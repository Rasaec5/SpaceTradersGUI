"""
Trading strategy — automated inter-market arbitrage.

Params:
  min_profit_per_unit  — skip routes below this (default 100 cr)
  max_fill             — don't fill cargo beyond this fraction (default 0.9)
  rescan_interval      — rescan all markets every N cycles (default 5)
  preferred_symbols    — only trade these goods (comma-sep string or list)
  blacklist_symbols    — never trade these goods
  max_buy_price        — skip any route where buy price exceeds this
  trade_volume_limit   — cap units bought per trip (0 = no cap, default 0)
  min_trade_volume     — skip routes with volume below this (default 1)
"""
import logging
import time

from api_client import SpaceTradersClient
from models import Market
from modules import fleet, market as market_mod
from modules.exploration import find_marketplace_waypoints
from strategies.base_strategy import BaseStrategy

logger = logging.getLogger(__name__)


def _parse_symbols(val) -> list[str]:
    """Accept either a list or a comma-separated string."""
    if not val:
        return []
    if isinstance(val, list):
        return [s.strip().upper() for s in val if s.strip()]
    return [s.strip().upper() for s in str(val).split(",") if s.strip()]


class TradingStrategy(BaseStrategy):
    def __init__(
        self,
        client: SpaceTradersClient,
        ship_symbol: str,
        system_symbol: str,
        min_profit_per_unit: int = 100,
        max_fill: float = 0.9,
        rescan_interval: int = 5,
        preferred_symbols=None,     # only trade these goods
        blacklist_symbols=None,     # never trade these goods
        max_buy_price: int = None,  # skip if buy price exceeds this
        trade_volume_limit: int = 0,    # cap units per trip (0 = no limit)
        min_trade_volume: int = 1,      # skip routes with trade_volume < this
    ):
        super().__init__(client, ship_symbol)
        self.system_symbol = system_symbol
        self.min_profit_per_unit = min_profit_per_unit
        self.max_fill = max_fill
        self.rescan_interval = rescan_interval
        self.preferred_symbols = _parse_symbols(preferred_symbols)
        self.blacklist_symbols = _parse_symbols(blacklist_symbols)
        self.max_buy_price = max_buy_price
        self.trade_volume_limit = max(0, int(trade_volume_limit or 0))
        self.min_trade_volume = max(1, int(min_trade_volume or 1))
        self._markets: list[Market] = []

    def _refresh_markets(self):
        self.log("Scanning markets...")
        self.set_action("Scanning markets")
        waypoints = find_marketplace_waypoints(self.client, self.system_symbol)
        self._markets = []
        for wp in waypoints:
            try:
                m = market_mod.get_market(self.client, self.system_symbol, wp.symbol)
                self._markets.append(m)
            except Exception as e:
                self.log(f"Failed to fetch market {wp.symbol}: {e}", "warning")
        self.log(f"Found {len(self._markets)} markets")

    def run_cycle(self):
        if not self._markets or self.cycle_count % self.rescan_interval == 0:
            self._refresh_markets()

        if not self._markets:
            self.log("No markets found, waiting...")
            time.sleep(30)
            return

        routes = market_mod.get_trade_routes(
            self._markets,
            min_profit=self.min_profit_per_unit,
            preferred_symbols=self.preferred_symbols or None,
            blacklist_symbols=self.blacklist_symbols or None,
            max_buy_price=self.max_buy_price,
        )

        if self.min_trade_volume > 1:
            routes = [r for r in routes if r.trade_volume >= self.min_trade_volume]

        if not routes:
            self.log(f"No profitable routes (min {self.min_profit_per_unit} cr/unit), waiting...")
            time.sleep(60)
            return

        route = routes[0]
        self.log(f"Best route: {route.trade_symbol} "
                 f"{route.buy_waypoint}@{route.buy_price} → "
                 f"{route.sell_waypoint}@{route.sell_price} "
                 f"(+{route.profit_per_unit} cr/unit)")

        ship = fleet.get_ship(self.client, self.ship_symbol)
        cargo_space = int(ship.cargo.capacity * self.max_fill) - ship.cargo.units
        units_to_buy = min(cargo_space, route.trade_volume)
        if self.trade_volume_limit > 0:
            units_to_buy = min(units_to_buy, self.trade_volume_limit)

        if units_to_buy <= 0:
            self.log("Cargo full, clearing before next route...")
            self._sell_all_at_best(ship)
            return

        # Buy
        self.set_action(f"Buying {route.trade_symbol} @ {route.buy_waypoint}")
        fleet.navigate(self.client, self.ship_symbol, route.buy_waypoint)
        fleet.dock(self.client, self.ship_symbol)
        fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.4)
        self.log(f"Buying {units_to_buy}x {route.trade_symbol} @ {route.buy_price} cr")
        self.client.post(f"/my/ships/{self.ship_symbol}/purchase", {
            "symbol": route.trade_symbol,
            "units": units_to_buy,
        })

        # Sell
        self.set_action(f"Selling {route.trade_symbol} @ {route.sell_waypoint}")
        fleet.navigate(self.client, self.ship_symbol, route.sell_waypoint)
        fleet.dock(self.client, self.ship_symbol)
        fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.4)

        ship = fleet.get_ship(self.client, self.ship_symbol)
        item = ship.cargo.find(route.trade_symbol)
        if item and item.units > 0:
            self.log(f"Selling {item.units}x {route.trade_symbol} @ {route.sell_price} cr")
            self.client.post(f"/my/ships/{self.ship_symbol}/sell", {
                "symbol": route.trade_symbol,
                "units": item.units,
            })
            profit = (route.sell_price - route.buy_price) * item.units
            self.log(f"Cycle profit: {profit:,} cr")

    def _sell_all_at_best(self, ship):
        for item in ship.cargo.inventory:
            result = market_mod.find_best_sell(self._markets, item.symbol)
            if result:
                wp, _ = result
                fleet.navigate(self.client, self.ship_symbol, wp)
                fleet.dock(self.client, self.ship_symbol)
                fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.4)
                self.client.post(f"/my/ships/{self.ship_symbol}/sell", {
                    "symbol": item.symbol,
                    "units": item.units,
                })
