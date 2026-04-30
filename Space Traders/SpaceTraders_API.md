# SpaceTraders API Reference

**Version:** 2.3.0  
**Base URL:** `https://api.spacetraders.io/v2`  
**Spec:** OpenAPI 3.0.1  
**Game Status:** Alpha (weekly server resets on Saturdays)

---

## Authentication

SpaceTraders uses two types of Bearer JWT tokens, both passed in the `Authorization` header:

```
Authorization: Bearer <token>
```

### AgentToken

Your primary gameplay token. Obtained when you register a new agent (the `token` field in the `/register` response). Use this for all authenticated game actions — managing ships, contracts, cargo, etc.

**Example header:**
```
Authorization: Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...
```

### AccountToken

A higher-privilege token tied to your account (not your agent). Required only for the registration endpoint to link a new agent to your account. If you do not have an account token, you can register without one — the agent will simply not be linked to a persistent account.

### Unauthenticated Endpoints

Several read-only endpoints (game status, factions, public agent info, systems, waypoints) work without any authentication, making them suitable for market data scrapers and explorers.

---

## Table of Contents

1. [Global](#global) — 2 endpoints
2. [Agents](#agents) — 3 endpoints
3. [Contracts](#contracts) — 5 endpoints
4. [Factions](#factions) — 2 endpoints
5. [Fleet](#fleet) — 28 endpoints
6. [Systems](#systems) — 9 endpoints

---

## Common Response Envelope

All successful responses wrap their payload in a `data` field:

```json
{
  "data": { ... }
}
```

Paginated list endpoints also include a `meta` field:

```json
{
  "data": [ ... ],
  "meta": {
    "total": 42,
    "page": 1,
    "limit": 10
  }
}
```

### Meta Object

| Field | Type | Description |
|-------|------|-------------|
| `total` | integer | Total number of items that exist |
| `page` | integer | Current page number (min: 1, default: 1) |
| `limit` | integer | Items per page (min: 1, max: 20, default: 10) |

### Error Response

```json
{
  "error": {
    "message": "Token is invalid.",
    "code": 4100,
    "data": { }
  }
}
```

---

## Shared Schema Reference

These schemas are referenced by multiple endpoints.

### Agent

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `accountId` | string | No | Account ID tied to this agent. Only present on your own agent. |
| `symbol` | string (3–14 chars) | Yes | Unique agent identifier/callsign. |
| `headquarters` | string | Yes | Waypoint symbol of the agent's HQ. |
| `credits` | integer (int64) | Yes | Credits available. Can be negative if overdrawn. |
| `startingFaction` | string | Yes | Faction the agent started with. |
| `shipCount` | integer | Yes | Number of ships owned. |

### Contract

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | string | Yes | Unique contract ID. |
| `factionSymbol` | string | Yes | Faction offering the contract. |
| `type` | string enum | Yes | `PROCUREMENT`, `TRANSPORT`, or `SHUTTLE` |
| `terms` | ContractTerms | Yes | Deadline, payment, and delivery requirements. |
| `accepted` | boolean | Yes | Whether you've accepted it. Default: `false` |
| `fulfilled` | boolean | Yes | Whether it's been fulfilled. Default: `false` |
| `deadlineToAccept` | string (date-time) | No | Last moment to accept the contract. |
| `expiration` | string (date-time) | Yes | *Deprecated* — use `deadlineToAccept`. |

#### ContractTerms

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `deadline` | string (date-time) | Yes | Delivery deadline. |
| `payment` | ContractPayment | Yes | Upfront and fulfillment credits. |
| `deliver` | ContractDeliverGood[] | No | List of goods to deliver. |

#### ContractPayment

| Field | Type | Description |
|-------|------|-------------|
| `onAccepted` | integer | Credits paid immediately when you accept. |
| `onFulfilled` | integer | Credits paid when all terms are met. |

#### ContractDeliverGood

| Field | Type | Description |
|-------|------|-------------|
| `tradeSymbol` | string | The good to deliver (see TradeSymbol enum). |
| `destinationSymbol` | string | Waypoint where goods must be delivered. |
| `unitsRequired` | integer | Total units required. |
| `unitsFulfilled` | integer | Units already delivered. |

### Faction

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | FactionSymbol | Yes | Unique faction identifier. |
| `name` | string | Yes | Display name. |
| `description` | string | Yes | Lore description. |
| `headquarters` | string | No | Waypoint of faction HQ. |
| `traits` | FactionTrait[] | Yes | List of faction traits. |
| `isRecruiting` | boolean | Yes | Whether new agents can join. |

#### FactionTrait

| Field | Type | Description |
|-------|------|-------------|
| `symbol` | FactionTraitSymbol | Trait identifier. |
| `name` | string | Trait display name. |
| `description` | string | Trait description. |

#### FactionSymbol Enum

`COSMIC`, `VOID`, `GALACTIC`, `QUANTUM`, `DOMINION`, `ASTRO`, `CORSAIRS`, `OBSIDIAN`, `AEGIS`, `UNITED`, `SOLITARY`, `COBALT`, `OMEGA`, `ECHO`, `LORDS`, `CULT`, `ANCIENTS`, `SHADOW`, `ETHEREAL`

#### FactionTraitSymbol Enum

`BUREAUCRATIC`, `SECRETIVE`, `CAPITALISTIC`, `INDUSTRIOUS`, `PEACEFUL`, `DISTRUSTFUL`, `WELCOMING`, `SMUGGLERS`, `SCAVENGERS`, `REBELLIOUS`, `EXILES`, `PIRATES`, `RAIDERS`, `CLAN`, `GUILD`, `DOMINION`, `FRINGE`, `FORSAKEN`, `ISOLATED`, `LOCALIZED`, `ESTABLISHED`, `NOTABLE`, `DOMINANT`, `INESCAPABLE`, `INNOVATIVE`, `BOLD`, `VISIONARY`, `CURIOUS`, `DARING`, `EXPLORATORY`, `RESOURCEFUL`, `FLEXIBLE`, `COOPERATIVE`, `UNITED`, `STRATEGIC`, `INTELLIGENT`, `RESEARCH_FOCUSED`, `COLLABORATIVE`, `PROGRESSIVE`, `MILITARISTIC`, `TECHNOLOGICALLY_ADVANCED`, `AGGRESSIVE`, `IMPERIALISTIC`, `TREASURE_HUNTERS`, `DEXTEROUS`, `UNPREDICTABLE`, `BRUTAL`, `FLEETING`, `ADAPTABLE`, `SELF_SUFFICIENT`, `DEFENSIVE`, `PROUD`, `DIVERSE`, `INDEPENDENT`, `SELF_INTERESTED`, `FRAGMENTED`, `COMMERCIAL`, `FREE_MARKETS`, `ENTREPRENEURIAL`

### Waypoint

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Unique waypoint identifier (e.g. `X1-OE-PM`). |
| `type` | WaypointType | Yes | Type of location. |
| `systemSymbol` | string | Yes | Parent system symbol. |
| `x` | integer | Yes | Relative X position within the system. |
| `y` | integer | Yes | Relative Y position within the system. |
| `orbitals` | WaypointOrbital[] | Yes | Waypoints that orbit this one. Each has a `symbol` string. |
| `orbits` | string | No | Symbol of parent waypoint, if this orbits another. |
| `faction` | WaypointFaction | No | Faction controlling this waypoint. |
| `traits` | WaypointTrait[] | Yes | List of traits. |
| `modifiers` | WaypointModifier[] | No | Active environmental modifiers. |
| `chart` | Chart | No | Charting information if charted. |
| `isUnderConstruction` | boolean | Yes | Whether the waypoint is under construction. |

#### WaypointType Enum

`PLANET`, `GAS_GIANT`, `MOON`, `ORBITAL_STATION`, `JUMP_GATE`, `ASTEROID_FIELD`, `ASTEROID`, `ENGINEERED_ASTEROID`, `ASTEROID_BASE`, `NEBULA`, `DEBRIS_FIELD`, `GRAVITY_WELL`, `ARTIFICIAL_GRAVITY_WELL`, `FUEL_STATION`

#### WaypointTrait

| Field | Type | Description |
|-------|------|-------------|
| `symbol` | WaypointTraitSymbol | Trait identifier. |
| `name` | string | Display name. |
| `description` | string | Description. |

#### WaypointTraitSymbol Enum

`UNCHARTED`, `UNDER_CONSTRUCTION`, `MARKETPLACE`, `SHIPYARD`, `OUTPOST`, `SCATTERED_SETTLEMENTS`, `SPRAWLING_CITIES`, `MEGA_STRUCTURES`, `PIRATE_BASE`, `OVERCROWDED`, `HIGH_TECH`, `CORRUPT`, `BUREAUCRATIC`, `TRADING_HUB`, `INDUSTRIAL`, `BLACK_MARKET`, `RESEARCH_FACILITY`, `MILITARY_BASE`, `SURVEILLANCE_OUTPOST`, `EXPLORATION_OUTPOST`, `MINERAL_DEPOSITS`, `COMMON_METAL_DEPOSITS`, `PRECIOUS_METAL_DEPOSITS`, `RARE_METAL_DEPOSITS`, `METHANE_POOLS`, `ICE_CRYSTALS`, `EXPLOSIVE_GASES`, `STRONG_MAGNETOSPHERE`, `VIBRANT_AURORAS`, `SALT_FLATS`, `CANYONS`, `PERPETUAL_DAYLIGHT`, `PERPETUAL_OVERCAST`, `DRY_SEABEDS`, `MAGMA_SEAS`, `SUPERVOLCANOES`, `ASH_CLOUDS`, `VAST_RUINS`, `MUTATED_FLORA`, `TERRAFORMED`, `EXTREME_TEMPERATURES`, `EXTREME_PRESSURE`, `DIVERSE_LIFE`, `SCARCE_LIFE`, `FOSSILS`, `WEAK_GRAVITY`, `STRONG_GRAVITY`, `CRUSHING_GRAVITY`, `TOXIC_ATMOSPHERE`, `CORROSIVE_ATMOSPHERE`, `BREATHABLE_ATMOSPHERE`, `THIN_ATMOSPHERE`, `JOVIAN`, `ROCKY`, `VOLCANIC`, `FROZEN`, `SWAMP`, `BARREN`, `TEMPERATE`, `JUNGLE`, `OCEAN`, `RADIOACTIVE`, `MICRO_GRAVITY_ANOMALIES`, `DEBRIS_CLUSTER`, `DEEP_CRATERS`, `SHALLOW_CRATERS`, `UNSTABLE_COMPOSITION`, `HOLLOWED_INTERIOR`, `STRIPPED`

#### WaypointModifier

| Field | Type | Description |
|-------|------|-------------|
| `symbol` | WaypointModifierSymbol | Modifier identifier. |
| `name` | string | Display name. |
| `description` | string | Description. |

#### WaypointModifierSymbol Enum

`STRIPPED`, `UNSTABLE`, `RADIATION_LEAK`, `CRITICAL_LIMIT`, `CIVIL_UNREST`

### Chart

| Field | Type | Description |
|-------|------|-------------|
| `waypointSymbol` | string | The charted waypoint. |
| `submittedBy` | string | Agent symbol who submitted the chart. |
| `submittedOn` | string (date-time) | When the chart was submitted. |

### System

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | System identifier (e.g. `X1-OE`). |
| `sectorSymbol` | string | Yes | Sector identifier. |
| `constellation` | string | No | Constellation name. |
| `name` | string | No | System name. |
| `type` | SystemType | Yes | Star type. |
| `x` | integer | Yes | X position in sector. |
| `y` | integer | Yes | Y position in sector. |
| `waypoints` | SystemWaypoint[] | Yes | Waypoints in this system (abbreviated). |
| `factions` | SystemFaction[] | Yes | Factions with presence in the system. |

#### SystemType Enum

`NEUTRON_STAR`, `RED_STAR`, `ORANGE_STAR`, `BLUE_STAR`, `YOUNG_STAR`, `WHITE_DWARF`, `BLACK_HOLE`, `HYPERGIANT`, `NEBULA`, `UNSTABLE`

#### SystemWaypoint

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Waypoint symbol. |
| `type` | WaypointType | Yes | Waypoint type. |
| `x` | integer | Yes | Relative X position. |
| `y` | integer | Yes | Relative Y position. |
| `orbitals` | WaypointOrbital[] | Yes | Orbiting waypoints. |
| `orbits` | string | No | Parent waypoint symbol if orbiting. |

### Ship

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Unique ship ID, format: `[AGENT_SYMBOL]-[HEX_ID]` |
| `registration` | ShipRegistration | Yes | Public registration info. |
| `nav` | ShipNav | Yes | Current navigation state. |
| `crew` | ShipCrew | Yes | Crew details. |
| `frame` | ShipFrame | Yes | Frame component. |
| `reactor` | ShipReactor | Yes | Reactor component. |
| `engine` | ShipEngine | Yes | Engine component. |
| `cooldown` | Cooldown | Yes | Current reactor cooldown. |
| `modules` | ShipModule[] | Yes | Installed modules. |
| `mounts` | ShipMount[] | Yes | Installed mounts. |
| `cargo` | ShipCargo | Yes | Cargo hold details. |
| `fuel` | ShipFuel | Yes | Fuel tank details. |

#### ShipRegistration

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Registered ship name. |
| `factionSymbol` | string | Faction the ship is registered with. |
| `role` | ShipRole | Operational role. |

#### ShipRole Enum

`FABRICATOR`, `HARVESTER`, `HAULER`, `INTERCEPTOR`, `EXCAVATOR`, `TRANSPORT`, `REPAIR`, `SURVEYOR`, `COMMAND`, `CARRIER`, `PATROL`, `SATELLITE`, `EXPLORER`, `REFINERY`

#### ShipNav

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `systemSymbol` | string | Yes | Current system. |
| `waypointSymbol` | string | Yes | Current waypoint. |
| `route` | ShipNavRoute | Yes | Route details. |
| `status` | ShipNavStatus | Yes | Current status. |
| `flightMode` | ShipNavFlightMode | Yes | Current flight mode. |

#### ShipNavStatus Enum

| Value | Description |
|-------|-------------|
| `IN_TRANSIT` | Ship is currently traveling. Cannot perform most actions. |
| `IN_ORBIT` | Ship is in orbit. Can navigate, jump, warp, scan, survey, extract, siphon, chart. |
| `DOCKED` | Ship is docked at a waypoint. Can trade, refuel, purchase/sell cargo, negotiate contracts. |

#### ShipNavFlightMode Enum

| Value | Description |
|-------|-------------|
| `DRIFT` | Minimal fuel use, slowest speed. Useful when fuel is scarce. |
| `STEALTH` | Reduced detection, moderate speed and fuel use. |
| `CRUISE` | Balanced speed and fuel consumption. Default mode. |
| `BURN` | Maximum speed, highest fuel consumption. |

#### ShipNavRoute

| Field | Type | Description |
|-------|------|-------------|
| `destination` | ShipNavRouteWaypoint | Destination waypoint details. |
| `origin` | ShipNavRouteWaypoint | Origin waypoint details. |
| `departureTime` | string (date-time) | When the ship departed. |
| `arrival` | string (date-time) | Actual or expected arrival time. |

#### ShipNavRouteWaypoint

| Field | Type | Description |
|-------|------|-------------|
| `symbol` | string | Waypoint symbol. |
| `type` | WaypointType | Waypoint type. |
| `systemSymbol` | string | Parent system symbol. |
| `x` | integer | X coordinate. |
| `y` | integer | Y coordinate. |

#### ShipCrew

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `current` | integer | Yes | Current crew count. |
| `required` | integer | Yes | Minimum crew to operate. |
| `capacity` | integer | Yes | Maximum crew capacity. |
| `rotation` | string enum | Yes | `STRICT` (better performance) or `RELAXED` (better morale). Default: `STRICT` |
| `morale` | integer (0–100) | Yes | Crew morale. Low morale increases accident risk. |
| `wages` | integer | Yes | Credits per crew member per hour, paid when docking at civilized waypoints. |

#### ShipFrame

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | ShipFrameSymbol | Yes | Frame type. |
| `name` | string | Yes | Display name. |
| `description` | string | Yes | Description. |
| `condition` | number (0–1) | Yes | Repairable condition. 0 = needs repair, 1 = perfect. |
| `integrity` | number (0–1) | Yes | Permanent integrity. Non-repairable, degrades over time. |
| `moduleSlots` | integer | Yes | Number of module installation slots. |
| `mountingPoints` | integer | Yes | Number of mount installation points. |
| `fuelCapacity` | integer | Yes | Maximum fuel storage. |
| `requirements` | ShipRequirements | Yes | Power, crew, and slot requirements. |
| `quality` | number (integer) | Yes | Component quality. Affects scrapping yield and repair costs. |

#### ShipFrameSymbol Enum

`FRAME_PROBE`, `FRAME_DRONE`, `FRAME_INTERCEPTOR`, `FRAME_RACER`, `FRAME_FIGHTER`, `FRAME_FRIGATE`, `FRAME_SHUTTLE`, `FRAME_EXPLORER`, `FRAME_MINER`, `FRAME_LIGHT_FREIGHTER`, `FRAME_HEAVY_FREIGHTER`, `FRAME_TRANSPORT`, `FRAME_DESTROYER`, `FRAME_CRUISER`, `FRAME_CARRIER`, `FRAME_BULK_FREIGHTER`

#### ShipReactor

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | ShipReactorSymbol | Yes | Reactor type. |
| `name` | string | Yes | Display name. |
| `description` | string | Yes | Description. |
| `condition` | number (0–1) | Yes | Repairable condition. |
| `integrity` | number (0–1) | Yes | Permanent integrity. |
| `powerOutput` | integer (min: 1) | Yes | Power units provided. Lower output increases cooldown durations. |
| `requirements` | ShipRequirements | Yes | Installation requirements. |
| `quality` | number | Yes | Component quality. |

#### ShipReactorSymbol Enum

`REACTOR_SOLAR_I`, `REACTOR_FUSION_I`, `REACTOR_FISSION_I`, `REACTOR_CHEMICAL_I`, `REACTOR_ANTIMATTER_I`

#### ShipEngine

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | ShipEngineSymbol | Yes | Engine type. |
| `name` | string | Yes | Display name. |
| `description` | string | Yes | Description. |
| `condition` | number (0–1) | Yes | Repairable condition. |
| `integrity` | number (0–1) | Yes | Permanent integrity. |
| `speed` | integer (min: 1) | Yes | Travel speed. Higher values reduce travel time. |
| `requirements` | ShipRequirements | Yes | Installation requirements. |
| `quality` | number | Yes | Component quality. |

#### ShipEngineSymbol Enum

`ENGINE_IMPULSE_DRIVE_I`, `ENGINE_ION_DRIVE_I`, `ENGINE_ION_DRIVE_II`, `ENGINE_HYPER_DRIVE_I`

#### ShipModule

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | ShipModuleSymbol | Yes | Module type. |
| `name` | string | Yes | Display name. |
| `description` | string | Yes | Description. |
| `capacity` | integer | No | Bonus capacity (cargo holds, quarters). |
| `range` | integer | No | Range bonus (sensor modules). |
| `requirements` | ShipRequirements | Yes | Power, crew, slots required. |

#### ShipModuleSymbol Enum

`MODULE_MINERAL_PROCESSOR_I`, `MODULE_GAS_PROCESSOR_I`, `MODULE_CARGO_HOLD_I`, `MODULE_CARGO_HOLD_II`, `MODULE_CARGO_HOLD_III`, `MODULE_CREW_QUARTERS_I`, `MODULE_ENVOY_QUARTERS_I`, `MODULE_PASSENGER_CABIN_I`, `MODULE_MICRO_REFINERY_I`, `MODULE_SCIENCE_LAB_I`, `MODULE_JUMP_DRIVE_I`, `MODULE_JUMP_DRIVE_II`, `MODULE_JUMP_DRIVE_III`, `MODULE_WARP_DRIVE_I`, `MODULE_WARP_DRIVE_II`, `MODULE_WARP_DRIVE_III`, `MODULE_SHIELD_GENERATOR_I`, `MODULE_SHIELD_GENERATOR_II`, `MODULE_ORE_REFINERY_I`, `MODULE_FUEL_REFINERY_I`

#### ShipMount

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | ShipMountSymbol | Yes | Mount type. |
| `name` | string | Yes | Display name. |
| `description` | string | No | Description. |
| `strength` | integer | No | Power of this mount (for mining lasers, etc.). |
| `deposits` | string[] | No | Resource types this mount can extract. |
| `requirements` | ShipRequirements | Yes | Power, crew, slots required. |

#### ShipMountSymbol Enum

`MOUNT_GAS_SIPHON_I`, `MOUNT_GAS_SIPHON_II`, `MOUNT_GAS_SIPHON_III`, `MOUNT_SURVEYOR_I`, `MOUNT_SURVEYOR_II`, `MOUNT_SURVEYOR_III`, `MOUNT_SENSOR_ARRAY_I`, `MOUNT_SENSOR_ARRAY_II`, `MOUNT_SENSOR_ARRAY_III`, `MOUNT_MINING_LASER_I`, `MOUNT_MINING_LASER_II`, `MOUNT_MINING_LASER_III`, `MOUNT_LASER_CANNON_I`, `MOUNT_MISSILE_LAUNCHER_I`, `MOUNT_TURRET_I`

#### ShipRequirements

| Field | Type | Description |
|-------|------|-------------|
| `power` | integer | Power required from reactor. |
| `crew` | integer | Crew members required. |
| `slots` | integer | Module slots consumed. |

#### ShipCargo

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `capacity` | integer (min: 0) | Yes | Maximum cargo units. |
| `units` | integer (min: 0) | Yes | Currently stored units. |
| `inventory` | ShipCargoItem[] | Yes | Items in hold. |

#### ShipCargoItem

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | TradeSymbol | Yes | Trade good identifier. |
| `name` | string | Yes | Item name. |
| `description` | string | Yes | Item description. |
| `units` | integer (min: 1) | Yes | Units held. |

#### ShipFuel

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `current` | integer (min: 0) | Yes | Current fuel level. |
| `capacity` | integer (min: 0) | Yes | Maximum fuel capacity. |
| `consumed` | object | No | Fuel consumed in last action. Contains `amount` (integer) and `timestamp` (date-time). |

#### Cooldown

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship on cooldown. |
| `totalSeconds` | integer (min: 0) | Yes | Total cooldown duration. |
| `remainingSeconds` | integer (min: 0) | Yes | Seconds remaining. |
| `expiration` | string (date-time) | No | ISO 8601 expiry time. |

### Market

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Waypoint symbol where market is located. |
| `exports` | TradeGood[] | Yes | Goods produced/sold here. |
| `imports` | TradeGood[] | Yes | Goods purchased/consumed here. |
| `exchange` | TradeGood[] | Yes | Goods traded between agents at flat rates. |
| `transactions` | MarketTransaction[] | No | Recent transactions. **Only visible when a ship is present.** |
| `tradeGoods` | MarketTradeGood[] | No | Live price and supply data. **Only visible when a ship is present.** |

#### TradeGood

| Field | Type | Description |
|-------|------|-------------|
| `symbol` | TradeSymbol | Good identifier. |
| `name` | string | Display name. |
| `description` | string | Description. |

#### MarketTradeGood

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | TradeSymbol | Yes | Good identifier. |
| `type` | string enum | Yes | `EXPORT`, `IMPORT`, or `EXCHANGE` |
| `tradeVolume` | integer (min: 1) | Yes | Max units per transaction. Lower volume = more price volatility. |
| `supply` | SupplyLevel | Yes | Current supply level. |
| `activity` | ActivityLevel | No | Production/consumption activity level. |
| `purchasePrice` | integer (min: 0) | Yes | Price to buy from market. |
| `sellPrice` | integer (min: 0) | Yes | Price market pays when you sell. |

#### SupplyLevel Enum

`SCARCE`, `LIMITED`, `MODERATE`, `HIGH`, `ABUNDANT`

#### ActivityLevel Enum

| Value | Description |
|-------|-------------|
| `WEAK` | Very low production or consumption. May indicate surplus or low demand. |
| `GROWING` | Increasing activity. Developing market. |
| `STRONG` | High production or consumption. Healthy, active market. |
| `RESTRICTED` | Bottleneck in production or consumption. |

#### MarketTransaction

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `waypointSymbol` | string | Yes | Where the transaction occurred. |
| `shipSymbol` | string | Yes | Ship that made the transaction. |
| `tradeSymbol` | string | Yes | Good traded. |
| `type` | string enum | Yes | `PURCHASE` or `SELL` |
| `units` | integer (min: 0) | Yes | Quantity. |
| `pricePerUnit` | integer (min: 0) | Yes | Per-unit price. |
| `totalPrice` | integer (min: 0) | Yes | Total cost. |
| `timestamp` | string (date-time) | Yes | When it occurred. |

### Shipyard

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Waypoint symbol where shipyard is located. |
| `shipTypes` | object[] | Yes | Available ship types. Each has a `type` (ShipType) field. |
| `transactions` | ShipyardTransaction[] | No | Recent purchase transactions. |
| `ships` | ShipyardShip[] | No | Ships currently for sale with full specs. |
| `modificationsFee` | integer | Yes | Flat fee per mount, per slot for module installs/removals. |

#### ShipType Enum

`SHIP_PROBE`, `SHIP_MINING_DRONE`, `SHIP_SIPHON_DRONE`, `SHIP_INTERCEPTOR`, `SHIP_LIGHT_HAULER`, `SHIP_COMMAND_FRIGATE`, `SHIP_EXPLORER`, `SHIP_HEAVY_FREIGHTER`, `SHIP_LIGHT_SHUTTLE`, `SHIP_ORE_HOUND`, `SHIP_REFINING_FREIGHTER`, `SHIP_SURVEYOR`, `SHIP_BULK_FREIGHTER`

#### ShipyardTransaction

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `waypointSymbol` | string | Yes | Shipyard location. |
| `shipType` | string | Yes | Type of ship purchased (e.g. `SHIP_MINING_DRONE`). |
| `shipSymbol` | string | Yes | *Deprecated* — not the purchased ship's symbol. Use `shipType`. |
| `price` | integer (min: 0) | Yes | Purchase price. |
| `agentSymbol` | string | Yes | Buying agent. |
| `timestamp` | string (date-time) | Yes | Transaction time. |

#### ShipyardShip

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | ShipType | Yes | Ship type. |
| `name` | string | Yes | Ship name. |
| `description` | string | Yes | Description. |
| `supply` | SupplyLevel | Yes | Availability. |
| `activity` | ActivityLevel | No | Market activity. |
| `purchasePrice` | integer | Yes | Cost in credits. |
| `frame` | ShipFrame | Yes | Frame specs. |
| `reactor` | ShipReactor | Yes | Reactor specs. |
| `engine` | ShipEngine | Yes | Engine specs. |
| `modules` | ShipModule[] | Yes | Installed modules. |
| `mounts` | ShipMount[] | Yes | Installed mounts. |
| `crew` | object | Yes | `{ required: integer, capacity: integer }` |

### TradeSymbol Enum (All Tradeable Goods)

**Raw Resources:** `PRECIOUS_STONES`, `QUARTZ_SAND`, `SILICON_CRYSTALS`, `AMMONIA_ICE`, `LIQUID_HYDROGEN`, `LIQUID_NITROGEN`, `ICE_WATER`, `EXOTIC_MATTER`, `IRON_ORE`, `COPPER_ORE`, `ALUMINUM_ORE`, `SILVER_ORE`, `GOLD_ORE`, `PLATINUM_ORE`, `URANITE_ORE`, `MERITIUM_ORE`, `HYDROCARBON`

**Processed Metals:** `IRON`, `COPPER`, `ALUMINUM`, `SILVER`, `GOLD`, `PLATINUM`, `URANITE`, `MERITIUM`, `DIAMONDS`

**Manufactured Goods:** `ADVANCED_CIRCUITRY`, `GRAVITON_EMITTERS`, `ANTIMATTER`, `FAB_MATS`, `FERTILIZERS`, `FABRICS`, `FOOD`, `JEWELRY`, `MACHINERY`, `FIREARMS`, `ASSAULT_RIFLES`, `MILITARY_EQUIPMENT`, `EXPLOSIVES`, `LAB_INSTRUMENTS`, `AMMUNITION`, `ELECTRONICS`, `SHIP_PLATING`, `SHIP_PARTS`, `EQUIPMENT`, `FUEL`, `MEDICINE`, `DRUGS`, `CLOTHING`, `MICROPROCESSORS`, `PLASTICS`, `POLYNUCLEOTIDES`, `BIOCOMPOSITES`, `QUANTUM_STABILIZERS`, `NANOBOTS`, `AI_MAINFRAMES`, `QUANTUM_DRIVES`, `ROBOTIC_DRONES`, `CYBER_IMPLANTS`, `GENE_THERAPEUTICS`, `NEURAL_CHIPS`, `MOOD_REGULATORS`, `VIRAL_AGENTS`, `MICRO_FUSION_GENERATORS`, `SUPERGRAINS`, `LASER_RIFLES`, `HOLOGRAPHICS`

**Explorables/Collectibles:** `SHIP_SALVAGE`, `RELIC_TECH`, `NOVEL_LIFEFORMS`, `BOTANICAL_SPECIMENS`, `CULTURAL_ARTIFACTS`

**Ship Components (for scrapping/repair):** `FRAME_PROBE` … `FRAME_BULK_FREIGHTER`, `REACTOR_SOLAR_I` … `REACTOR_ANTIMATTER_I`, `ENGINE_IMPULSE_DRIVE_I` … `ENGINE_HYPER_DRIVE_I`, `MODULE_MINERAL_PROCESSOR_I` … `MODULE_FUEL_REFINERY_I`, `MOUNT_GAS_SIPHON_I` … `MOUNT_TURRET_I`

**Ship Types (as trade goods):** `SHIP_PROBE`, `SHIP_MINING_DRONE`, `SHIP_SIPHON_DRONE`, `SHIP_INTERCEPTOR`, `SHIP_LIGHT_HAULER`, `SHIP_COMMAND_FRIGATE`, `SHIP_EXPLORER`, `SHIP_HEAVY_FREIGHTER`, `SHIP_LIGHT_SHUTTLE`, `SHIP_ORE_HOUND`, `SHIP_REFINING_FREIGHTER`, `SHIP_SURVEYOR`, `SHIP_BULK_FREIGHTER`

### JumpGate

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Waypoint symbol of the gate. |
| `connections` | string[] | Yes | Symbols of all connected gate waypoints. |

### Construction

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Waypoint under construction. |
| `materials` | ConstructionMaterial[] | Yes | Required materials. |
| `isComplete` | boolean | Yes | Whether construction is finished. |

#### ConstructionMaterial

| Field | Type | Description |
|-------|------|-------------|
| `tradeSymbol` | TradeSymbol | Material type. |
| `required` | integer | Total units needed. |
| `fulfilled` | integer | Units already supplied. |

### Survey

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `signature` | string | Yes | Unique signature verifying this survey for extractions. |
| `symbol` | string | Yes | Waypoint this survey covers. |
| `deposits` | SurveyDeposit[] | Yes | Deposit types found. |
| `expiration` | string (date-time) | Yes | When this survey expires and is no longer usable. |
| `size` | string enum | Yes | `SMALL`, `MODERATE`, or `LARGE`. Indicates extraction capacity. |

#### SurveyDeposit

| Field | Type | Description |
|-------|------|-------------|
| `symbol` | string | Trade symbol of the deposit. Multiple instances of the same symbol = higher yield chance. |

### ShipConditionEvent

Events returned alongside extraction, siphon, navigation, and other actions.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string enum | Yes | Event type (see list below). |
| `component` | string enum | Yes | Affected component: `FRAME`, `REACTOR`, or `ENGINE` |
| `name` | string | Yes | Event name. |
| `description` | string | Yes | Description. |

#### ShipConditionEvent Symbol Enum

`REACTOR_OVERLOAD`, `ENERGY_SPIKE_FROM_MINERAL`, `SOLAR_FLARE_INTERFERENCE`, `COOLANT_LEAK`, `POWER_DISTRIBUTION_FLUCTUATION`, `MAGNETIC_FIELD_DISRUPTION`, `HULL_MICROMETEORITE_STRIKES`, `STRUCTURAL_STRESS_FRACTURES`, `CORROSIVE_MINERAL_CONTAMINATION`, `THERMAL_EXPANSION_MISMATCH`, `VIBRATION_DAMAGE_FROM_DRILLING`, `ELECTROMAGNETIC_FIELD_INTERFERENCE`, `IMPACT_WITH_EXTRACTED_DEBRIS`, `FUEL_EFFICIENCY_DEGRADATION`, `COOLANT_SYSTEM_AGEING`, `DUST_MICROABRASIONS`, `THRUSTER_NOZZLE_WEAR`, `EXHAUST_PORT_CLOGGING`, `BEARING_LUBRICATION_FADE`, `SENSOR_CALIBRATION_DRIFT`, `HULL_MICROMETEORITE_DAMAGE`, `SPACE_DEBRIS_COLLISION`, `THERMAL_STRESS`, `VIBRATION_OVERLOAD`, `PRESSURE_DIFFERENTIAL_STRESS`, `ELECTROMAGNETIC_SURGE_EFFECTS`, `ATMOSPHERIC_ENTRY_HEAT`

### ScannedSystem

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | System symbol. |
| `sectorSymbol` | string | Yes | Sector symbol. |
| `type` | SystemType | Yes | Star type. |
| `x` | integer | Yes | Universe X coordinate. |
| `y` | integer | Yes | Universe Y coordinate. |
| `distance` | integer | Yes | Distance from scanning ship. |

### ScannedWaypoint

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Waypoint symbol. |
| `type` | WaypointType | Yes | Waypoint type. |
| `systemSymbol` | string | Yes | Parent system. |
| `x` | integer | Yes | X coordinate. |
| `y` | integer | Yes | Y coordinate. |
| `orbitals` | WaypointOrbital[] | Yes | Orbiting waypoints. |
| `faction` | WaypointFaction | No | Controlling faction. |
| `traits` | WaypointTrait[] | Yes | Waypoint traits. |
| `chart` | Chart | No | Chart data if available. |

### ScannedShip

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `symbol` | string | Yes | Ship symbol. |
| `registration` | ShipRegistration | Yes | Public registration. |
| `nav` | ShipNav | Yes | Navigation state. |
| `frame` | object | No | `{ symbol: string }` — frame type. |
| `reactor` | object | No | `{ symbol: string }` — reactor type. |
| `engine` | object | Yes | `{ symbol: string }` — engine type. |
| `mounts` | object[] | No | Array of `{ symbol: string }` — mount types. |

---

## Global

### GET /
#### Get Status

Returns the current status of the game server including announcements, server stats, reset schedule, and leaderboards.

**Auth:** Not required

**Path Parameters:** None

**Query Parameters:** None

**Request Body:** None

**Response:**

```json
{
  "data": {
    "status": "SpaceTraders is currently online and available to play",
    "version": "v2.3.0",
    "resetDate": "2025-01-01",
    "description": "SpaceTraders is a headless API and fleet-management game...",
    "stats": {
      "accounts": 3154,
      "agents": 5200,
      "ships": 33908,
      "systems": 7029,
      "waypoints": 199416
    },
    "leaderboards": {
      "mostCredits": [
        { "agentSymbol": "IYR", "credits": 3200000000 }
      ],
      "mostSubmittedCharts": [
        { "agentSymbol": "CHAMLIS", "chartCount": 9552 }
      ]
    },
    "serverResets": {
      "next": "2025-01-07T00:00:00.000Z",
      "frequency": "weekly"
    },
    "announcements": [
      { "title": "Server Reset", "body": "..." }
    ],
    "links": [
      { "name": "Discord", "url": "https://discord.gg/jh6zurdWk5" }
    ]
  }
}
```

**Notes:** Use this endpoint to check if the server is online before beginning a session. The `resetDate` tells you when the current universe was created; after a reset, all agents and ships are wiped and you must re-register.

---

### POST /register
#### Register New Agent

Creates a new agent, assigns a starting contract, starting faction ships, and returns your bearer token.

**Auth:** AccountToken required (optional — omitting it creates an unlinked agent)

**Path Parameters:** None

**Query Parameters:** None

**Request Body:**

```json
{
  "symbol": "BADGER",        // string, required, 3–14 chars — your agent callsign
  "faction": "COSMIC",       // string (FactionSymbol), required — starting faction
  "email": "me@example.com"  // string, optional — links to your account
}
```

**Response (201):**

```json
{
  "data": {
    "agent": { /* Agent object */ },
    "contract": { /* Contract object — your first delivery contract */ },
    "faction": { /* Faction object */ },
    "ships": [ /* Array of Ship objects — your starting ships */ ],
    "token": "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9..."
  }
}
```

**Notes:**
- **Save the `token` immediately.** There is no way to recover it if lost.
- You start with one COMMAND_FRIGATE and one PROBE ship, a small amount of credits, and one procurement contract.
- Only factions with `isRecruiting: true` can be selected as starting factions.
- If you already have an agent from a previous reset, re-registering with the same symbol requires you to use a new callsign or wait for the next server reset.
- Valid starting factions include: `COSMIC`, `VOID`, `GALACTIC`, `QUANTUM`, `DOMINION`, `ASTRO`, `CORSAIRS`, `OBSIDIAN`, `AEGIS`, `UNITED`.

---

## Agents

### GET /my/agent
#### Get Agent

Fetch your own agent's details, including your private `accountId`.

**Auth:** AgentToken required

**Path Parameters:** None

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "accountId": "cls7y5i2v0000s1y20yqfadk7",
    "symbol": "BADGER",
    "headquarters": "X1-OE-PM",
    "credits": 150000,
    "startingFaction": "COSMIC",
    "shipCount": 3
  }
}
```

**Notes:** This is the only endpoint that returns `accountId`. Use `shipCount` to track fleet size without listing all ships.

---

### GET /agents
#### List Agents

Fetch a paginated list of all public agent profiles in the game.

**Auth:** Not required

**Path Parameters:** None

**Query Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `page` | integer | No | 1 | Page number (min: 1) |
| `limit` | integer | No | 10 | Results per page (min: 1, max: 20) |

**Request Body:** None

**Response (200):**

```json
{
  "data": [ /* Array of Agent objects (no accountId) */ ],
  "meta": { "total": 5200, "page": 1, "limit": 10 }
}
```

**Notes:** Returns public data only — `accountId` is never included. Useful for leaderboard-style comparisons or finding other agents.

---

### GET /agents/{agentSymbol}
#### Get Public Agent

Fetch public details of a specific agent by their callsign.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `agentSymbol` | string | Yes | The agent's callsign (e.g. `BADGER`) |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "symbol": "BADGER",
    "headquarters": "X1-OE-PM",
    "credits": 150000,
    "startingFaction": "COSMIC",
    "shipCount": 3
  }
}
```

**Notes:** No `accountId` in the response — that is private. Use this to look up competitors or teammates.

---

## Contracts

### GET /my/contracts
#### List Contracts

Return a paginated list of all contracts offered to or accepted by your agent.

**Auth:** AgentToken required

**Path Parameters:** None

**Query Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `page` | integer | No | 1 | Page number (min: 1) |
| `limit` | integer | No | 10 | Results per page (min: 1, max: 20) |

**Request Body:** None

**Response (200):**

```json
{
  "data": [
    {
      "id": "clm0e2oeu0000s1yfj6qdq4x0",
      "factionSymbol": "COSMIC",
      "type": "PROCUREMENT",
      "terms": {
        "deadline": "2025-02-01T00:00:00.000Z",
        "payment": {
          "onAccepted": 20000,
          "onFulfilled": 80000
        },
        "deliver": [
          {
            "tradeSymbol": "IRON_ORE",
            "destinationSymbol": "X1-OE-PM",
            "unitsRequired": 60,
            "unitsFulfilled": 0
          }
        ]
      },
      "accepted": false,
      "fulfilled": false,
      "deadlineToAccept": "2025-01-15T00:00:00.000Z"
    }
  ],
  "meta": { "total": 1, "page": 1, "limit": 10 }
}
```

**Notes:** New contracts can be generated by negotiating with faction representatives (see `POST /my/ships/{shipSymbol}/negotiate/contract`). Unaccepted contracts expire at `deadlineToAccept`.

---

### GET /my/contracts/{contractId}
#### Get Contract

Get details of a specific contract by ID.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `contractId` | string | Yes | The contract's unique ID |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": { /* Contract object */ }
}
```

---

### POST /my/contracts/{contractId}/accept
#### Accept Contract

Accept a contract that has been offered to you. You receive the `onAccepted` payment immediately.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `contractId` | string | Yes | Contract to accept |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "agent": { /* Updated Agent (reflects new credit balance) */ },
    "contract": { /* Contract with accepted: true */ }
  }
}
```

**Notes:**
- You must accept before `deadlineToAccept` or the contract becomes unavailable.
- Accepting pays `terms.payment.onAccepted` credits immediately.
- You do not need to be docked anywhere to accept a contract.
- Failing to fulfill a contract by its `terms.deadline` does not currently penalize you, but you will not receive the fulfillment payment.

---

### POST /my/contracts/{contractId}/deliver
#### Deliver Cargo to Contract

Deliver goods from your ship's cargo hold to the contract destination. The ship must be docked at the destination waypoint.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `contractId` | string | Yes | Contract to deliver to |

**Query Parameters:** None

**Request Body:**

```json
{
  "shipSymbol": "BADGER-1",    // string, required — ship at the delivery location
  "tradeSymbol": "IRON_ORE",  // string, required — good to deliver
  "units": 30                  // integer, required — units to deliver
}
```

**Response (200):**

```json
{
  "data": {
    "contract": { /* Updated Contract (unitsFulfilled incremented) */ },
    "cargo": { /* Updated ShipCargo */ }
  }
}
```

**Notes:**
- Ship must be **docked** at the `destinationSymbol` listed in the contract's `deliver` terms.
- You can deliver in multiple trips — `unitsFulfilled` accumulates.
- Delivering more than `unitsRequired` is allowed but does not provide extra payment.
- After all delivery terms are met, you still need to call `/fulfill` to claim the reward.

---

### POST /my/contracts/{contractId}/fulfill
#### Fulfill Contract

Mark a contract as fulfilled and collect the `onFulfilled` payment. All delivery terms must be met first.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `contractId` | string | Yes | Contract to fulfill |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "agent": { /* Updated Agent (credits increased by onFulfilled amount) */ },
    "contract": { /* Contract with fulfilled: true */ }
  }
}
```

**Notes:**
- All `unitsFulfilled` values must equal `unitsRequired` for all deliver goods before this succeeds.
- You can fulfill from anywhere — no ship location requirement.
- Credits from `onFulfilled` are added to your agent balance.

---

## Factions

### GET /factions
#### List Factions

Return a paginated list of all factions in the game universe.

**Auth:** Not required

**Path Parameters:** None

**Query Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `page` | integer | No | 1 | Page number (min: 1) |
| `limit` | integer | No | 10 | Results per page (min: 1, max: 20) |

**Request Body:** None

**Response (200):**

```json
{
  "data": [
    {
      "symbol": "COSMIC",
      "name": "Cosmic Engineers",
      "description": "Pioneers of deep space construction...",
      "headquarters": "X1-OE-PM",
      "traits": [
        { "symbol": "INNOVATIVE", "name": "Innovative", "description": "..." }
      ],
      "isRecruiting": true
    }
  ],
  "meta": { "total": 19, "page": 1, "limit": 10 }
}
```

**Notes:** Factions with `isRecruiting: true` are valid choices for new agent registration. Faction `headquarters` is where you can negotiate new contracts.

---

### GET /factions/{factionSymbol}
#### Get Faction

Get details of a specific faction.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `factionSymbol` | string | Yes | Faction symbol (e.g. `COSMIC`) |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": { /* Faction object */ }
}
```

---

## Fleet

The fleet section contains the core gameplay loop. Ships can be in one of three states — `DOCKED`, `IN_ORBIT`, or `IN_TRANSIT` — and most actions require a specific state. Key rules:

- **Docked:** Trade (buy/sell), refuel, negotiate contracts, install/remove mounts, repair, scrap, transfer cargo.
- **In Orbit:** Navigate, warp, jump, survey, extract, siphon, chart, scan.
- **In Transit:** No actions until arrival.

Reactor-intensive actions (extract, siphon, scan, survey, jump, refine) trigger a **cooldown**. You cannot perform another cooldown-generating action until it expires.

---

### GET /my/ships
#### List Ships

Return a paginated list of all ships owned by your agent.

**Auth:** AgentToken required

**Path Parameters:** None

**Query Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `page` | integer | No | 1 | Page number (min: 1) |
| `limit` | integer | No | 10 | Results per page (min: 1, max: 20) |

**Request Body:** None

**Response (200):**

```json
{
  "data": [ /* Array of Ship objects */ ],
  "meta": { "total": 5, "page": 1, "limit": 10 }
}
```

**Notes:** For large fleets, paginate through all pages. Each Ship object contains the complete state including nav, cargo, fuel, crew, components, and cooldown.

---

### POST /my/ships
#### Purchase Ship

Purchase a ship from a shipyard. One of your existing ships must be docked at the target waypoint with a `SHIPYARD` trait.

**Auth:** AgentToken required

**Path Parameters:** None

**Query Parameters:** None

**Request Body:**

```json
{
  "shipType": "SHIP_MINING_DRONE",  // string (ShipType), required
  "waypointSymbol": "X1-OE-PM"     // string, required — must have SHIPYARD trait
}
```

**Response (201):**

```json
{
  "data": {
    "agent": { /* Updated Agent (credits deducted) */ },
    "ship": { /* New Ship object */ },
    "transaction": {
      "waypointSymbol": "X1-OE-PM",
      "shipType": "SHIP_MINING_DRONE",
      "shipSymbol": "SHIP_MINING_DRONE",
      "price": 50000,
      "agentSymbol": "BADGER",
      "timestamp": "2025-01-01T00:00:00.000Z"
    }
  }
}
```

**Notes:**
- One of your ships (not necessarily the one buying) must be docked at the shipyard waypoint.
- Check `GET /systems/{systemSymbol}/waypoints/{waypointSymbol}/shipyard` first to see available ships and prices.
- The new ship starts docked at the purchase waypoint.
- The `shipSymbol` field in the transaction is deprecated and misleading — use `shipType`.

---

### GET /my/ships/{shipSymbol}
#### Get Ship

Retrieve full details of a specific ship.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol (e.g. `BADGER-1`) |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": { /* Complete Ship object */ }
}
```

---

### GET /my/ships/{shipSymbol}/cargo
#### Get Ship Cargo

Retrieve only the cargo hold contents of a ship.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "capacity": 40,
    "units": 15,
    "inventory": [
      {
        "symbol": "IRON_ORE",
        "name": "Iron Ore",
        "description": "Raw iron ore...",
        "units": 15
      }
    ]
  }
}
```

