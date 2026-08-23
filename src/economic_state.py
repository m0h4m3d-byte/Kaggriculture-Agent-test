"""
economic_state.py — Phase 7 EconomicState (17-field defensible joint state)

Production + Portfolio + Market + Temporal — no worker/path/history.
Built at hour 0 before decision, from observable state only (no outcome).
"""
from dataclasses import dataclass, field
from typing import Dict, List, Any

@dataclass
class EconomicState:
    # Production (6)
    crop_composition: Dict[str, int]  # counts per crop
    planted_tiles: List[Dict[str, Any]]  # per-tile: x,y,crop,planted_day,yield_units,watered_today,fertilized_until_day
    maturity_age: Dict[str, int]  # per tile age
    yield_units: Dict[str, int]  # per tile yield
    fertilization_state: Dict[str, int]  # per tile fertilized_until_day
    deadlines: Dict[str, int]  # per tile max_lifespan_step

    # Portfolio (5)
    cash: float
    shed_composition: Dict[str, int]
    seed_inventory: Dict[str, int]
    field_capacity: Dict[str, int]  # unlocked, planted, empty
    animal_feed_state: Dict[str, Any]  # animals, fed_today, consecutive_unfed

    # Market (3)
    current_prices: Dict[str, int]
    market_inventory: Dict[str, int]
    sell_mechanics: Dict[str, Any]  # cap 10, deterministic per B1

    # Temporal (3)
    day_hour: Dict[str, int]  # day, hour, step
    remaining_horizon: int  # remaining turns
    maturity_deadlines: Dict[str, int]  # per crop deadlines

    # Metadata
    raw_obs_ref: Any = None  # for debugging, not used in valuation

def build_economic_state(obs) -> EconomicState:
    """Build defensible 17-field EconomicState at hour 0 before action."""
    player = obs["player"]
    me = obs["farms"][player]
    private = obs["private"]
    market = obs["market"]
    day = obs["day"]
    hour = obs["hour"]
    step = obs.get("step", day*24+hour)

    tiles = me["tiles"]
    planted_tiles = []
    crop_composition = {}
    maturity_age = {}
    yield_units = {}
    fertilization_state = {}
    deadlines = {}
    for y in range(len(tiles)):
        for x in range(len(tiles[y])):
            tile = tiles[y][x]
            if isinstance(tile, dict) and tile.get("kind") == "PLANT":
                key = f"{x},{y}"
                planted_tiles.append({"x": x, "y": y, **tile})
                crop = tile["crop"]
                crop_composition[crop] = crop_composition.get(crop, 0) + 1
                age = day - tile["planted_day"]
                maturity_age[key] = age
                yield_units[key] = tile.get("yield_units", 0)
                fertilization_state[key] = tile.get("fertilized_until_day", -1)
                deadlines[key] = tile.get("max_lifespan_step", -1)

    # Portfolio
    cash = float(me["money"])
    shed_composition = dict(private.get("shed", {}))
    seed_inventory = dict(private.get("seeds", {}))
    unlocked = len(me["unlocked_quadrants"])
    total_tiles = unlocked * 25
    planted_count = len(planted_tiles)
    # Count weeds/structures for empty estimate
    non_empty = len([1 for row in tiles for t in row if t is not None and t != "LOCKED"])
    empty = max(0, total_tiles - non_empty)
    field_capacity = {"unlocked": unlocked, "total": total_tiles, "planted": planted_count, "empty": empty, "non_empty": non_empty}
    # Animal/feed
    animals = []
    for y in range(len(tiles)):
        for x in range(len(tiles[y])):
            tile = tiles[y][x]
            if isinstance(tile, dict) and "animal" in tile:
                animals.append({"x": x, "y": y, **tile})
    animal_feed_state = {"animals": animals, "count": len(animals)}

    # Market
    current_prices = dict(market["prices"])
    market_inventory = dict(market["inventory"])
    sell_mechanics = {"cap_per_player_per_turn": 10, "deterministic": True, "price_at_execution": True, "overflow_EOD": True}

    # Temporal
    remaining_horizon = (29 - day) * 24 + (24 - hour)
    maturity_deadlines = {crop: 4 if crop=="WHEAT" else 16 if crop=="STRAWBERRY" else 12 for crop in crop_composition}

    return EconomicState(
        crop_composition=crop_composition,
        planted_tiles=planted_tiles,
        maturity_age=maturity_age,
        yield_units=yield_units,
        fertilization_state=fertilization_state,
        deadlines=deadlines,
        cash=cash,
        shed_composition=shed_composition,
        seed_inventory=seed_inventory,
        field_capacity=field_capacity,
        animal_feed_state=animal_feed_state,
        current_prices=current_prices,
        market_inventory=market_inventory,
        sell_mechanics=sell_mechanics,
        day_hour={"day": day, "hour": hour, "step": step},
        remaining_horizon=remaining_horizon,
        maturity_deadlines=maturity_deadlines,
        raw_obs_ref=obs,
    )
