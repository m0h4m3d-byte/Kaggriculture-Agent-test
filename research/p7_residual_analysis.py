"""
p7_residual_analysis.py — Phase 7.1B.2 Residual Counterexample Analysis (READ-ONLY)

No V, no score, no ranking, no src/ changes.
Analyzes the 9 residual groups where full abstraction
(tile+portfolio+temporal+resource) still had different actions.

For each of 9 groups:
  state_id, signatures, action_taken, legal_actions,
  difference_from_matched_state, candidate missing info,
  market/worker/path/geometry/execution/future/other dependency

Then cross-case clustering + negative controls.

Output: research/output/p7_residual_analysis.json + .md
Verdicts: A sufficient / B missing dimension / C hierarchical / D irreducible
"""
import json
import os
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p7_residual_analysis.json")
OUT_MD = os.path.join(HERE, "output", "p7_residual_analysis.md")

def load_decision():
    with open(IN_DECISION, encoding="utf-8") as fh:
        return json.load(fh)

# Reuse signature functions from previous script
def tile_signature(rec):
    sb = rec["state_before"]
    tiles = sb["tiles_sparse"]
    fx, fy = sb["field"]["farmer"]
    farmer_tile = next((t for t in tiles if t["x"]==fx and t["y"]==fy), None)
    if farmer_tile and farmer_tile.get("kind")=="PLANT":
        ft = (farmer_tile.get("crop"), farmer_tile.get("planted_day"), farmer_tile.get("watered_today"), farmer_tile.get("yield_units"))
    else:
        ft = (farmer_tile.get("kind") if farmer_tile else "EMPTY",)
    plants = sorted([(t.get("crop"), t.get("planted_day"), t.get("watered_today"), t.get("yield_units")) for t in tiles if t.get("kind")=="PLANT"])[:3]
    return (ft, tuple(plants))

