from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------

@dataclass
class Agent:
    symbol: str
    account_id: str
    headquarters: str
    credits: int
    starting_faction: str
    ship_count: int = 0

    @classmethod
    def from_dict(cls, d: dict) -> Agent:
        return cls(
            symbol=d["symbol"],
            account_id=d.get("accountId", ""),
            headquarters=d["headquarters"],
            credits=d["credits"],
            starting_faction=d["startingFaction"],
            ship_count=d.get("shipCount", 0),
        )


# ---------------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------------

@dataclass
class RouteWaypoint:
    symbol: str
    type: str
    system_symbol: str
    x: int
    y: int

    @classmethod
    def from_dict(cls, d: dict) -> RouteWaypoint:
        return cls(
            symbol=d["symbol"],
            type=d["type"],
            system_symbol=d["systemSymbol"],
            x=d["x"],
            y=d["y"],
        )


@dataclass
class ShipRoute:
    destination: RouteWaypoint
    origin: RouteWaypoint
    departure_time: str
    arrival: str

    @classmethod
    def from_dict(cls, d: dict) -> ShipRoute:
        return cls(
            destination=RouteWaypoint.from_dict(d["destination"]),
            origin=RouteWaypoint.from_dict(d["origin"]),
            departure_time=d["departureTime"],
            arrival=d["arrival"],
        )


@dataclass
class ShipNav:
    system_symbol: str
    waypoint_symbol: str
    status: str          # IN_TRANSIT | IN_ORBIT | DOCKED
    flight_mode: str     # DRIFT | STEALTH | CRUISE | BURN
    route: ShipRoute

    @classmethod
    def from_dict(cls, d: dict) -> ShipNav:
        return cls(
            system_symbol=d["systemSymbol"],
            waypoint_symbol=d["waypointSymbol"],
            status=d["status"],
            flight_mode=d["flightMode"],
            route=ShipRoute.from_dict(d["route"]),
        )


# ---------------------------------------------------------------------------
# Cargo
# ---------------------------------------------------------------------------

@dataclass
class CargoItem:
    symbol: str
    name: str
    description: str
    units: int

    @classmethod
    def from_dict(cls, d: dict) -> CargoItem:
        return cls(
            symbol=d["symbol"],
            name=d.get("name", ""),
            description=d.get("description", ""),
            units=d["units"],
        )


@dataclass
class ShipCargo:
    capacity: int
    units: int
    inventory: list[CargoItem]

    @classmethod
    def from_dict(cls, d: dict) -> ShipCargo:
        return cls(
            capacity=d["capacity"],
            units=d["units"],
            inventory=[CargoItem.from_dict(i) for i in d.get("inventory", [])],
        )

    @property
    def fill_pct(self) -> float:
        return self.units / self.capacity if self.capacity else 0.0

    def find(self, symbol: str) -> CargoItem | None:
        return next((i for i in self.inventory if i.symbol == symbol), None)


# ---------------------------------------------------------------------------
# Fuel
# ---------------------------------------------------------------------------

@dataclass
class ShipFuel:
    current: int
    capacity: int

    @classmethod
    def from_dict(cls, d: dict) -> ShipFuel:
        return cls(current=d["current"], capacity=d["capacity"])

    @property
    def pct(self) -> float:
        return self.current / self.capacity if self.capacity else 0.0


# ---------------------------------------------------------------------------
# Ship
# ---------------------------------------------------------------------------

@dataclass
class ShipFrame:
    symbol: str
    name: str
    condition: float

    @classmethod
    def from_dict(cls, d: dict) -> ShipFrame:
        return cls(
            symbol=d["symbol"],
            name=d.get("name", ""),
            condition=d.get("condition", 1.0),
        )


@dataclass
class ShipMount:
    symbol: str
    name: str
    strength: int = 0

    @classmethod
    def from_dict(cls, d: dict) -> ShipMount:
        return cls(
            symbol=d["symbol"],
            name=d.get("name", ""),
            strength=d.get("strength", 0),
        )


@dataclass
class Ship:
    symbol: str
    nav: ShipNav
    cargo: ShipCargo
    fuel: ShipFuel
    frame: ShipFrame
    role: str = ""
    mounts: list = field(default_factory=list)   # list[ShipMount]
    cooldown_expiration: str | None = None

    @classmethod
    def from_dict(cls, d: dict) -> Ship:
        cooldown = d.get("cooldown", {})
        return cls(
            symbol=d["symbol"],
            nav=ShipNav.from_dict(d["nav"]),
            cargo=ShipCargo.from_dict(d["cargo"]),
            fuel=ShipFuel.from_dict(d["fuel"]),
            frame=ShipFrame.from_dict(d["frame"]),
            role=d.get("registration", {}).get("role", ""),
            mounts=[ShipMount.from_dict(m) for m in d.get("mounts", [])],
            cooldown_expiration=cooldown.get("expiration"),
        )

    def is_mining_ship(self) -> bool:
        return "MINER" in self.frame.symbol or "DRONE" in self.frame.symbol

    def is_freighter(self) -> bool:
        return "FREIGHTER" in self.frame.symbol or "HAULER" in self.frame.symbol


# ---------------------------------------------------------------------------
# Contracts
# ---------------------------------------------------------------------------

@dataclass
class ContractPayment:
    on_accepted: int
    on_fulfilled: int

    @classmethod
    def from_dict(cls, d: dict) -> ContractPayment:
        return cls(on_accepted=d["onAccepted"], on_fulfilled=d["onFulfilled"])


