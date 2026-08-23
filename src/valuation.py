"""
valuation.py — Phase 7 PerTileValuation (M2.1)

Implements M2.1 — Per-Tile Future Production using actual per-tile info:
  crop, planted_day, maturity, yield_units, fertilization, deadline,
  remaining horizon, relevant market price

No reward as feature, no ML, best-supported from 7.1D.1 (16/23).
"""
from typing import Dict, Any

CROP_PRICE = {"WHEAT": 25, "STRAWBERRY": 120, "MELON": 250, "CARROT": 35, "TOMATO": 60, "EGG": 50, "MILK": 160, "WOOL": 200, "FERTILIZER": 100}
CROP_YIELD = {"WHEAT": 6, "STRAWBERRY": 4, "MELON": 6, "CARROT": 4, "TOMATO": 4}
CROP_PARAMS = {
    "WHEAT": {"first": 2, "max": 4},
    "STRAWBERRY": {"first": 10, "max": 16, "harvests": [10,12,14,16]},
    "MELON": {"first": 10, "max": 12},
    "CARROT": {"first": 2, "max": 3},
    "TOMATO": {"first": 8, "max": 8, "harvests": [8,11]},  # approx
}

def _future_for_tile(tile: Dict[str, Any], day: int, price: int) -> float:
    """Deterministic future production for one planted tile."""
    crop = tile.get("crop")
    if crop not in CROP_PARAMS:
        return 0.0
    planted = tile.get("planted_day", day)
    age = day - planted
    params = CROP_PARAMS[crop]
    # Ongoing strawberry/tomato: count remaining harvests
    if crop in ("STRAWBERRY", "TOMATO") and "harvests" in params:
        total = 0.0
        for hd in params["harvests"]:
            h_day = planted + hd
            if h_day >= day and h_day <= 29:
                y = 2 if tile.get("fertilized_until_day", -1) >= h_day else 1
                # Yield per harvest is 1-2, but max per tile is 4 total
                total += y * price
        return total
    else:
        # One-time: if already harvestable, yield_units is current, else future max
        y_units = tile.get("yield_units", 0)
        if y_units > 0 and age >= params["first"]:
            # Can harvest now, value is current yield
            # If in window and not max, could add water bonus (assume +1)
            if age >= (params["max"]+1)//2 and y_units < CROP_YIELD.get(crop, 4):
                y_units = min(CROP_YIELD[crop], y_units + 1)
            return float(y_units * price)
        elif age < params["first"]:
            # Future one-time
            remaining = (29 - day) * 24
            if remaining >= params["max"] * 24:
                return float(CROP_YIELD[crop] * price * 0.8)  # discounted for time
            else:
                return 0.0
        else:
            return 0.0

def per_tile_valuation(state, candidate: Dict[str, Any]) -> float:
    """M2.1 valuation for a candidate in given EconomicState."""
    day = state.day_hour["day"]
    # Future of existing planted tiles
    existing_future = 0.0
    for tile in state.planted_tiles:
        crop = tile.get("crop")
        price = state.current_prices.get(crop, CROP_PRICE.get(crop, 60))
        existing_future += _future_for_tile(tile, day, price)

    action = candidate.get("action", "")
    typ = candidate.get("type", "")

    if typ == "HOLD" or action == "HOLD":
        # HOLD keeps existing future, no immediate
        return existing_future

    if typ == "PLANT":
        crop = candidate.get("crop", "WHEAT")
        price = state.current_prices.get(crop, CROP_PRICE.get(crop, 25))
        # Cost
        seed_cost = 10 if crop=="WHEAT" else 100 if crop=="STRAWBERRY" else 80
        # Future of new plant (planted today)
        new_tile = {"crop": crop, "planted_day": day, "yield_units": 1, "fertilized_until_day": -1}
        new_future = _future_for_tile(new_tile, day, price) if crop in CROP_PARAMS else 0
        # But need to consider remaining horizon for new plant
        if crop == "STRAWBERRY" and (29 - day) < 10:
            new_future = 0
        if crop == "WHEAT" and (29 - day) < 4:
            new_future = 0
        return existing_future + new_future - seed_cost

    if typ == "HARVEST":
        # Immediate harvest value is sum of harvestable yield * price
        immediate = 0.0
        for tile in state.planted_tiles:
            if tile.get("yield_units",0) > 0:
                crop = tile["crop"]
                price = state.current_prices.get(crop, CROP_PRICE.get(crop, 60))
                immediate += tile["yield_units"] * price
        # After harvest, future is reduced (ongoing crops keep future, one-time cleared)
        return immediate + existing_future * 0.5  # simplified

    if typ == "SELL":
        # SELL_NOW: immediate shed * price, HOLD keeps shed for future (but shed future is same as existing)
        # For valuation, SELL is immediate, HOLD is future
        item = candidate.get("item", "WHEAT")
        qty = candidate.get("qty", 0)
        price = state.current_prices.get(item, CROP_PRICE.get(item, 100))
        # B1 mechanics: price at execution, deterministic
        return float(qty * price)

    if typ == "BUY_SEED":
        # Cost now, future benefit via planting later — not valued here, treat as -cost
        cost = candidate.get("cost", 10)
        return -float(cost)

    if typ == "BUY_LAND":
        cost = candidate.get("cost", 1000)
        return -float(cost)  # future field value not modeled in M2.1

    return existing_future

def valuations_for_candidates(state, candidates):
    """Return dict candidate_action -> value."""
    return {c["action"]: per_tile_valuation(state, c) for c in candidates}
