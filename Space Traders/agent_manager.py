"""
Agent manager — orchestrates multiple agents running concurrently via threads.
"""
import json
import logging
import os
import threading
import time
from datetime import datetime, timezone

from api_client import SpaceTradersClient, SpaceTradersError
from config import AgentConfig, DATA_DIR, ensure_data_dir
from models import Ship
from modules import fleet
from modules.contracts import list_contracts, accept_contract
from strategies.base_strategy import BaseStrategy
from strategies.mining_strategy import MiningStrategy
from strategies.trading_strategy import TradingStrategy
from strategies.contract_strategy import ContractStrategy
from strategies.expansion_strategy import ExpansionStrategy
from strategies.exploration_strategy import ExplorationStrategy
from modules.exploration import find_asteroid_waypoints, find_marketplace_waypoints

logger = logging.getLogger(__name__)

_STATE_FILE = os.path.join(DATA_DIR, "agent_state.json")


class AgentRunner:
    """Runs one strategy per ship in a background thread."""

    def __init__(self, client: SpaceTradersClient, strategy: BaseStrategy):
        self.client = client
        self.strategy = strategy
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def start(self):
        with self._lock:
            self._thread = threading.Thread(
                target=self.strategy.run,
                name=f"{self.client.agent_symbol}-{self.strategy.ship_symbol}",
                daemon=True,
            )
            self._thread.start()

    def replace_strategy(self, new_strategy: BaseStrategy):
        """Stop the current strategy and start a new one on a fresh thread."""
        with self._lock:
            self.strategy.stop()
            # Brief wait for the current cycle to finish
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=5)
            new_strategy._state = self.strategy._state   # carry over GUI state ref
            self.strategy = new_strategy
        self.start()

    def is_alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def stop(self):
        self.strategy.stop()


