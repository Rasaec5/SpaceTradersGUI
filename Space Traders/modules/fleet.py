"""
Fleet module — ship movement, state management, and utility helpers.
All functions require an authenticated SpaceTradersClient.
"""
import logging
import time
from datetime import datetime, timezone

from api_client import SpaceTradersClient, TransitError
from models import Ship, ShipNav, ShipCargo

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Ship queries
# ---------------------------------------------------------------------------

def get_ship(client: SpaceTradersClient, ship_symbol: str) -> Ship:
    data = client.get(f"/my/ships/{ship_symbol}")
    return Ship.from_dict(data["data"])


def list_ships(client: SpaceTradersClient) -> list[Ship]:
    ships = []
    page = 1
    while True:
        data = client.get("/my/ships", params={"page": page, "limit": 20})
        batch = data["data"]
        ships.extend(Ship.from_dict(s) for s in batch)
        meta = data.get("meta", {})
        if len(ships) >= meta.get("total", len(ships)):
            break
        page += 1
    return ships


def purchase_ship(client: SpaceTradersClient, ship_type: str, waypoint_symbol: str) -> Ship:
    data = client.post("/my/ships", {"shipType": ship_type, "waypointSymbol": waypoint_symbol})
    ship = Ship.from_dict(data["data"]["ship"])
    logger.info("[%s] Purchased %s at %s", client.agent_symbol, ship.symbol, waypoint_symbol)
    return ship


# ---------------------------------------------------------------------------
# State transitions
# ---------------------------------------------------------------------------

def orbit(client: SpaceTradersClient, ship_symbol: str) -> ShipNav:
    """Put ship into orbit. Safe to call if already in orbit."""
    ship = get_ship(client, ship_symbol)
    if ship.nav.status == "IN_ORBIT":
        return ship.nav
    data = client.post(f"/my/ships/{ship_symbol}/orbit")
    return ShipNav.from_dict(data["data"]["nav"])


def dock(client: SpaceTradersClient, ship_symbol: str) -> ShipNav:
    """Dock ship. Safe to call if already docked."""
    ship = get_ship(client, ship_symbol)
    if ship.nav.status == "DOCKED":
        return ship.nav
    data = client.post(f"/my/ships/{ship_symbol}/dock")
    return ShipNav.from_dict(data["data"]["nav"])


def navigate(client: SpaceTradersClient, ship_symbol: str, waypoint_symbol: str) -> ShipNav:
    """
    Navigate to a waypoint in the same system.
    Automatically waits for arrival before returning.
    Ship must be in orbit — calls orbit() first if needed.
    """
    ship = get_ship(client, ship_symbol)

    # Already there
    if ship.nav.waypoint_symbol == waypoint_symbol and ship.nav.status != "IN_TRANSIT":
        return ship.nav

    # Must be in orbit to navigate
    if ship.nav.status == "DOCKED":
        orbit(client, ship_symbol)

    # Ship might already be in transit to this waypoint
    if ship.nav.status == "IN_TRANSIT":
        client.wait_for_arrival(ship.nav.route.arrival)
        return get_ship(client, ship_symbol).nav

    data = client.post(f"/my/ships/{ship_symbol}/navigate", {"waypointSymbol": waypoint_symbol})
    nav = ShipNav.from_dict(data["data"]["nav"])
    logger.info("[%s] %s navigating to %s, arrival: %s",
                client.agent_symbol, ship_symbol, waypoint_symbol, nav.route.arrival)
    client.wait_for_arrival(nav.route.arrival)
    return get_ship(client, ship_symbol).nav


def warp(client: SpaceTradersClient, ship_symbol: str, waypoint_symbol: str) -> ShipNav:
    """Warp to a waypoint in a different system. Ship must be in orbit."""
    orbit(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/warp", {"waypointSymbol": waypoint_symbol})
    nav = ShipNav.from_dict(data["data"]["nav"])
    client.wait_for_arrival(nav.route.arrival)
    return get_ship(client, ship_symbol).nav


def jump(client: SpaceTradersClient, ship_symbol: str, waypoint_symbol: str) -> ShipNav:
    """Jump to a waypoint via jump gate. Ship must be in orbit. Triggers cooldown."""
    orbit(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/jump", {"waypointSymbol": waypoint_symbol})
    nav = ShipNav.from_dict(data["data"]["nav"])
    client.wait_for_cooldown(ship_symbol)
    return nav


def set_flight_mode(client: SpaceTradersClient, ship_symbol: str, mode: str) -> ShipNav:
    """
    Set flight mode: DRIFT | STEALTH | CRUISE | BURN
    - DRIFT: slowest, minimal fuel
    - CRUISE: default, balanced
    - BURN: fastest, double fuel
    - STEALTH: slow, avoids detection
    """
    data = client.patch(f"/my/ships/{ship_symbol}/nav", {"flightMode": mode})
    return ShipNav.from_dict(data["data"])


# ---------------------------------------------------------------------------
# Fuel
# ---------------------------------------------------------------------------

def refuel(client: SpaceTradersClient, ship_symbol: str, units: int = None, from_cargo: bool = False) -> dict:
    """
    Refuel ship. Ship must be docked.
    units=None means fill to capacity.
    from_cargo=True uses FUEL from cargo instead of purchasing.
    """
    dock(client, ship_symbol)
    body: dict = {"fromCargo": from_cargo}
    if units is not None:
        body["units"] = units
    data = client.post(f"/my/ships/{ship_symbol}/refuel", body)
    fuel = data["data"]["fuel"]
    logger.info("[%s] %s refueled: %d/%d", client.agent_symbol, ship_symbol,
                fuel["current"], fuel["capacity"])
    return data["data"]


def refuel_if_needed(client: SpaceTradersClient, ship_symbol: str, threshold: float = 0.5):
    """Refuel if below threshold fraction (default 50%)."""
    ship = get_ship(client, ship_symbol)
    if ship.fuel.pct < threshold:
        refuel(client, ship_symbol)


# ---------------------------------------------------------------------------
# Cargo
# ---------------------------------------------------------------------------

def get_cargo(client: SpaceTradersClient, ship_symbol: str) -> ShipCargo:
    data = client.get(f"/my/ships/{ship_symbol}/cargo")
    return ShipCargo.from_dict(data["data"])


def jettison(client: SpaceTradersClient, ship_symbol: str, trade_symbol: str, units: int) -> dict:
    """Jettison cargo into space. Use to dump low-value ore when full."""
    data = client.post(f"/my/ships/{ship_symbol}/jettison", {
        "symbol": trade_symbol,
        "units": units,
    })
    logger.info("[%s] %s jettisoned %dx %s", client.agent_symbol, ship_symbol, units, trade_symbol)
    return data["data"]


def transfer_cargo(client: SpaceTradersClient, from_ship: str, to_ship: str,
                   trade_symbol: str, units: int) -> dict:
    """Transfer cargo between two ships at the same waypoint."""
    data = client.post(f"/my/ships/{from_ship}/transfer", {
        "tradeSymbol": trade_symbol,
        "units": units,
        "shipSymbol": to_ship,
    })
    return data["data"]
