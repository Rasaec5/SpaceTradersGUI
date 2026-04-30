"""
SQLite database for persisting explored game world data.

Tables:
  waypoints       — every waypoint seen, with traits
  market_goods    — price snapshots per waypoint (latest row per good)
  shipyard_ships  — ships for sale per shipyard
  surveys         — active/recent survey results from asteroid mining
  jump_gates      — connected systems per jump gate waypoint
  trade_routes    — cached computed trade routes (for quick GUI reads)
"""
import json
import logging
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone

from config import DATA_DIR

logger = logging.getLogger(__name__)

_DB_PATH = os.path.join(DATA_DIR, "spacetraders.db")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS waypoints (
    symbol          TEXT PRIMARY KEY,
    type            TEXT,
    system_symbol   TEXT,
    x               INTEGER,
    y               INTEGER,
    traits          TEXT,       -- JSON array of trait symbols
    last_scanned    REAL        -- unix timestamp
);
CREATE INDEX IF NOT EXISTS idx_waypoints_system ON waypoints(system_symbol);
CREATE INDEX IF NOT EXISTS idx_waypoints_type   ON waypoints(type);

CREATE TABLE IF NOT EXISTS market_goods (
    waypoint_symbol TEXT    NOT NULL,
    trade_symbol    TEXT    NOT NULL,
    good_type       TEXT,           -- EXPORT | IMPORT | EXCHANGE
    purchase_price  INTEGER,
    sell_price      INTEGER,
    supply          TEXT,
    demand          TEXT,
    trade_volume    INTEGER,
    recorded_at     REAL    NOT NULL,
    PRIMARY KEY (waypoint_symbol, trade_symbol)
);
CREATE INDEX IF NOT EXISTS idx_mg_trade ON market_goods(trade_symbol);

CREATE TABLE IF NOT EXISTS market_listings (
    waypoint_symbol TEXT NOT NULL,
    trade_symbol    TEXT NOT NULL,
    listing_type    TEXT NOT NULL,  -- IMPORT | EXPORT | EXCHANGE
    PRIMARY KEY (waypoint_symbol, trade_symbol, listing_type)
);

CREATE TABLE IF NOT EXISTS shipyard_ships (
    waypoint_symbol TEXT    NOT NULL,
    ship_type       TEXT    NOT NULL,
    purchase_price  INTEGER,
    recorded_at     REAL    NOT NULL,
    PRIMARY KEY (waypoint_symbol, ship_type)
);

CREATE TABLE IF NOT EXISTS surveys (
    signature       TEXT PRIMARY KEY,
    waypoint_symbol TEXT,
    deposits        TEXT,       -- JSON array of deposit symbols
    size            TEXT,       -- SMALL | MODERATE | LARGE
    expiration      TEXT,       -- ISO 8601
    recorded_at     REAL
);

