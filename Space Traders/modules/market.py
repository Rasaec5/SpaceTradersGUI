"""
Market module — price fetching, caching, and trade route analysis.
Writes all fetched data into the SQLite database for persistent history.
"""
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone

from api_client import SpaceTradersClient
from config import DATA_DIR
from models import Market, MarketTradeGood

logger = logging.getLogger(__name__)

_PRICE_CACHE_FILE = os.path.join(DATA_DIR, "market_prices.json")
_CACHE_TTL_SECONDS = 300  # 5 minutes


@dataclass
class TradeRoute:
    trade_symbol: str
    buy_waypoint: str
    buy_price: int
    sell_waypoint: str
    sell_price: int
    trade_volume: int

    @property
    def profit_per_unit(self) -> int:
        return self.sell_price - self.buy_price

    @property
    def estimated_profit(self) -> int:
        return self.profit_per_unit * self.trade_volume


# ---------------------------------------------------------------------------
# Market data fetching
# ---------------------------------------------------------------------------

def get_market(client: SpaceTradersClient, system_symbol: str,
               waypoint_symbol: str) -> Market:
    """Fetch market data. Uses JSON cache if fresh (< 5 min)."""
    cached = _load_cache(waypoint_symbol)
    if cached:
        return Market.from_dict(cached)
    data = client.get(f"/systems/{system_symbol}/waypoints/{waypoint_symbol}/market")
    market_data = data["data"]
    _save_cache(waypoint_symbol, market_data)
    _write_to_db(market_data)
    return Market.from_dict(market_data)


def get_market_uncached(client: SpaceTradersClient, system_symbol: str,
                        waypoint_symbol: str) -> Market:
    """Force a fresh fetch, bypassing the JSON cache."""
    data = client.get(f"/systems/{system_symbol}/waypoints/{waypoint_symbol}/market")
    market_data = data["data"]
    _save_cache(waypoint_symbol, market_data)
    _write_to_db(market_data)
    return Market.from_dict(market_data)


# ---------------------------------------------------------------------------
# Price analysis (in-memory, from Market objects)
# ---------------------------------------------------------------------------

def find_best_sell(markets: list[Market], trade_symbol: str) -> tuple[str, int] | None:
    best_waypoint, best_price = None, -1
    for market in markets:
        good = market.get_trade_good(trade_symbol)
        if good and market.sells(trade_symbol) and good.sell_price > best_price:
            best_price = good.sell_price
            best_waypoint = market.symbol
    return (best_waypoint, best_price) if best_waypoint else None


def find_best_buy(markets: list[Market], trade_symbol: str) -> tuple[str, int] | None:
    best_waypoint, best_price = None, float("inf")
    for market in markets:
        good = market.get_trade_good(trade_symbol)
        if good and good.purchase_price > 0 and good.purchase_price < best_price:
            best_price = good.purchase_price
            best_waypoint = market.symbol
    return (best_waypoint, int(best_price)) if best_waypoint else None


