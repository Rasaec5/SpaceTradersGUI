"""
Mining strategy — automated asteroid mining loop.

Params:
  asteroid_waypoint  — where to mine
  sell_waypoint      — where to sell
  use_surveys        — survey before extracting (auto-disabled if no mount)
  fill_threshold     — cargo % at which to head to market (default 0.85)
  desired_minerals   — if set, only keep these; jettison everything else
  keep_symbols       — always keep these regardless (e.g. contract items)
"""
import logging

from api_client import SpaceTradersClient
from models import Survey, Market
from modules import fleet, mining, market as market_mod
from strategies.base_strategy import BaseStrategy

logger = logging.getLogger(__name__)

_SURVEY_MOUNTS = {"MOUNT_SURVEYOR_I", "MOUNT_SURVEYOR_II", "MOUNT_SURVEYOR_III"}
_MINING_MOUNTS = {"MOUNT_MINING_LASER_I", "MOUNT_MINING_LASER_II", "MOUNT_MINING_LASER_III"}


def _has_mount(ship_data: dict, mount_symbols: set) -> bool:
    return any(m.get("symbol") in mount_symbols for m in ship_data.get("mounts", []))


class MiningStrategy(BaseStrategy):
    def __init__(
        self,
        client: SpaceTradersClient,
        ship_symbol: str,
        asteroid_waypoint: str,
        sell_waypoint: str,
        system_symbol: str,
        use_surveys: bool = True,
        fill_threshold: float = 0.85,
        desired_minerals: list[str] = None,   # only keep these minerals
        keep_symbols: list[str] = None,        # never jettison these
    ):
        super().__init__(client, ship_symbol)
        self.asteroid_waypoint = asteroid_waypoint
        self.sell_waypoint = sell_waypoint
        self.system_symbol = system_symbol
        self.use_surveys = use_surveys
        self.fill_threshold = fill_threshold
        self.desired_minerals = [m.upper() for m in desired_minerals] if desired_minerals else []
        self.keep_symbols = list({*(keep_symbols or []), *self.desired_minerals})
        self._surveys: list[Survey] = []
        self._sell_market: Market | None = None
        self._can_survey: bool | None = None
        self._can_extract: bool | None = None

    def _check_capabilities(self):
        raw = self.client.get(f"/my/ships/{self.ship_symbol}")
        ship_data = raw["data"]
        self._can_survey = _has_mount(ship_data, _SURVEY_MOUNTS)
        self._can_extract = _has_mount(ship_data, _MINING_MOUNTS)
        if not self._can_extract:
            self.log("No mining laser — stopping MiningStrategy.", "warning")
            self.running = False
            return
        if not self._can_survey:
            self.log("No survey mount — surveys disabled.")
            self.use_surveys = False

    def run_cycle(self):
        if self._can_extract is None:
            self._check_capabilities()
            if not self.running:
                return

        ship = fleet.get_ship(self.client, self.ship_symbol)

        # ---- Phase 1: Mine ----
        if ship.nav.waypoint_symbol != self.asteroid_waypoint or ship.cargo.fill_pct < self.fill_threshold:
            if ship.nav.waypoint_symbol != self.asteroid_waypoint:
                self.set_action(f"Navigating → {self.asteroid_waypoint}")
                fleet.navigate(self.client, self.ship_symbol, self.asteroid_waypoint)

            while True:
                ship = fleet.get_ship(self.client, self.ship_symbol)

                # Jettison unwanted cargo if desired_minerals is set
                if self.desired_minerals:
                    self._jettison_unwanted(ship)
                    ship = fleet.get_ship(self.client, self.ship_symbol)

                if ship.cargo.fill_pct >= self.fill_threshold:
                    self.log(f"Cargo full ({ship.cargo.units}/{ship.cargo.capacity})")
                    break

                if self.use_surveys:
                    best = mining.get_best_survey(self._surveys)
                    if not best:
                        self.set_action("Surveying")
                        self._surveys = mining.survey(self.client, self.ship_symbol)
                        best = mining.get_best_survey(self._surveys)

                    # If desired minerals set, prefer surveys that contain them
                    if self.desired_minerals:
                        best = self._pick_best_survey_for_desired() or best

                    self.set_action(f"Extracting ({best.size if best else 'no survey'})")
                    mining.extract(self.client, self.ship_symbol, best)
                else:
                    self.set_action("Extracting")
                    mining.extract(self.client, self.ship_symbol)

        # ---- Phase 2: Sell ----
        # Re-read ship to get fresh cargo state, then find best market from DB
        ship = fleet.get_ship(self.client, self.ship_symbol)
        sell_wp = self._best_sell_waypoint(ship)
        self.set_action(f"Selling @ {sell_wp}")
        fleet.navigate(self.client, self.ship_symbol, sell_wp)
        fleet.dock(self.client, self.ship_symbol)
        fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.5)

        self._sell_market = market_mod.get_market_uncached(
            self.client, self.system_symbol, sell_wp
        )
        # keep_symbols protects desired_minerals and any contract items
        earned = mining.sell_all_cargo(
            self.client, self.ship_symbol, self._sell_market,
            skip_symbols=self.keep_symbols if not self.desired_minerals else [],
        )
        self.log(f"Sold cargo, earned {earned:,} cr")

    def _best_sell_waypoint(self, ship) -> str:
        """
        Query the DB for which waypoint offers the highest total revenue
        for the current cargo mix.  Falls back to sell_waypoint if no data.
        """
        from database import db
        protected = set(self.keep_symbols or [])
        items = [i for i in ship.cargo.inventory
                 if i.symbol not in protected and i.units > 0]
        if not items:
            return self.sell_waypoint

        # Sum expected revenue per candidate waypoint across all cargo items
        waypoint_revenue: dict[str, int] = {}
        for item in items:
            row = db.get_best_sell(item.symbol)
            if row and row.get("sell_price", 0) > 0:
                wp = row["waypoint_symbol"]
                waypoint_revenue[wp] = (
                    waypoint_revenue.get(wp, 0) + row["sell_price"] * item.units
                )

        if waypoint_revenue:
            best_wp = max(waypoint_revenue, key=waypoint_revenue.get)
            est = waypoint_revenue[best_wp]
            self.log(f"Best sell location (DB): {best_wp}  ~{est:,} cr estimated")
            return best_wp

        self.log(f"No DB sell data yet — using configured {self.sell_waypoint}")
        return self.sell_waypoint

    def _jettison_unwanted(self, ship):
        """Jettison anything not in desired_minerals or keep_symbols."""
        protected = set(self.desired_minerals) | set(self.keep_symbols)
        for item in list(ship.cargo.inventory):
            if item.symbol not in protected:
                self.log(f"Jettisoning {item.units}x {item.symbol} (not desired)")
                fleet.jettison(self.client, self.ship_symbol, item.symbol, item.units)

    def _pick_best_survey_for_desired(self) -> Survey | None:
        """From cached surveys, pick the one with most desired mineral deposits."""
        desired_set = set(self.desired_minerals)
        scored = []
        for s in self._surveys:
            hits = sum(1 for d in s.deposit_symbols() if d in desired_set)
            if hits > 0:
                scored.append((hits, s))
        if not scored:
            return None
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1]