CREATE TABLE IF NOT EXISTS jump_gates (
    waypoint_symbol     TEXT PRIMARY KEY,
    connected_systems   TEXT,   -- JSON array of system symbols
    recorded_at         REAL
);
"""


class Database:
    """Thread-safe SQLite wrapper. One instance shared across all threads."""

    def __init__(self, db_path: str = _DB_PATH):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._path = db_path
        self._local = threading.local()
        self._init_schema()

    def _conn(self) -> sqlite3.Connection:
        """Return a per-thread connection (SQLite connections aren't thread-safe)."""
        if not hasattr(self._local, "conn") or self._local.conn is None:
            self._local.conn = sqlite3.connect(self._path, check_same_thread=False)
            self._local.conn.row_factory = sqlite3.Row
            self._local.conn.execute("PRAGMA journal_mode=WAL")
        return self._local.conn

    def _init_schema(self):
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _tx(self):
        conn = self._conn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    # ------------------------------------------------------------------
    # Waypoints
    # ------------------------------------------------------------------

    def upsert_waypoint(self, symbol: str, wtype: str, system_symbol: str,
                        x: int, y: int, traits: list[str]):
        with self._tx() as conn:
            conn.execute("""
                INSERT INTO waypoints (symbol, type, system_symbol, x, y, traits, last_scanned)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                    type=excluded.type, traits=excluded.traits,
                    last_scanned=excluded.last_scanned
            """, (symbol, wtype, system_symbol, x, y,
                  json.dumps(traits), _now()))

    def get_waypoints(self, system_symbol: str = None,
                      wtype: str = None, trait: str = None) -> list[dict]:
        q = "SELECT * FROM waypoints WHERE 1=1"
        args = []
        if system_symbol:
            q += " AND system_symbol=?"
            args.append(system_symbol)
        if wtype:
            q += " AND type=?"
            args.append(wtype)
        if trait:
            # JSON array contains check
            q += " AND traits LIKE ?"
            args.append(f'%"{trait}"%')
        q += " ORDER BY system_symbol, symbol"
        rows = self._conn().execute(q, args).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Market goods
    # ------------------------------------------------------------------

    def upsert_market_good(self, waypoint_symbol: str, trade_symbol: str,
                           good_type: str, purchase_price: int, sell_price: int,
                           supply: str, demand: str, trade_volume: int):
        with self._tx() as conn:
            conn.execute("""
                INSERT INTO market_goods
                    (waypoint_symbol, trade_symbol, good_type, purchase_price,
                     sell_price, supply, demand, trade_volume, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(waypoint_symbol, trade_symbol) DO UPDATE SET
                    good_type=excluded.good_type,
                    purchase_price=excluded.purchase_price,
                    sell_price=excluded.sell_price,
                    supply=excluded.supply,
                    demand=excluded.demand,
                    trade_volume=excluded.trade_volume,
                    recorded_at=excluded.recorded_at
            """, (waypoint_symbol, trade_symbol, good_type, purchase_price,
                  sell_price, supply, demand, trade_volume, _now()))

    def upsert_market_listing(self, waypoint_symbol: str,
                               trade_symbol: str, listing_type: str):
        with self._tx() as conn:
            conn.execute("""
                INSERT OR IGNORE INTO market_listings
                    (waypoint_symbol, trade_symbol, listing_type)
                VALUES (?, ?, ?)
            """, (waypoint_symbol, trade_symbol, listing_type))

    def get_market_goods(self, waypoint_symbol: str = None,
                         trade_symbol: str = None) -> list[dict]:
        q = "SELECT * FROM market_goods WHERE 1=1"
        args = []
        if waypoint_symbol:
            q += " AND waypoint_symbol=?"
            args.append(waypoint_symbol)
        if trade_symbol:
            q += " AND trade_symbol=?"
            args.append(trade_symbol)
        q += " ORDER BY waypoint_symbol, trade_symbol"
        return [dict(r) for r in self._conn().execute(q, args).fetchall()]

    def get_best_sell(self, trade_symbol: str) -> dict | None:
        """Return the waypoint with highest sell_price for a trade symbol."""
        row = self._conn().execute("""
            SELECT * FROM market_goods
            WHERE trade_symbol=? AND sell_price > 0
            ORDER BY sell_price DESC LIMIT 1
        """, (trade_symbol,)).fetchone()
        return dict(row) if row else None

    def get_best_buy(self, trade_symbol: str) -> dict | None:
        """Return the waypoint with lowest purchase_price for a trade symbol."""
        row = self._conn().execute("""
            SELECT * FROM market_goods
            WHERE trade_symbol=? AND purchase_price > 0
            ORDER BY purchase_price ASC LIMIT 1
        """, (trade_symbol,)).fetchone()
        return dict(row) if row else None

    def get_trade_routes(self, min_profit: int = 50,
                          system_symbol: str = None) -> list[dict]:
        """
        Compute all profitable trade routes from stored market data.
        Returns list of dicts sorted by profit_per_unit desc.
        """
        scope = ""
        args: list = []
        if system_symbol:
            scope = """
                JOIN waypoints w ON mg.waypoint_symbol = w.symbol
                AND w.system_symbol = ?
            """
            args.append(system_symbol)

        query = f"""
            SELECT
                b.trade_symbol,
                b.waypoint_symbol  AS buy_waypoint,
                b.purchase_price   AS buy_price,
                s.waypoint_symbol  AS sell_waypoint,
                s.sell_price,
                (s.sell_price - b.purchase_price) AS profit_per_unit,
                MIN(b.trade_volume, s.trade_volume) AS trade_volume,
                b.supply, s.demand
            FROM market_goods b
            JOIN market_goods s ON b.trade_symbol = s.trade_symbol
                AND b.waypoint_symbol != s.waypoint_symbol
                AND b.purchase_price > 0
                AND s.sell_price > 0
                AND (s.sell_price - b.purchase_price) >= ?
            {scope}
            ORDER BY profit_per_unit DESC
        """
        args_full = [min_profit] + args
        return [dict(r) for r in self._conn().execute(query, args_full).fetchall()]

    # ------------------------------------------------------------------
    # Shipyards
    # ------------------------------------------------------------------

    def upsert_shipyard_ship(self, waypoint_symbol: str, ship_type: str,
                              purchase_price: int):
        with self._tx() as conn:
            conn.execute("""
                INSERT INTO shipyard_ships
                    (waypoint_symbol, ship_type, purchase_price, recorded_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(waypoint_symbol, ship_type) DO UPDATE SET
                    purchase_price=excluded.purchase_price,
                    recorded_at=excluded.recorded_at
            """, (waypoint_symbol, ship_type, purchase_price, _now()))

    def get_shipyard_ships(self, waypoint_symbol: str = None) -> list[dict]:
        q = "SELECT * FROM shipyard_ships"
        args = []
        if waypoint_symbol:
            q += " WHERE waypoint_symbol=?"
            args.append(waypoint_symbol)
        q += " ORDER BY waypoint_symbol, ship_type"
        return [dict(r) for r in self._conn().execute(q, args).fetchall()]

    # ------------------------------------------------------------------
    # Surveys
    # ------------------------------------------------------------------

    def upsert_survey(self, signature: str, waypoint_symbol: str,
                       deposits: list[str], size: str, expiration: str):
        with self._tx() as conn:
            conn.execute("""
                INSERT INTO surveys
                    (signature, waypoint_symbol, deposits, size, expiration, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(signature) DO UPDATE SET
                    deposits=excluded.deposits, size=excluded.size,
                    expiration=excluded.expiration, recorded_at=excluded.recorded_at
            """, (signature, waypoint_symbol, json.dumps(deposits), size, expiration, _now()))

    def get_surveys(self, waypoint_symbol: str = None,
                    active_only: bool = True) -> list[dict]:
        q = "SELECT * FROM surveys WHERE 1=1"
        args = []
        if waypoint_symbol:
            q += " AND waypoint_symbol=?"
            args.append(waypoint_symbol)
        if active_only:
            q += " AND expiration > ?"
            args.append(datetime.now(timezone.utc).isoformat())
        q += " ORDER BY size DESC, recorded_at DESC"
        rows = self._conn().execute(q, args).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["deposits"] = json.loads(d["deposits"])
            result.append(d)
        return result

    # ------------------------------------------------------------------
    # Jump gates
    # ------------------------------------------------------------------

    def upsert_jump_gate(self, waypoint_symbol: str, connected_systems: list[str]):
        with self._tx() as conn:
            conn.execute("""
                INSERT INTO jump_gates (waypoint_symbol, connected_systems, recorded_at)
                VALUES (?, ?, ?)
                ON CONFLICT(waypoint_symbol) DO UPDATE SET
                    connected_systems=excluded.connected_systems,
                    recorded_at=excluded.recorded_at
            """, (waypoint_symbol, json.dumps(connected_systems), _now()))

    def get_jump_gates(self) -> list[dict]:
        rows = self._conn().execute(
            "SELECT * FROM jump_gates ORDER BY waypoint_symbol"
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["connected_systems"] = json.loads(d["connected_systems"])
            result.append(d)
        return result

    # ------------------------------------------------------------------
    # Stats helpers
    # ------------------------------------------------------------------

    def get_stats(self) -> dict:
        conn = self._conn()
        return {
            "waypoints":    conn.execute("SELECT COUNT(*) FROM waypoints").fetchone()[0],
            "market_goods": conn.execute("SELECT COUNT(*) FROM market_goods").fetchone()[0],
            "shipyards":    conn.execute("SELECT COUNT(DISTINCT waypoint_symbol) FROM shipyard_ships").fetchone()[0],
            "surveys":      conn.execute("SELECT COUNT(*) FROM surveys WHERE expiration > ?",
                                         (datetime.now(timezone.utc).isoformat(),)).fetchone()[0],
            "jump_gates":   conn.execute("SELECT COUNT(*) FROM jump_gates").fetchone()[0],
        }


def _now() -> float:
    return datetime.now(timezone.utc).timestamp()


# Global singleton
db = Database()
