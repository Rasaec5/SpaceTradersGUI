"""
Exploration strategy — comprehensive system mapping.

For every waypoint in the system, this strategy extracts and persists
as much information as possible into the database:

  ALL waypoints    → symbol, type, x/y coords, traits (written by list_waypoints)
  UNCHARTED        → chart it to reveal full trait data
  MARKETPLACE      → dock and fetch full tradeGoods price data
  SHIPYARD         → dock and fetch ships-for-sale inventory
  JUMP_GATE        → orbit and fetch connected systems
  ASTEROID / ENG.  → orbit and survey for mineral deposit data
  Any waypoint     → active waypoint scan if ship has a scanner mount

Waypoints are prioritised by staleness — least-recently-visited first.
After a full pass the strategy sleeps for scan_interval before repeating.

Config params (set via GUI ⚙ dialog):
  scan_interval     — seconds between full sweeps (default 600)
  survey_asteroids  — survey asteroids for mineral data (default True)
  chart_uncharted   — chart uncharted waypoints (default True)
  visit_shipyards   — fetch shipyard inventories (default True)
  deep_scan         — use scanner mount to find hidden waypoints (default True)
  market_priority   — visit marketplaces first each sweep (default True)
  target_systems    — extra systems to explore (comma-sep symbols, blank = home only)
"""
import logging
import time
from datetime import datetime, timezone

from api_client import SpaceTradersClient, SpaceTradersError
from models import Waypoint
from modules import fleet
from modules import exploration as exp_mod
from modules.market import get_market_uncached
from modules.mining import survey as do_survey
from strategies.base_strategy import BaseStrategy

logger = logging.getLogger(__name__)

# Trait constants
_MARKETPLACE  = "MARKETPLACE"
_SHIPYARD     = "SHIPYARD"
_JUMP_GATE    = "JUMP_GATE"
_UNCHARTED    = "UNCHARTED"
_ASTEROID     = "ASTEROID"

# Waypoint types that are worth surveying
_SURVEY_TYPES = {"ASTEROID", "ENGINEERED_ASTEROID", "ASTEROID_BASE"}

# Mount that enables active waypoint scanning
_SCANNER_MOUNTS = {"MOUNT_SENSOR_ARRAY_I", "MOUNT_SENSOR_ARRAY_II", "MOUNT_SENSOR_ARRAY_III"}
_SURVEYOR_MOUNTS = {"MOUNT_SURVEYOR_I", "MOUNT_SURVEYOR_II", "MOUNT_SURVEYOR_III"}


