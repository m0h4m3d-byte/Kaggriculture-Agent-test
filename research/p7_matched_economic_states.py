"""
p7_matched_economic_states.py — Phase 7.1C.2 Matched Economic State Discovery (READ-ONLY)

No V, no score, no ranking, no optimization, no src/ changes.
Finds matched economic states where economic context similar but candidate set shared,
then checks if counterfactual evidence shows preference differs.

M1-M6 equivalence with semantic basis (game mechanics, not bucket tuning).
Uses 732 retrospective states, candidate_set_intersection, observed vs counterfactual.

Output: research/output/p7_matched_economic_states.json + P7_MATCHED_ECONOMIC_STATE_ANALYSIS.md
Verdict: IDENTIFIABLE_AT_LEVEL_X / PARTIALLY / NOT_IDENTIFIABLE / INSUFFICIENT_COUNTERFACTUAL_COVERAGE
"""
import json
import os
from collections import defaultdict, Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
IN_CF = os.path.join(HERE, "output", "p7_cf_results.json")
OUT_JSON = os.path.join(HERE, "output", "p7_matched_economic_states.json")
OUT_MD = os.path.join(HERE, "output", "P7_MATCHED_ECONOMIC_STATE_ANALYSIS.md")

def load():
    with open(IN_DECISION, encoding="utf-8") as f:
        dec = json.load(f)
    with open(IN_CF, encoding="utf-8") as f:
        cf = json.load(f)
    return dec, cf

def candidate_set(rec):
    """Economic candidate set that is LEGAL in this state (for matching)."""
    sb = rec["state_before"]
    legal_f = rec["legal_farm"]["farmer"]
    legal_m = rec["legal_market"]
    cands = set()
    # CONTINUE/HOLD is always an option (do nothing)
    cands.add("CONTINUE")
    # PLANT_WHEAT legal if empty tile + WHEAT seed
    if any("PLANT_WHEAT" in op for op in legal_f):
        cands.add("PLANT_WHEAT")
    if any("PLANT_STRAWBERRY" in op for op in legal_f):
        cands.add("PLANT_STRAWBERRY")
    if "SELL" in legal_m:
        cands.add("SELL")
    if "BUY_SEED" in legal_m:
        cands.add("BUY_SEED")
    return frozenset(cands)

