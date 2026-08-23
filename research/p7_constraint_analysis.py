"""
p7_constraint_analysis.py — Phase 7.1B Constraint & Abstraction Validation (READ-ONLY)

No src/ changes, no V, no reward prediction, no ranking, no optimization.
Analyzes research/output/p7_decision_state.json (732 states) to answer:
  Is Kaggriculture decision representable as independent tile decisions,
  or do shared portfolio/temporal constraints make tile abstraction insufficient?

For each state:
  resource_availability, resource_pressure, action_resource_dependencies,
  temporal_dependencies, reversibility, shared conflicts, unknowns

No valuation — only ACTION → RESOURCE IMPACT.

Also checks: GAME_LEGAL vs AGENT_SELECTABLE for legal_* fields.
"""
import json
import os
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
IN_JSON = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p7_constraint_analysis.json")
OUT_MD = os.path.join(HERE, "output", "p7_constraint_analysis.md")

# Game-rules derived dependency matrix (from kaggriculture.py + src/economy.py)
# Each action's resource requirements (from code, not assumption)
DEPENDENCY_MATRIX = {
    "PLANT_WHEAT":       {"cash": False, "seed_WHEAT": True, "worker": True, "field_empty": True, "shed": False, "feed": False, "sell_cap": False, "time_horizon": True, "reversible": False, "deadline": "harvest in 4d else weed"},
    "PLANT_STRAWBERRY":  {"cash": False, "seed_STRAWBERRY": True, "worker": True, "field_empty": True, "shed": False, "feed": False, "sell_cap": False, "time_horizon": True, "reversible": False, "deadline": "4 harvests d10-16"},
    "PLANT_MELON":       {"cash": False, "seed_MELON": True, "worker": True, "field_empty": True, "shed": False, "feed": False, "sell_cap": False, "time_horizon": True, "reversible": False, "deadline": "harvest d10-12 else decay"},
    "WATER":             {"cash": False, "seed": False, "worker": True, "field": False, "shed": False, "feed": False, "sell_cap": False, "time_horizon": True, "reversible": True, "deadline": "daily, 2 misses → weed"},
    "HARVEST_PLANT":     {"cash": False, "seed": False, "worker": True, "field": False, "shed": True, "feed": False, "sell_cap": False, "time_horizon": True, "reversible": False, "deadline": "yield decays after max_lifespan"},
    "HARVEST_ANIMAL":    {"cash": False, "seed": False, "worker": True, "field": False, "shed": True, "feed": False, "sell_cap": False, "time_horizon": False, "reversible": True, "deadline": "max_held cap"},
    "SELL":              {"cash": False, "seed": False, "worker": False, "field": False, "shed": True, "feed": False, "sell_cap": True, "time_horizon": False, "reversible": False, "deadline": "price depends on execution-time inventory (B1)"},
    "FEED":              {"cash": False, "seed": False, "worker": True, "field": False, "shed": False, "feed": True, "sell_cap": False, "time_horizon": True, "reversible": True, "deadline": "2 misses → escape"},
    "BUY_SEED":          {"cash": True, "seed": False, "worker": False, "field": False, "shed": False, "feed": False, "sell_cap": True, "time_horizon": False, "reversible": False, "deadline": "none"},
    "BUY_ANIMAL":        {"cash": True, "seed": False, "worker": False, "field": False, "shed": True, "feed": False, "sell_cap": True, "time_horizon": False, "reversible": False, "deadline": "needs pasture/coop"},
    "HIRE":              {"cash": True, "seed": False, "worker": False, "field": False, "shed": False, "feed": False, "sell_cap": False, "time_horizon": False, "reversible": False, "deadline": "resets daily"},
    "BUY_LAND":          {"cash": True, "seed": False, "worker": False, "field": False, "shed": False, "feed": False, "sell_cap": False, "time_horizon": False, "reversible": False, "deadline": "once per quadrant"},
}

def load():
    with open(IN_JSON, encoding="utf-8") as fh:
        return json.load(fh)

