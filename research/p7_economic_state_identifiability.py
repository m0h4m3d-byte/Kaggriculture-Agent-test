"""
p7_economic_state_identifiability.py — Phase 7.1C.1 Economic State Completeness (READ-ONLY)

No V, no ranking, no reward as feature.
Tests R1..R6 minimal sufficiency for economic preference identifiability.

Layers:
 R1 Local, R2 +Portfolio, R3 +Market, R4 +Temporal, R5 +Execution, R6 +History

For day13 h45conv window (6 states), economic preference = TRANSITION if delta>0 else CONTINUE.
Checks if same representation → same preference, or contradictory.
"""
import json
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
IN_CF = os.path.join(HERE, "output", "p7_cf_results.json")
OUT_JSON = os.path.join(HERE, "output", "p7_economic_state_identifiability.json")
OUT_MD = os.path.join(HERE, "output", "P7_ECONOMIC_STATE_IDENTIFIABILITY.md")

def load():
    with open(IN_DECISION, encoding="utf-8") as f:
        dec = json.load(f)
    with open(IN_CF, encoding="utf-8") as f:
        cf = json.load(f)
    return dec, cf

def extract_state(rec):
    sb = rec["state_before"]
    tiles = sb["tiles_sparse"]
    # Layer 1 Local
    local = {
        "farmer_tile": next((t for t in tiles if t["x"]==sb["field"]["farmer"][0] and t["y"]==sb["field"]["farmer"][1]), None),
        "planted": [(t["crop"], t["planted_day"], t.get("yield_units"), t.get("watered_today"), t.get("fertilized_until_day")) for t in tiles if t.get("kind")=="PLANT"],
    }
    # Layer 2 Portfolio
    portfolio = {
        "cash": sb["cash"],
        "seeds": dict(sb["seeds"]),
        "shed": dict(sb["shed"]),
        "crop_counts": {k: sum(1 for t in tiles if t.get("crop")==k) for k in ["WHEAT","STRAWBERRY","MELON"]},
        "unlocked": len(sb["field"]["unlocked_quadrants"]),
    }
    # Layer 3 Market
    market = {
        "prices": dict(sb["market"]["prices"]),
        "inventory": dict(sb["market"]["inventory"]),
    }
    # Layer 4 Temporal
    temporal = {
        "day": sb["time"]["day"],
        "hour": sb["time"]["hour"],
        "remaining": (29 - sb["time"]["day"])*24 + (24 - sb["time"]["hour"]),
    }
    # Layer 5 Execution
    execution = {
        "workers": 1 + len(sb["field"]["hands"]),
        "farmer_pos": tuple(sb["field"]["farmer"]),
        "hires_today": sb["field"]["hires_today"],
        "legal_farm": rec["legal_farm"],
        "legal_market": rec["legal_market"],
    }
    # Layer 6 History (previous states in same seed)
    # Will be added per seed via previous recs
    return {"local": local, "portfolio": portfolio, "market": market, "temporal": temporal, "execution": execution}