**Notes:** More efficient than `GET /my/ships/{shipSymbol}` when you only need cargo info. Use this when looping to check cargo fill levels.

---

### POST /my/ships/{shipSymbol}/orbit
#### Orbit Ship

Move your ship into orbit at its current location.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "nav": { /* ShipNav object with status: "IN_ORBIT" */ }
  }
}
```

**Notes:**
- Ship must currently be `DOCKED`. Calling this when already `IN_ORBIT` is idempotent (returns 200 without error).
- No fuel consumed. Instantaneous.
- Required before navigating, jumping, warping, surveying, extracting, siphoning, or charting.

---

### POST /my/ships/{shipSymbol}/refine
#### Ship Refine

Refine raw materials into processed goods using an onboard Refinery module (`MODULE_ORE_REFINERY_I` or `MODULE_MICRO_REFINERY_I`). Approximately 100 units of raw ore are converted to 10 units of refined metal.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "produce": "IRON"  // string enum, required — output good to produce
}
```

Valid `produce` values: `IRON`, `COPPER`, `SILVER`, `GOLD`, `ALUMINUM`, `PLATINUM`, `URANITE`, `MERITIUM`, `FUEL`

**Response (201):**

```json
{
  "data": {
    "cargo": { /* Updated ShipCargo */ },
    "cooldown": { /* Cooldown object */ },
    "produced": [
      { "tradeSymbol": "IRON", "units": 10 }
    ],
    "consumed": [
      { "tradeSymbol": "IRON_ORE", "units": 100 }
    ]
  }
}
```

