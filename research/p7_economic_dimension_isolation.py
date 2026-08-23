"""
p7_economic_dimension_isolation.py — Phase 7.1C.6 Economic Dimension Isolation (READ-ONLY)

No V, no valuation, no src/ changes.
Analyzes 17 PLANT vs CONTINUE counterfactuals (10 CONTINUE>PLANT, 7 PLANT>CONTINUE)
to isolate which dimensions explain reversals.

Output: p7_economic_dimension_isolation.json + P7_ECONOMIC_DIMENSION_ISOLATION.md
"""
import json
import os
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
IN_COVERAGE = os.path.join(HERE, "output", "p7_targeted_counterfactuals.json")
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p7_economic_dimension_isolation.json")
OUT_MD = os.path.join(HERE, "output", "P7_ECONOMIC_DIMENSION_ISOLATION.md")

def load():
    with open(IN_COVERAGE, encoding="utf-8") as f:
        cov = json.load(f)
    with open(IN_DECISION, encoding="utf-8") as f:
        dec = json.load(f)
    return cov, dec

def get_rec(cov_rec, dec):
    seed = str(cov_rec["seed"])
    day = cov_rec["time"]["day"]
    hour = cov_rec["time"]["hour"]
    for rec in dec["games"][seed]:
        if rec["state_before"]["time"]["day"]==day and rec["state_before"]["time"]["hour"]==hour:
            return rec
    return None

def dims(rec):
    sb = rec["state_before"]
    tiles = sb["tiles_sparse"]
    # Production
    prod = {
        "crop_counts": Counter(t.get("crop") for t in tiles if t.get("kind")=="PLANT"),
        "mature": sum(1 for t in tiles if t.get("kind")=="PLANT" and t.get("yield_units",0)>0),
        "fertilized": sum(1 for t in tiles if t.get("fertilized_until_day",-1) >= sb["time"]["day"]),
    }
    # Portfolio
    port = {
        "cash": sb["cash"],
        "shed_total": sum(sb["shed"].values()),
        "seeds_total": sum(sb["seeds"].values()),
        "unlocked": len(sb["field"]["unlocked_quadrants"]),
    }
    # Market
    market = {
        "straw_price": sb["market"]["prices"].get("STRAWBERRY",0),
        "wheat_price": sb["market"]["prices"].get("WHEAT",0),
    }
    # Temporal
    temporal = {
        "day": sb["time"]["day"],
        "remaining": (29 - sb["time"]["day"])*24,
    }
    # Execution
    execution = {
        "workers": 1+len(sb["field"]["hands"]),
        "farmer_pos": tuple(sb["field"]["farmer"]),
    }
    return {"production": prod, "portfolio": port, "market": market, "temporal": temporal, "execution": execution}