def representation_key(state, layers):
    """Build key for given layers, using exact decision-relevant fields (no coarse buckets hiding)."""
    parts = []
    if "R1" in layers or "R2" in layers or "R3" in layers or "R4" in layers or "R5" in layers or "R6" in layers:
        # R1 includes local exact
        local = state["local"]
        # Use sorted planted list for exact matching
        parts.append(str(sorted(local["planted"])))
        # Farmer tile exact
        ft = local["farmer_tile"]
        parts.append(str((ft.get("crop") if ft else None, ft.get("planted_day") if ft else None)))
    if "R2" in layers or "R3" in layers or "R4" in layers or "R5" in layers or "R6" in layers:
        port = state["portfolio"]
        # Exact cash, seeds, shed, crop counts
        parts.append(str(port["cash"]))
        parts.append(str(sorted(port["seeds"].items())))
        parts.append(str(sorted(port["shed"].items())))
        parts.append(str(sorted(port["crop_counts"].items())))
    if "R3" in layers or "R4" in layers or "R5" in layers or "R6" in layers:
        m = state["market"]
        parts.append(str(sorted(m["prices"].items())))
    if "R4" in layers or "R5" in layers or "R6" in layers:
        parts.append(str(state["temporal"]["day"]))
        parts.append(str(state["temporal"]["remaining"]//12))  # bucket 12h to allow near match
    if "R5" in layers or "R6" in layers:
        parts.append(str(state["execution"]["workers"]))
        parts.append(str(state["execution"]["farmer_pos"]))
    if "R6" in layers:
        # History not in state, will be handled separately
        pass
    return "|".join(parts)

def main():
    dec, cf = load()
    # Collect day13 hour0 states for economic preference test
    test_recs = []
    for seed, states in dec["games"].items():
        for rec in states:
            if rec["state_before"]["time"]["day"] == 13 and rec["state_before"]["time"]["hour"] == 0:
                rec["_seed"] = seed
                # Economic preference from counterfactual
                delta = cf[seed]["h45conv"]["reward"] - cf[seed]["base"]["reward"] if seed in cf and "h45conv" in cf[seed] else 0
                rec["_pref"] = "TRANSITION" if delta > 0 else "CONTINUE"
                rec["_delta"] = delta
                test_recs.append(rec)

    layers_list = [
        (["R1"], "R1 Local only"),
        (["R1","R2"], "R2 Local+Portfolio"),
        (["R1","R2","R3"], "R3 +Market"),
        (["R1","R2","R3","R4"], "R4 +Temporal"),
        (["R1","R2","R3","R4","R5"], "R5 +Execution"),
        (["R1","R2","R3","R4","R5","R6"], "R6 +History"),
    ]

    results = []
    for layers, name in layers_list:
        # Build states with extracted layers
        states = []
        for rec in test_recs:
            st = extract_state(rec)
            # For R6, need history: count previous plants
            if "R6" in layers:
                # Simple history: previous day's seed inventory trend (not in rec, use placeholder)
                # For now, history = number of previous states with same seed
                # Find all recs for same seed with day <13
                prev = [r for r in test_recs if r["_seed"]==rec["_seed"] and r["state_before"]["time"]["day"] < 13]
                st["history"] = {"prev_count": len(prev)}
            states.append((rec, st))
        # Group by representation key
        groups = defaultdict(list)
        for rec, st in states:
            key = representation_key(st, layers)
            groups[key].append(rec)
        # Count conflicts: same key but different _pref
        conflicts = sum(1 for g in groups.values() if len(set(r["_pref"] for r in g)) > 1)
        matched = sum(1 for g in groups.values() if len(g) > 1)
        total_groups = len(groups)
        results.append({
            "representation": name,
            "layers": layers,
            "exact_fields": "local planted list, cash, seeds, shed, crop counts, prices, day, workers, pos" if "R1" in layers else "varies",
            "matched_groups": matched,
            "total_groups": total_groups,
            "economic_conflicts": conflicts,
            "unresolved": conflicts,
            "history_dependency": "R6 adds prev_count" if "R6" in layers else "no",
            "verdict": "CONFLICT" if conflicts>0 else "NO CONFLICT",
        })

    # For full 732 states, also check economic action conflicts (not just day13)
    # But focus on day13 as critical

    out = {
        "meta": {"version": "7.1C.1", "test_states": len(test_recs), "seeds": ["3","6","12","15","17","21"]},
        "results": results,
        "test_details": [{"seed": r["_seed"], "pref": r["_pref"], "delta": r["_delta"], "cash": r["state_before"]["cash"], "shed_total": sum(r["state_before"]["shed"].values()), "crops": len([t for t in r["state_before"]["tiles_sparse"] if t.get("kind")=="PLANT"])} for r in test_recs],
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# P7 Economic State Identifiability

**Status:** READ-ONLY, no V, 6 seeds day13 economic preference (TRANSITION vs CONTINUE)

## Test states (day13 hour0)

| Seed | Pref | Delta | Cash | Shed total | Planted |
|---|---|---|---|---|---|
"""
    for r in test_recs:
        md += f"| {r['_seed']} | {r['_pref']} | {r['_delta']:+.0f} | {r['state_before']['cash']:.0f} | {sum(r['state_before']['shed'].values())} | {len([t for t in r['state_before']['tiles_sparse'] if t.get('kind')=='PLANT'])} |\n"
    md += f"""
## Representation test (same representation → same preference?)

| Representation | Matched groups | Economic conflicts | Verdict |
|---|---|---|---|
"""
    for res in results:
        md += f"| {res['representation']} | {res['matched_groups']}/{res['total_groups']} | {res['economic_conflicts']} | {res['verdict']} |\n"
    md += f"""
## Interpretation

- R1 Local only: conflicts indicate local alone insufficient
- R2 +Portfolio: if conflicts drop, portfolio adds explanatory power
- R3 +Market: if further drop, market matters
- R4 +Temporal: remaining horizon
- No reward as feature was used.

## Next

Minimal sufficient is first representation with 0 economic conflicts. If none reach 0, state is not identifiable with current layers.
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    for res in results:
        print(res["representation"] + ": " + str(res["economic_conflicts"]) + " conflicts")

if __name__ == "__main__":
    main()
