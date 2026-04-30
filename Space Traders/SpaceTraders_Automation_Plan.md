# SpaceTraders Automation — Python Project Plan

**Goal:** A multi-agent automation system that loads agent tokens from `TokenList.txt`, manages each agent's fleet independently, and runs configurable automation strategies (mining, trading, contracts) concurrently.

---

## Project Structure

```
Space Traders/
├── TokenList.txt               # Agent tokens (tab-separated: index \t JWT)
├── SpaceTraders_API.md         # API reference
├── SpaceTraders_Automation_Plan.md
│
├── config.py                   # Token loading, global settings
├── api_client.py               # HTTP wrapper (auth, rate limiting, retries)
├── models.py                   # Dataclasses for API response objects
├── agent_manager.py            # Multi-agent orchestrator
│
├── modules/
│   ├── __init__.py
│   ├── fleet.py                # Ship state, navigation, orbit/dock
│   ├── contracts.py            # Contract lifecycle
│   ├── market.py               # Market data, price tracking
│   ├── mining.py               # Extract + sell loop
│   ├── trading.py              # Buy low / sell high loop
│   └── exploration.py          # Scan + chart loop
│
├── strategies/
│   ├── __init__.py
│   ├── base_strategy.py        # Abstract Strategy base class
│   ├── mining_strategy.py      # Asteroid mining automation
│   ├── trading_strategy.py     # Inter-market trading automation
│   ├── contract_strategy.py    # Contract fulfillment automation
│   └── expansion_strategy.py  # Buy ships, unlock new systems
│
├── data/
│   ├── market_prices.json      # Cached market price history (per waypoint)
│   ├── waypoint_cache.json     # Cached waypoint/system data
│   └── agent_state.json        # Last-known state for each agent
│
├── main.py                     # Entry point — spins up all agents
└── requirements.txt
```

---

## File-by-File Plan

---

### `config.py`
**Purpose:** Load all tokens, set global constants.

```python
# Key responsibilities:
# - Parse TokenList.txt (format: "<index>\t<JWT>")
# - Return dict: { "RASAEC_1": "<token>", ... }
# - Store BASE_URL, rate limit constants, data file paths
# - Provide a Settings dataclass for per-agent config overrides
```

**Key items:**
| Setting | Value |
|---|---|
| `BASE_URL` | `https://api.spacetraders.io/v2` |
| `RATE_LIMIT_PER_SECOND` | `2` (SpaceTraders enforces ~2 req/s per token) |
| `MAX_RETRIES` | `3` |
| `RETRY_BACKOFF_SECONDS` | `2` |
| `TOKEN_FILE` | `TokenList.txt` |

**Token file parsing logic:**
- Split each line on `\t`
- Index 0 = agent number, Index 1 = JWT
- Decode the JWT payload (base64, no verification needed) to extract the `identifier` field as the agent symbol

---

### `api_client.py`
**Purpose:** Single HTTP client per agent token. Handles auth headers, rate limiting, retries, and error parsing.

```python
class SpaceTradersClient:
    def __init__(self, token: str, agent_symbol: str)
    
    def get(self, path: str, params: dict = None) -> dict
    def post(self, path: str, body: dict = None) -> dict
    def patch(self, path: str, body: dict = None) -> dict
    
    def _request(self, method, path, **kwargs) -> dict
    # - Prepends BASE_URL to path
    # - Adds Authorization: Bearer <token> header
    # - Enforces rate limit (token bucket or simple sleep)
    # - On 429: waits retry-after and retries
    # - On cooldown error (4000): extracts expiration, waits, retries
    # - On 5xx: retries with exponential backoff
    # - Raises SpaceTradersError on 4xx that aren't retryable
    
    def wait_for_cooldown(self, ship_symbol: str)
    # - GET /my/ships/{shipSymbol}/cooldown
    # - Sleeps until expiration if cooldown active

class SpaceTradersError(Exception):
    # Wraps API error: code, message
```

**Error codes to handle:**
| Code | Meaning | Action |
|---|---|---|
| 429 | Rate limited | Wait `retry-after`, retry |
| 4000 | Cooldown active | Wait until `expiration`, retry |
| 4214 | Ship in transit | Wait until `arrival`, retry |
| 4228 | Ship not in orbit | Call orbit first |
| 4236 | Ship not docked | Call dock first |
| 401 | Bad/expired token | Log error, skip agent |