def get_trade_routes(markets: list[Market], min_profit: int = 50,
                     preferred_symbols: list[str] = None,
                     blacklist_symbols: list[str] = None,
                     max_buy_price: int = None) -> list[TradeRoute]:
    """
    Compute profitable routes from a list of Market objects.
    preferred_symbols: if set, only consider these trade goods
    blacklist_symbols: never trade these goods
    max_buy_price:     skip routes where buy price exceeds this
    """
    blacklist = set(blacklist_symbols or [])
    preferred = set(preferred_symbols) if preferred_symbols else None

    by_symbol: dict[str, list[tuple[str, MarketTradeGood]]] = {}
    for market in markets:
        for good in market.trade_goods:
            if good.symbol in blacklist:
                continue
            if preferred and good.symbol not in preferred:
                continue
            by_symbol.setdefault(good.symbol, []).append((market.symbol, good))

    routes: list[TradeRoute] = []
    for symbol, entries in by_symbol.items():
        if len(entries) < 2:
            continue
        buyers  = [(wp, g) for wp, g in entries if g.purchase_price > 0]
        sellers = [(wp, g) for wp, g in entries if g.sell_price > 0]
        for buy_wp, buy_good in buyers:
            if max_buy_price and buy_good.purchase_price > max_buy_price:
                continue
            for sell_wp, sell_good in sellers:
                if buy_wp == sell_wp:
                    continue
                profit = sell_good.sell_price - buy_good.purchase_price
                if profit >= min_profit:
                    routes.append(TradeRoute(
                        trade_symbol=symbol,
                        buy_waypoint=buy_wp,
                        buy_price=buy_good.purchase_price,
                        sell_waypoint=sell_wp,
                        sell_price=sell_good.sell_price,
                        trade_volume=min(buy_good.trade_volume, sell_good.trade_volume),
                    ))

    routes.sort(key=lambda r: r.estimated_profit, reverse=True)
    return routes


def get_trade_routes_from_db(system_symbol: str = None,
                              min_profit: int = 50) -> list[dict]:
    """Query trade routes directly from the SQLite database."""
    from database import db
    return db.get_trade_routes(min_profit=min_profit, system_symbol=system_symbol)


# ---------------------------------------------------------------------------
# DB write helper
# ---------------------------------------------------------------------------

def _write_to_db(market_data: dict):
    """Persist market data to SQLite. Silently ignores errors."""
    try:
        from database import db
        wp = market_data.get("symbol", "")
        if not wp:
            return

        # Listings (imports/exports/exchange — no price data needed)
        for good in market_data.get("imports", []):
            db.upsert_market_listing(wp, good["symbol"], "IMPORT")
        for good in market_data.get("exports", []):
            db.upsert_market_listing(wp, good["symbol"], "EXPORT")
        for good in market_data.get("exchange", []):
            db.upsert_market_listing(wp, good["symbol"], "EXCHANGE")

        # Full price rows (only present when ship is docked here)
        for good in market_data.get("tradeGoods", []):
            db.upsert_market_good(
                waypoint_symbol=wp,
                trade_symbol=good["symbol"],
                good_type=good.get("type", "EXCHANGE"),
                purchase_price=good.get("purchasePrice", 0),
                sell_price=good.get("sellPrice", 0),
                supply=good.get("supply", ""),
                demand=good.get("activity", ""),
                trade_volume=good.get("tradeVolume", 0),
            )
    except Exception as e:
        logger.debug("DB write failed for market: %s", e)


# ---------------------------------------------------------------------------
# JSON cache helpers (kept for fast TTL-based reads)
# ---------------------------------------------------------------------------

def _load_cache(waypoint_symbol: str) -> dict | None:
    if not os.path.exists(_PRICE_CACHE_FILE):
        return None
    try:
        with open(_PRICE_CACHE_FILE) as f:
            cache = json.load(f)
    except (json.JSONDecodeError, OSError):
        return None
    entry = cache.get(waypoint_symbol)
    if not entry:
        return None
    age = datetime.now(timezone.utc).timestamp() - entry.get("_cached_at", 0)
    if age > _CACHE_TTL_SECONDS:
        return None
    return entry.get("data")


def _save_cache(waypoint_symbol: str, market_data: dict):
    os.makedirs(DATA_DIR, exist_ok=True)
    cache: dict = {}
    if os.path.exists(_PRICE_CACHE_FILE):
        try:
            with open(_PRICE_CACHE_FILE) as f:
                cache = json.load(f)
        except (json.JSONDecodeError, OSError):
            cache = {}
    cache[waypoint_symbol] = {
        "_cached_at": datetime.now(timezone.utc).timestamp(),
        "data": market_data,
    }
    with open(_PRICE_CACHE_FILE, "w") as f:
        json.dump(cache, f, indent=2)
