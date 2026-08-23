"""
decision_engine.py — Phase 7 DecisionEngine (LEGAL → VALUE → FEASIBILITY → COST → SELECT)

Orchestrates EconomicState → Candidates → Valuation → Feasibility → Selection.
Includes deterministic B1 SELL mechanics, HOLD/CONTINUE as real candidate.

No worker position/path inside valuation; execution cost separate.
"""
from typing import List, Dict, Any
from src.economic_state import EconomicState
from src.candidate import generate_candidates
from src.valuation import valuations_for_candidates
from src.execution import feasibility_for_candidates

def decide(economic_state: EconomicState, candidates: List[Dict[str, Any]] = None):
    """
    Full decision pipeline.
    Returns dict with selected action and trace for debugging.
    """
    if candidates is None:
        candidates = generate_candidates(economic_state)

    # LEGALITY already done via candidate generation

    # ECONOMIC VALUE (M2.1 per-tile)
    valuations = valuations_for_candidates(economic_state, candidates)

    # EXECUTION FEASIBILITY / COST
    feas = feasibility_for_candidates(economic_state, candidates)

    # Filter to feasible
    feasible_cands = [c for c in candidates if feas[c["action"]][0]]

    # If none feasible (should not happen, HOLD is always feasible), fallback to HOLD
    if not feasible_cands:
        feasible_cands = [c for c in candidates if c["type"]=="HOLD"]
        if not feasible_cands:
            return {"selected": None, "valuations": valuations, "feasibility": feas, "candidates": candidates}

    # Terminal liquidation: at day >=27, SELL is mandatory if shed has items (per game, unsold inventory = 0 value)
    day = economic_state.day_hour["day"]
    if day >= 27:
        sell_cands = [c for c in feasible_cands if c["type"] == "SELL"]
        if sell_cands and sum(economic_state.shed_composition.values()) > 0:
            # Pick SELL with highest valuation (most valuable item)
            best_sell = max(sell_cands, key=lambda c: valuations.get(c["action"], 0))
            return {
                "selected": best_sell,
                "valuations": valuations,
                "feasibility": feas,
                "candidates": candidates,
                "economic_state": economic_state,
                "confidence": "high",
                "delta": float("inf"),
            }

    # SELECT: max economic value among feasible, tie-break by lower execution cost
    # LEGAL → VALUE → FEASIBILITY → COST → SELECT
    # Phase 7.4: add confidence/uncertainty — conservative fallback if delta small
    best = None
    second_val = float("-inf")
    best_val = float("-inf")
    best_cost = float("inf")
    for c in feasible_cands:
        act = c["action"]
        val = valuations.get(act, 0)
        cost = feas[act][1]
        if val > best_val or (val == best_val and cost < best_cost):
            second_val = best_val
            best = c
            best_val = val
            best_cost = cost
        elif val > second_val:
            second_val = val

    # Confidence: deterministic, semantic threshold (conservative)
    # For PLANT vs HOLD, need large delta to be confident (field opportunity + seed cost)
    # Use 500 as conservative threshold (approx value of one harvest) — not tuned on failures, but semantic: need clear win
    confidence = "high"
    delta = best_val - second_val if second_val != float("-inf") else float("inf")
    if best and best["type"] == "PLANT":
        if delta < 500:
            confidence = "low"
    elif best and best["type"] == "HOLD":
        if delta < 500:
            confidence = "low"
    # SELL vs HOLD at non-terminal: delta threshold 0, but keep high if shed has items
    # For now, keep as high if delta >0

    return {
        "selected": best,
        "valuations": valuations,
        "feasibility": feas,
        "candidates": candidates,
        "economic_state": economic_state,
        "confidence": confidence,
        "delta": delta,
    }

def decide_from_obs(obs):
    """Convenience: obs → EconomicState → decision."""
    from src.economic_state import build_economic_state
    state = build_economic_state(obs)
    return decide(state)
