"""
Exploration module — system/waypoint discovery, scanning, charting.
Writes all discovered waypoint and shipyard data into the SQLite database.
"""
import logging

from api_client import SpaceTradersClient
from models import Waypoint
from modules.fleet import orbit

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# System queries
# ---------------------------------------------------------------------------

def list_systems(client: SpaceTradersClient, page: int = 1, limit: int = 20) -> list[dict]:
    data = client.get("/systems", params={"page": page, "limit": limit})
    return data["data"]


def get_system(client: SpaceTradersClient, system_symbol: str) -> dict:
    data = client.get(f"/systems/{system_symbol}")
    return data["data"]


# ---------------------------------------------------------------------------
# Waypoint queries
# ---------------------------------------------------------------------------

def list_waypoints(client: SpaceTradersClient, system_symbol: str,
                   trait: str = None, waypoint_type: str = None) -> list[Waypoint]:
    waypoints = []
    page = 1
    params: dict = {"limit": 20}
    if trait:
        params["traits"] = trait
    if waypoint_type:
        params["type"] = waypoint_type

    while True:
        params["page"] = page
        data = client.get(f"/systems/{system_symbol}/waypoints", params=params)
        batch = data["data"]
        waypoints.extend(Waypoint.from_dict(w) for w in batch)
        meta = data.get("meta", {})
        if len(waypoints) >= meta.get("total", len(waypoints)):
            break
        page += 1

    _save_waypoints_to_db(waypoints, system_symbol)
    return waypoints


def get_waypoint(client: SpaceTradersClient, system_symbol: str,
                 waypoint_symbol: str) -> Waypoint:
    data = client.get(f"/systems/{system_symbol}/waypoints/{waypoint_symbol}")
    wp = Waypoint.from_dict(data["data"])
    _save_waypoints_to_db([wp], system_symbol)
    return wp


def find_waypoints_with_trait(client: SpaceTradersClient, system_symbol: str,
                               trait: str) -> list[Waypoint]:
    return list_waypoints(client, system_symbol, trait=trait)


def find_marketplace_waypoints(client: SpaceTradersClient,
                                system_symbol: str) -> list[Waypoint]:
    return find_waypoints_with_trait(client, system_symbol, "MARKETPLACE")


def find_asteroid_waypoints(client: SpaceTradersClient,
                             system_symbol: str) -> list[Waypoint]:
    return (list_waypoints(client, system_symbol, waypoint_type="ENGINEERED_ASTEROID") +
            list_waypoints(client, system_symbol, waypoint_type="ASTEROID"))


def get_shipyard(client: SpaceTradersClient, system_symbol: str,
                 waypoint_symbol: str) -> dict:
    data = client.get(
        f"/systems/{system_symbol}/waypoints/{waypoint_symbol}/shipyard"
    )
    yard = data["data"]
    _save_shipyard_to_db(waypoint_symbol, yard)
    return yard


def get_jump_gate(client: SpaceTradersClient, system_symbol: str,
                  waypoint_symbol: str) -> dict:
    data = client.get(
        f"/systems/{system_symbol}/waypoints/{waypoint_symbol}/jump-gate"
    )
    gate = data["data"]
    _save_jump_gate_to_db(waypoint_symbol, gate)
    return gate


def get_construction(client: SpaceTradersClient, system_symbol: str,
                     waypoint_symbol: str) -> dict:
    data = client.get(
        f"/systems/{system_symbol}/waypoints/{waypoint_symbol}/construction"
    )
    return data["data"]


def supply_construction(client: SpaceTradersClient, system_symbol: str,
                         waypoint_symbol: str, ship_symbol: str,
                         trade_symbol: str, units: int) -> dict:
    data = client.post(
        f"/systems/{system_symbol}/waypoints/{waypoint_symbol}/construction/supply",
        {"shipSymbol": ship_symbol, "tradeSymbol": trade_symbol, "units": units},
    )
    return data["data"]


# ---------------------------------------------------------------------------
# Active scanning
# ---------------------------------------------------------------------------

def scan_systems(client: SpaceTradersClient, ship_symbol: str) -> list[dict]:
    orbit(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/scan/systems")
    client.wait_for_cooldown(ship_symbol)
    return data["data"]["systems"]


def scan_waypoints(client: SpaceTradersClient, ship_symbol: str) -> list[Waypoint]:
    orbit(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/scan/waypoints")
    client.wait_for_cooldown(ship_symbol)
    waypoints = [Waypoint.from_dict(w) for w in data["data"]["waypoints"]]
    if waypoints:
        _save_waypoints_to_db(waypoints, waypoints[0].system_symbol)
    return waypoints


def scan_ships(client: SpaceTradersClient, ship_symbol: str) -> list[dict]:
    orbit(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/scan/ships")
    client.wait_for_cooldown(ship_symbol)
    return data["data"]["ships"]


def chart_waypoint(client: SpaceTradersClient, ship_symbol: str) -> dict:
    orbit(client, ship_symbol)
    data = client.post(f"/my/ships/{ship_symbol}/chart")
    waypoint = data["data"]["waypoint"]
    logger.info("[%s] %s charted %s", client.agent_symbol, ship_symbol,
                waypoint.get("symbol"))
    return data["data"]


# ---------------------------------------------------------------------------
# DB write helpers
# ---------------------------------------------------------------------------

def _save_waypoints_to_db(waypoints: list[Waypoint], system_symbol: str):
    try:
        from database import db
        for wp in waypoints:
            traits = [t.symbol for t in wp.traits]
            db.upsert_waypoint(
                symbol=wp.symbol,
                wtype=wp.type,
                system_symbol=system_symbol,
                x=wp.x,
                y=wp.y,
                traits=traits,
            )
    except Exception as e:
        logger.debug("DB waypoint write failed: %s", e)


def _save_shipyard_to_db(waypoint_symbol: str, yard: dict):
    try:
        from database import db
        for ship in yard.get("ships", []):
            db.upsert_shipyard_ship(
                waypoint_symbol=waypoint_symbol,
                ship_type=ship.get("type", ""),
                purchase_price=ship.get("purchasePrice", 0),
            )
    except Exception as e:
        logger.debug("DB shipyard write failed: %s", e)


def _save_jump_gate_to_db(waypoint_symbol: str, gate: dict):
    try:
        from database import db
        connections = [c.get("symbol", "") for c in gate.get("connections", [])]
        db.upsert_jump_gate(waypoint_symbol, connections)
    except Exception as e:
        logger.debug("DB jump gate write failed: %s", e)