**Notes:**
- Requires `MODULE_ORE_REFINERY_I` or `MODULE_MICRO_REFINERY_I` installed.
- Triggers a reactor **cooldown**. Cannot refine again until cooldown expires.
- Ship can be docked or in orbit.
- Raw ore must already be in cargo. The refinery consumes ~10x input for 1x output.
- Lower reactor `powerOutput` = longer cooldown.

---

### POST /my/ships/{shipSymbol}/chart
#### Create Chart

Chart an uncharted waypoint at your ship's current location, making it visible and named on the map for all agents. Awards a one-time credit reward.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (201):**

```json
{
  "data": {
    "chart": {
      "waypointSymbol": "X1-ZZ-A1",
      "submittedBy": "BADGER",
      "submittedOn": "2025-01-01T12:00:00.000Z"
    },
    "waypoint": { /* Full Waypoint object, now with traits revealed */ },
    "agent": { /* Updated Agent (credit reward applied) */ }
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT` at the uncharted waypoint.
- Can only chart a waypoint once — subsequent attempts fail.
- Reveals the waypoint's traits, name, and faction to all players.
- Credit reward scales with distance from the starting system; remote discoveries pay more.
- Waypoints with `UNCHARTED` in their traits list are the targets.

---

### GET /my/ships/{shipSymbol}/cooldown
#### Get Ship Cooldown

