"""
Mining module — survey, extract, siphon, and cargo selling helpers.
"""
import logging
from datetime import datetime, timezone

from api_client import SpaceTradersClient
from models import Survey, ShipCargo, Market
from modules.fleet import orbit, dock

logger = logging.getLogger(__name__)

# Ore symbols roughly ordered by value (low → high)
_ORE_VALUE_RANK = [
    "ICE_WATER", "QUARTZ_SAND", "SILICON_CRYSTALS", "AMMONIA_ICE",
    "IRON_ORE", "COPPER_ORE", "ALUMINUM_ORE", "SILVER_ORE",
    "GOLD_ORE", "PLATINUM_ORE", "DIAMONDS", "URANITE_ORE", "MERITIUM_ORE",
]


# ---------------------------------------------------------------------------
# Survey
# ---------------------------------------------------------------------------

def survey(client: SpaceTradersClient, ship_symbol: str) -> list[Survey]:
    """
    Survey the current asteroid field. Ship must be in orbit.
    Waits for cooldown before returning.
    """
    orbit(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/survey")
    surveys = [Survey.from_dict(s) for s in data["data"]["surveys"]]
    client.wait_for_cooldown(ship_symbol)
    logger.info("[%s] %s surveyed: %d surveys", client.agent_symbol, ship_symbol, len(surveys))
    _save_surveys_to_db(surveys)
    return surveys


def get_best_survey(surveys: list[Survey]) -> Survey | None:
    """
    Return the highest-value unexpired survey.
    Scores by size (LARGE > MODERATE > SMALL) then rare deposit count.
    """
    _size_score = {"LARGE": 3, "MODERATE": 2, "SMALL": 1}
    _rare = {"DIAMONDS", "PLATINUM_ORE", "GOLD_ORE", "MERITIUM_ORE", "URANITE_ORE"}

    now = datetime.now(timezone.utc)
    valid = []
    for s in surveys:
        exp = datetime.fromisoformat(s.expiration.replace("Z", "+00:00"))
        if exp > now:
            rare_count = sum(1 for d in s.deposits if d.symbol in _rare)
            score = _size_score.get(s.size, 1) * 10 + rare_count
            valid.append((score, s))

    if not valid:
        return None
    valid.sort(key=lambda x: x[0], reverse=True)
    return valid[0][1]


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

def extract(client: SpaceTradersClient, ship_symbol: str,
            survey: Survey = None) -> dict:
    """
    Extract resources. Ship must be in orbit.
    Optionally uses a survey for better yields.
    Waits for cooldown after extracting.
    """
    orbit(client, ship_symbol)
    if survey:
        data = client.post(f"/my/ships/{ship_symbol}/extract/survey", survey.__dict__ | {
            "deposits": [{"symbol": d.symbol} for d in survey.deposits],
        })
    else:
        data = client.post(f"/my/ships/{ship_symbol}/extract")

    extraction = data["data"]["extraction"]
    yield_data = extraction.get("yield", {})
    logger.info("[%s] %s extracted %dx %s",
                client.agent_symbol, ship_symbol,
                yield_data.get("units", 0), yield_data.get("symbol", "?"))
    client.wait_for_cooldown(ship_symbol)
    return data["data"]


def siphon(client: SpaceTradersClient, ship_symbol: str) -> dict:
    """
    Siphon gases from a gas giant. Ship must be in orbit.
    Waits for cooldown after siphoning.
    """
    orbit(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/siphon")
    siphon_data = data["data"]["siphon"]
    yield_data = siphon_data.get("yield", {})
    logger.info("[%s] %s siphoned %dx %s",
                client.agent_symbol, ship_symbol,
                yield_data.get("units", 0), yield_data.get("symbol", "?"))
    client.wait_for_cooldown(ship_symbol)
    return data["data"]


# ---------------------------------------------------------------------------
# Selling
# ---------------------------------------------------------------------------

def sell_cargo_item(client: SpaceTradersClient, ship_symbol: str,
                    trade_symbol: str, units: int) -> dict:
    """Sell a specific cargo item. Ship must be docked."""
    dock(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/sell", {
        "symbol": trade_symbol,
        "units": units,
    })
    tx = data["data"]["transaction"]
    logger.info("[%s] %s sold %dx %s @ %d cr each (total: %d cr)",
                client.agent_symbol, ship_symbol,
                tx["units"], tx["tradeSymbol"],
                tx["pricePerUnit"], tx["totalPrice"])
    return data["data"]


def sell_all_cargo(client: SpaceTradersClient, ship_symbol: str,
                   market: Market, skip_symbols: list[str] = None) -> int:
    """
    Sell all cargo items that this market accepts.
    skip_symbols: items to hold (e.g., contract delivery goods).
    Returns total credits earned.
    """
    skip = set(skip_symbols or [])
    dock(client, ship_symbol)
    from modules.fleet import get_cargo
    cargo = get_cargo(client, ship_symbol)
    total_earned = 0

    for item in cargo.inventory:
        if item.symbol in skip:
            continue
        if not market.sells(item.symbol):
            continue
        result = sell_cargo_item(client, ship_symbol, item.symbol, item.units)
        total_earned += result["transaction"]["totalPrice"]

    return total_earned


def jettison_low_value(client: SpaceTradersClient, ship_symbol: str,
                       keep_symbols: list[str] = None, keep_top_n: int = 3):
    """
    When cargo is full, jettison the lowest-value ore to make room.
    Keeps items in keep_symbols and the top-N most valuable by rank.
    """
    keep = set(keep_symbols or [])
    from modules.fleet import get_cargo, jettison as _jettison
    cargo = get_cargo(client, ship_symbol)

    # Sort by value rank (lowest first = first to jettison)
    def rank(symbol: str) -> int:
        try:
            return _ORE_VALUE_RANK.index(symbol)
        except ValueError:
            return len(_ORE_VALUE_RANK)  # unknown = treat as high value

    dumpable = [
        item for item in sorted(cargo.inventory, key=lambda i: rank(i.symbol))
        if item.symbol not in keep
    ]

    for item in dumpable[:-keep_top_n] if len(dumpable) > keep_top_n else []:
        _jettison(client, ship_symbol, item.symbol, item.units)


# ---------------------------------------------------------------------------
# DB helper
# ---------------------------------------------------------------------------

def _save_surveys_to_db(surveys: list[Survey]):
    try:
        from database import db
        for s in surveys:
            db.upsert_survey(
                signature=s.signature,
                waypoint_symbol=s.symbol,
                deposits=s.deposit_symbols(),
                size=s.size,
                expiration=s.expiration,
            )
    except Exception as e:
        logger.debug("DB survey write failed: %s", e)


# ---------------------------------------------------------------------------
# Refine
# ---------------------------------------------------------------------------

def refine(client: SpaceTradersClient, ship_symbol: str, produce: str) -> dict:
    """
    Refine raw materials into processed goods on ships with a refinery mount.
    produce: e.g. IRON, COPPER, SILVER, GOLD, ALUMINUM, PLATINUM, URANITE, MERITIUM, FUEL
    Triggers cooldown.
    """
    data = client.post(f"/my/ships/{ship_symbol}/refine", {"produce": produce})
    client.wait_for_cooldown(ship_symbol)
    return data["data"]