---

### `models.py`
**Purpose:** Typed dataclasses (or Pydantic models) for all API response objects. Avoids raw dict access everywhere.

```python
# Dataclasses covering:
@dataclass
class Agent:          # symbol, credits, headquarters, startingFaction
class Ship:           # symbol, nav, cargo, fuel, cooldown, frame, modules, mounts
class ShipNav:        # systemSymbol, waypointSymbol, status, flightMode, route
class ShipCargo:      # capacity, units, inventory: list[CargoItem]
class Contract:       # id, type, terms, accepted, fulfilled, expiration
class ContractTerms:  # deadline, payment, deliver: list[DeliverItem]
class Market:         # symbol, imports, exports, tradeGoods
class MarketTradeGood:# symbol, purchasePrice, sellPrice, supply, demand, tradeVolume
class Waypoint:       # symbol, type, systemSymbol, x, y, traits, modifiers
class Survey:         # signature, symbol, deposits, expiration, size
class ScannedShip:    # symbol, registration, nav, frame, reactor, engine, mounts
```

Each dataclass has a `from_dict(d: dict)` classmethod that parses API responses.

---

### `agent_manager.py`
**Purpose:** Top-level orchestrator. Creates one `Agent` instance per token, assigns strategies, runs them concurrently.

```python
class AgentManager:
    def __init__(self, token_file: str)
    # - Calls config.load_tokens()
    # - Creates one SpaceTradersClient per token
    # - Creates one AgentRunner per client
    
    def assign_strategy(self, agent_symbol: str, strategy: BaseStrategy)
    # - Let you override what a specific agent does
    
    def run_all(self)
    # - Uses asyncio (or ThreadPoolExecutor) to run all AgentRunners concurrently
    # - Each agent runs its own strategy loop independently
    
    def status(self)
    # - Prints a summary table: agent | credits | ships | current_action

class AgentRunner:
    def __init__(self, client: SpaceTradersClient, strategy: BaseStrategy)
    
    async def run(self)
    # - Calls strategy.run() in a loop
    # - Catches and logs errors without crashing other agents
    # - Saves state to data/agent_state.json after each cycle
```

---

### `modules/fleet.py`
**Purpose:** All ship movement and state management helpers. Every other module imports from here.

```python
# Functions (take client + ship_symbol):

def get_ship(client, ship_symbol) -> Ship
def list_ships(client) -> list[Ship]
def purchase_ship(client, ship_type, waypoint_symbol) -> Ship

def orbit(client, ship_symbol) -> ShipNav
# POST /my/ships/{shipSymbol}/orbit

def dock(client, ship_symbol) -> ShipNav
# POST /my/ships/{shipSymbol}/dock

def navigate(client, ship_symbol, waypoint_symbol) -> ShipNav
# POST /my/ships/{shipSymbol}/navigate
# Automatically waits for arrival (sleeps until route.arrival)

def warp(client, ship_symbol, waypoint_symbol) -> ShipNav
# POST /my/ships/{shipSymbol}/warp

def jump(client, ship_symbol, waypoint_symbol) -> ShipNav
# POST /my/ships/{shipSymbol}/jump

def set_flight_mode(client, ship_symbol, mode: str) -> ShipNav
# PATCH /my/ships/{shipSymbol}/nav  (DRIFT | STEALTH | CRUISE | BURN)

def refuel(client, ship_symbol, units=None, from_cargo=False) -> dict
# POST /my/ships/{shipSymbol}/refuel

def get_cooldown(client, ship_symbol) -> datetime | None
# GET /my/ships/{shipSymbol}/cooldown
# Returns expiration datetime or None if no cooldown

def wait_for_arrival(nav: ShipNav)
# Sleeps until nav.route.arrival timestamp

def wait_for_cooldown(client, ship_symbol)
# Polls cooldown and sleeps until clear
```

---

### `modules/contracts.py`
**Purpose:** Full contract lifecycle.