Check the current reactor cooldown status of a ship.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200) — cooldown active:**

```json
{
  "data": {
    "shipSymbol": "BADGER-2",
    "totalSeconds": 70,
    "remainingSeconds": 45,
    "expiration": "2025-01-01T12:00:45.000Z"
  }
}
```

**Response (204) — no cooldown:** Empty body. Ship is ready to act.

**Notes:**
- Returns 204 (no content) when there is no active cooldown — check for this before attempting actions.
- Actions that trigger cooldown: `extract`, `extract/survey`, `siphon`, `survey`, `jump`, `scan/systems`, `scan/waypoints`, `scan/ships`, `refine`.
- Cooldown duration depends on the reactor's `powerOutput` — higher power = shorter cooldowns.

---

### POST /my/ships/{shipSymbol}/dock
#### Dock Ship

Dock your ship at its current location.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "nav": { /* ShipNav object with status: "DOCKED" */ }
  }
}
```

**Notes:**
- Ship must currently be `IN_ORBIT`. Calling this when already `DOCKED` is idempotent (returns 200).
- No fuel consumed. Instantaneous.
- Required before trading, refueling, purchasing cargo, negotiating contracts, installing/removing mounts, repairing, and scrapping.
- Crew wages are paid when docking at a waypoint with a civilization (e.g. `MARKETPLACE`, `SHIPYARD`, `SPRAWLING_CITIES`).

---

### POST /my/ships/{shipSymbol}/survey
#### Create Survey

Create one or more resource surveys at the ship's current waypoint. Surveys identify deposit types and their relative abundance for targeted extraction.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (201):**

```json
{
  "data": {
    "cooldown": { /* Cooldown object */ },
    "surveys": [
      {
        "signature": "S-X1-OE-A1-7392A",
        "symbol": "X1-OE-A1",
        "deposits": [
          { "symbol": "IRON_ORE" },
          { "symbol": "IRON_ORE" },
          { "symbol": "COPPER_ORE" }
        ],
        "expiration": "2025-01-01T14:00:00.000Z",
        "size": "LARGE"
      }
    ]
  }
}
```

**Notes:**
- Requires at least one `MOUNT_SURVEYOR_*` mount installed. Higher tier surveyors (`_II`, `_III`) create more surveys per action and longer-lasting surveys.
- Ship must be `IN_ORBIT` at an `ASTEROID`, `ASTEROID_FIELD`, `ENGINEERED_ASTEROID`, or similar mineable waypoint.
- Triggers a reactor **cooldown**.
- Multiple identical deposit symbols in the `deposits` array means higher probability of extracting that resource.
- Surveys expire at `expiration` — store and use them before then.
- `LARGE` size surveys allow more extractions before exhaustion; `SMALL` surveys deplete faster.
- Use the survey with `POST /my/ships/{shipSymbol}/extract/survey` to maximize yields.

---

### POST /my/ships/{shipSymbol}/extract
#### Extract Resources

Extract resources from the current waypoint into cargo. Optional: provide a survey for targeted extraction.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "survey": { /* Survey object, optional, deprecated */ }
}
```