@dataclass
class DeliverItem:
    trade_symbol: str
    destination_symbol: str
    units_required: int
    units_fulfilled: int

    @classmethod
    def from_dict(cls, d: dict) -> DeliverItem:
        return cls(
            trade_symbol=d["tradeSymbol"],
            destination_symbol=d["destinationSymbol"],
            units_required=d["unitsRequired"],
            units_fulfilled=d["unitsFulfilled"],
        )

    @property
    def units_remaining(self) -> int:
        return self.units_required - self.units_fulfilled


@dataclass
class ContractTerms:
    deadline: str
    payment: ContractPayment
    deliver: list[DeliverItem]

    @classmethod
    def from_dict(cls, d: dict) -> ContractTerms:
        return cls(
            deadline=d["deadline"],
            payment=ContractPayment.from_dict(d["payment"]),
            deliver=[DeliverItem.from_dict(i) for i in d.get("deliver", [])],
        )


@dataclass
class Contract:
    id: str
    faction_symbol: str
    type: str
    terms: ContractTerms
    accepted: bool
    fulfilled: bool
    expiration: str

    @classmethod
    def from_dict(cls, d: dict) -> Contract:
        return cls(
            id=d["id"],
            faction_symbol=d["factionSymbol"],
            type=d["type"],
            terms=ContractTerms.from_dict(d["terms"]),
            accepted=d["accepted"],
            fulfilled=d["fulfilled"],
            expiration=d.get("expiration", d.get("deadlineToAccept", "")),
        )

    @property
    def total_payout(self) -> int:
        return self.terms.payment.on_accepted + self.terms.payment.on_fulfilled


# ---------------------------------------------------------------------------
# Market
# ---------------------------------------------------------------------------

@dataclass
class TradeGood:
    symbol: str
    name: str
    description: str

    @classmethod
    def from_dict(cls, d: dict) -> TradeGood:
        return cls(symbol=d["symbol"], name=d.get("name", ""), description=d.get("description", ""))


@dataclass
class MarketTradeGood:
    symbol: str
    type: str            # EXPORT | IMPORT | EXCHANGE
    trade_volume: int
    supply: str          # SCARCE | LIMITED | MODERATE | HIGH | ABUNDANT
    activity: str        # WEAK | GROWING | STRONG | RESTRICTED
    purchase_price: int
    sell_price: int

    @classmethod
    def from_dict(cls, d: dict) -> MarketTradeGood:
        return cls(
            symbol=d["symbol"],
            type=d.get("type", "EXCHANGE"),
            trade_volume=d.get("tradeVolume", 0),
            supply=d.get("supply", "MODERATE"),
            activity=d.get("activity", "GROWING"),
            purchase_price=d.get("purchasePrice", 0),
            sell_price=d.get("sellPrice", 0),
        )

    @property
    def spread(self) -> int:
        return self.purchase_price - self.sell_price


@dataclass
class Market:
    symbol: str
    imports: list[TradeGood]
    exports: list[TradeGood]
    exchange: list[TradeGood]
    trade_goods: list[MarketTradeGood]

    @classmethod
    def from_dict(cls, d: dict) -> Market:
        return cls(
            symbol=d["symbol"],
            imports=[TradeGood.from_dict(g) for g in d.get("imports", [])],
            exports=[TradeGood.from_dict(g) for g in d.get("exports", [])],
            exchange=[TradeGood.from_dict(g) for g in d.get("exchange", [])],
            trade_goods=[MarketTradeGood.from_dict(g) for g in d.get("tradeGoods", [])],
        )

    def get_trade_good(self, symbol: str) -> MarketTradeGood | None:
        return next((g for g in self.trade_goods if g.symbol == symbol), None)

    def sells(self, symbol: str) -> bool:
        """True if this market accepts this good (i.e. agent can sell it here)."""
        sellable = {g.symbol for g in self.imports + self.exchange}
        return symbol in sellable


# ---------------------------------------------------------------------------
# Waypoint / System
# ---------------------------------------------------------------------------

@dataclass
class WaypointTrait:
    symbol: str
    name: str
    description: str

    @classmethod
    def from_dict(cls, d: dict) -> WaypointTrait:
        return cls(symbol=d["symbol"], name=d.get("name", ""), description=d.get("description", ""))


@dataclass
class Waypoint:
    symbol: str
    type: str
    system_symbol: str
    x: int
    y: int
    traits: list[WaypointTrait]

    @classmethod
    def from_dict(cls, d: dict) -> Waypoint:
        return cls(
            symbol=d["symbol"],
            type=d["type"],
            system_symbol=d["systemSymbol"],
            x=d["x"],
            y=d["y"],
            traits=[WaypointTrait.from_dict(t) for t in d.get("traits", [])],
        )

    def has_trait(self, trait_symbol: str) -> bool:
        return any(t.symbol == trait_symbol for t in self.traits)


# ---------------------------------------------------------------------------
# Survey
# ---------------------------------------------------------------------------

@dataclass
class SurveyDeposit:
    symbol: str

    @classmethod
    def from_dict(cls, d: dict) -> SurveyDeposit:
        return cls(symbol=d["symbol"])


@dataclass
class Survey:
    signature: str
    symbol: str
    deposits: list[SurveyDeposit]
    expiration: str
    size: str            # SMALL | MODERATE | LARGE

    @classmethod
    def from_dict(cls, d: dict) -> Survey:
        return cls(
            signature=d["signature"],
            symbol=d["symbol"],
            deposits=[SurveyDeposit.from_dict(dep) for dep in d.get("deposits", [])],
            expiration=d["expiration"],
            size=d["size"],
        )

    def deposit_symbols(self) -> list[str]:
        return [d.symbol for d in self.deposits]
