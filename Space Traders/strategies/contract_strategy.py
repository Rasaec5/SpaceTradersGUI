"""
Contract strategy — automated contract fulfillment.

Params:
  asteroid_waypoint       — mining location for PROCUREMENT contracts
  contract_id             — target a specific contract by ID
  preferred_contract_type — PROCUREMENT | TRANSPORT | TRANSFER (default any)
  sell_extras             — if True, sell non-contract cargo when delivering
  auto_accept_next        — auto-accept a new contract after fulfilling (default True)
"""
import logging
import time

from api_client import SpaceTradersClient
from models import Contract, DeliverItem
from modules import fleet, mining, market as market_mod, contracts as contracts_mod
from modules.exploration import find_asteroid_waypoints, find_marketplace_waypoints
from strategies.base_strategy import BaseStrategy

logger = logging.getLogger(__name__)

_MINE_SYMBOLS = {
    "IRON_ORE", "COPPER_ORE", "ALUMINUM_ORE", "SILVER_ORE", "GOLD_ORE",
    "PLATINUM_ORE", "DIAMONDS", "URANITE_ORE", "MERITIUM_ORE",
    "ICE_WATER", "AMMONIA_ICE", "QUARTZ_SAND", "SILICON_CRYSTALS",
}


class ContractStrategy(BaseStrategy):
    def __init__(
        self,
        client: SpaceTradersClient,
        ship_symbol: str,
        system_symbol: str,
        asteroid_waypoint: str = None,
        contract_id: str = None,
        preferred_contract_type: str = None,   # PROCUREMENT | TRANSPORT | TRANSFER
        sell_extras: bool = True,               # sell non-contract cargo en route
        auto_accept_next: bool = True,          # accept next contract after fulfilling
    ):
        super().__init__(client, ship_symbol)
        self.system_symbol = system_symbol
        self.asteroid_waypoint = asteroid_waypoint
        self._target_contract_id = contract_id
        self.preferred_contract_type = preferred_contract_type.upper() if preferred_contract_type else None
        self.sell_extras = sell_extras
        self.auto_accept_next = auto_accept_next
        self._contract: Contract | None = None
        self._surveys = []
        self._markets: list = []

    def _ensure_contract(self) -> bool:
        all_contracts = contracts_mod.list_contracts(self.client)

        if self._target_contract_id:
            target = next((c for c in all_contracts
                           if c.id == self._target_contract_id), None)
            if not target:
                self.log(f"Contract {self._target_contract_id} not found", "warning")
                time.sleep(30)
                return False
            if not target.accepted:
                target = contracts_mod.accept_contract(self.client, target.id)
            self._contract = target
            return True

        active = contracts_mod.get_active_contract(all_contracts)
        if active:
            self._contract = active
            return True

        best = contracts_mod.get_best_unaccepted(
            all_contracts, preferred_type=self.preferred_contract_type
        )
        if not best:
            self.log("No contracts available, waiting...")
            time.sleep(60)
            return False

        self._contract = contracts_mod.accept_contract(self.client, best.id)
        self.log(f"Accepted contract {self._contract.id} ({self._contract.type}): "
                 f"+{self._contract.total_payout:,} cr total")
        return True

    def run_cycle(self):
        if not self._ensure_contract():
            return

        remaining = contracts_mod.get_remaining_deliveries(self._contract)
        if not remaining:
            contracts_mod.fulfill_contract(self.client, self._contract.id)
            self.log("Contract fulfilled!")
            self._contract = None
            if not self.auto_accept_next:
                self.log("auto_accept_next disabled — going idle.")
                self.running = False
            return

        delivery = remaining[0]
        self.log(f"Need {delivery.units_remaining}x {delivery.trade_symbol} "
                 f"→ {delivery.destination_symbol}")

        ship = fleet.get_ship(self.client, self.ship_symbol)
        in_cargo = ship.cargo.find(delivery.trade_symbol)
        have = in_cargo.units if in_cargo else 0

        # Deliver immediately if cargo is full or we already have enough
        cargo_full = ship.cargo.fill_pct >= 0.9
        have_enough = have >= delivery.units_remaining

        if not have_enough and not cargo_full:
            self.set_action(f"Acquiring {delivery.trade_symbol}")
            # Only acquire up to what fits in remaining cargo space
            space = ship.cargo.capacity - ship.cargo.units
            needed = min(delivery.units_remaining - have, space)
            self._acquire(delivery.trade_symbol, needed)

        # Re-read cargo after acquisition
        ship = fleet.get_ship(self.client, self.ship_symbol)
        in_cargo = ship.cargo.find(delivery.trade_symbol)
        have = in_cargo.units if in_cargo else 0

        if have == 0:
            return  # couldn't acquire anything this cycle

        # Sell non-contract items if cargo is nearly full before delivering
        if self.sell_extras and ship.cargo.fill_pct >= 0.7:
            self._sell_extras(delivery.trade_symbol)

        # Deliver what we have (may be a partial batch — loop will handle the rest)
        units_to_deliver = min(have, delivery.units_remaining)
        self.set_action(f"Delivering {units_to_deliver}x {delivery.trade_symbol} → {delivery.destination_symbol}")
        self.log(f"Delivering {units_to_deliver}x {delivery.trade_symbol} "
                 f"({have - units_to_deliver} remaining in cargo after)")
        fleet.navigate(self.client, self.ship_symbol, delivery.destination_symbol)
        fleet.dock(self.client, self.ship_symbol)
        fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.4)
        contracts_mod.deliver_cargo(
            self.client, self._contract.id,
            self.ship_symbol, delivery.trade_symbol, units_to_deliver,
        )
        self._contract = contracts_mod.get_contract(self.client, self._contract.id)

    def _acquire(self, trade_symbol: str, units_needed: int):
        if trade_symbol in _MINE_SYMBOLS:
            self._mine_for(trade_symbol, units_needed)
        else:
            self._buy_from_market(trade_symbol, units_needed)

    def _mine_for(self, trade_symbol: str, units_needed: int):
        asteroid = self.asteroid_waypoint
        if not asteroid:
            asteroids = find_asteroid_waypoints(self.client, self.system_symbol)
            if not asteroids:
                self._buy_from_market(trade_symbol, units_needed)
                return
            asteroid = asteroids[0].symbol

        self.log(f"Mining for {units_needed}x {trade_symbol} at {asteroid}")
        fleet.navigate(self.client, self.ship_symbol, asteroid)

        while True:
            ship = fleet.get_ship(self.client, self.ship_symbol)
            in_cargo = ship.cargo.find(trade_symbol)
            have = in_cargo.units if in_cargo else 0
            if have >= units_needed or ship.cargo.fill_pct >= 0.95:
                break
            best = mining.get_best_survey(self._surveys)
            if not best:
                self._surveys = mining.survey(self.client, self.ship_symbol)
                best = mining.get_best_survey(self._surveys)
            mining.extract(self.client, self.ship_symbol, best)

    def _buy_from_market(self, trade_symbol: str, units_needed: int):
        waypoints = find_marketplace_waypoints(self.client, self.system_symbol)
        markets = []
        for wp in waypoints:
            try:
                m = market_mod.get_market(self.client, self.system_symbol, wp.symbol)
                markets.append(m)
            except Exception:
                pass

        result = market_mod.find_best_buy(markets, trade_symbol)
        if not result:
            self.log(f"Cannot find {trade_symbol} on any market", "warning")
            time.sleep(30)
            return

        buy_wp, price = result
        self.log(f"Buying {units_needed}x {trade_symbol} from {buy_wp} @ {price} cr")
        fleet.navigate(self.client, self.ship_symbol, buy_wp)
        fleet.dock(self.client, self.ship_symbol)
        fleet.refuel_if_needed(self.client, self.ship_symbol)
        self.client.post(f"/my/ships/{self.ship_symbol}/purchase", {
            "symbol": trade_symbol,
            "units": units_needed,
        })
        self._markets = markets

    def _sell_extras(self, protect_symbol: str):
        """
        Sell non-contract cargo at the best available market.
        Uses DB price data first (fast); falls back to live market scan when
        an item has no DB record.
        """
        ship = fleet.get_ship(self.client, self.ship_symbol)
        extras = [i for i in ship.cargo.inventory if i.symbol != protect_symbol]
        if not extras:
            return

        from database import db

        # --- DB-first pass: group items by their best sell waypoint ---
        waypoint_items: dict[str, list] = {}
        no_data: list = []
        for item in extras:
            row = db.get_best_sell(item.symbol)
            if row and row.get("sell_price", 0) > 0:
                wp = row["waypoint_symbol"]
                waypoint_items.setdefault(wp, []).append(item)
            else:
                no_data.append(item)

        for wp, items in waypoint_items.items():
            fleet.navigate(self.client, self.ship_symbol, wp)
            fleet.dock(self.client, self.ship_symbol)
            fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.4)
            for item in items:
                try:
                    result = self.client.post(f"/my/ships/{self.ship_symbol}/sell", {
                        "symbol": item.symbol, "units": item.units,
                    })
                    tx = result.get("data", {}).get("transaction", {})
                    earned = tx.get("totalPrice", 0)
                    self.log(f"Sold extra {item.units}x {item.symbol} @ {wp} "
                             f"({earned:,} cr)")
                except Exception as e:
                    self.log(f"Could not sell {item.symbol} @ {wp}: {e}", "warning")

        # --- Fallback: live market scan for items not in DB ---
        if no_data:
            if not self._markets:
                waypoints = find_marketplace_waypoints(self.client, self.system_symbol)
                for w in waypoints:
                    try:
                        self._markets.append(
                            market_mod.get_market(self.client, self.system_symbol, w.symbol)
                        )
                    except Exception:
                        pass

            for item in no_data:
                result = market_mod.find_best_sell(self._markets, item.symbol)
                if not result:
                    self.log(f"No buyer found for {item.symbol}, keeping in cargo",
                             "warning")
                    continue
                sell_wp, price = result
                self.log(f"Selling extra {item.units}x {item.symbol} "
                         f"@ {sell_wp} ({price} cr/unit, live scan)")
                fleet.navigate(self.client, self.ship_symbol, sell_wp)
                fleet.dock(self.client, self.ship_symbol)
                fleet.refuel_if_needed(self.client, self.ship_symbol, threshold=0.4)
                try:
                    self.client.post(f"/my/ships/{self.ship_symbol}/sell", {
                        "symbol": item.symbol, "units": item.units,
                    })
                except Exception as e:
                    self.log(f"Could not sell {item.symbol}: {e}", "warning")