> Note: The `survey` field in this endpoint is deprecated. Use `POST /my/ships/{shipSymbol}/extract/survey` for survey-based extraction instead.

**Response (201):**

```json
{
  "data": {
    "cooldown": { /* Cooldown object */ },
    "extraction": {
      "shipSymbol": "BADGER-2",
      "yield": {
        "symbol": "IRON_ORE",
        "units": 7
      }
    },
    "cargo": { /* Updated ShipCargo */ },
    "modifiers": [ /* Array of active extraction modifiers */ ],
    "events": [ /* Array of ShipConditionEvent objects */ ]
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT` at an extractable waypoint: `ASTEROID`, `ASTEROID_FIELD`, `ENGINEERED_ASTEROID`, `ASTEROID_BASE`, `DEBRIS_FIELD`.
- Requires a `MOUNT_MINING_LASER_*` mount.
- Triggers a reactor **cooldown**.
- Without a survey, the extracted resource is random based on waypoint deposits.
- Extraction fills cargo; if cargo is full (units == capacity), extraction will fail.
- `events` may include `ShipConditionEvent` objects indicating damage to ship components from the extraction process — monitor component `condition` values.
- Higher-strength mining lasers (`_II`, `_III`) yield more units per extraction.
- **Consumes no fuel.**

---

### POST /my/ships/{shipSymbol}/siphon
#### Siphon Resources

Siphon gases from a gas giant. Requires gas siphon mounts and a gas processor module.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (201):**

```json
{
  "data": {
    "cooldown": { /* Cooldown object */ },
    "siphon": {
      "shipSymbol": "BADGER-3",
      "yield": {
        "symbol": "LIQUID_HYDROGEN",
        "units": 5
      }
    },
    "cargo": { /* Updated ShipCargo */ },
    "events": [ /* Array of ShipConditionEvent objects */ ]
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT` at a `GAS_GIANT` waypoint.
- Requires at least one `MOUNT_GAS_SIPHON_*` mount installed.
- Requires `MODULE_GAS_PROCESSOR_I` module installed.
- Triggers a reactor **cooldown**.
- Typically yields `LIQUID_HYDROGEN` or `LIQUID_NITROGEN`.
- Monitor `events` for component damage.
- **Consumes no fuel.**

---

### POST /my/ships/{shipSymbol}/extract/survey
#### Extract Resources with Survey