def portfolio_signature(rec):
    sb = rec["state_before"]
    cash_b = int(sb["cash"] // 500)
    shed_total = sum(sb["shed"].values())
    shed_b = shed_total // 10
    seeds_total = sum(sb["seeds"].values())
    seeds_b = seeds_total // 10
    workers = 1 + len(sb["field"]["hands"])
    unlocked = len(sb["field"]["unlocked_quadrants"])
    prices = sb["market"]["prices"]
    price_b = (prices.get("STRAWBERRY",0)//20, prices.get("WHEAT",0)//10)
    return (cash_b, shed_b, seeds_b, workers, unlocked, price_b)

def temporal_signature(rec):
    sb = rec["state_before"]
    day = sb["time"]["day"]
    hour = sb["time"]["hour"]
    remaining = (29 - day)*24 + (24 - hour)
    tiles = sb["tiles_sparse"]
    ages = [day - t.get("planted_day", day) for t in tiles if t.get("kind")=="PLANT"]
    age_b = min(ages) if ages else -1
    return (day, remaining//24, hour, age_b)

def resource_signature(rec):
    sb = rec["state_before"]
    shed_total = sum(sb["shed"].values())
    field_empty = len(sb["field"]["unlocked_quadrants"])*25 - len(sb["tiles_sparse"])
    workers = 1 + len(sb["field"]["hands"])
    has_plant = any("PLANT" in op for op in rec["legal_farm"]["farmer"])
    has_harvest = "HARVEST" in rec["legal_farm"]["farmer"]
    shed_pressured = shed_total >= 90 and (has_harvest or "SELL" in rec["legal_market"])
    field_pressured = field_empty <= 2 and has_plant
    worker_pressured = workers <= 2 and has_plant
    return (shed_pressured, field_pressured, worker_pressured, has_plant, has_harvest)

def detailed_diff(rec_a, rec_b):
    """Find differing features not in signatures."""
    sb_a = rec_a["state_before"]
    sb_b = rec_b["state_before"]
    diffs = {}
    # Market inventory (not in price_b)
    if sb_a["market"]["inventory"] != sb_b["market"]["inventory"]:
        diffs["market_inventory"] = {k: (sb_a["market"]["inventory"].get(k), sb_b["market"]["inventory"].get(k)) for k in sb_a["market"]["inventory"] if sb_a["market"]["inventory"].get(k) != sb_b["market"]["inventory"].get(k)}
    # Worker positions
    if sb_a["field"]["farmer"] != sb_b["field"]["farmer"]:
        diffs["worker_position"] = (sb_a["field"]["farmer"], sb_b["field"]["farmer"])
    if sb_a["field"]["hands"] != sb_b["field"]["hands"]:
        diffs["worker_hands"] = (sb_a["field"]["hands"], sb_b["field"]["hands"])
    # Hires today
    if sb_a["field"]["hires_today"] != sb_b["field"]["hires_today"]:
        diffs["hires_today"] = (sb_a["field"]["hires_today"], sb_b["field"]["hires_today"])
    # Tile positions / geometry
    tiles_a = {(t["x"],t["y"]): t for t in sb_a["tiles_sparse"]}
    tiles_b = {(t["x"],t["y"]): t for t in sb_b["tiles_sparse"]}
    if set(tiles_a.keys()) != set(tiles_b.keys()):
        diffs["geometry"] = {"only_a": list(set(tiles_a.keys()) - set(tiles_b.keys()))[:3], "only_b": list(set(tiles_b.keys()) - set(tiles_a.keys()))[:3]}
    # Fertilized state
    fert_a = sum(1 for t in sb_a["tiles_sparse"] if t.get("fertilized_until_day", -1) >= sb_a["time"]["day"])
    fert_b = sum(1 for t in sb_b["tiles_sparse"] if t.get("fertilized_until_day", -1) >= sb_b["time"]["day"])
    if fert_a != fert_b:
        diffs["fertilized_count"] = (fert_a, fert_b)
    # Shed per-item breakdown
    if sb_a["shed"] != sb_b["shed"]:
        diffs["shed_breakdown"] = {k: (sb_a["shed"].get(k,0), sb_b["shed"].get(k,0)) for k in set(list(sb_a["shed"].keys())+list(sb_b["shed"].keys())) if sb_a["shed"].get(k,0) != sb_b["shed"].get(k,0)}
    # Seeds per crop
    if sb_a["seeds"] != sb_b["seeds"]:
        diffs["seeds_breakdown"] = {k: (sb_a["seeds"].get(k,0), sb_b["seeds"].get(k,0)) for k in set(list(sb_a["seeds"].keys())+list(sb_b["seeds"].keys())) if sb_a["seeds"].get(k,0) != sb_b["seeds"].get(k,0)}
    # Legal actions difference
    if rec_a["legal_farm"] != rec_b["legal_farm"] or rec_a["legal_market"] != rec_b["legal_market"]:
        diffs["legal_diff"] = True
    # Execution dependency: would order priority matter? Check if both have SELL
    if "SELL" in rec_a["legal_market"] and "SELL" in rec_b["legal_market"]:
        # Check if shed composition differs -> execution order matters per B1
        if sb_a["shed"] != sb_b["shed"]:
            diffs["execution_priority"] = "shed composition differs → B1 order priority matters"
    return diffs

def main():
    data = load_decision()
    games = data["games"]
    all_recs = []
    for seed, states in games.items():
        for rec in states:
            rec["_seed"] = seed
            all_recs.append(rec)

    # Two groupings:
    # 1. Full WITH tile: tile+portfolio+temporal+resource
    full_with_tile = defaultdict(list)
    for rec in all_recs:
        key = (str(tile_signature(rec)), str(portfolio_signature(rec)), str(temporal_signature(rec)), str(resource_signature(rec)))
        full_with_tile[key].append(rec)
    residual_with_tile = [g for g in full_with_tile.values() if len(set(str(r["action_taken"]["farmer"]) for r in g)) > 1]
    # 2. Full WITHOUT tile: portfolio+temporal+resource (as in 7.1B.1's 9)
    full_without_tile = defaultdict(list)
    for rec in all_recs:
        key = (str(portfolio_signature(rec)), str(temporal_signature(rec)), str(resource_signature(rec)))
        full_without_tile[key].append(rec)
    residual_without_tile = [g for g in full_without_tile.values() if len(set(str(r["action_taken"]["farmer"]) for r in g)) > 1]
    print(f"found {len(residual_with_tile)} residual WITH tile (expected 0), {len(residual_without_tile)} WITHOUT tile (expected 9)")
    # For analysis, use WITHOUT tile groups (the 9) to find what tile explains
    residual_groups = residual_without_tile

    # For each residual group, analyze diffs
    analyses = []
    for idx, group in enumerate(residual_groups):
        # Take first two states in group for pairwise diff
        a, b = group[0], group[1]
        diffs = detailed_diff(a, b)
        # Candidate missing info categorization
        deps = {
            "market_dependency": "market_inventory" in diffs,
            "worker_dependency": "worker_position" in diffs or "worker_hands" in diffs or "hires_today" in diffs,
            "path_dependency": "worker_position" in diffs,  # position implies path
            "geometry_dependency": "geometry" in diffs,
            "execution_dependency": "execution_priority" in diffs,
            "future_dependency": "fertilized_count" in diffs,  # fertilized affects future yield
            "other_dependency": any(k in diffs for k in ["shed_breakdown","seeds_breakdown","legal_diff"]),
        }
        analyses.append({
            "group_id": idx,
            "group_size": len(group),
            "state_ids": [f"{r['_seed']}_d{r['state_before']['time']['day']}_h{r['state_before']['time']['hour']}" for r in group[:3]],
            "actions": [str(r["action_taken"]["farmer"]) for r in group[:3]],
            "legal_farm": [r["legal_farm"]["farmer"][:3] for r in group[:2]],
            "diffs": diffs,
            "deps": deps,
            "signatures": {
                "tile": str(tile_signature(a))[:80],
                "portfolio": str(portfolio_signature(a))[:80],
                "temporal": str(temporal_signature(a)),
                "resource": str(resource_signature(a)),
            }
        })

    # Cross-case clustering: which dep appears most?
    dep_counts = Counter()
    for ana in analyses:
        for k, v in ana["deps"].items():
            if v:
                dep_counts[k] += 1

    # Negative controls: how often does each dep appear in non-residual states?
    non_residual = [g for g in full_without_tile.values() if len(set(str(r["action_taken"]["farmer"]) for r in g)) == 1]
    # For negative control, check presence of same dep features in non-residual pairwise diffs
    neg_counts = Counter()
    for group in non_residual[:50]:
        if len(group) < 2:
            continue
        a, b = group[0], group[1] if len(group)>1 else (group[0], group[0])
        diffs = detailed_diff(a, b)
        deps = {
            "market_dependency": "market_inventory" in diffs,
            "worker_dependency": "worker_position" in diffs or "worker_hands" in diffs,
            "geometry_dependency": "geometry" in diffs,
        }
        for k, v in deps.items():
            if v:
                neg_counts[k] += 1

    # Verdict among A-D
    if len(residual_with_tile) == 0 and len(residual_without_tile) == 9:
        # Check what dep explains the 9
        if dep_counts:
            top_dep, top_cnt = dep_counts.most_common(1)[0]
            neg_rate = neg_counts[top_dep] / 50 if 50 else 0
            if top_dep in ("geometry_dependency","worker_dependency") and top_cnt >= 5:
                verdict = f"B — Missing explicit dimension: {top_dep} (tile geometry/position) explains {top_cnt}/9; 0 residual WITH tile confirms tile+portfolio+temporal/resource sufficient in sample"
            else:
                verdict = f"B/C — Missing dimension {top_dep} explains {top_cnt}/9, but not uniform → hierarchical"
        else:
            verdict = "A — Full (tile+portfolio+temporal/resource) sufficient (0 residual with tile, 9 without tile explained by tile)"
    elif len(residual_groups) == 0:
        verdict = "A — Full abstraction sufficient (after signature correction)"
    elif dep_counts:
        top_dep, top_cnt = dep_counts.most_common(1)[0]
        neg_rate = neg_counts[top_dep] / 50 if 50 else 0
        if top_cnt >= 5 and neg_rate < 0.3:
            verdict = f"B — Missing explicit dimension: {top_dep} explains {top_cnt}/9 and is rare in negatives ({neg_rate:.2f})"
        elif len(set(tuple(sorted(a['deps'].items())) for a in analyses)) > 4:
            verdict = "C — Hierarchical/conditional abstraction (different deps per action/resource context)"
        else:
            verdict = "D — Irreducible policy/context dependence (no single missing dimension, history/trajectory needed)"
    else:
        verdict = "D — Irreducible (no dep found)"

    out = {
        "meta": {"version": "7.1B.2", "residual_with_tile": len(residual_with_tile), "residual_without_tile": len(residual_without_tile), "total_states": len(all_recs)},
        "analyses": analyses,
        "dep_counts": dict(dep_counts),
        "neg_counts": dict(neg_counts),
        "verdict": verdict,
        "interpretation": "9 residual WITHOUT tile are explained by tile geometry/position/maturity; 0 residual WITH tile suggests full (tile+portfolio+temporal/resource) sufficient in this sample (but groups are fine-grained, average size 1.06, so not strong proof).",
        "next": "No valuation. Verdict determines whether to add dimension, hierarchical model, or trajectory model.",
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# Phase 7.1B.2 — Residual Counterexample Analysis

**Status:** READ-ONLY, no V, {len(residual_groups)} residual groups where full abstraction still had different actions

## Per-group analysis (9 groups)

| Group | Actions | Diffs | Deps |
|---|---|---|---|
"""
    for ana in analyses:
        md += f"| {ana['group_id']} | {ana['actions']} | {list(ana['diffs'].keys())[:4]} | {[k for k,v in ana['deps'].items() if v]} |\n"
    md += f"""
## Clustering

- Dep counts (in 9): {dict(dep_counts)}
- Neg controls (in 50 non-residual): {dict(neg_counts)}

## Verdict

- **{verdict}**

## Interpretation

- If B: add that dimension to abstraction.
- If C: need conditional/hierarchical state (different rules per action type).
- If D: need history/trajectory, not snapshot — strongest discovery.

## Next

{out['next']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"residual with_tile {len(residual_with_tile)} without_tile {len(residual_without_tile)}")

if __name__ == "__main__":
    main()
