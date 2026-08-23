"""
candidate.py — Phase 7 CandidateGenerator (legal economic candidates)

Derives LEGAL candidates from EconomicState + game rules (kaggriculture.py).
No valuation, no feasibility — only legality.

Candidates may include HOLD/CONTINUE, PLANT, HARVEST, SELL, BUY_SEED, BUY_LAND
but only if actually legal in current state.
"""
from typing import List, Dict, Any

# Keep in sync with kaggriculture.py CROPS
CROP_SEED_COST = {"WHEAT": 10, "STRAWBERRY": 100, "MELON": 80, "CARROT": 20, "TOMATO": 50}

def generate_candidates(state) -> List[Dict[str, Any]]:
    """Return list of legal economic candidates for this EconomicState."""
    cands = []

    # HOLD / CONTINUE is always legal
    cands.append({"action": "HOLD", "type": "HOLD", "reason": "always legal"})

    # PLANT — need empty tile + seed inventory (or cash to buy seed, but seed must be in inventory to plant)
    # Game rule: PLANT requires tile None and private.seeds[crop] >0 (kaggriculture.py:412)
    empty = state.field_capacity["empty"]
    if empty > 0:
        for crop, seed_cost in CROP_SEED_COST.items():
            if state.seed_inventory.get(crop, 0) > 0:
                # Also check maturity/horizon: planting near end may be wasted, but that's valuation not legality
                cands.append({"action": f"PLANT_{crop}", "type": "PLANT", "crop": crop, "reason": f"empty {empty} and seed {crop} {state.seed_inventory[crop]}"})
            elif state.cash >= seed_cost:
                # Seed not in inventory but could be bought — still consider PLANT as candidate if cash allows buy
                # Legality of PLANT itself still requires seed, but BUY_SEED could make it legal next turn
                # For candidate generation, we include PLANT only if seed already available to keep legality strict
                pass

    # HARVEST — need mature plant with yield_units >0 and age >= first_yield_day
    # We check planted_tiles for any harvestable
    harvestable = [t for t in state.planted_tiles if t.get("yield_units",0) > 0]
    if harvestable:
        cands.append({"action": "HARVEST", "type": "HARVEST", "count": len(harvestable), "reason": f"{len(harvestable)} harvestable"})

    # SELL — need shed item >0 (kaggriculture.py:641)
    for item, qty in state.shed_composition.items():
        if qty > 0 and item in ["WHEAT","CARROT","TOMATO","STRAWBERRY","MELON","EGG","MILK","WOOL","FERTILIZER"]:
            cands.append({"action": f"SELL_{item}", "type": "SELL", "item": item, "qty": qty, "reason": f"shed {item} {qty}"})
            break  # One SELL candidate represents SELL_NOW; valuation will handle which item

    # BUY_SEED — need cash
    for crop, cost in CROP_SEED_COST.items():
        if state.cash >= cost:
            cands.append({"action": f"BUY_SEED_{crop}", "type": "BUY_SEED", "crop": crop, "cost": cost, "reason": f"cash {state.cash:.0f} >= {cost}"})
            break  # One BUY_SEED candidate

    # BUY_LAND — need cash and not all unlocked
    if len(state.field_capacity) and state.field_capacity["unlocked"] < 4:
        # LAND_ORDER prices 1000,2000,4000
        prices = [1000,2000,4000]
        idx = state.field_capacity["unlocked"] - 1  # NW already, so next is 0
        if 0 <= idx < len(prices) and state.cash >= prices[idx]:
            cands.append({"action": "BUY_LAND", "type": "BUY_LAND", "cost": prices[idx], "reason": f"cash {state.cash:.0f} >= {prices[idx]}"})

    # Deduplicate to HOLD + at most one per type for valuation simplicity
    # Keep HOLD + first PLANT + first SELL + first BUY
    seen_types = set()
    filtered = []
    for c in cands:
        t = c["type"]
        if t == "HOLD":
            filtered.append(c)
        elif t not in seen_types:
            filtered.append(c)
            seen_types.add(t)
    return filtered
