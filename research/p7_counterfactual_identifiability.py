"""
p7_counterfactual_identifiability.py — Phase 7.1C.4 Counterfactual Identifiability (READ-ONLY)

No V, no valuation, no src/ changes.
Analyzes 24 states from C.3 to find which information dimensions explain preference reversals.

Output: p7_counterfactual_identifiability.json + P7_COUNTERFACTUAL_IDENTIFIABILITY.md
Verdict: IDENTIFIABLE / PARTIALLY / NOT_IDENTIFIABLE / INSUFFICIENT
"""
import json
import os
from collections import defaultdict, Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_COVERAGE = os.path.join(HERE, "output", "p7_counterfactual_coverage.json")
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p7_counterfactual_identifiability.json")
OUT_MD = os.path.join(HERE, "output", "P7_COUNTERFACTUAL_IDENTIFIABILITY.md")

def load():
    with open(IN_COVERAGE, encoding="utf-8") as f:
        cov = json.load(f)
    with open(IN_DECISION, encoding="utf-8") as f:
        dec = json.load(f)
    return cov, dec

def get_state_for_result(result, dec):
    seed = result["seed"]
    day = result["time"]["day"]
    hour = result["time"]["hour"]
    for rec in dec["games"][seed]:
        if rec["state_before"]["time"]["day"]==day and rec["state_before"]["time"]["hour"]==hour:
            return rec
    return None

def m_production(rec):
    sb = rec["state_before"]
    tiles = sb["tiles_sparse"]
    counts = Counter(t.get("crop") for t in tiles if t.get("kind")=="PLANT")
    # Maturity: avg age
    day = sb["time"]["day"]
    ages = [day - t.get("planted_day", day) for t in tiles if t.get("kind")=="PLANT"]
    avg_age = sum(ages)/len(ages) if ages else -1
    return (tuple(sorted(counts.items())), round(avg_age))

