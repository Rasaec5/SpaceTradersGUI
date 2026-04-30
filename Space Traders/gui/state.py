"""
Thread-safe shared state between GUI and background strategy threads.

Strategies write to AppState; the GUI polls it every few seconds.
Commands flow the other way via a Queue: GUI pushes, AgentManager processes.
"""
import queue
import threading
from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Data shapes the GUI reads
# ---------------------------------------------------------------------------

@dataclass
class ShipState:
    symbol: str
    agent_symbol: str
    strategy: str = "Idle"
    nav_status: str = ""          # IN_ORBIT | DOCKED | IN_TRANSIT
    waypoint: str = ""
    cargo_pct: float = 0.0
    fuel_pct: float = 0.0
    current_action: str = "Starting..."
    cycles: int = 0
    # Detailed fields updated by _push_state
    cargo_inventory: list = field(default_factory=list)   # [{symbol, units, name}]
    cargo_capacity: int = 0
    cargo_units: int = 0
    frame_name: str = ""
    role: str = ""
    mounts: list = field(default_factory=list)    # mount symbol strings
    flight_mode: str = "CRUISE"


@dataclass
class AgentState:
    symbol: str
    credits: int = 0
    ship_count: int = 0
    online: bool = False


@dataclass
class ContractState:
    id: str
    agent_symbol: str
    type: str
    faction: str
    accepted: bool
    fulfilled: bool
    deadline: str
    on_accepted: int
    on_fulfilled: int
    deliver_items: list[dict] = field(default_factory=list)  # {symbol, required, fulfilled, destination}


# ---------------------------------------------------------------------------
# Shared state store
# ---------------------------------------------------------------------------

class AppState:
    """Central state bag. All mutations are lock-protected."""

    def __init__(self):
        self._lock = threading.Lock()
        self.agents: dict[str, AgentState] = {}
        self.ships: dict[str, ShipState] = {}          # keyed by ship_symbol
        self.contracts: dict[str, ContractState] = {}  # keyed by contract_id
        self.log_lines: list[str] = []
        self._max_log = 500
        self.ship_command_logs: dict[str, list[str]] = {}  # per-ship manual command log

    # -- Agents --

    def upsert_agent(self, state: AgentState):
        with self._lock:
            self.agents[state.symbol] = state

    def get_agents(self) -> list[AgentState]:
        with self._lock:
            return list(self.agents.values())

    # -- Ships --

    def upsert_ship(self, state: ShipState):
        with self._lock:
            self.ships[state.symbol] = state

    def get_ships(self) -> list[ShipState]:
        with self._lock:
            return list(self.ships.values())

    def update_ship_action(self, ship_symbol: str, action: str):
        with self._lock:
            if ship_symbol in self.ships:
                self.ships[ship_symbol].current_action = action

    def update_ship_strategy(self, ship_symbol: str, strategy: str):
        with self._lock:
            if ship_symbol in self.ships:
                self.ships[ship_symbol].strategy = strategy

    # -- Contracts --

    def upsert_contract(self, state: ContractState):
        with self._lock:
            self.contracts[state.id] = state

    def get_contracts(self) -> list[ContractState]:
        with self._lock:
            return list(self.contracts.values())

    # -- Log --

    def log(self, message: str):
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        entry = f"[{ts}] {message}"
        with self._lock:
            self.log_lines.append(entry)
            if len(self.log_lines) > self._max_log:
                self.log_lines = self.log_lines[-self._max_log:]

    def get_log(self) -> list[str]:
        with self._lock:
            return list(self.log_lines)

    # -- Per-ship command log (manual control panel) --

    def append_ship_log(self, ship_symbol: str, message: str):
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        entry = f"[{ts}] {message}"
        with self._lock:
            if ship_symbol not in self.ship_command_logs:
                self.ship_command_logs[ship_symbol] = []
            self.ship_command_logs[ship_symbol].append(entry)
            if len(self.ship_command_logs[ship_symbol]) > 300:
                self.ship_command_logs[ship_symbol] = \
                    self.ship_command_logs[ship_symbol][-300:]

    def get_ship_log(self, ship_symbol: str) -> list[str]:
        with self._lock:
            return list(self.ship_command_logs.get(ship_symbol, []))

    def clear_ship_log(self, ship_symbol: str):
        with self._lock:
            self.ship_command_logs[ship_symbol] = []


# ---------------------------------------------------------------------------
# Command queue (GUI → AgentManager)
# ---------------------------------------------------------------------------

class CommandType:
    CHANGE_STRATEGY    = "change_strategy"     # {ship_symbol, strategy}
    CONFIGURE_STRATEGY = "configure_strategy"  # {ship_symbol, strategy, params: dict}
    ACCEPT_CONTRACT    = "accept_contract"     # {agent_symbol, contract_id}
    ASSIGN_CONTRACT    = "assign_contract"     # {ship_symbol, contract_id}
    REFRESH_AGENT      = "refresh_agent"       # {agent_symbol}
    BUY_SHIP           = "buy_ship"            # {agent_symbol, traveling_ship_symbol, ship_type, shipyard_waypoint, new_ship_strategy}
    SHIP_ACTION        = "ship_action"         # {ship_symbol, action, params}


@dataclass
class Command:
    type: str
    payload: dict = field(default_factory=dict)


# Global singletons
app_state = AppState()
command_queue: queue.Queue[Command] = queue.Queue()
