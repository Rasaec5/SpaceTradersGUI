"""
Base strategy — abstract class all strategies inherit from.
"""
import logging
import time
from abc import ABC, abstractmethod

from api_client import SpaceTradersClient, SpaceTradersError

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    def __init__(self, client: SpaceTradersClient, ship_symbol: str):
        self.client = client
        self.ship_symbol = ship_symbol
        self.agent_symbol = client.agent_symbol
        self.cycle_count = 0
        self.running = True
        self._state = None   # injected by AgentManager if GUI is active

    @abstractmethod
    def run_cycle(self) -> None:
        """Execute one iteration of this strategy."""

    def run(self) -> None:
        """Run the strategy in a loop until stopped."""
        self.log(f"Starting {self.__class__.__name__}")
        self._push_state(strategy=self.__class__.__name__)
        while self.running:
            try:
                self.run_cycle()
                self.cycle_count += 1
                self._sync_ship_state()
            except SpaceTradersError as e:
                self.log(f"API error (cycle {self.cycle_count}): {e}")
                time.sleep(5)
            except KeyboardInterrupt:
                self.running = False
            except Exception as e:
                self.log(f"Unexpected error (cycle {self.cycle_count}): {e}")
                time.sleep(10)

    def stop(self):
        self.running = False

    def log(self, message: str, level: str = "info"):
        prefix = f"[{self.agent_symbol}][{self.ship_symbol}]"
        getattr(logger, level)("%s %s", prefix, message)
        if self._state:
            self._state.log(f"{prefix} {message}")

    def set_action(self, action: str):
        """Update the current action label visible in the GUI."""
        if self._state:
            self._state.update_ship_action(self.ship_symbol, action)

    def refuel_if_needed(self, threshold: float = 0.4):
        """
        Dock and refuel if fuel is below threshold.
        Safe to call before any navigate — will only act if needed.
        Skips silently if ship is already in transit or no fuel issue.
        """
        try:
            from modules.fleet import get_ship, dock, refuel
            ship = get_ship(self.client, self.ship_symbol)
            if ship.fuel.capacity == 0:
                return  # ship uses no fuel (e.g. probe)
            if ship.fuel.pct < threshold and ship.nav.status == "DOCKED":
                self.set_action("Refueling")
                refuel(self.client, self.ship_symbol)
        except Exception:
            pass

    def _push_state(self, strategy: str = None):
        """Write a ShipState snapshot into shared AppState."""
        if not self._state:
            return
        try:
            from modules.fleet import get_ship
            from gui.state import ShipState
            ship = get_ship(self.client, self.ship_symbol)
            inventory = [
                {"symbol": i.symbol, "units": i.units, "name": i.name}
                for i in ship.cargo.inventory
            ]
            self._state.upsert_ship(ShipState(
                symbol=self.ship_symbol,
                agent_symbol=self.agent_symbol,
                strategy=strategy or self.__class__.__name__,
                nav_status=ship.nav.status,
                waypoint=ship.nav.waypoint_symbol,
                cargo_pct=round(ship.cargo.fill_pct, 2),
                fuel_pct=round(ship.fuel.pct, 2),
                current_action="Running",
                cycles=self.cycle_count,
                cargo_inventory=inventory,
                cargo_capacity=ship.cargo.capacity,
                cargo_units=ship.cargo.units,
                frame_name=ship.frame.name,
                role=ship.role,
                mounts=[m.symbol for m in ship.mounts],
                flight_mode=ship.nav.flight_mode,
            ))
        except Exception:
            pass

    def _sync_ship_state(self):
        self._push_state()