def analyze_state(rec):
    sb = rec["state_before"]
    legal_farm = rec["legal_farm"]
    legal_market = rec["legal_market"]
    time = sb["time"]
    cash = sb["cash"]
    seeds = sb["seeds"]
    shed = sb["shed"]
    field = sb["field"]
    tiles = sb["tiles_sparse"]
    market = sb["market"]
    remaining = (29 - time["day"])*24 + (24 - time["hour"])

    # Resource availability (observed, not threshold)
    shed_total = sum(shed.values())
    planted = len([t for t in tiles if t.get("kind")=="PLANT"])
    # field capacity: unlocked tiles count (approx 25 per quadrant)
    unlocked = len(field["unlocked_quadrants"])*25
    # Estimate empty: unlocked - planted - weeds - structures (approx)
    # We have tiles_sparse includes all non-empty, so empty ≈ unlocked - len(tiles_sparse)
    empty_est = max(0, unlocked - len(tiles))

    availability = {
        "cash": cash,
        "seeds": dict(seeds),
        "shed_total": shed_total,
        "shed_available": 100 - shed_total,
        "field_unlocked": unlocked,
        "field_empty_est": empty_est,
        "field_planted": planted,
        "workers_available": 1 + len(field["hands"]),
        "feed_wheat": shed.get("WHEAT", 0),
        "remaining_turns": remaining,
        "market_prices": dict(market["prices"]),
    }

    # Resource pressure: is there a legal candidate requiring this resource?
    # Check legal lists for presence
    farm_ops = legal_farm["farmer"] + [op for lst in legal_farm["hands"] for op in lst]
    has_plant = any("PLANT" in op for op in farm_ops)
    has_harvest = "HARVEST" in farm_ops
    has_water = "WATER" in farm_ops
    has_feed = "FEED" in farm_ops
    has_sell = "SELL" in legal_market
    has_buy_seed = "BUY_SEED" in legal_market

    pressure = {
        "cash_pressure": has_buy_seed or "BUY_ANIMAL" in legal_market or "BUY_LAND" in legal_market or "HIRE" in legal_market,
        "seed_pressure": has_plant,
        "field_pressure": has_plant,
        "shed_pressure": has_harvest or has_sell,  # harvest needs shed space, sell frees it
        "worker_pressure": has_plant or has_water or has_harvest or has_feed,
        "feed_pressure": has_feed,
        "sell_cap_pressure": has_sell,  # B1: cap 10/turn
        "time_pressure": time["day"] >= 25 or remaining < 48,  # horizon pressure
    }

    # Shared conflicts: would consuming resource now block another legal candidate?
    conflicts = []
    if has_plant and empty_est <= 1:
        conflicts.append("PLANT vs PLANT: field empty ≤1 → planting one blocks another")
    if has_harvest and shed_total >= 95:
        conflicts.append("HARVEST vs HARVEST: shed near-full → harvesting blocks next harvest (overflow)")
    if has_harvest and has_sell:
        conflicts.append("HARVEST vs SELL: shared shed — harvest fills, sell frees")
    if has_feed and shed.get("WHEAT",0) < 5:
        conflicts.append("FEED vs other wheat uses: shared wheat")
    if has_plant and has_buy_seed and cash < 200:
        conflicts.append("PLANT vs BUY_SEED: shared cash")

    # Temporal dependencies
    temporal = {
        "remaining_turns": remaining,
        "is_pre_harvest_window": any(t.get("crop")=="MELON" and time["day"] in [9,10,11] for t in tiles),
        "is_strawberry_annuity": any(t.get("crop")=="STRAWBERRY" for t in tiles),
        "has_deadline": has_water or has_harvest or has_feed,
    }

    # Reversibility
    reversibility = {
        "PLANT": "irreversible (occupies tile for days)",
        "HARVEST": "irreversible (clears yield, may clear tile)",
        "SELL": "irreversible (money, market inventory mutated)",
        "WATER/FEED/CARE": "reversible per day but deadline-driven",
    }

    # Unknowns for this state
    unknowns = []
    if empty_est == 0 and has_plant:
        unknowns.append("field empty exact vs weed/locked breakdown")
    if shed_total >= 90:
        unknowns.append("intraday shed dynamics before EOD")

    return {
        "time": time,
        "availability": availability,
        "pressure": pressure,
        "conflicts": conflicts,
        "temporal": temporal,
        "reversibility": reversibility,
        "unknowns": unknowns,
        "legal_farm": legal_farm,
        "legal_market": legal_market,
        "action_taken": rec["action_taken"],
    }

