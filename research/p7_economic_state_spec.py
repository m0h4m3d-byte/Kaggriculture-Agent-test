"""
p7_economic_state_spec.py — Phase 7.1C.8 Economic State Specification (READ-ONLY)

No V, no valuation.
Transforms C.7 verdict (defensible joint state) into explicit spec.

Output: p7_economic_state_spec.json + P7_ECONOMIC_STATE_SPEC.md
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "output", "p7_economic_state_spec.json")
OUT_MD = os.path.join(HERE, "output", "P7_ECONOMIC_STATE_SPEC.md")

FIELDS = [
    # Production
    {"field": "crop_composition", "source": "tiles_sparse crop counts", "classification": "OBSERVED", "semantic": "CROPS max_yield_day/first_yield_day determines yield opportunities", "relevance": "determines remaining harvests", "uncertainty": "low — exact at hour 0"},
    {"field": "planted_tiles", "source": "tiles_sparse positions", "classification": "OBSERVED", "semantic": "field capacity + location for yield", "relevance": "PLANT feasibility + yield", "uncertainty": "low"},
    {"field": "maturity_age", "source": "day - planted_day", "classification": "DERIVED", "semantic": "age determines yield window (kaggriculture.py: window_start = (max_yield_day+1)//2)", "relevance": "harvest eligibility", "uncertainty": "low"},
    {"field": "yield_units", "source": "tiles_sparse yield_units", "classification": "OBSERVED", "semantic": "current harvestable amount", "relevance": "immediate HARVEST value", "uncertainty": "low"},
    {"field": "fertilization", "source": "fertilized_until_day", "classification": "OBSERVED", "semantic": "bonus +1 if watered during window (kaggriculture.py: bonus 2 if fertilized)", "relevance": "yield bonus", "uncertainty": "low"},
    {"field": "production_deadlines", "source": "max_lifespan_step", "classification": "DERIVED", "semantic": "decay after max_lifespan", "relevance": "horizon for harvest", "uncertainty": "low"},
    # Portfolio
    {"field": "cash", "source": "farms[0].money hour 0", "classification": "OBSERVED", "semantic": "LAND 1000/2000/4000, seed 10/100, hire fib", "relevance": "BUY legality", "uncertainty": "low"},
    {"field": "shed_composition", "source": "private.shed hour 0", "classification": "OBSERVED", "semantic": "capacity 100, overflow at EOD", "relevance": "SELL/HARVEST feasibility + realization", "uncertainty": "low at hour 0, intraday unknown"},
    {"field": "seed_inventory", "source": "private.seeds hour 0 (A1)", "classification": "OBSERVED", "semantic": "PLANT requires seed", "relevance": "L1 legality — blocking", "uncertainty": "low (now observed)"},
    {"field": "field_capacity", "source": "unlocked_quadrants *25", "classification": "DERIVED", "semantic": "NW 25 + NE/SW/SE 25 each", "relevance": "PLANT feasibility", "uncertainty": "low"},
    {"field": "animal_feed_state", "source": "animals, fed_today, consecutive_unfed", "classification": "OBSERVED", "semantic": "2 misses → escape, 1 wheat/day", "relevance": "FEED legality", "uncertainty": "low"},
    # Market
    {"field": "current_prices", "source": "market.prices hour 0", "classification": "OBSERVED", "semantic": "MARKET_PARAMS base/I0/T + price(inv)", "relevance": "SELL value", "uncertainty": "low"},
    {"field": "market_inventory", "source": "market.inventory", "classification": "OBSERVED", "semantic": "price = f(inventory), town consumes", "relevance": "price evolution", "uncertainty": "low"},
    {"field": "sell_mechanics", "source": "B1: cap 10/player/turn, order matters, per-unit price, overflow EOD", "classification": "DERIVED (code)", "semantic": "kaggriculture.py:538-615 deterministic", "relevance": "SELL realization", "uncertainty": "low — deterministic"},
    # Temporal
    {"field": "day_hour", "source": "obs.day/hour", "classification": "OBSERVED", "semantic": "30 days *24, liquidation 27", "relevance": "horizon", "uncertainty": "low"},
    {"field": "remaining_horizon", "source": "derived (29-day)*24", "classification": "DERIVED", "semantic": "remaining turns for maturity", "relevance": "PLANT requires 4-16 days", "uncertainty": "low"},
    {"field": "maturity_deadlines", "source": "planted_day + max_yield_day", "classification": "DERIVED", "semantic": "harvest window", "relevance": "temporal feasibility", "uncertainty": "low"},
]

OUTSIDE = [
    {"field": "worker_positions", "reason": "execution/navigation, not economic value; affects path cost but not yield/price", "where": "ExecutionState"},
    {"field": "path_cost", "reason": "movement cost, execution feasibility, not production value", "where": "ExecutionState"},
    {"field": "geometry_detailed", "reason": "tile adjacency for movement, not economic", "where": "ExecutionState"},
    {"field": "history_trajectory", "reason": "not required by current evidence (B.3 history 0/21, C.7 insufficient)", "where": "not in EconomicState"},
    {"field": "hands_task_queue", "reason": "planner queue, execution layer", "where": "ExecutionState"},
]

SEPARATION = {
    "EconomicState": "Production+Portfolio+Market+Temporal — for valuation (what is worth doing?)",
    "ExecutionState": "Workers, geometry, path, legal_farm details — for feasibility/cost (can we do it? at what movement cost?)",
    "interface": "EconomicState proposes ranked economic candidates; ExecutionState filters by feasibility and adds execution cost; no V includes worker position directly",
}

def main():
    out = {
        "meta": {"version": "7.1C.8", "verdict": "DEFENSIBLE JOINT ECONOMIC STATE — not proven minimal, but removing any component not proven safe"},
        "economic_state": FIELDS,
        "outside_economic_state": OUTSIDE,
        "separation": SEPARATION,
        "uncertainty_summary": "All fields low uncertainty at hour 0 except shed intraday (needs EOD) — no inferred thresholds",
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    md = f"""# P7 Economic State Specification

**Status:** READ-ONLY, defensible joint state (C.7), no V

## Verdict

- **{out['meta']['verdict']}**
- Production+Portfolio+Market+Temporal must stay together until proven safe to remove.

## EconomicState fields

| Field | Source | Class | Semantic | Relevance | Uncertainty |
|---|---|---|---|---|---|
"""
    for fld in FIELDS:
        md += f"| {fld['field']} | {fld['source']} | {fld['classification']} | {fld['semantic'][:40]} | {fld['relevance']} | {fld['uncertainty']} |\n"
    md += f"""
## Outside EconomicState

| Field | Reason | Where |
|---|---|---|
"""
    for fld in OUTSIDE:
        md += f"| {fld['field']} | {fld['reason']} | {fld['where']} |\n"
    md += f"""
## Separation

- **EconomicState:** {SEPARATION['EconomicState']}
- **ExecutionState:** {SEPARATION['ExecutionState']}
- **Interface:** {SEPARATION['interface']}

## Next

EconomicState is now specified — next is valuation on this state, with execution cost separate.
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"fields {len(FIELDS)}, outside {len(OUTSIDE)}")

if __name__ == "__main__":
    main()
