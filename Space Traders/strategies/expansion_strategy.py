"""
Expansion strategy — grow the fleet by purchasing new ships when credits allow.

Cycle:
  1. Check agent credits
  2. If below target ship count and credits allow, find a shipyard
  3. Buy the preferred ship type
  4. Sleep longer between cycles (no need to run constantly)
"""
import logging
import time

from api_client import SpaceTradersClient
from modules import fleet
from modules.exploration import find_waypoints_with_trait, get_shipyard
from strategies.base_strategy import BaseStrategy

logger = logging.getLogger(__name__)

# Default priority-ordered list of ship types to buy
_DEFAULT_PREFERRED_TYPES = [
    "SHIP_MINING_DRONE",
    "SHIP_ORE_HOUND",
    "SHIP_LIGHT_FREIGHTER",
    "SHIP_INTERCEPTOR",
]


class ExpansionStrategy(BaseStrategy):
    def __init__(
        self,
        client: SpaceTradersClient,
        ship_symbol: str,
        system_symbol: str,
        target_ship_count: int = 5,
        reserve_credits: int = 50_000,
        check_interval: int = 120,          # seconds between expansion checks
        preferred_ship_types: str = "",     # comma-sep override for ship type priority
        auto_assign_strategy: str = "mining",  # strategy to give new ships
    ):
        super().__init__(client, ship_symbol)
        self.system_symbol = system_symbol
        self.target_ship_count = target_ship_count
        self.reserve_credits = reserve_credits
        self.check_interval = check_interval
        self.auto_assign_strategy = auto_assign_strategy or "mining"
        # Build buy priority list from param or fall back to defaults
        if preferred_ship_types:
            self._preferred_types = [s.strip() for s in preferred_ship_types.split(",") if s.strip()]
        else:
            self._preferred_types = list(_DEFAULT_PREFERRED_TYPES)

    def run_cycle(self):
        agent_data = self.client.get("/my/agent")["data"]
        credits = agent_data["credits"]
        ships = fleet.list_ships(self.client)
        ship_count = len(ships)

        self.log(f"Credits: {credits:,} | Ships: {ship_count}/{self.target_ship_count}")

        if ship_count >= self.target_ship_count:
            self.log(f"Target ship count reached ({self.target_ship_count}), sleeping...")
            time.sleep(self.check_interval)
            return

        # Find shipyards
        shipyard_waypoints = find_waypoints_with_trait(self.client, self.system_symbol, "SHIPYARD")
        if not shipyard_waypoints:
            self.log("No shipyards found in system", "warning")
            time.sleep(self.check_interval)
            return

        # Check each shipyard for a ship we can afford
        for wp in shipyard_waypoints:
            try:
                yard = get_shipyard(self.client, self.system_symbol, wp.symbol)
            except Exception as e:
                self.log(f"Failed to fetch shipyard {wp.symbol}: {e}", "warning")
                continue

            ships_for_sale = yard.get("ships", [])
            for preferred_type in self._preferred_types:
                match = next(
                    (s for s in ships_for_sale if s.get("type") == preferred_type), None
                )
                if not match:
                    continue

                price = match.get("purchasePrice", 0)
                if credits - price < self.reserve_credits:
                    self.log(f"{preferred_type} costs {price:,} cr, "
                             f"can't afford (reserve: {self.reserve_credits:,})")
                    continue

                self.log(f"Buying {preferred_type} at {wp.symbol} for {price:,} cr")
                fleet.navigate(self.client, self.ship_symbol, wp.symbol)
                fleet.dock(self.client, self.ship_symbol)
                fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.4)
                new_ship = fleet.purchase_ship(self.client, preferred_type, wp.symbol)
                self.log(f"Purchased {new_ship.symbol}!")
                time.sleep(self.check_interval)
                return

        self.log("No affordable ships found at any shipyard")
        time.sleep(self.check_interval)