def m_portfolio(rec):
    sb = rec["state_before"]
    return (int(sb["cash"]//1000), sum(sb["shed"].values())//20, sum(sb["seeds"].values())//10)

def m_market(rec):
    sb = rec["state_before"]
    p = sb["market"]["prices"]
    return (p.get("STRAWBERRY",0)//20, p.get("WHEAT",0)//10)

def m_temporal(rec):
    sb = rec["state_before"]
    return (sb["time"]["day"]//3, ((29 - sb["time"]["day"])*24)//24)

def m_execution(rec):
    sb = rec["state_before"]
    return (1+len(sb["field"]["hands"]), tuple(sb["field"]["farmer"]))

def main():
    cov, dec = load()
    results = cov["results"]
    # Build enriched recs with full state
    enriched = []
    for r in results:
        rec = get_state_for_result(r, dec)
        if not rec:
            continue
        sb = rec["state_before"]
        enriched.append({
            "seed": r["seed"],
            "time": r["time"],
            "candidates": r["candidates"],
            "preference": r["preference_evidence"],
            "raw_delta": r["raw_delta_by_horizon"]["terminal"],
            "m1": m_production(rec),
            "m2": m_portfolio(rec),
            "m3": m_market(rec),
            "m4": m_temporal(rec),
            "m5": m_execution(rec),
            "candidate_set": set(r["candidates"]),
            "full_rec": rec,
        })

    # Find reversal pairs: same candidate pair but opposite preference
    # Group by candidate pair
    by_pair = defaultdict(list)
    for e in enriched:
        # Only economic: PLANT vs CONTINUE or SELL vs CONTINUE
        pair = tuple(sorted(e["candidates"]))
        by_pair[pair].append(e)

    reversals = []
    for pair, group in by_pair.items():
        # Check if both directions present
        prefs = set(e["preference"] for e in group)
        has_a_gt_b = any("PLANT > CONTINUE" in p or "SELL > CONTINUE" in p for p in prefs)
        has_b_gt_a = any("CONTINUE > PLANT" in p or "CONTINUE > SELL" in p for p in prefs)
        if has_a_gt_b and has_b_gt_a:
            # Find one pair with opposite
            a = next(e for e in group if "PLANT > CONTINUE" in e["preference"] or "SELL > CONTINUE" in e["preference"])
            b = next(e for e in group if "CONTINUE > PLANT" in e["preference"] or "CONTINUE > SELL" in e["preference"])
            # Decompose dimensions that differ
            diffs = {}
            for dim in ["m1","m2","m3","m4","m5"]:
                if a[dim] != b[dim]:
                    diffs[dim] = True
            reversals.append({"pair": pair, "a": a["seed"]+f" d{a['time']['day']}", "b": b["seed"]+f" d{b['time']['day']}", "diffs": list(diffs.keys()), "a_pref": a["preference"], "b_pref": b["preference"]})

    # M1-M6 analysis: for each level, group by that level's signature and count economic conflicts
    levels = {
        "M1_Production": lambda e: e["m1"],
        "M2_Portfolio": lambda e: (e["m1"], e["m2"]),
        "M3_Market": lambda e: (e["m1"], e["m2"], e["m3"]),
        "M4_Temporal": lambda e: (e["m1"], e["m2"], e["m3"], e["m4"]),
        "M5_Execution": lambda e: (e["m1"], e["m2"], e["m3"], e["m4"], e["m5"]),
    }
    level_results = {}
    for lname, fn in levels.items():
        groups = defaultdict(list)
        for e in enriched:
            # Only economic preferences
            if "UNKNOWN" in e["preference"]:
                continue
            groups[fn(e)].append(e)
        matched = [g for g in groups.values() if len(g)>=2]
        conflicts = sum(1 for g in matched if len(set(x["preference"] for x in g))>1)
        level_results[lname] = {"matched_groups": len(matched), "economic_conflicts": conflicts, "total_groups": len(groups)}

    # Negative controls: for each dimension, how often differs in reversal vs non-reversal matched
    # For this small sample, just report diff counts
    dep_counts = Counter()
    for rev in reversals:
        for d in rev["diffs"]:
            dep_counts[d] += 1

    # Verdict
    if len(enriched) < 10 or sum(1 for e in enriched if "UNKNOWN" not in e["preference"]) < 10:
        verdict = "INSUFFICIENT_COUNTERFACTUAL_COVERAGE — only 24 states, need more"
    elif not reversals:
        verdict = "IDENTIFIABLE — no reversal found with same candidate pair (but sample small)"
    elif all("m1" in r["diffs"] for r in reversals):
        verdict = "PARTIALLY_IDENTIFIABLE — production dimension differs in all reversals, but not sufficient alone"
    else:
        # Check if any single dimension explains all reversals
        for dim in ["m1","m2","m3","m4","m5"]:
            if all(dim in r["diffs"] for r in reversals):
                verdict = f"IDENTIFIABLE at {dim} — {dim} differs in all reversals"
                break
        else:
            verdict = "NOT_IDENTIFIABLE — no single dimension explains all reversals, need hybrid or more data"

    # For our data, reversals are PLANT vs CONTINUE: we have at least one pair
    # Let's compute actual: we have results, check

    out = {
        "meta": {"version": "7.1C.4", "total_states": len(enriched), "reversals": len(reversals)},
        "level_results": level_results,
        "reversals": reversals,
        "dep_counts": dict(dep_counts),
        "verdict": verdict,
        "limitations": "24 states, only 2 candidate pairs (PLANT/CONTINUE, SELL/CONTINUE), small sample, no history yet",
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# P7 Counterfactual Identifiability

**Status:** READ-ONLY, no V, {len(enriched)} states with known preference

## Reversal matrix

| Pair | Reversals | Example |
|---|---|---|
"""
    for rev in reversals:
        md += f"| {rev['pair']} | {rev['a']} {rev['a_pref']} vs {rev['b']} {rev['b_pref']} | diffs {rev['diffs']} |\n"
    if not reversals:
        md += f"| — | 0 reversals | — |\n"
    md += f"""
## M1-M6 analysis (economic conflicts where same signature but different preference)

| Level | Matched | Economic conflicts |
|---|---|---|
"""
    for lname in ["M1_Production","M2_Portfolio","M3_Market","M4_Temporal","M5_Execution"]:
        r = level_results[lname]
        md += f"| {lname} | {r['matched_groups']}/{r['total_groups']} | {r['economic_conflicts']} |\n"
    md += f"""
## Dep counts in reversals

- {dict(dep_counts)}

## Verdict

- **{verdict}**

## Limitations

- {out['limitations']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"reversals {len(reversals)}, verdict {verdict}")
    for lname in level_results:
        print(lname, level_results[lname])

if __name__ == "__main__":
    main()