```python
def list_contracts(client) -> list[Contract]
def get_contract(client, contract_id) -> Contract
def accept_contract(client, contract_id) -> Contract
def deliver_cargo(client, contract_id, ship_symbol, trade_symbol, units) -> dict
def fulfill_contract(client, contract_id) -> dict

def find_best_contract(contracts: list[Contract]) -> Contract
# Scores contracts by: (onFulfilled payment) / (unitsRequired * estimated_difficulty)
# Returns highest-value incomplete accepted contract

def get_delivery_requirements(contract: Contract) -> list[DeliverItem]
# Returns items still needed (unitsRequired - unitsFulfilled)
```

---

### `modules/market.py`
**Purpose:** Market data fetching and price analysis. Caches results to avoid redundant API calls.

```python
def get_market(client, system_symbol, waypoint_symbol) -> Market
# GET /systems/{systemSymbol}/waypoints/{waypointSymbol}/market
# Caches result in data/market_prices.json with timestamp

def find_best_sell(client, trade_symbol: str, current_system: str) -> tuple[str, int]
# Returns (waypoint_symbol, sell_price) for best sell location in system

def find_best_buy(client, trade_symbol: str, current_system: str) -> tuple[str, int]
# Returns (waypoint_symbol, purchase_price) for cheapest buy location

def get_trade_route(client, system_symbol: str) -> list[TradeRoute]
# Analyzes all markets in a system
# Returns sorted list of (buy_waypoint, sell_waypoint, trade_symbol, profit_per_unit)

def update_price_cache(market: Market, waypoint_symbol: str)
# Writes latest prices to data/market_prices.json

@dataclass
class TradeRoute:
    trade_symbol: str
    buy_waypoint: str
    buy_price: int
    sell_waypoint: str
    sell_price: int
    profit_per_unit: int
    trade_volume: int
```

---

### `modules/mining.py`
**Purpose:** Extraction mechanics — survey, extract, jettison waste, sell ore.

```python
def survey(client, ship_symbol) -> list[Survey]
# POST /my/ships/{shipSymbol}/survey
# Waits for cooldown before returning

def extract(client, ship_symbol, survey: Survey = None) -> dict
# POST /my/ships/{shipSymbol}/extract  (no survey)
# POST /my/ships/{shipSymbol}/extract/survey  (with survey)
# Waits for cooldown after extraction

def siphon(client, ship_symbol) -> dict
# POST /my/ships/{shipSymbol}/siphon  (gas giants)
# Waits for cooldown

def jettison(client, ship_symbol, trade_symbol, units) -> dict
# POST /my/ships/{shipSymbol}/jettison
# Use to dump low-value ore when cargo is full

def sell_all_cargo(client, ship_symbol, market: Market, skip_symbols: list[str] = None)
# Iterates ship cargo, sells each item present in market.exports or market.exchange
# skip_symbols: items to keep (e.g., contract delivery goods)

def get_best_survey(surveys: list[Survey]) -> Survey
# Scores surveys by deposit rarity/value, returns best unexpired one
```

---

### `modules/exploration.py`
**Purpose:** System and waypoint discovery.

```python
def list_systems(client, page=1, limit=20) -> list[dict]
def get_system(client, system_symbol) -> dict
def list_waypoints(client, system_symbol, trait=None, type=None) -> list[Waypoint]
def get_waypoint(client, system_symbol, waypoint_symbol) -> Waypoint
def get_shipyard(client, system_symbol, waypoint_symbol) -> dict
def get_jump_gate(client, system_symbol, waypoint_symbol) -> dict
def get_construction(client, system_symbol, waypoint_symbol) -> dict
def supply_construction(client, system_symbol, waypoint_symbol, ship_symbol, trade_symbol, units) -> dict

def scan_systems(client, ship_symbol) -> list[dict]
# POST /my/ships/{shipSymbol}/scan/systems  (triggers cooldown)

def scan_waypoints(client, ship_symbol) -> list[Waypoint]
# POST /my/ships/{shipSymbol}/scan/waypoints  (triggers cooldown)

def chart_waypoint(client, ship_symbol) -> dict
# POST /my/ships/{shipSymbol}/chart  (creates chart for uncharted waypoints)

def find_waypoints_with_trait(client, system_symbol, trait: str) -> list[Waypoint]
# Wraps list_waypoints with trait filter
# Useful traits: MARKETPLACE, SHIPYARD, ASTEROID, GAS_GIANT, JUMP_GATE
```

---