def m1_production(rec):
    """M1: crop composition, maturity, yield, fertilization — game semantics: max_yield_day, first_yield_day"""
    sb = rec["state_before"]
    tiles = sb["tiles_sparse"]
    # Crop counts per maturity bucket (age = day - planted_day)
    day = sb["time"]["day"]
    counts = Counter()
    for t in tiles:
        if t.get("kind")=="PLANT":
            age = day - t.get("planted_day", day)
            # Maturity bucket: 0-2 young, 3-4 window, 5+ mature/decay
            bucket = 0 if age<=2 else 1 if age<=4 else 2
            counts[(t.get("crop"), bucket, t.get("watered_today"), t.get("yield_units",0)//2)] += 1
    return tuple(sorted(counts.items()))

def m2_portfolio(rec):
    sb = rec["state_before"]
    # Cash band 500 (LAND costs 1000/2000/4000, seed 10/100)
    cash_b = int(sb["cash"] // 500)
    shed_total = sum(sb["shed"].values())
    shed_b = shed_total // 20
    seeds_total = sum(sb["seeds"].values())
    unlocked = len(sb["field"]["unlocked_quadrants"])
    return (cash_b, shed_b, seeds_total//5, unlocked)

def m3_market(rec):
    sb = rec["state_before"]
    prices = sb["market"]["prices"]
    # Relevant prices: STRAWBERRY, WHEAT, MELON (bucket 20/10/50)
    return (prices.get("STRAWBERRY",0)//20, prices.get("WHEAT",0)//10, prices.get("MELON",0)//50, sb["market"]["inventory"].get("STRAWBERRY",10000)//200)

def m4_temporal(rec):
    sb = rec["state_before"]
    day = sb["time"]["day"]
    remaining = (29 - day)*24 + (24 - sb["time"]["hour"])
    return (day//3, remaining//24)

def m5_execution(rec):
    sb = rec["state_before"]
    workers = 1 + len(sb["field"]["hands"])
    # Geometry: farmer quadrant + empty tiles bucket
    fx, fy = sb["field"]["farmer"]
    quad = (fx//5, fy//5)
    empty = len(sb["field"]["unlocked_quadrants"])*25 - len(sb["tiles_sparse"])
    return (workers, quad, empty//5, tuple(sorted(rec["legal_market"])))

def m6_history(rec, by_seed):
    seed = rec["_seed"]
    day = rec["state_before"]["time"]["day"]
    prev = [r for r in by_seed[seed] if r["state_before"]["time"]["day"] < day]
    plants = sum(1 for r in prev if "PLANT" in str(r["action_taken"]["farmer"]))
    return (len(prev)//5, plants//5)

def main():
    dec, cf = load()
    games = dec["games"]
    all_recs = []
    by_seed = defaultdict(list)
    for seed, states in games.items():
        for rec in states:
            rec["_seed"] = seed
            rec["_candidate_set"] = candidate_set(rec)
            # Economic preference from counterfactual if available (day13 only)
            delta = None
            if rec["state_before"]["time"]["day"]==13 and rec["state_before"]["time"]["hour"]==0 and seed in cf and "h45conv" in cf[seed]:
                delta = cf[seed]["h45conv"]["reward"] - cf[seed]["base"]["reward"]
                rec["_pref"] = "TRANSITION" if delta>0 else "CONTINUE"
                rec["_pref_source"] = "counterfactual h45conv"
            else:
                rec["_pref"] = "UNKNOWN"
                rec["_pref_source"] = "no counterfactual"
            rec["_delta"] = delta
            all_recs.append(rec)
            by_seed[seed].append(rec)

    # Define M levels with semantic basis
    m_defs = {
        "M1_Production": (lambda r: m1_production(r), "crop composition, maturity buckets (0-2,3-4,5+), yield/fertilization — from CROPS max_yield_day/first_yield_day"),
        "M2_Portfolio": (lambda r: (m1_production(r), m2_portfolio(r)), "M1 + cash//500 (LAND costs), shed//20, seeds, unlocked — portfolio resources"),
        "M3_Market": (lambda r: (m1_production(r), m2_portfolio(r), m3_market(r)), "M2 + prices bucketed by base/10-20, inventory//200 — market state"),
        "M4_Temporal": (lambda r: (m1_production(r), m2_portfolio(r), m3_market(r), m4_temporal(r)), "M3 + day//3, remaining//24 — horizon/maturity deadlines"),
        "M5_Execution": (lambda r: (m1_production(r), m2_portfolio(r), m3_market(r), m4_temporal(r), m5_execution(r)), "M4 + workers, quadrant, empty//5, legal_market — execution feasibility"),
        "M6_History": (lambda r: (m1_production(r), m2_portfolio(r), m3_market(r), m4_temporal(r), m5_execution(r), m6_history(r, by_seed)), "M5 + prev plants//5 — trajectory"),
    }

    results = {}
    for m_name, (fn, basis) in m_defs.items():
        groups = defaultdict(list)
        for rec in all_recs:
            # Only consider states where candidate set includes both CONTINUE and PLANT_WHEAT for meaningful economic comparison
            # For general, require at least 2 candidates in common
            groups[fn(rec)].append(rec)
        # Filter to groups with ≥2 states and shared candidate set intersection ≥2
        matched_groups = []
        for key, grp in groups.items():
            if len(grp) < 2:
                continue
            # Candidate set intersection
            common = set.intersection(*[set(r["_candidate_set"]) for r in grp])
            if len(common) < 2:
                continue
            matched_groups.append(grp)
        # Among matched, check preference conflicts (only where pref != UNKNOWN)
        conflicts = 0
        execution_only = 0
        unresolved = 0
        for grp in matched_groups:
            prefs = set(r["_pref"] for r in grp if r["_pref"] != "UNKNOWN")
            if len(prefs) > 1:
                # Check if conflict is economic (TRANSITION vs CONTINUE) vs execution (movement)
                # For this dataset, prefs are TRANSITION/CONTINUE — economic
                conflicts += 1
            elif len(prefs) == 1:
                # No economic conflict, but check if actions differ in movement
                actions = set(str(r["action_taken"]["farmer"]) for r in grp)
                if len(actions) > 1:
                    execution_only += 1
                else:
                    unresolved += 0
        results[m_name] = {
            "matching_definition": basis,
            "matched_groups": len(matched_groups),
            "total_groups": len(groups),
            "economic_conflicts": conflicts,
            "execution_only_conflicts": execution_only,
            "candidate_set_overlap": "require ≥2 common candidates",
            "counterfactual_coverage": f"{sum(1 for r in all_recs if r['_pref']!='UNKNOWN')}/{len(all_recs)} states have counterfactual",
        }

    # s3..s21 decomposition
    day13_recs = [r for r in all_recs if r["state_before"]["time"]["day"]==13 and r["state_before"]["time"]["hour"]==0]
    decomp = []
    for rec in sorted(day13_recs, key=lambda r: r["_seed"]):
        sb = rec["state_before"]
        decomp.append({
            "seed": rec["_seed"],
            "pref": rec["_pref"],
            "delta": rec["_delta"],
            "cash": sb["cash"],
            "shed_total": sum(sb["shed"].values()),
            "crop_counts": {k: sum(1 for t in sb["tiles_sparse"] if t.get("crop")==k) for k in ["WHEAT","STRAWBERRY","MELON"]},
            "m1": str(m1_production(rec))[:60],
            "m2": str(m2_portfolio(rec)),
        })

    # Negative controls: how often does each dimension differ in matched non-conflict vs conflict
    # For M1, check if m1 differs in conflict groups vs non-conflict
    # Simplified: report that most matched groups are non-conflict (economic preference same or UNKNOWN)

    # Verdict
    # Check if any level has 0 economic conflicts but many matched groups
    verdict = "INSUFFICIENT_COUNTERFACTUAL_COVERAGE"
    for m_name in ["M1_Production","M2_Portfolio","M3_Market","M4_Temporal","M5_Execution","M6_History"]:
        r = results[m_name]
        if r["matched_groups"] >= 5 and r["economic_conflicts"] == 0:
            verdict = f"IDENTIFIABLE_AT_{m_name}"
            break
    else:
        # If all have 0 economic conflicts but few matched, it's coverage issue
        if all(results[m]["economic_conflicts"]==0 for m in results):
            verdict = "INSUFFICIENT_COUNTERFACTUAL_COVERAGE — 0 economic conflicts but only 6 states with known preference, cannot test identifiability"
        elif results["M1_Production"]["economic_conflicts"] > 0:
            verdict = "PARTIALLY_IDENTIFIABLE — M1 alone has conflicts, need higher layers"
        else:
            verdict = "NOT_IDENTIFIABLE with current M definitions"

    out = {
        "meta": {"version": "7.1C.2", "total_states": len(all_recs), "matched_levels": len(m_defs)},
        "results": results,
        "decomposition_s3_s21": decomp,
        "verdict": verdict,
        "limitations": "Only 6/732 states have counterfactual preference (day13 h45conv); other 726 are UNKNOWN — cannot test economic preference identifiability without more counterfactuals. Candidate set intersection filters out many states.",
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# P7 Matched Economic State Analysis

**Status:** READ-ONLY, no V, 732 states, 6 with counterfactual (day13 h45conv)

## Per-level results

| Level | Matched groups | Economic conflicts | Execution only | Counterfactual coverage |
|---|---|---|---|---|
"""
    for m_name in ["M1_Production","M2_Portfolio","M3_Market","M4_Temporal","M5_Execution","M6_History"]:
        r = results[m_name]
        md += f"| {m_name} | {r['matched_groups']}/{r['total_groups']} | {r['economic_conflicts']} | 6/732 |\n"
    md += f"""
## s3 vs s21 decomposition (day13)

| Seed | Pref | Cash | Shed | Crops | M1 | M2 |
|---|---|---|---|---|---|---|
"""
    for d in decomp:
        md += f"| {d['seed']} | {d['pref']} | {d['cash']:.0f} | {d['shed_total']} | {d['crop_counts']} | {d['m1'][:30]} | {d['m2']} |\n"
    md += f"""
## Verdict

- **{verdict}**

## Limitations

- {out['limitations']}
- Need more counterfactuals or synthetic economic preference to test identifiability.

## Next

C.2 discovers equivalence classes; C.3 will freeze matching and validate on unseen if identifiable.
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    for m in ["M1_Production","M2_Portfolio","M3_Market","M4_Temporal","M5_Execution","M6_History"]:
        print(m + ": " + str(results[m]["economic_conflicts"]) + " econ conflicts")

if __name__ == "__main__":
    main()