Extract resources using a specific survey for targeted, higher-yield extraction.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "signature": "S-X1-OE-A1-7392A",
  "symbol": "X1-OE-A1",
  "deposits": [
    { "symbol": "IRON_ORE" },
    { "symbol": "IRON_ORE" },
    { "symbol": "COPPER_ORE" }
  ],
  "expiration": "2025-01-01T14:00:00.000Z",
  "size": "LARGE"
}
```

The complete Survey object (all fields required): `signature`, `symbol`, `deposits`, `expiration`, `size`.

**Response (201):**

```json
{
  "data": {
    "cooldown": { /* Cooldown object */ },
    "extraction": {
      "shipSymbol": "BADGER-2",
      "yield": {
        "symbol": "IRON_ORE",
        "units": 12
      }
    },
    "cargo": { /* Updated ShipCargo */ },
    "events": [ /* Array of ShipConditionEvent objects */ ]
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT` at the same waypoint as the survey's `symbol`.
- The `signature` field is cryptographically verified server-side — you must pass the exact survey object returned from `POST /survey`.
- Surveys expire; attempting to use an expired survey returns an error.
- Surveys can be exhausted (server-side). When exhausted, the server returns an error and the survey should be discarded.
- Triggers a reactor **cooldown**.
- Higher deposit count for a resource = higher probability of extracting that resource.
- Typically yields significantly more units per extraction than unsurveyed extraction.

---

### POST /my/ships/{shipSymbol}/jettison
#### Jettison Cargo

Permanently discard cargo items from the ship's hold into space.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "symbol": "IRON_ORE",  // string (TradeSymbol), required — item to jettison
  "units": 10            // integer, required, min: 1 — units to discard
}
```

**Response (200):**

```json
{
  "data": {
    "cargo": { /* Updated ShipCargo */ }
  }
}
```

**Notes:**
- Items are permanently lost. There is no undo.
- Use this to make room in cargo when approaching capacity, especially before high-yield extractions.
- No location requirements — can be docked or in orbit.
- Cannot jettison more units than currently held.

---

### POST /my/ships/{shipSymbol}/jump
#### Jump Ship

Instantly teleport your ship to a connected system via a jump gate. Consumes one unit of `ANTIMATTER` from the local market (credits deducted automatically).

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "waypointSymbol": "X1-ZZ-JG1"  // string, required — destination JUMP_GATE waypoint
}
```

**Response (200):**

```json
{
  "data": {
    "nav": { /* Updated ShipNav — ship now at destination */ },
    "cooldown": { /* Cooldown object */ },
    "transaction": {
      "waypointSymbol": "X1-OE-JG1",
      "shipSymbol": "BADGER-1",
      "tradeSymbol": "ANTIMATTER",
      "totalPrice": 9000,
      "timestamp": "2025-01-01T12:00:00.000Z"
    },
    "agent": { /* Updated Agent (credits deducted) */ }
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT` at a `JUMP_GATE` waypoint.
- Destination must be a connected gate (check `GET /systems/{systemSymbol}/waypoints/{waypointSymbol}/jump-gate` for `connections`).
- Requires `MODULE_JUMP_DRIVE_*` installed OR the ship is at a public jump gate (gates can be used without a drive).
- Triggers a reactor **cooldown**.
- **Does not consume fuel** from the fuel tank.
- Deducts `ANTIMATTER` cost from your credits automatically — ensure you have enough credits.
- Travel is instantaneous — ship arrives immediately, unlike `navigate`.

---

### POST /my/ships/{shipSymbol}/navigate
#### Navigate Ship

Send your ship to a destination waypoint within the same system. Consumes fuel based on distance and flight mode.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "waypointSymbol": "X1-OE-A1"  // string, required — destination in same system
}
```

**Response (200):**

```json
{
  "data": {
    "fuel": { /* Updated ShipFuel with consumed amount */ },
    "nav": {
      "systemSymbol": "X1-OE",
      "waypointSymbol": "X1-OE-PM",
      "route": {
        "destination": { "symbol": "X1-OE-A1", "type": "ASTEROID_FIELD", ... },
        "origin": { "symbol": "X1-OE-PM", "type": "PLANET", ... },
        "departureTime": "2025-01-01T12:00:00.000Z",
        "arrival": "2025-01-01T12:05:30.000Z"
      },
      "status": "IN_TRANSIT",
      "flightMode": "CRUISE"
    },
    "events": [ /* Array of ShipConditionEvent objects */ ]
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT`. Cannot navigate while `DOCKED` or `IN_TRANSIT`.
- Destination must be in the **same system** as the ship. Use `warp` or `jump` for inter-system travel.
- **Consumes fuel.** Amount depends on distance and `flightMode`:
  - `DRIFT`: Minimal fuel (1 unit minimum), very slow.
  - `STEALTH`: Moderate fuel, moderate speed.
  - `CRUISE`: Standard fuel and speed (default).
  - `BURN`: Maximum fuel consumption, fastest travel.
- If insufficient fuel, the ship will travel as far as possible and stop — it will not automatically refuel.
- Ship enters `IN_TRANSIT` status until `nav.route.arrival` time.
- Monitor `events` for component condition damage during transit.
- Change flight mode via `PATCH /my/ships/{shipSymbol}/nav` before navigating.

---

### GET /my/ships/{shipSymbol}/nav
#### Get Ship Nav

Retrieve the current navigation state of a ship.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "systemSymbol": "X1-OE",
    "waypointSymbol": "X1-OE-PM",
    "route": {
      "destination": { "symbol": "X1-OE-PM", ... },
      "origin": { "symbol": "X1-OE-PM", ... },
      "departureTime": "2025-01-01T11:55:00.000Z",
      "arrival": "2025-01-01T12:00:00.000Z"
    },
    "status": "DOCKED",
    "flightMode": "CRUISE"
  }
}
```

**Notes:** More efficient than fetching the full ship object when you only need nav state and arrival time.

---

### PATCH /my/ships/{shipSymbol}/nav
#### Patch Ship Nav

Update the ship's navigation configuration, specifically the flight mode.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "flightMode": "BURN"  // string (ShipNavFlightMode), optional
}
```

Valid values: `DRIFT`, `STEALTH`, `CRUISE` (default), `BURN`

**Response (200):**

```json
{
  "data": {
    "nav": { /* Updated ShipNav */ },
    "fuel": { /* ShipFuel */ },
    "events": [ /* ShipConditionEvent array */ ]
  }
}
```

**Notes:**
- Can be changed at any time — even while `IN_TRANSIT` (will apply to the next navigation).
- **Flight mode trade-offs:**
  - `DRIFT`: Use when fuel is critically low. Very slow but minimal consumption.
  - `STEALTH`: Slightly faster than drift, useful for avoiding detection in PvP scenarios.
  - `CRUISE`: Best for routine travel — balanced fuel and speed.
  - `BURN`: Use when time is critical and fuel is plentiful. Expensive.
- This setting persists between navigations until changed.

---

### POST /my/ships/{shipSymbol}/warp
#### Warp Ship

Warp your ship to a destination in a **different** system without using a jump gate. Consumes significant fuel.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "waypointSymbol": "X1-ZZ-PM"  // string, required — destination in another system
}
```

**Response (200):**

```json
{
  "data": {
    "fuel": { /* Updated ShipFuel with consumed amount */ },
    "nav": { /* ShipNav — status becomes IN_TRANSIT */ }
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT`.
- Requires `MODULE_WARP_DRIVE_*` installed. Higher tier drives (`_II`, `_III`) enable longer-range warps.
- **Consumes fuel** — significantly more than in-system navigation.
- Unlike jumping, warp takes real time (travel duration based on distance).
- No `ANTIMATTER` cost, but the fuel cost can be substantial.
- Useful when jump gates don't exist or are too far away.

---

### POST /my/ships/{shipSymbol}/sell
#### Sell Cargo

Sell cargo from your ship to a marketplace. Ship must be docked at a waypoint with the `MARKETPLACE` trait.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "symbol": "IRON_ORE",  // string (TradeSymbol), required — item to sell
  "units": 30            // integer, required — units to sell
}
```

**Response (201):**

```json
{
  "data": {
    "agent": { /* Updated Agent (credits increased) */ },
    "cargo": { /* Updated ShipCargo */ },
    "transaction": {
      "waypointSymbol": "X1-OE-PM",
      "shipSymbol": "BADGER-1",
      "tradeSymbol": "IRON_ORE",
      "type": "SELL",
      "units": 30,
      "pricePerUnit": 250,
      "totalPrice": 7500,
      "timestamp": "2025-01-01T12:00:00.000Z"
    }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at a waypoint where the good appears in `imports` or `exchange`. You cannot sell goods the market doesn't want.
- Selling into an `IMPORT` market pays better prices. Selling into `EXCHANGE` is at a flat rate.
- Prices fluctuate based on `supply` and `activity`. Selling large quantities into a market will drive prices down.
- `tradeVolume` limits how many units you can sell per transaction — make multiple calls if needed.
- Watch `supply` levels: selling into an `ABUNDANT` market yields lower prices.

---

### POST /my/ships/{shipSymbol}/scan/systems
#### Scan Systems

Scan nearby systems, revealing their type, location, and distance from your ship. Requires a Sensor Array mount.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (201):**

```json
{
  "data": {
    "cooldown": { /* Cooldown object */ },
    "systems": [
      {
        "symbol": "X1-ZZ",
        "sectorSymbol": "X1",
        "type": "RED_STAR",
        "x": -24,
        "y": 75,
        "distance": 80
      }
    ]
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT`.
- Requires `MOUNT_SENSOR_ARRAY_*` mount. Higher tier arrays scan more systems and at greater range.
- Triggers a reactor **cooldown**.
- Useful for discovering uncharted systems without having to navigate there first.
- Returns `ScannedSystem` objects sorted by distance.

---

### POST /my/ships/{shipSymbol}/scan/waypoints
#### Scan Waypoints

Scan nearby waypoints in the current system, revealing traits and faction info. Requires a Sensor Array mount.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (201):**

```json
{
  "data": {
    "cooldown": { /* Cooldown object */ },
    "waypoints": [
      {
        "symbol": "X1-OE-A1",
        "type": "ASTEROID_FIELD",
        "systemSymbol": "X1-OE",
        "x": 20,
        "y": -35,
        "orbitals": [],
        "traits": [
          { "symbol": "MINERAL_DEPOSITS", "name": "Mineral Deposits", "description": "..." }
        ]
      }
    ]
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT`.
- Requires `MOUNT_SENSOR_ARRAY_*` mount.
- Triggers a reactor **cooldown**.
- Returns `ScannedWaypoint` objects — more detail than `SystemWaypoint` but less than a full `Waypoint`.
- Useful for discovering which waypoints have markets, shipyards, or mineral deposits without visiting each one.

---

### POST /my/ships/{shipSymbol}/scan/ships
#### Scan Ships

Scan for nearby ships in the current system, revealing their registration, nav state, and equipment. Requires a Sensor Array mount.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (201):**

```json
{
  "data": {
    "cooldown": { /* Cooldown object */ },
    "ships": [
      {
        "symbol": "ENEMY-1",
        "registration": { "name": "ENEMY-1", "factionSymbol": "CORSAIRS", "role": "HAULER" },
        "nav": { "systemSymbol": "X1-OE", "waypointSymbol": "X1-OE-PM", "status": "DOCKED", ... },
        "frame": { "symbol": "FRAME_LIGHT_FREIGHTER" },
        "reactor": { "symbol": "REACTOR_FUSION_I" },
        "engine": { "symbol": "ENGINE_ION_DRIVE_II" },
        "mounts": [{ "symbol": "MOUNT_SENSOR_ARRAY_I" }]
      }
    ]
  }
}
```

**Notes:**
- Ship must be `IN_ORBIT`.
- Requires `MOUNT_SENSOR_ARRAY_*` mount.
- Triggers a reactor **cooldown**.
- Returns `ScannedShip` objects — simplified ship data (no cargo, crew, or condition info).
- Higher-tier sensor arrays (`_II`, `_III`) reveal more distant ships.

---

### POST /my/ships/{shipSymbol}/refuel
#### Refuel Ship

Purchase fuel from a local market and add it to your ship's tanks. Ship must be docked at a waypoint with the `MARKETPLACE` trait that trades `FUEL`.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "units": 400,      // integer, optional, min: 1 — fuel units to add (default: fill to capacity)
  "fromCargo": false  // boolean, optional, default: false — use FUEL from cargo instead of buying
}
```

**Response (200):**

```json
{
  "data": {
    "agent": { /* Updated Agent (credits deducted, unless fromCargo) */ },
    "fuel": {
      "current": 1200,
      "capacity": 1200,
      "consumed": { "amount": 400, "timestamp": "2025-01-01T12:00:00.000Z" }
    },
    "transaction": {
      "waypointSymbol": "X1-OE-PM",
      "shipSymbol": "BADGER-1",
      "tradeSymbol": "FUEL",
      "type": "PURCHASE",
      "units": 4,
      "pricePerUnit": 75,
      "totalPrice": 300,
      "timestamp": "2025-01-01T12:00:00.000Z"
    },
    "cargo": { /* Updated ShipCargo (if fromCargo: true, FUEL units removed) */ }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at a waypoint where `FUEL` is available in the market.
- Each market unit of `FUEL` adds 100 units to the ship's fuel tank. So buying 4 units fills 400 tank units.
- With `fromCargo: true`, uses `FUEL` trade goods stored in your cargo hold instead of purchasing from market. No credits deducted.
- If `units` is omitted, the ship is filled to capacity.
- Fuel is critical — running out during transit leaves you stranded. Keep your tanks topped off.
- Fuel price varies by market supply/demand.

---

### POST /my/ships/{shipSymbol}/purchase
#### Purchase Cargo

Buy cargo from a marketplace and load it into your ship's hold. Ship must be docked at a waypoint with the `MARKETPLACE` trait.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "symbol": "FOOD",  // string (TradeSymbol), required — item to buy
  "units": 20        // integer, required — units to purchase
}
```

**Response (201):**

```json
{
  "data": {
    "agent": { /* Updated Agent (credits deducted) */ },
    "cargo": { /* Updated ShipCargo */ },
    "transaction": {
      "waypointSymbol": "X1-OE-PM",
      "shipSymbol": "BADGER-1",
      "tradeSymbol": "FOOD",
      "type": "PURCHASE",
      "units": 20,
      "pricePerUnit": 180,
      "totalPrice": 3600,
      "timestamp": "2025-01-01T12:00:00.000Z"
    }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at a market that `exports` or `exchanges` the good.
- Cannot buy more than `(cargo.capacity - cargo.units)` units — will fail if cargo is too full.
- `tradeVolume` limits units per transaction.
- Purchasing from `export` markets is typically cheaper than `exchange`.
- Buying large quantities raises prices for subsequent buyers (supply/demand simulation).

---

### POST /my/ships/{shipSymbol}/transfer
#### Transfer Cargo

Transfer cargo items from one ship to another. Both ships must be at the same waypoint.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Source ship symbol (the ship losing cargo) |

**Query Parameters:** None

**Request Body:**

```json
{
  "tradeSymbol": "IRON_ORE",       // string (TradeSymbol), required — good to transfer
  "units": 15,                      // integer, required — units to transfer
  "shipSymbol": "BADGER-2"         // string, required — receiving ship's symbol
}
```

**Response (200):**

```json
{
  "data": {
    "cargo": { /* Updated ShipCargo of the source ship */ }
  }
}
```

**Notes:**
- Both ships must be at the **same waypoint** (either both docked or both in orbit).
- Receiving ship must have sufficient cargo space.
- Useful for consolidating cargo before selling, or distributing goods across a fleet.
- Transfer is instantaneous.

---

### POST /my/ships/{shipSymbol}/negotiate/contract
#### Negotiate Contract

While docked at a faction's headquarters or an outpost, negotiate a new contract with that faction.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (201):**

```json
{
  "data": {
    "contract": { /* New Contract object (not yet accepted) */ }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at a faction headquarters waypoint.
- Generates a new contract offer from the local faction.
- The contract is not active until you call `POST /my/contracts/{contractId}/accept`.
- You must accept before `deadlineToAccept` or the contract expires.
- Useful for getting fresh contracts when your existing ones are fulfilled.

---

### GET /my/ships/{shipSymbol}/mounts
#### Get Ship Mounts

List all mounts currently installed on a ship.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": [
    {
      "symbol": "MOUNT_MINING_LASER_II",
      "name": "Mining Laser II",
      "description": "A powerful mining laser...",
      "strength": 25,
      "deposits": ["IRON_ORE", "COPPER_ORE", "SILVER_ORE", "GOLD_ORE"],
      "requirements": { "power": 2, "crew": 0, "slots": 1 }
    }
  ]
}
```

**Notes:** Returns the full `ShipMount` objects for each installed mount. Cross-reference with the ship's frame's `mountingPoints` to know how many more can be added.

---

### POST /my/ships/{shipSymbol}/mounts/install
#### Install Mount

Install a mount from your ship's cargo onto the ship at a shipyard.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "symbol": "MOUNT_SURVEYOR_II"  // string (ShipMountSymbol), required — mount to install
}
```

**Response (201):**

```json
{
  "data": {
    "agent": { /* Updated Agent (installation fee deducted) */ },
    "mounts": [ /* Updated array of all ShipMount objects */ ],
    "cargo": { /* Updated ShipCargo (mount item removed) */ },
    "transaction": {
      "waypointSymbol": "X1-OE-SY",
      "shipSymbol": "BADGER-1",
      "tradeSymbol": "MOUNT_SURVEYOR_II",
      "totalPrice": 500,
      "timestamp": "2025-01-01T12:00:00.000Z"
    }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at a waypoint with the `SHIPYARD` trait.
- The mount item must be in the ship's **cargo hold** before installation.
- A fee is charged per mount based on the shipyard's `modificationsFee`.
- The ship's frame must have available `mountingPoints` and sufficient reactor `powerOutput`.
- Installation is permanent until removed via `POST /my/ships/{shipSymbol}/mounts/remove`.

---

### POST /my/ships/{shipSymbol}/mounts/remove
#### Remove Mount

Remove an installed mount from the ship, placing it into cargo.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:**

```json
{
  "symbol": "MOUNT_MINING_LASER_I"  // string (ShipMountSymbol), required — mount to remove
}
```

**Response (201):**

```json
{
  "data": {
    "agent": { /* Updated Agent (removal fee deducted) */ },
    "mounts": [ /* Updated array of remaining ShipMount objects */ ],
    "cargo": { /* Updated ShipCargo (removed mount added as item) */ },
    "transaction": {
      "waypointSymbol": "X1-OE-SY",
      "shipSymbol": "BADGER-1",
      "tradeSymbol": "MOUNT_MINING_LASER_I",
      "totalPrice": 500,
      "timestamp": "2025-01-01T12:00:00.000Z"
    }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at a waypoint with the `SHIPYARD` trait.
- A fee is charged based on the shipyard's `modificationsFee`.
- The removed mount goes into the ship's cargo hold as a trade item.
- Ensure cargo has space for the removed mount before calling this.
- Removed mounts can be sold at markets or reinstalled on another ship.

---

### GET /my/ships/{shipSymbol}/scrap
#### Get Scrap Value

Get the estimated scrap value of a ship before committing to scrapping it.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "transaction": {
      "waypointSymbol": "X1-OE-SY",
      "shipSymbol": "BADGER-3",
      "totalPrice": 12500,
      "timestamp": "2025-01-01T12:00:00.000Z"
    }
  }
}
```

**Notes:**
- Returns the `ScrapTransaction` with the `totalPrice` you would receive.
- This is a **read-only preview** — does not scrap the ship.
- Scrap value depends on component quality, condition, and integrity.
- High-quality components (`quality`) return more SHIP_PARTS and SHIP_PLATING.
- Always check this before scrapping to ensure the deal is worthwhile.

---

### POST /my/ships/{shipSymbol}/scrap
#### Scrap Ship

Permanently destroy your ship and receive credits based on its components' scrap value.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "agent": { /* Updated Agent (scrap credits received) */ },
    "transaction": {
      "waypointSymbol": "X1-OE-SY",
      "shipSymbol": "BADGER-3",
      "totalPrice": 12500,
      "timestamp": "2025-01-01T12:00:00.000Z"
    }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at a waypoint with the `SHIPYARD` trait.
- **Permanent and irreversible.** The ship is gone forever.
- Cargo is NOT automatically sold — empty the cargo hold before scrapping or the goods are lost.
- Scrap value is paid directly to your agent's credits.
- Higher component `quality` and `condition` yield higher scrap value.
- Remove any valuable mounts before scrapping (they can be reinstalled elsewhere).

---

### GET /my/ships/{shipSymbol}/repair
#### Get Repair Cost

Get the estimated cost to repair a ship's components before committing.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "transaction": {
      "waypointSymbol": "X1-OE-SY",
      "shipSymbol": "BADGER-1",
      "totalPrice": 3200,
      "timestamp": "2025-01-01T12:00:00.000Z"
    }
  }
}
```

**Notes:**
- Read-only estimate — does not repair the ship.
- Repair cost depends on how degraded the ship's components are (`condition` values).
- Higher-quality components cost more to repair but are worth maintaining.

---

### POST /my/ships/{shipSymbol}/repair
#### Repair Ship

Repair your ship's components at a shipyard, restoring `condition` values.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `shipSymbol` | string | Yes | Ship symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "agent": { /* Updated Agent (repair cost deducted) */ },
    "ship": { /* Updated Ship object with restored condition values */ },
    "transaction": {
      "waypointSymbol": "X1-OE-SY",
      "shipSymbol": "BADGER-1",
      "totalPrice": 3200,
      "timestamp": "2025-01-01T12:00:00.000Z"
    }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at a waypoint with the `SHIPYARD` trait.
- Repairs restore `condition` toward 1.0 on frame, reactor, and engine.
- **`integrity` is NOT restored** — it permanently degrades over time and represents wear that cannot be undone.
- Cost is automatically deducted from your agent's credits.
- Regular repairs are important: low `condition` reduces component performance (e.g., low engine condition = slower travel, low reactor condition = longer cooldowns).

---

## Systems

### GET /systems
#### List Systems

Return a paginated list of all systems in the universe.

**Auth:** Not required

**Path Parameters:** None

**Query Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `page` | integer | No | 1 | Page number (min: 1) |
| `limit` | integer | No | 10 | Results per page (min: 1, max: 20) |

**Request Body:** None

**Response (200):**

```json
{
  "data": [
    {
      "symbol": "X1-OE",
      "sectorSymbol": "X1",
      "type": "ORANGE_STAR",
      "x": 0,
      "y": 0,
      "waypoints": [
        { "symbol": "X1-OE-PM", "type": "PLANET", "x": -33, "y": 12, "orbitals": [...] }
      ],
      "factions": [
        { "symbol": "COSMIC" }
      ]
    }
  ],
  "meta": { "total": 7029, "page": 1, "limit": 10 }
}
```

**Notes:**
- With 7000+ systems, you'll need many paginated calls to get all systems. Consider caching this list as it doesn't change often within a reset.
- The `waypoints` array in each system is abbreviated (`SystemWaypoint`) — use `GET /systems/{systemSymbol}/waypoints` for full waypoint details.
- Coordinates `x` and `y` are relative to the sector origin, not the universe origin.

---

### GET /systems/{systemSymbol}
#### Get System

Get full details of a specific star system.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `systemSymbol` | string | Yes | System symbol (e.g. `X1-OE`) |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "symbol": "X1-OE",
    "sectorSymbol": "X1",
    "constellation": "Andromeda",
    "name": "Omega Prime",
    "type": "ORANGE_STAR",
    "x": 0,
    "y": 0,
    "waypoints": [ /* Array of SystemWaypoint objects */ ],
    "factions": [ /* Array of SystemFaction objects */ ]
  }
}
```

---

### GET /systems/{systemSymbol}/waypoints
#### List Waypoints in System

Return a paginated list of waypoints in a system. Uncharted waypoints show only the `UNCHARTED` trait.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `systemSymbol` | string | Yes | System symbol |

**Query Parameters:**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `page` | integer | No | 1 | Page number (min: 1) |
| `limit` | integer | No | 10 | Results per page (min: 1, max: 20) |
| `type` | string (WaypointType) | No | — | Filter by waypoint type |
| `traits` | string or string[] | No | — | Filter by one or more trait symbols |

**Request Body:** None

**Response (200):**

```json
{
  "data": [
    {
      "symbol": "X1-OE-PM",
      "type": "PLANET",
      "systemSymbol": "X1-OE",
      "x": -33,
      "y": 12,
      "orbitals": [ { "symbol": "X1-OE-PM1M" } ],
      "faction": { "symbol": "COSMIC" },
      "traits": [
        { "symbol": "MARKETPLACE", "name": "Marketplace", "description": "..." },
        { "symbol": "SHIPYARD", "name": "Shipyard", "description": "..." }
      ],
      "modifiers": [],
      "chart": { "submittedBy": "BADGER", "submittedOn": "2025-01-01T00:00:00.000Z" },
      "isUnderConstruction": false
    }
  ],
  "meta": { "total": 23, "page": 1, "limit": 10 }
}
```

**Notes:**
- Use `type=JUMP_GATE` to find jump gates for inter-system travel.
- Use `traits=MARKETPLACE` or `traits=SHIPYARD` to filter by facility type.
- Uncharted waypoints only show `UNCHARTED` in traits — send a probe ship to chart them.
- Waypoints `isUnderConstruction: true` may have limited services until construction completes.

---

### GET /systems/{systemSymbol}/waypoints/{waypointSymbol}
#### Get Waypoint

Get detailed information about a specific waypoint.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `systemSymbol` | string | Yes | System symbol |
| `waypointSymbol` | string | Yes | Waypoint symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": { /* Full Waypoint object */ }
}
```

**Notes:** Returns the full Waypoint with all traits, modifiers, chart info, and orbital details.

---

### GET /systems/{systemSymbol}/waypoints/{waypointSymbol}/market
#### Get Market

Retrieve market data for a waypoint. The waypoint must have the `MARKETPLACE` trait.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `systemSymbol` | string | Yes | System symbol |
| `waypointSymbol` | string | Yes | Waypoint symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "symbol": "X1-OE-PM",
    "exports": [
      { "symbol": "MACHINERY", "name": "Machinery", "description": "..." }
    ],
    "imports": [
      { "symbol": "IRON_ORE", "name": "Iron Ore", "description": "..." }
    ],
    "exchange": [
      { "symbol": "FOOD", "name": "Food", "description": "..." }
    ],
    "transactions": [
      /* Only visible when a ship is present at the market */
      {
        "waypointSymbol": "X1-OE-PM",
        "shipSymbol": "BADGER-1",
        "tradeSymbol": "IRON_ORE",
        "type": "SELL",
        "units": 30,
        "pricePerUnit": 250,
        "totalPrice": 7500,
        "timestamp": "2025-01-01T12:00:00.000Z"
      }
    ],
    "tradeGoods": [
      /* Only visible when a ship is present at the market */
      {
        "symbol": "IRON_ORE",
        "type": "IMPORT",
        "tradeVolume": 100,
        "supply": "MODERATE",
        "activity": "STRONG",
        "purchasePrice": 300,
        "sellPrice": 250
      }
    ]
  }
}
```

**Notes:**
- **Without a ship present:** Returns `exports`, `imports`, and `exchange` lists only. No live prices or recent transactions.
- **With a ship docked or in orbit:** Also returns `tradeGoods` (live prices and supply) and `transactions` (recent history).
- This is the primary endpoint for trade route planning. Compare `sellPrice` at different import markets.
- `supply` and `activity` levels affect prices dynamically throughout the reset.
- `tradeVolume` determines max units per buy/sell transaction and influences price impact.

---

### GET /systems/{systemSymbol}/waypoints/{waypointSymbol}/shipyard
#### Get Shipyard

Get shipyard data for a waypoint. The waypoint must have the `SHIPYARD` trait.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `systemSymbol` | string | Yes | System symbol |
| `waypointSymbol` | string | Yes | Waypoint symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "symbol": "X1-OE-PM",
    "shipTypes": [
      { "type": "SHIP_MINING_DRONE" },
      { "type": "SHIP_COMMAND_FRIGATE" }
    ],
    "transactions": [
      /* Recent shipyard purchases */
    ],
    "ships": [
      /* Full ShipyardShip objects with specs and prices — only visible when a ship is present */
      {
        "type": "SHIP_MINING_DRONE",
        "name": "Mining Drone",
        "description": "...",
        "supply": "HIGH",
        "purchasePrice": 50000,
        "frame": { /* ShipFrame */ },
        "reactor": { /* ShipReactor */ },
        "engine": { /* ShipEngine */ },
        "modules": [ /* ShipModule array */ ],
        "mounts": [ /* ShipMount array */ ],
        "crew": { "required": 0, "capacity": 0 }
      }
    ],
    "modificationsFee": 500
  }
}
```

**Notes:**
- **Without a ship present:** Returns `shipTypes` list (available types) and `modificationsFee` only — no prices or specs.
- **With a ship docked or in orbit:** Also returns full `ships` array with complete specs and `purchasePrice`.
- `modificationsFee` applies per mount (flat) and per module slot when installing/removing equipment.
- Compare shipyard prices across systems — they can vary significantly.

---

### GET /systems/{systemSymbol}/waypoints/{waypointSymbol}/jump-gate
#### Get Jump Gate

Get jump gate connection data for a waypoint. The waypoint must be of type `JUMP_GATE`.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `systemSymbol` | string | Yes | System symbol |
| `waypointSymbol` | string | Yes | Waypoint symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "symbol": "X1-OE-JG1",
    "connections": [
      "X1-ZZ-JG1",
      "X1-AB-JG1",
      "X1-MK-JG1"
    ]
  }
}
```

**Notes:**
- `connections` lists the waypoint symbols of all connected jump gates. Pass one of these symbols to `POST /my/ships/{shipSymbol}/jump`.
- Jump gates can be used by any ship in orbit — no `MODULE_JUMP_DRIVE_*` required for established gates.
- Newly constructed gates may have no connections until other gates in the network are also completed.
- Jump travel is instant but costs `ANTIMATTER` credits.

---

### GET /systems/{systemSymbol}/waypoints/{waypointSymbol}/construction
#### Get Construction Site

Get construction progress details for a waypoint that is under construction.

**Auth:** Not required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `systemSymbol` | string | Yes | System symbol |
| `waypointSymbol` | string | Yes | Waypoint symbol |

**Query Parameters:** None

**Request Body:** None

**Response (200):**

```json
{
  "data": {
    "symbol": "X1-ZZ-JG1",
    "materials": [
      {
        "tradeSymbol": "FAB_MATS",
        "required": 4000,
        "fulfilled": 1200
      },
      {
        "tradeSymbol": "ADVANCED_CIRCUITRY",
        "required": 1000,
        "fulfilled": 350
      }
    ],
    "isComplete": false
  }
}
```

**Notes:**
- Returns the list of materials required, how many have been supplied, and whether construction is finished.
- Waypoint must have `isUnderConstruction: true` or the `UNDER_CONSTRUCTION` trait.
- Use `POST /systems/{systemSymbol}/waypoints/{waypointSymbol}/construction/supply` to contribute materials.
- Construction typically builds new JUMP_GATEs or other infrastructure.

---

### POST /systems/{systemSymbol}/waypoints/{waypointSymbol}/construction/supply
#### Supply Construction Site

Deliver construction materials from your ship's cargo to a waypoint under construction.

**Auth:** AgentToken required

**Path Parameters:**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `systemSymbol` | string | Yes | System symbol |
| `waypointSymbol` | string | Yes | Waypoint symbol under construction |

**Query Parameters:** None

**Request Body:**

```json
{
  "shipSymbol": "BADGER-1",     // string, required — ship at the construction site
  "tradeSymbol": "FAB_MATS",   // string (TradeSymbol), required — material to supply
  "units": 200                  // integer, required — units to deliver
}
```

**Response (201):**

```json
{
  "data": {
    "construction": {
      "symbol": "X1-ZZ-JG1",
      "materials": [
        { "tradeSymbol": "FAB_MATS", "required": 4000, "fulfilled": 1400 },
        { "tradeSymbol": "ADVANCED_CIRCUITRY", "required": 1000, "fulfilled": 350 }
      ],
      "isComplete": false
    },
    "cargo": { /* Updated ShipCargo (materials removed) */ }
  }
}
```

**Notes:**
- Ship must be **DOCKED** at the construction waypoint.
- The specified materials must be in the ship's cargo hold.
- Multiple agents can contribute materials — this is often a cooperative community effort.
- When `isComplete` becomes `true`, the waypoint becomes operational (e.g., jump gate opens).
- Required materials are specified in the `construction.materials` array from `GET /construction`.

---

## Appendix: Quick Reference

### Ship State Requirements Summary

| Action | Required State |
|--------|---------------|
| Navigate | IN_ORBIT |
| Jump | IN_ORBIT (at JUMP_GATE) |
| Warp | IN_ORBIT |
| Extract | IN_ORBIT (at asteroid/debris) |
| Siphon | IN_ORBIT (at GAS_GIANT) |
| Survey | IN_ORBIT |
| Chart | IN_ORBIT |
| Scan Systems/Waypoints/Ships | IN_ORBIT |
| Dock | IN_ORBIT (to transition) |
| Orbit | DOCKED (to transition) |
| Refuel | DOCKED (with MARKETPLACE) |
| Buy Cargo | DOCKED (with MARKETPLACE) |
| Sell Cargo | DOCKED (with MARKETPLACE) |
| Negotiate Contract | DOCKED (at faction HQ) |
| Deliver Contract | DOCKED (at destination) |
| Install Mount | DOCKED (with SHIPYARD) |
| Remove Mount | DOCKED (with SHIPYARD) |
| Repair Ship | DOCKED (with SHIPYARD) |
| Scrap Ship | DOCKED (with SHIPYARD) |
| Transfer Cargo | Same waypoint (either state) |
| Jettison Cargo | Any |
| Fulfill Contract | Any |
| Refine | Any (with Refinery module) |

### Cooldown-Triggering Actions

| Action | Notes |
|--------|-------|
| Extract Resources | Mining laser required |
| Extract with Survey | Mining laser + survey required |
| Siphon Resources | Gas siphon + gas processor required |
| Create Survey | Surveyor mount required |
| Jump Ship | Instant travel |
| Scan Systems | Sensor array required |
| Scan Waypoints | Sensor array required |
| Scan Ships | Sensor array required |
| Ship Refine | Refinery module required |

### Fuel Consumption by Flight Mode

| Mode | Speed | Fuel Cost | Best Use |
|------|-------|-----------|----------|
| `DRIFT` | Slowest | Minimal (min 1) | Emergency, fuel conservation |
| `STEALTH` | Slow | Low | Avoid detection |
| `CRUISE` | Normal | Moderate | Default — most situations |
| `BURN` | Fastest | High | Time-critical, fuel-rich situations |

### Market Presence Requirement

Some endpoints return different data depending on whether a ship is present:

| Endpoint | Without Ship | With Ship Present |
|----------|-------------|-------------------|
| GET Market | exports/imports/exchange only | + tradeGoods (live prices) + transactions |
| GET Shipyard | shipTypes + modificationsFee only | + ships (full specs + prices) + transactions |

### Supply and Demand

- **SCARCE** supply → highest sell prices for sellers, highest buy prices for buyers.
- **ABUNDANT** supply → lowest sell prices, lowest buy prices.
- Selling into a market increases supply (lowers prices over time).
- Buying from a market decreases supply (raises prices over time).
- `activity` level (`WEAK` → `STRONG`) describes how fast supply recovers.

### Component Condition vs Integrity

| Property | Range | Repairable | Effect |
|----------|-------|------------|--------|
| `condition` | 0–1 | Yes (via repair) | Performance (speed, cooldown, etc.) |
| `integrity` | 0–1 | No (permanent wear) | Long-term quality; affects scrap/repair cost |

---

*Documentation generated from SpaceTraders OpenAPI v2.3.0 specification.*  
*Base URL: `https://api.spacetraders.io/v2`*  
*Last updated: April 2026*