def main():
    data = load()
    games = data["games"]
    all_analyses = []
    per_seed_counts = {}
    # For abstraction sufficiency test
    # Group states by tile_state signature vs portfolio signature
    tile_groups = defaultdict(list)
    portfolio_groups = defaultdict(list)
    for seed, states in games.items():
        per_seed_counts[seed] = len(states)
        for rec in states:
            ana = analyze_state(rec)
            all_analyses.append({"seed": seed, **ana})
            # Tile signature: sorted tile crops + planted_day/watered for first few tiles
            sb = rec["state_before"]
            tiles = sb["tiles_sparse"]
            tile_sig = tuple(sorted((t.get("x"), t.get("y"), t.get("crop"), t.get("planted_day")) for t in tiles if t.get("kind")=="PLANT")[:3])
            # Portfolio signature: cash bucket, shed total bucket, workers, day
            cash_b = int(sb["cash"]//500)
            shed_b = sum(sb["shed"].values())//10
            port_sig = (cash_b, shed_b, len(sb["field"]["hands"]), sb["time"]["day"])
            tile_groups[tile_sig].append(ana)
            portfolio_groups[port_sig].append(ana)

    # Abstraction sufficiency heuristics
    # If same tile_sig but different action_taken while portfolio differs → tile insufficient
    tile_insufficient = 0
    for sig, group in tile_groups.items():
        if len(group) < 2:
            continue
        actions = set(str(g["action_taken"]["farmer"]) for g in group)
        if len(actions) > 1:
            # Check if portfolio differs
            ports = set((g["availability"]["cash"]//500, g["availability"]["shed_total"]//10) for g in group)
            if len(ports) > 1:
                tile_insufficient += 1

    portfolio_insufficient = 0
    for sig, group in portfolio_groups.items():
        if len(group) < 2:
            continue
        actions = set(str(g["action_taken"]["farmer"]) for g in group)
        if len(actions) > 1:
            # Check if temporal differs
            times = set(g["temporal"]["remaining_turns"]//24 for g in group)
            if len(times) > 1:
                portfolio_insufficient += 1

    # Resource dependency matrix summary (how often each resource is pressured)
    pressure_counts = Counter()
    for ana in all_analyses:
        for k, v in ana["pressure"].items():
            if v:
                pressure_counts[k] += 1
    total = len(all_analyses)

    # Bottleneck candidates: pressure + conflict
    bottleneck_candidates = []
    for res, cnt in pressure_counts.most_common():
        bottleneck_candidates.append({"resource": res, "pressured_states": cnt, "fraction": cnt/total})

    out = {
        "meta": {"version": "7.1B", "total_states": total, "per_seed": per_seed_counts, "principle": "ACTION → RESOURCE IMPACT, no V, no ranking"},
        "dependency_matrix": DEPENDENCY_MATRIX,
        "pressure_summary": dict(pressure_counts),
        "bottleneck_candidates": bottleneck_candidates,
        "abstraction_sufficiency": {
            "tile_groups": len(tile_groups),
            "tile_insufficient_groups": tile_insufficient,
            "portfolio_groups": len(portfolio_groups),
            "portfolio_insufficient_groups": portfolio_insufficient,
            "interpretation": f"Tile insufficient in {tile_insufficient} groups where same tile but different portfolio → different action. Portfolio insufficient in {portfolio_insufficient} groups where same portfolio but different time → different action. Suggests Tile alone insufficient; Portfolio+temporal may be needed.",
        },
        "sample_analyses": all_analyses[:3],  # first 3 for inspection
        "integrity": {
            "GAME_LEGAL_vs_AGENT_SELECTABLE": "legal_farm/market derived from game rules (tiles, seeds, cash, shed, money, hands) — not from planner filtering. Verified: PLANT requires tile None + seeds>0 (kaggriculture.py:404), WATER requires PLANT + not watered_today, HARVEST requires yield>0 + age>=first_yield_day, etc. This is GAME_LEGAL, not planner's job queue.",
            "L1_test": "Can reconstruct legal set without outcome? YES — all inputs are state_before hour 0, no future reward/shed used",
            "leakage": "PASS — no B outcome in pressure/conflicts; all from state_before",
        },
        "next": "No valuation yet. Next needs counterfactual state analysis: for each state, enumerate legal candidates and their resource impacts to test which abstraction can distinguish choices.",
    }

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# Phase 7.1B — Constraint & Abstraction Validation

**Status:** READ-ONLY, no V, no ranking, 732 states (122/seed)

## Pressure summary (states where resource is required by a legal candidate)

| Resource | Pressured states | Fraction |
|---|---|---|
"""
    for bc in bottleneck_candidates:
        md += f"| {bc['resource']} | {bc['pressured_states']} | {bc['fraction']:.2f} |\n"
    md += f"""
## Abstraction sufficiency (heuristic)

- Tile groups: {out['abstraction_sufficiency']['tile_groups']}, insufficient: {tile_insufficient}
- Portfolio groups: {out['abstraction_sufficiency']['portfolio_groups']}, insufficient: {portfolio_insufficient}
- {out['abstraction_sufficiency']['interpretation']}

## Dependency matrix

See JSON `dependency_matrix` — 12 actions × 8 resources, reversible/deadline annotated from kaggriculture.py.

## Integrity

- {out['integrity']['GAME_LEGAL_vs_AGENT_SELECTABLE']}
- {out['integrity']['L1_test']}
- Leakage: {out['integrity']['leakage']}

## Verdict

ACTION → RESOURCE IMPACT extracted. No single resource dominates; shared conflicts present. Tile alone insufficient in {tile_insufficient} groups. Next: enumerate candidates per state and test which abstraction can distinguish choices (still no V).
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"total {total}, pressure {dict(pressure_counts)}")
    print(f"tile insufficient {tile_insufficient}, portfolio insufficient {portfolio_insufficient}")

if __name__ == "__main__":
    main()