class AgentManager:
    _CONTRACT_REFRESH_INTERVAL = 300   # re-query contracts every 5 minutes

    def __init__(self, configs: list[AgentConfig], app_state=None):
        self.configs = configs
        self.clients: dict[str, SpaceTradersClient] = {}
        self.runners: dict[str, AgentRunner] = {}  # keyed by ship_symbol
        self._app_state = app_state   # gui.state.AppState, may be None in headless mode
        # Cache world context per agent for strategy rebuilds
        self._world: dict[str, dict] = {}  # agent_symbol → {system, asteroid_wp, sell_wp}
        self._strategy_params: dict[str, dict] = {}  # ship_symbol → user-set params
        self._last_contract_refresh: float = 0.0

    def setup(self):
        """Initialize clients, probe each agent, build runners."""
        ensure_data_dir()

        # Restore saved session: pre-populate params and note saved strategy names
        from session import load_session
        saved_session = load_session()
        for ship_sym, data in saved_session.items():
            if data.get("params"):
                self._strategy_params[ship_sym] = dict(data["params"])

        for cfg in self.configs:
            client = SpaceTradersClient(cfg.token, cfg.symbol)
            try:
                agent_data = client.get("/my/agent")["data"]
                logger.info("Agent %s online | Credits: %s | HQ: %s",
                            cfg.symbol,
                            f"{agent_data['credits']:,}",
                            agent_data["headquarters"])
                if self._app_state:
                    from gui.state import AgentState
                    self._app_state.upsert_agent(AgentState(
                        symbol=cfg.symbol,
                        credits=agent_data["credits"],
                        ship_count=agent_data.get("shipCount", 0),
                        online=True,
                    ))
            except SpaceTradersError as e:
                logger.error("Failed to connect agent %s: %s", cfg.symbol, e)
                if self._app_state:
                    from gui.state import AgentState
                    self._app_state.upsert_agent(AgentState(symbol=cfg.symbol, online=False))
                continue

            self.clients[cfg.symbol] = client
            self._assign_strategies(client, cfg, saved_session)
            self._load_contracts(client, cfg.symbol)

    def _assign_strategies(self, client: SpaceTradersClient, cfg: AgentConfig,
                            saved_session: dict = None):
        """Auto-assign a strategy to each ship, restoring from session if available."""
        try:
            ships = fleet.list_ships(client)
        except SpaceTradersError as e:
            logger.error("[%s] Cannot list ships: %s", cfg.symbol, e)
            return

        if not ships:
            logger.warning("[%s] No ships found", cfg.symbol)
            return

        system_symbol = ships[0].nav.system_symbol
        asteroids = find_asteroid_waypoints(client, system_symbol)
        marketplaces = find_marketplace_waypoints(client, system_symbol)
        asteroid_wp = asteroids[0].symbol if asteroids else None
        sell_wp = marketplaces[0].symbol if marketplaces else None

        self._world[cfg.symbol] = {
            "system": system_symbol,
            "asteroid_wp": asteroid_wp,
            "sell_wp": sell_wp,
        }

        for ship in ships:
            # Use saved strategy name if available
            saved = (saved_session or {}).get(ship.symbol, {})
            override = saved.get("strategy") or None
            strategy = self._build_strategy(client, ship, cfg, system_symbol,
                                            asteroid_wp, sell_wp, override=override)
            if self._app_state:
                strategy._state = self._app_state
            runner = AgentRunner(client, strategy)
            self.runners[ship.symbol] = runner
            src = "session" if override else "auto"
            logger.info("[%s] %s → %s (%s)", cfg.symbol, ship.symbol,
                        strategy.__class__.__name__, src)

    def _build_strategy(self, client, ship: Ship, cfg: AgentConfig,
                        system_symbol: str, asteroid_wp: str | None,
                        sell_wp: str | None,
                        override: str = None) -> BaseStrategy:
        name = (override or cfg.strategy).lower()
        p = self._strategy_params.get(ship.symbol, {})  # user-configured params

        def _csv(key, default="") -> list[str]:
            raw = p.get(key, default) or ""
            return [s.strip() for s in raw.split(",") if s.strip()]

        if name == "trading":
            return TradingStrategy(
                client, ship.symbol, system_symbol,
                min_profit_per_unit=p.get("min_profit_per_unit") or 100,
                max_fill=p.get("max_fill", 0.9),
                rescan_interval=p.get("rescan_interval") or 5,
                preferred_symbols=_csv("preferred_symbols") or None,
                blacklist_symbols=_csv("blacklist_symbols") or None,
                max_buy_price=p.get("max_buy_price") or None,
                trade_volume_limit=p.get("trade_volume_limit") or 0,
                min_trade_volume=p.get("min_trade_volume") or 1,
            )
        if name in ("contract", "contracts"):
            ptype = p.get("preferred_contract_type", "")
            return ContractStrategy(
                client, ship.symbol, system_symbol,
                asteroid_waypoint=p.get("asteroid_waypoint") or asteroid_wp,
                contract_id=p.get("contract_id") or None,
                preferred_contract_type=ptype if ptype and ptype != "Any" else None,
                sell_extras=p.get("sell_extras", True),
                auto_accept_next=p.get("auto_accept_next", True),
            )
        if name == "expansion":
            return ExpansionStrategy(
                client, ship.symbol, system_symbol,
                target_ship_count=p.get("target_ship_count") or 5,
                reserve_credits=p.get("reserve_credits") or 50_000,
                check_interval=p.get("check_interval") or 120,
                preferred_ship_types=p.get("preferred_ship_types", ""),
                auto_assign_strategy=p.get("auto_assign_strategy", "mining"),
            )
        if name in ("exploration", "explore"):
            return ExplorationStrategy(
                client, ship.symbol, system_symbol,
                scan_interval=p.get("scan_interval") or 600,
                survey_asteroids=p.get("survey_asteroids", True),
                chart_uncharted=p.get("chart_uncharted", True),
                visit_shipyards=p.get("visit_shipyards", True),
                deep_scan=p.get("deep_scan", True),
                market_priority=p.get("market_priority", True),
                target_systems=p.get("target_systems", ""),
            )
        if name == "idle":
            return IdleStrategy(client, ship.symbol)
        if name == "mining":
            aw = p.get("asteroid_waypoint") or asteroid_wp
            sw = p.get("sell_waypoint") or sell_wp
            if aw and sw:
                return MiningStrategy(
                    client, ship.symbol, aw, sw, system_symbol,
                    use_surveys=p.get("use_surveys", True),
                    fill_threshold=p.get("fill_threshold", 0.85),
                    desired_minerals=_csv("desired_minerals") or None,
                    keep_symbols=_csv("keep_symbols") or None,
                )

        # Auto-detect from ship frame
        if ship.is_freighter():
            return TradingStrategy(client, ship.symbol, system_symbol)
        if asteroid_wp and sell_wp:
            return MiningStrategy(client, ship.symbol, asteroid_wp, sell_wp, system_symbol)
        return ContractStrategy(client, ship.symbol, system_symbol)

    def _load_contracts(self, client: SpaceTradersClient, agent_symbol: str):
        """Push contract data into AppState."""
        if not self._app_state:
            return
        try:
            contracts = list_contracts(client)
            for c in contracts:
                from gui.state import ContractState
                self._app_state.upsert_contract(ContractState(
                    id=c.id,
                    agent_symbol=agent_symbol,
                    type=c.type,
                    faction=c.faction_symbol,
                    accepted=c.accepted,
                    fulfilled=c.fulfilled,
                    deadline=c.terms.deadline,
                    on_accepted=c.terms.payment.on_accepted,
                    on_fulfilled=c.terms.payment.on_fulfilled,
                    deliver_items=[
                        {
                            "symbol": d.trade_symbol,
                            "required": d.units_required,
                            "fulfilled": d.units_fulfilled,
                            "destination": d.destination_symbol,
                        }
                        for d in c.terms.deliver
                    ],
                ))
        except Exception as e:
            logger.warning("[%s] Could not load contracts: %s", agent_symbol, e)

    # ------------------------------------------------------------------
    # Command handler (called from GUI thread via app._process_commands)
    # ------------------------------------------------------------------

    def handle_command(self, cmd):
        from gui.state import CommandType
        try:
            if cmd.type == CommandType.CHANGE_STRATEGY:
                self._cmd_change_strategy(cmd.payload)
            elif cmd.type == CommandType.CONFIGURE_STRATEGY:
                self._cmd_configure_strategy(cmd.payload)
            elif cmd.type == CommandType.ACCEPT_CONTRACT:
                self._cmd_accept_contract(cmd.payload)
            elif cmd.type == CommandType.ASSIGN_CONTRACT:
                self._cmd_assign_contract(cmd.payload)
            elif cmd.type == CommandType.REFRESH_AGENT:
                self._cmd_refresh_agent(cmd.payload)
            elif cmd.type == CommandType.BUY_SHIP:
                self._cmd_buy_ship(cmd.payload)
            elif cmd.type == CommandType.SHIP_ACTION:
                self._cmd_ship_action(cmd.payload)
        except Exception as e:
            logger.error("Command error (%s): %s", cmd.type, e)

    def _cmd_change_strategy(self, payload: dict):
        ship_symbol = payload["ship_symbol"]
        strategy_name = payload["strategy"]
        runner = self.runners.get(ship_symbol)
        if not runner:
            return
        # Find which agent owns this ship
        client = runner.client
        agent_sym = client.agent_symbol
        world = self._world.get(agent_sym, {})
        # Dummy Ship object to pass to _build_strategy
        ship = fleet.get_ship(client, ship_symbol)
        cfg = next((c for c in self.configs if c.symbol == agent_sym), None)
        if not cfg:
            return
        new_strategy = self._build_strategy(
            client, ship, cfg,
            world.get("system", ship.nav.system_symbol),
            world.get("asteroid_wp"),
            world.get("sell_wp"),
            override=strategy_name,
        )
        if self._app_state:
            new_strategy._state = self._app_state
            self._app_state.update_ship_strategy(ship_symbol, strategy_name)
        runner.replace_strategy(new_strategy)
        logger.info("[%s] %s strategy changed to %s", agent_sym, ship_symbol, strategy_name)

    def _cmd_configure_strategy(self, payload: dict):
        """Store new params for a ship and restart its strategy with them applied."""
        ship_symbol = payload["ship_symbol"]
        strategy_name = payload["strategy"]
        params = payload.get("params", {})

        # Merge into stored params (preserve keys not touched by this dialog)
        existing = self._strategy_params.get(ship_symbol, {})
        existing.update(params)
        self._strategy_params[ship_symbol] = existing

        runner = self.runners.get(ship_symbol)
        if not runner:
            return
        client = runner.client
        agent_sym = client.agent_symbol
        world = self._world.get(agent_sym, {})
        ship = fleet.get_ship(client, ship_symbol)
        cfg = next((c for c in self.configs if c.symbol == agent_sym), None)
        if not cfg:
            return
        new_strategy = self._build_strategy(
            client, ship, cfg,
            world.get("system", ship.nav.system_symbol),
            world.get("asteroid_wp"),
            world.get("sell_wp"),
            override=strategy_name,
        )
        if self._app_state:
            new_strategy._state = self._app_state
            self._app_state.update_ship_strategy(ship_symbol, strategy_name)
        runner.replace_strategy(new_strategy)
        logger.info("[%s] %s reconfigured with params: %s", agent_sym, ship_symbol, params)

    def _cmd_accept_contract(self, payload: dict):
        agent_symbol = payload["agent_symbol"]
        contract_id = payload["contract_id"]
        client = self.clients.get(agent_symbol)
        if not client:
            return
        contract = accept_contract(client, contract_id)
        if self._app_state:
            self._load_contracts(client, agent_symbol)

    def _cmd_assign_contract(self, payload: dict):
        ship_symbol = payload["ship_symbol"]
        contract_id = payload["contract_id"]
        runner = self.runners.get(ship_symbol)
        if not runner:
            return
        client = runner.client
        agent_sym = client.agent_symbol
        world = self._world.get(agent_sym, {})
        ship = fleet.get_ship(client, ship_symbol)
        new_strategy = ContractStrategy(
            client, ship_symbol,
            world.get("system", ship.nav.system_symbol),
            asteroid_waypoint=world.get("asteroid_wp"),
            contract_id=contract_id,
        )
        if self._app_state:
            new_strategy._state = self._app_state
            self._app_state.update_ship_strategy(ship_symbol, "contract")
        runner.replace_strategy(new_strategy)
        logger.info("[%s] %s assigned to contract %s", agent_sym, ship_symbol, contract_id)

    def _cmd_refresh_agent(self, payload: dict):
        agent_symbol = payload["agent_symbol"]
        client = self.clients.get(agent_symbol)
        if not client or not self._app_state:
            return
        try:
            agent_data = client.get("/my/agent")["data"]
            from gui.state import AgentState
            self._app_state.upsert_agent(AgentState(
                symbol=agent_symbol,
                credits=agent_data["credits"],
                ship_count=agent_data.get("shipCount", 0),
                online=True,
            ))
            self._load_contracts(client, agent_symbol)
        except Exception as e:
            logger.error("Refresh failed for %s: %s", agent_symbol, e)

    def _cmd_buy_ship(self, payload: dict):
        """
        Travel to a shipyard and purchase a ship in a background thread.
        The traveling ship navigates to the shipyard; the new ship is registered
        as a runner with the requested strategy.
        """
        agent_symbol          = payload["agent_symbol"]
        traveling_ship_symbol = payload["traveling_ship_symbol"]
        ship_type             = payload["ship_type"]
        shipyard_waypoint     = payload["shipyard_waypoint"]
        new_ship_strategy     = payload.get("new_ship_strategy", "mining")

        client = self.clients.get(agent_symbol)
        if not client:
            logger.error("BUY_SHIP: unknown agent %s", agent_symbol)
            return

        def _do_buy():
            try:
                logger.info("[%s] Traveling to %s to buy %s",
                            agent_symbol, shipyard_waypoint, ship_type)
                fleet.navigate(client, traveling_ship_symbol, shipyard_waypoint)
                fleet.dock(client, traveling_ship_symbol)
                fleet.refuel_if_needed(client, traveling_ship_symbol, threshold=0.4)
                new_ship = fleet.purchase_ship(client, ship_type, shipyard_waypoint)
                logger.info("[%s] Purchased %s (%s)", agent_symbol, new_ship.symbol, ship_type)

                # Register new ship as a runner
                world = self._world.get(agent_symbol, {})
                cfg = next((c for c in self.configs if c.symbol == agent_symbol), None)
                if cfg:
                    fresh = fleet.get_ship(client, new_ship.symbol)
                    strat = self._build_strategy(
                        client, fresh, cfg,
                        world.get("system", fresh.nav.system_symbol),
                        world.get("asteroid_wp"),
                        world.get("sell_wp"),
                        override=new_ship_strategy,
                    )
                    if self._app_state:
                        strat._state = self._app_state
                    runner = AgentRunner(client, strat)
                    self.runners[new_ship.symbol] = runner
                    runner.start()
                    logger.info("[%s] %s started with %s strategy",
                                agent_symbol, new_ship.symbol, new_ship_strategy)

                # Refresh agent credits in GUI
                if self._app_state:
                    try:
                        agent_data = client.get("/my/agent")["data"]
                        from gui.state import AgentState
                        self._app_state.upsert_agent(AgentState(
                            symbol=agent_symbol,
                            credits=agent_data["credits"],
                            ship_count=agent_data.get("shipCount", 0),
                            online=True,
                        ))
                    except Exception:
                        pass
            except Exception as e:
                logger.error("[%s] Failed to buy %s: %s", agent_symbol, ship_type, e)

        t = threading.Thread(target=_do_buy,
                              name=f"buy-{ship_type}-{agent_symbol}",
                              daemon=True)
        t.start()

    # ------------------------------------------------------------------
    # Run modes
    # ------------------------------------------------------------------

    def run_all(self):
        """Headless mode — block in a monitor loop."""
        if not self.runners:
            logger.error("No runners to start. Did you call setup()?")
            return

        for runner in self.runners.values():
            runner.start()

        self.print_status()

        try:
            while True:
                time.sleep(30)
                self._save_state()
                self._maybe_refresh_contracts()
                for runner in self.runners.values():
                    if not runner.is_alive():
                        logger.warning("Runner %s died, restarting...",
                                       runner.strategy.ship_symbol)
                        runner.start()
        except KeyboardInterrupt:
            logger.info("Stopping all agents...")
            for runner in self.runners.values():
                runner.stop()

    def start_background(self):
        """GUI mode — start all runners and return (don't block)."""
        for runner in self.runners.values():
            runner.start()
        self.print_status()

    def stop_all(self):
        self._save_session_state()
        for runner in self.runners.values():
            runner.stop()

    def _cmd_ship_action(self, payload: dict):
        """
        Execute a single manual ship action in a background thread.
        Results are written to app_state.ship_command_logs[ship_symbol].
        """
        ship_symbol = payload["ship_symbol"]
        action      = payload["action"]
        params      = payload.get("params", {})

        runner = self.runners.get(ship_symbol)
        if not runner:
            logger.warning("SHIP_ACTION: unknown ship %s", ship_symbol)
            return
        client = runner.client

        def _log(msg: str):
            logger.info("[manual][%s] %s", ship_symbol, msg)
            if self._app_state:
                self._app_state.append_ship_log(ship_symbol, msg)

        def _run():
            try:
                if action == "orbit":
                    fleet.orbit(client, ship_symbol)
                    _log("✓ Now in orbit")

                elif action == "dock":
                    fleet.dock(client, ship_symbol)
                    _log("✓ Docked")

                elif action == "navigate":
                    wp = params["waypoint"]
                    _log(f"▶ Navigating to {wp}…")
                    fleet.navigate(client, ship_symbol, wp)
                    _log(f"✓ Arrived at {wp}")

                elif action == "refuel":
                    fleet.refuel(client, ship_symbol)
                    _log("✓ Refueled")

                elif action == "set_flight_mode":
                    mode = params["mode"]
                    fleet.set_flight_mode(client, ship_symbol, mode)
                    _log(f"✓ Flight mode → {mode}")

                elif action == "extract":
                    from modules.mining import extract
                    data = extract(client, ship_symbol)
                    y = data.get("extraction", {}).get("yield", {})
                    _log(f"✓ Extracted {y.get('units', '?')}× {y.get('symbol', '?')}")

                elif action == "survey":
                    from modules.mining import survey as do_survey
                    surveys = do_survey(client, ship_symbol)
                    deposits: set = set()
                    for s in surveys:
                        deposits.update(s.deposit_symbols())
                    _log(f"✓ Survey: {len(surveys)} result(s) — "
                         f"deposits: {', '.join(sorted(deposits)) or 'none'}")

                elif action == "sell_cargo":
                    sym   = params["symbol"]
                    units = int(params["units"])
                    fleet.dock(client, ship_symbol)
                    result = client.post(f"/my/ships/{ship_symbol}/sell",
                                         {"symbol": sym, "units": units})
                    tx = result.get("data", {}).get("transaction", {})
                    _log(f"✓ Sold {units}× {sym} — {tx.get('totalPrice', '?'):,} cr total")

                elif action == "sell_all":
                    fleet.dock(client, ship_symbol)
                    raw = client.get(f"/my/ships/{ship_symbol}/cargo")
                    inventory = raw["data"].get("inventory", [])
                    total = 0
                    for item in inventory:
                        try:
                            r = client.post(f"/my/ships/{ship_symbol}/sell", {
                                "symbol": item["symbol"], "units": item["units"]
                            })
                            tx = r.get("data", {}).get("transaction", {})
                            earned = tx.get("totalPrice", 0)
                            total += earned
                            _log(f"  Sold {item['units']}× {item['symbol']} — {earned:,} cr")
                        except Exception as e:
                            _log(f"  Could not sell {item['symbol']}: {e}")
                    _log(f"✓ Sell all done — ~{total:,} cr total")

                elif action == "buy_cargo":
                    sym   = params["symbol"].upper()
                    units = int(params["units"])
                    fleet.dock(client, ship_symbol)
                    client.post(f"/my/ships/{ship_symbol}/purchase",
                                {"symbol": sym, "units": units})
                    _log(f"✓ Bought {units}× {sym}")

                elif action == "jettison":
                    sym   = params["symbol"]
                    units = int(params["units"])
                    fleet.jettison(client, ship_symbol, sym, units)
                    _log(f"✓ Jettisoned {units}× {sym}")

                elif action == "chart":
                    from modules.exploration import chart_waypoint
                    result = chart_waypoint(client, ship_symbol)
                    charted = result.get("waypoint", {}).get("symbol", "?")
                    _log(f"✓ Charted {charted}")

                elif action == "scan":
                    from modules.exploration import scan_waypoints
                    found = scan_waypoints(client, ship_symbol)
                    _log(f"✓ Scan complete — {len(found)} waypoint(s) found")

                elif action == "warp":
                    wp = params["waypoint"]
                    _log(f"▶ Warping to {wp}…")
                    fleet.warp(client, ship_symbol, wp)
                    _log(f"✓ Warped to {wp}")

                elif action == "jump":
                    wp = params["waypoint"]
                    _log(f"▶ Jumping to {wp}…")
                    fleet.jump(client, ship_symbol, wp)
                    _log(f"✓ Jumped to {wp}")

                elif action == "siphon":
                    from modules.mining import siphon
                    data = siphon(client, ship_symbol)
                    y = data.get("siphon", {}).get("yield", {})
                    _log(f"✓ Siphoned {y.get('units', '?')}× {y.get('symbol', '?')}")

                elif action == "refine":
                    from modules.mining import refine
                    produce = params.get("produce", "IRON")
                    refine(client, ship_symbol, produce)
                    _log(f"✓ Refined → {produce}")

                else:
                    _log(f"✗ Unknown action: {action}")

            except Exception as e:
                _log(f"✗ {action} failed: {e}")

        t = threading.Thread(target=_run,
                              name=f"manual-{ship_symbol}-{action}",
                              daemon=True)
        t.start()

    def _save_session_state(self):
        """Persist current strategy assignments so the next startup can restore them."""
        from session import save_session
        _name_map = {
            "MiningStrategy":      "mining",
            "TradingStrategy":     "trading",
            "ContractStrategy":    "contract",
            "ExplorationStrategy": "exploration",
            "ExpansionStrategy":   "expansion",
            "IdleStrategy":        "idle",
        }
        assignments = {}
        for ship_sym, runner in self.runners.items():
            cls_name = runner.strategy.__class__.__name__
            strategy_name = _name_map.get(cls_name, cls_name.lower().replace("strategy", ""))
            assignments[ship_sym] = {
                "strategy": strategy_name,
                "params":   dict(self._strategy_params.get(ship_sym, {})),
            }
        save_session(assignments)

    def print_status(self):
        print("\n" + "=" * 60)
        print(f"{'Agent':<15} {'Ship':<20} {'Strategy':<25}")
        print("-" * 60)
        for runner in self.runners.values():
            print(f"{runner.client.agent_symbol:<15} "
                  f"{runner.strategy.ship_symbol:<20} "
                  f"{runner.strategy.__class__.__name__:<25}")
        print("=" * 60 + "\n")

    def _maybe_refresh_contracts(self):
        """Re-query contracts from the API every CONTRACT_REFRESH_INTERVAL seconds."""
        now = time.monotonic()
        if now - self._last_contract_refresh < self._CONTRACT_REFRESH_INTERVAL:
            return
        self._last_contract_refresh = now
        for agent_symbol, client in self.clients.items():
            self._load_contracts(client, agent_symbol)

    def _save_state(self):
        self._save_session_state()
        state = {}
        for ship_symbol, runner in self.runners.items():
            sym = runner.client.agent_symbol
            if sym not in state:
                state[sym] = {"ships": {}, "last_updated": datetime.now(timezone.utc).isoformat()}
            try:
                ship = fleet.get_ship(runner.client, ship_symbol)
                state[sym]["ships"][ship_symbol] = {
                    "strategy": runner.strategy.__class__.__name__,
                    "waypoint": ship.nav.waypoint_symbol,
                    "status": ship.nav.status,
                    "cargo_pct": round(ship.cargo.fill_pct, 2),
                    "fuel_pct": round(ship.fuel.pct, 2),
                    "cycles": runner.strategy.cycle_count,
                }
            except Exception:
                pass
        try:
            with open(_STATE_FILE, "w") as f:
                json.dump(state, f, indent=2)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Idle strategy (used when user selects "idle" from GUI)
# ---------------------------------------------------------------------------

class IdleStrategy(BaseStrategy):
    def run_cycle(self):
        self.set_action("Idle")
        time.sleep(10)

import time  # noqa: E402 — needed for IdleStrategy
