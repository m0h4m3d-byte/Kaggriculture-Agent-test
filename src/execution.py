"""
execution.py — Phase 7 ExecutionFeasibility (separate from valuation)

Covers only information already established as relevant:
  field availability, seed/cash, shed capacity, worker availability, basic constraints
No complex path/geometry unless executor requires it.
"""
from typing import Dict, Any, Tuple

def check_feasibility(state, candidate: Dict[str, Any]) -> Tuple[bool, float, str]:
    """
    Returns (feasible, execution_cost, reason)
    feasibility is boolean; cost is additional worker/path cost if feasible.
    """
    typ = candidate.get("type", "")
    action = candidate.get("action", "")

    # HOLD always feasible, cost 0
    if typ == "HOLD":
        return True, 0.0, "always feasible"

    # PLANT: need empty, seed, cash
    if typ == "PLANT":
        if state.field_capacity["empty"] <= 0:
            return False, 0.0, "field full"
        crop = candidate.get("crop", "WHEAT")
        if state.seed_inventory.get(crop, 0) <= 0 and state.cash < 10:
            return False, 0.0, f"no seed {crop} and cash {state.cash:.0f} <10"
        # Shed not needed for planting
        # Worker cost: 1 worker-turn
        return True, 1.0, "needs 1 worker"

    # HARVEST: need harvestable and shed space
    if typ == "HARVEST":
        if state.shed_composition and sum(state.shed_composition.values()) >= 100:
            return False, 0.0, "shed full"
        # Need worker
        return True, 1.0, "needs 1 worker + shed space"

    # SELL: need shed item, feasibility is deterministic per B1 (cap 10, but we check per candidate)
    if typ == "SELL":
        item = candidate.get("item")
        qty = candidate.get("qty", 0)
        if state.shed_composition.get(item, 0) < qty:
            return False, 0.0, f"shed {item} {state.shed_composition.get(item,0)} < {qty}"
        # Cap 10 per turn — if qty>10, only 10 will execute, but still feasible partially
        # For feasibility, SELL is feasible if qty>0 and item in shed
        return True, 0.0, f"SELL {qty} {item} feasible, cap 10"

    # BUY_SEED / BUY_LAND: need cash
    if typ in ("BUY_SEED", "BUY_LAND"):
        cost = candidate.get("cost", 0)
        if state.cash < cost:
            return False, 0.0, f"cash {state.cash:.0f} < {cost}"
        return True, 0.0, "cash feasible"

    return True, 0.0, "default feasible"

def feasibility_for_candidates(state, candidates):
    """Return dict action -> (feasible, cost, reason)."""
    return {c["action"]: check_feasibility(state, c) for c in candidates}