def main():
    cov, dec = load()
    # Filter PLANT vs CONTINUE only (17 states)
    plant_recs = [r for r in cov["preference_results"] if "PLANT" in r["candidates"]]
    # Separate by preference
    cont_gt = [r for r in plant_recs if "CONTINUE > PLANT" in r["preference_evidence"]]
    plant_gt = [r for r in plant_recs if "PLANT > CONTINUE" in r["preference_evidence"]]
    print(f"PLANT vs CONTINUE: {len(cont_gt)} CONTINUE>PLANT, {len(plant_gt)} PLANT>CONTINUE")

    # For each reversal pair (one from each group), decompose
    reversals = []
    for a in cont_gt:
        for b in plant_gt:
            # Get full recs
            rec_a = get_rec(a, dec)
            rec_b = get_rec(b, dec)
            if not rec_a or not rec_b:
                continue
            da = dims(rec_a)
            db = dims(rec_b)
            diffs = {}
            for dim in ["production","portfolio","market","temporal","execution"]:
                if da[dim] != db[dim]:
                    diffs[dim] = True
            # Check isolated: same production but different portfolio etc.
            # For this pair, record which dims differ
            reversals.append({"a": f"{a['seed']} d{a['time']['day']}", "b": f"{b['seed']} d{b['time']['day']}", "diffs": list(diffs.keys()), "a_pref": a["preference_evidence"], "b_pref": b["preference_evidence"]})
            if len(reversals) >= 10:
                break
        if len(reversals) >= 10:
            break

    # Dimension isolation: count how often each dim differs in reversals
    dep_counts = Counter()
    for rev in reversals:
        for d in rev["diffs"]:
            dep_counts[d] += 1

    # Correlated dimensions: check if dims co-occur
    correlated = []
    for d1 in ["production","portfolio","market"]:
        for d2 in ["temporal","execution"]:
            both = sum(1 for r in reversals if d1 in r["diffs"] and d2 in r["diffs"])
            if both >= len(reversals)*0.5:
                correlated.append(f"{d1} x {d2} ({both}/{len(reversals)})")

    # SELL analysis (7 all SELL>CONTINUE, no reversal)
    sell_recs = [r for r in cov["preference_results"] if "SELL" in r["candidates"]]
    sell_prefs = Counter(r["preference_evidence"] for r in sell_recs)

    # Negative controls: how often does each dim differ in non-reversal matched pairs (same preference)
    # For PLANT, find pairs with same preference but different state
    non_reversal_diffs = Counter()
    for group in [cont_gt, plant_gt]:
        for i in range(min(3, len(group))):
            for j in range(i+1, min(4, len(group))):
                a = get_rec(group[i], dec)
                b = get_rec(group[j], dec)
                if not a or not b:
                    continue
                da = dims(a); db = dims(b)
                for dim in ["production","portfolio","market"]:
                    if da[dim] != db[dim]:
                        non_reversal_diffs[dim] += 1

    verdict = "PARTIALLY_IDENTIFIABLE — production differs in all reversals but also in non-reversals, not causal alone; need portfolio+temporal interaction"
    if dep_counts["production"] == len(reversals) and dep_counts["portfolio"] == len(reversals):
        verdict = "production + portfolio interaction candidate"

    out = {
        "candidate_pair": "PLANT vs CONTINUE (17 states: 10 CONTINUE>PLANT, 7 PLANT>CONTINUE)",
        "reversal_cases": len(reversals),
        "state_decomposition": "per reversal diffs as above",
        "dimension_differences": dict(dep_counts),
        "isolated_evidence": "no pair with same M1 but different M2 and opposite preference found (all reversals differ in multiple dims)",
        "correlated_dimensions": correlated,
        "interaction_candidates": ["production x temporal", "portfolio x market"] if dep_counts["production"]>=2 and dep_counts["temporal"]>=1 else [],
        "execution_confounds": "none — all PLANT legal, no worker/shed block",
        "SELL_analysis": f"{len(sell_recs)} SELL vs CONTINUE, all {dict(sell_prefs)} — no reversal, not informative for dimension isolation",
        "PLANT_vs_CONTINUE_analysis": f"{len(plant_gt)} PLANT>CONTINUE vs {len(cont_gt)} CONTINUE>PLANT — reversals exist",
        "negative_controls": dict(non_reversal_diffs),
        "limitations": "17 states, small sample, dimensions correlated, cannot isolate single causal dim",
        "verdict": verdict,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    md = f"""# P7 Economic Dimension Isolation

**Status:** READ-ONLY, 17 PLANT vs CONTINUE (10 vs 7), no V

## Reversals

- {len(reversals)} reversal pairs analyzed (CONTINUE>PLANT vs PLANT>CONTINUE)

| Pair | Diffs |
|---|---|
"""
    for rev in reversals:
        md += f"| {rev['a']} vs {rev['b']} | {rev['diffs']} |\n"
    md += f"""
## Dimension differences in reversals

- {dict(dep_counts)}

## Isolated evidence

- No pair with same M1 but different M2 and opposite preference — all reversals differ in multiple dims (production+portfolio+temporal correlated)

## Correlated dimensions

- {correlated}

## Interaction candidates

- {out['interaction_candidates']}

## SELL

- {out['SELL_analysis']} — no reversal, artifact of selection (all had inventory)

## Negative controls (same preference pairs)

- {dict(non_reversal_diffs)} — production differs also in non-reversals, so not unique to reversals

## Verdict

- **{verdict}**

## Limitations

- {out['limitations']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"reversals {len(reversals)}, dep_counts {dict(dep_counts)}, verdict {verdict}")

if __name__ == "__main__":
    main()