### `strategies/base_strategy.py`
**Purpose:** Abstract base all strategies inherit from.

```python
class BaseStrategy(ABC):
    def __init__(self, client: SpaceTradersClient, ship_symbol: str)
    
    @abstractmethod
    async def run_cycle(self) -> None
    # One iteration of the strategy loop
    
    async def run(self) -> None
    # Calls run_cycle() in an infinite loop with error handling
    
    def log(self, message: str)
    # Prefixes log lines with [AgentSymbol][ShipSymbol]
```

---

### `strategies/mining_strategy.py`
**Purpose:** Fully automated mining loop for a single ship.

```python
class MiningStrategy(BaseStrategy):
    # Config:
    #   asteroid_waypoint: str       — where to mine
    #   sell_waypoint: str           — where to sell
    #   use_surveys: bool = True     — whether to survey before extracting
    #   keep_symbols: list[str] = [] — cargo to hold (for contracts)
    
    async def run_cycle(self):
        # 1. Navigate to asteroid_waypoint (if not already there)
        # 2. Enter orbit
        # 3. If use_surveys and no valid survey: call survey(), wait cooldown
        # 4. Call extract() with best valid survey
        # 5. If cargo >= 90% full:
        #    a. Jettison low-value items if needed
        #    b. Dock at sell_waypoint
        #    c. Refuel if < 50%
        #    d. sell_all_cargo() (skipping keep_symbols)
        #    e. Return to asteroid
        # 6. Repeat
```

---

### `strategies/trading_strategy.py`
**Purpose:** Automated arbitrage trading loop.

```python
class TradingStrategy(BaseStrategy):
    # Config:
    #   system_symbol: str           — system to trade within
    #   min_profit_per_unit: int = 100
    #   max_cargo_fill: float = 0.9  — don't fill beyond 90%
    
    async def run_cycle(self):
        # 1. Call get_trade_route() to find best profit opportunity
        # 2. If no route above min_profit_per_unit: wait and re-scan
        # 3. Navigate to buy_waypoint, dock
        # 4. Refuel
        # 5. Buy max affordable units of trade_symbol (respect cargo cap)
        # 6. Navigate to sell_waypoint, dock
        # 7. Sell all of that trade_symbol
        # 8. Log profit, update running total
```

---

### `strategies/contract_strategy.py`
**Purpose:** Accept and fulfill contracts automatically.

```python
class ContractStrategy(BaseStrategy):
    # Config:
    #   preferred_contract_type: str = "PROCUREMENT"
    #   mining_waypoint: str | None  — if set, mines for procurement contracts
    
    async def run_cycle(self):
        # 1. List contracts, accept the best unaccepted one if none active
        # 2. Get delivery requirements (what still needs to be delivered)
        # 3. For each required item:
        #    a. Check if ship already has it in cargo
        #    b. If not: find best source (market buy or mine it)
        #    c. Navigate to source, acquire goods
        # 4. Navigate to delivery destination
        # 5. Dock, deliver_cargo()
        # 6. If all requirements met: fulfill_contract()
        # 7. Log payout received
```

---

### `strategies/expansion_strategy.py`
**Purpose:** Grow the fleet by purchasing new ships when credits allow.

```python
class ExpansionStrategy(BaseStrategy):
    # Config:
    #   target_ship_count: int = 5
    #   preferred_ship_types: list[str] = ["SHIP_MINING_DRONE", "SHIP_LIGHT_FREIGHTER"]
    #   reserve_credits: int = 50000  — never drop below this
    
    async def run_cycle(self):
        # 1. Get agent credits
        # 2. List current ships
        # 3. If len(ships) < target_ship_count and credits > cost + reserve:
        #    a. Find nearest shipyard (exploration.find_waypoints_with_trait SHIPYARD)
        #    b. Get shipyard inventory
        #    c. Buy preferred ship type if available
        #    d. Assign new ship to MiningStrategy or TradingStrategy
        # 4. Sleep longer between cycles (this doesn't need to run constantly)
```

---

### `main.py`
**Purpose:** Entry point. Wires everything together and starts the event loop.