class ExplorationStrategy(BaseStrategy):
    def __init__(
        self,
        client: SpaceTradersClient,
        ship_symbol: str,
        system_symbol: str,
        scan_interval: int = 600,
        survey_asteroids: bool = True,
        chart_uncharted: bool = True,
        visit_shipyards: bool = True,
        deep_scan: bool = True,
        market_priority: bool = True,
        target_systems: str = "",
    ):
        super().__init__(client, ship_symbol)
        self.system_symbol = system_symbol
        self.scan_interval = scan_interval
        self.survey_asteroids = survey_asteroids
        self.chart_uncharted = chart_uncharted
        self.visit_shipyards = visit_shipyards
        self.deep_scan = deep_scan
        self.market_priority = market_priority
        # Parse comma-separated extra systems; home system always included
        extra = [s.strip() for s in str(target_systems or "").split(",") if s.strip()]
        self._all_systems: list[str] = [system_symbol] + [
            s for s in extra if s != system_symbol
        ]

        self._visited: dict[str, float] = {}   # waypoint_symbol → last-scanned monotonic time
        self._can_scan: bool | None = None      # has sensor array mount
        self._can_survey: bool | None = None    # has surveyor mount

    # ------------------------------------------------------------------
    # Capability detection
    # ------------------------------------------------------------------

    def _check_capabilities(self):
        raw = self.client.get(f"/my/ships/{self.ship_symbol}")
        mounts = {m.get("symbol") for m in raw["data"].get("mounts", [])}
        self._can_scan   = bool(mounts & _SCANNER_MOUNTS)
        self._can_survey = bool(mounts & _SURVEYOR_MOUNTS)
        self.log(
            f"Capabilities — scanner: {self._can_scan}, "
            f"surveyor: {self._can_survey}"
        )

    # ------------------------------------------------------------------
    # Main cycle
    # ------------------------------------------------------------------

    def run_cycle(self):
        if self._can_scan is None:
            self._check_capabilities()

        total_completed = 0
        total_waypoints = 0

        for system in self._all_systems:
            if not self.running:
                return

            self.log(f"Starting sweep of {system}")
            self.set_action(f"Listing waypoints in {system}")

            all_waypoints = exp_mod.list_waypoints(self.client, system)
            if not all_waypoints:
                self.log(f"No waypoints found in {system}, skipping")
                continue

            self.log(f"{system} has {len(all_waypoints)} waypoints total")
            total_waypoints += len(all_waypoints)

            # Sort order: never-visited first, then stale first.
            # When market_priority is on, marketplaces bubble to the top.
            now = time.monotonic()

            def _sort_key(w: Waypoint):
                has_market = any(t.symbol == _MARKETPLACE for t in w.traits)
                priority = 0 if (self.market_priority and has_market) else 1
                return (priority, self._visited.get(w.symbol, 0))

            ordered = sorted(all_waypoints, key=_sort_key)

            completed = 0
            for wp in ordered:
                if not self.running:
                    return
                age = now - self._visited.get(wp.symbol, 0)
                if age < self.scan_interval and wp.symbol in self._visited:
                    continue
                self._scan_waypoint(wp)
                completed += 1

            total_completed += completed
            self.log(f"{system} sweep: {completed}/{len(all_waypoints)} waypoints scanned")

        self.set_action(f"Sweep done ({total_completed} waypoints). Sleeping {self.scan_interval}s")
        self.log(
            f"Full sweep complete — {total_completed}/{total_waypoints} waypoints scanned "
            f"across {len(self._all_systems)} system(s). Next sweep in {self.scan_interval}s"
        )
        self._log_db_stats()
        time.sleep(self.scan_interval)

    # ------------------------------------------------------------------
    # Per-waypoint scanning
    # ------------------------------------------------------------------

    def _scan_waypoint(self, wp: Waypoint):
        """Run every applicable scan action for this waypoint."""
        traits = {t.symbol for t in wp.traits}
        actions = []

        if self.chart_uncharted and _UNCHARTED in traits:
            actions.append("chart")
        if _MARKETPLACE in traits:
            actions.append("market")
        if self.visit_shipyards and _SHIPYARD in traits:
            actions.append("shipyard")
        if _JUMP_GATE in traits or wp.type == "JUMP_GATE":
            actions.append("jump_gate")
        if self.survey_asteroids and wp.type in _SURVEY_TYPES and self._can_survey:
            actions.append("survey")
        if self.deep_scan and self._can_scan:
            actions.append("scan")

        if not actions:
            # Even for plain waypoints, the DB entry is already written by list_waypoints
            self._visited[wp.symbol] = time.monotonic()
            return

        self.set_action(f"{wp.symbol} [{', '.join(actions)}]")
        self.log(f"Scanning {wp.symbol} ({wp.type}) — {', '.join(actions)}")

        needs_dock = any(a in actions for a in ("market", "shipyard"))
        needs_orbit = any(a in actions for a in ("chart", "jump_gate", "survey", "scan"))

        try:
            if needs_dock:
                fleet.navigate(self.client, self.ship_symbol, wp.symbol)
                fleet.dock(self.client, self.ship_symbol)
                fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.25)

                if "market" in actions:
                    self._do_market(wp)
                if "shipyard" in actions:
                    self._do_shipyard(wp)

                # Go to orbit for remaining actions if needed
                if needs_orbit:
                    fleet.orbit(self.client, self.ship_symbol)
            elif needs_orbit:
                fleet.navigate(self.client, self.ship_symbol, wp.symbol)
                fleet.orbit(self.client, self.ship_symbol)

            if "chart" in actions:
                self._do_chart()
            if "jump_gate" in actions:
                self._do_jump_gate(wp)
            if "survey" in actions:
                self._do_survey(wp)
            if "scan" in actions:
                self._do_scan()

            self._visited[wp.symbol] = time.monotonic()

        except SpaceTradersError as e:
            self.log(f"API error at {wp.symbol}: {e}", "warning")
        except Exception as e:
            self.log(f"Unexpected error at {wp.symbol}: {e}", "warning")

    # ------------------------------------------------------------------
    # Individual scan actions
    # ------------------------------------------------------------------

    def _do_market(self, wp: Waypoint):
        try:
            market = get_market_uncached(self.client, self.system_symbol, wp.symbol)
            self.log(
                f"  Market {wp.symbol}: "
                f"{len(market.trade_goods)} priced goods, "
                f"{len(market.imports)} imports, "
                f"{len(market.exports)} exports"
            )
        except Exception as e:
            self.log(f"  Market fetch failed at {wp.symbol}: {e}", "warning")

    def _do_shipyard(self, wp: Waypoint):
        try:
            yard = exp_mod.get_shipyard(self.client, self.system_symbol, wp.symbol)
            ships = yard.get("ships", [])
            self.log(
                f"  Shipyard {wp.symbol}: "
                f"{len(ships)} ship type(s) for sale — "
                + ", ".join(f"{s.get('type')} ({s.get('purchasePrice', '?'):,} cr)"
                            for s in ships[:5])
            )
        except Exception as e:
            self.log(f"  Shipyard fetch failed at {wp.symbol}: {e}", "warning")

    def _do_chart(self):
        try:
            result = exp_mod.chart_waypoint(self.client, self.ship_symbol)
            charted = result.get("waypoint", {})
            self.log(f"  Charted {charted.get('symbol', '?')} — traits now visible")
        except SpaceTradersError as e:
            if e.code == 4230:  # already charted
                pass
            else:
                self.log(f"  Chart failed: {e}", "warning")

    def _do_jump_gate(self, wp: Waypoint):
        try:
            gate = exp_mod.get_jump_gate(self.client, self.system_symbol, wp.symbol)
            connections = gate.get("connections", [])
            self.log(f"  Jump gate {wp.symbol}: {len(connections)} connection(s) — "
                     + ", ".join(str(c) for c in connections[:5]))
        except Exception as e:
            self.log(f"  Jump gate fetch failed at {wp.symbol}: {e}", "warning")

    def _do_survey(self, wp: Waypoint):
        try:
            surveys = do_survey(self.client, self.ship_symbol)
            deposit_set: set[str] = set()
            for s in surveys:
                deposit_set.update(s.deposit_symbols())
            self.log(f"  Surveyed {wp.symbol}: {len(surveys)} survey(s), "
                     f"deposits: {', '.join(sorted(deposit_set))}")
        except SpaceTradersError as e:
            if e.code == 4000:   # cooldown — skip this cycle
                self.log(f"  Survey cooldown at {wp.symbol}, skipping", "warning")
            else:
                self.log(f"  Survey failed at {wp.symbol}: {e}", "warning")

    def _do_scan(self):
        """Active waypoint scan — reveals hidden waypoints nearby."""
        try:
            found = exp_mod.scan_waypoints(self.client, self.ship_symbol)
            self.log(f"  Active scan: found {len(found)} nearby waypoints")
        except SpaceTradersError as e:
            if e.code == 4000:
                pass   # cooldown, not a problem
            else:
                self.log(f"  Active scan failed: {e}", "warning")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _log_db_stats(self):
        try:
            from database import db
            s = db.get_stats()
            self.log(
                f"DB totals — waypoints: {s['waypoints']}, "
                f"market goods: {s['market_goods']}, "
                f"shipyards: {s['shipyards']}, "
                f"surveys: {s['surveys']}, "
                f"jump gates: {s['jump_gates']}"
            )
        except Exception:
            pass