```python
# 1. Load tokens from TokenList.txt via config.load_tokens()
# 2. Create AgentManager
# 3. For each agent:
#    a. Fetch agent info (GET /my/agent) to confirm token is valid
#    b. List ships
#    c. Assign default strategy per ship role (based on ship frame type):
#       - FRAME_DRONE / FRAME_MINER  → MiningStrategy
#       - FRAME_LIGHT_FREIGHTER      → TradingStrategy or ContractStrategy
#       - FRAME_EXPLORER             → ExplorationStrategy (future)
# 4. Print startup summary table
# 5. manager.run_all()  ← blocks, runs all agents concurrently via asyncio
```

**Startup output example:**
```
SpaceTraders Automation v1.0
========================================================
Agent        Ships   Credits   Strategy
------------ ------- --------- -------------------------
RASAEC_1     2       150,000   Ship1→Mining, Ship2→Trade
========================================================
Starting all agents...
```

---

### `requirements.txt`
```
requests>=2.31.0      # HTTP client (sync fallback)
aiohttp>=3.9.0        # Async HTTP (preferred for concurrent agents)
pydantic>=2.0.0       # Optional: stronger model validation than dataclasses
python-dotenv>=1.0.0  # Optional: if you move tokens to .env
```

---

## Concurrency Model

Since each agent has its own rate limit (2 req/s per token), agents should run **independently** without sharing an HTTP client. The recommended approach:

```
asyncio event loop
  ├── AgentRunner(RASAEC_1)  ← coroutine, runs strategy loop
  ├── AgentRunner(RASAEC_2)  ← coroutine, runs strategy loop
  └── ...

Each AgentRunner:
  └── runs its strategy's run_cycle() indefinitely
      └── uses aiohttp with per-token rate limiting (asyncio.Semaphore or token bucket)
```

Cooldowns and navigation arrivals are handled with `asyncio.sleep()` so they don't block other agents.

---

## State Persistence (`data/agent_state.json`)

```json
{
  "RASAEC_1": {
    "last_updated": "2026-04-02T12:00:00Z",
    "credits": 150000,
    "ships": {
      "RASAEC_1-1": {
        "strategy": "MiningStrategy",
        "status": "EXTRACTING",
        "waypoint": "X1-DF55-20250Z",
        "cargo_pct": 0.72
      }
    }
  }
}
```

Saved after every strategy cycle so the system can resume cleanly after a restart.

---

## Implementation Order

| Step | File(s) | Description |
|---|---|---|
| 1 | `config.py` | Token loader — get this working first |
| 2 | `api_client.py` | HTTP client with auth + rate limiting |
| 3 | `models.py` | Response dataclasses |
| 4 | `modules/fleet.py` | Core movement helpers |
| 5 | `modules/market.py` | Market data + caching |
| 6 | `modules/mining.py` | Extraction helpers |
| 7 | `modules/contracts.py` | Contract helpers |
| 8 | `strategies/base_strategy.py` | Abstract base |
| 9 | `strategies/mining_strategy.py` | First working strategy |
| 10 | `agent_manager.py` | Orchestrator |
| 11 | `main.py` | Entry point |
| 12 | `strategies/trading_strategy.py` | Second strategy |
| 13 | `strategies/contract_strategy.py` | Third strategy |
| 14 | `strategies/expansion_strategy.py` | Fleet growth |
| 15 | `modules/exploration.py` | Exploration helpers |

---

## Notes

- **Token format in `TokenList.txt`:** `<index>\t<JWT>` — agent symbol is encoded in the JWT payload as `identifier` (decode base64 middle segment, no signature verification needed).
- **Rate limits:** SpaceTraders enforces per-IP and per-token limits. Stay at or below 2 requests/second per token. Use `asyncio.sleep(0.5)` between requests as a baseline.
- **Cooldowns:** Many fleet actions (extract, survey, scan, jump, warp) trigger a ship cooldown of 60–120 seconds. Always check/wait for cooldown before retrying.
- **Ship states:** Navigation requires ORBIT status. Buying/selling/refueling requires DOCKED status. Always call `orbit()` or `dock()` as needed before other actions.
- **Surveys expire:** Survey objects have an `expiration` timestamp (~10 minutes). Discard expired surveys from your cache.
- **Market data requires presence:** Full `tradeGoods` price data (purchase/sell prices) only appears in `GET /market` if your ship is currently at that waypoint. Remote queries return only import/export lists.
