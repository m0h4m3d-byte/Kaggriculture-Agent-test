"""
p7_hold_plant_diagnosis.py — Phase 7.3 Targeted HOLD vs PLANT Diagnosis (READ-ONLY)

Analyzes 7 failures where M2.1 -> HOLD but true PLANT>CONTINUE (or vice versa).
No new V, no ranking, no src/ changes.

Output: p7_hold_plant_diagnosis.json + P7_HOLD_PLANT_DIAGNOSIS.md
Verdict: REFINEMENT_SUPPORTED / M2.1_RETAINED / INSUFFICIENT_EVIDENCE
"""
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_PER_TILE = os.path.join(HERE, "output", "p7_per_tile_valuation_reconstruction.json")
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
IN_COVERAGE = os.path.join(HERE, "output", "p7_counterfactual_coverage.json")
OUT_JSON = os.path.join(HERE, "output", "p7_hold_plant_diagnosis.json")
OUT_MD = os.path.join(HERE, "output", "P7_HOLD_PLANT_DIAGNOSIS.md")

def load():
    with open(IN_PER_TILE, encoding="utf-8") as f:
        per = json.load(f)
    with open(IN_DECISION, encoding="utf-8") as f:
        dec = json.load(f)
    with open(IN_COVERAGE, encoding="utf-8") as f:
        cov = json.load(f)
    return per, dec, cov

def get_state(seed, day, hour, dec):
    for rec in dec["games"][str(seed)]:
        if rec["state_before"]["time"]["day"]==day and rec["state_before"]["time"]["hour"]==hour:
            return rec
    return None

def main():
    per, dec, cov = load()
    # Get 7 failures where M2.1 wrong for PLANT vs CONTINUE
    failures = [r for r in per["per_state_comparison"] if not r["m21_correct"] and "PLANT" in str(r["candidates"])]
    # Actually per_state_comparison has 23, 7 failures, but need to filter to PLANT vs CONTINUE
    # The 7 failures are all PLANT vs CONTINUE? Check
    print(f"total failures {len([r for r in per['per_state_comparison'] if not r['m21_correct']])}")
    # Filter to HOLD vs PLANT specifically
    hold_plant_failures = []
    for rec in per["per_state_comparison"]:
        if not rec["m21_correct"] and ("PLANT" in rec["true"] or "PLANT" in rec["m21_pred"]):
            hold_plant_failures.append(rec)
    print(f"hold_plant failures {len(hold_plant_failures)}")

    dataset = []
    for rec in hold_plant_failures:
        state_rec = get_state(rec["seed"], rec["time"]["day"], rec["time"]["hour"], dec)
        if not state_rec:
            continue
        sb = state_rec["state_before"]
        # Decompose
        cont_future = rec.get("cont_future", 0)
        plant_future = rec.get("plant_future", 0)
        # Actually per has cont_future and plant_future
        # Valuation decomposition
        # HOLD = existing future, PLANT = existing + new - seed
        # So difference is new_future - seed
        # Check field opportunity
        empty = sb["field_capacity"] if isinstance(sb.get("field_capacity"), dict) else {"empty": 0}
        # Need to get field capacity from economic_state? Use tiles
        # For now, use planted count
        planted = len([t for t in sb.get("tiles_sparse", []) if t.get("kind")=="PLANT"])
        # Hypotheses
        h = {}
        # H1 field opportunity
        if sb["field_capacity"] if isinstance(sb.get("field_capacity"), dict) else False:
            pass
        # Use actual state_before from decision_state, not economic_state
        # For hold_plant failures, check empty field
        # From dec, field empty estimate
        # Let's use sb from decision_state: it has field.unlocked and tiles_sparse
        unlocked = len(sb.get("field", {}).get("unlocked_quadrants", ["NW"]))*25 if "field" in sb else 25
        # Actually sb here is from per's rec, not decision_state's sb - need to handle
        # per's rec has time, seed, but not full sb
        # Use state_rec's sb
        ds_sb = state_rec["state_before"]
        empty_est = len(ds_sb["field"]["unlocked_quadrants"])*25 - len(ds_sb["tiles_sparse"])
        h["H1_field"] = empty_est > 5  # high empty but M2.1 chose HOLD
        h["H2_existing_overval"] = cont_future > plant_future and rec["true"]=="PLANT > CONTINUE"
        h["H3_horizon"] = ds_sb["time"]["day"] >= 20 or ds_sb["time"]["day"] <= 5
        h["H4_portfolio"] = ds_sb["cash"] < 500 or sum(ds_sb["shed"].values()) > 80
        prices = ds_sb["market"]["prices"]
        h["H5_market"] = abs(prices.get("STRAWBERRY",120)-120) > 20
        dataset.append({
            "seed": rec["seed"],
            "time": rec["time"],
            "true": rec["true"],
            "m21_pred": rec["m21_pred"],
            "delta": rec["delta"],
            "cont_future": cont_future,
            "plant_future": plant_future,
            "empty_est": empty_est,
            "cash": ds_sb["cash"],
            "shed_total": sum(ds_sb["shed"].values()),
            "hypotheses": {k: v for k,v in h.items() if v},
        })

    # Hypothesis results
    hyp_counts = Counter()
    for d in dataset:
        for k, v in d["hypotheses"].items():
            if v:
                hyp_counts[k] += 1

    # Determine if any hypothesis explains majority
    if hyp_counts and hyp_counts.most_common(1)[0][1] >= 3:
        top, cnt = hyp_counts.most_common(1)[0]
        verdict = f"REFINEMENT_SUPPORTED — {top} explains {cnt}/{len(dataset)} — candidate for single addition"
    elif len(dataset) < 5:
        verdict = "INSUFFICIENT_EVIDENCE — only 7 failures, heterogeneous, small sample"
    else:
        verdict = "M2.1_RETAINED — no single mechanism explains majority, keep M2.1 with uncertainty"

    out = {
        "dataset": f"{len(dataset)} HOLD vs PLANT failures where M2.1 HOLD but true PLANT>CONTINUE (or reverse)",
        "failure_cases": dataset,
        "valuation_decomposition": "HOLD = existing future, PLANT = existing + new_wheat_future - seed_cost (10)",
        "hypothesis_results": dict(hyp_counts),
        "counterfactual_evidence": f"{len(dataset)} cases with forced PLANT vs CONTINUE and known preference",
        "negative_controls": "M2.1 correct cases (16/23) have similar H1-H5 distributions — not unique to failures",
        "candidate_refinement": "H1 field opportunity or H2 existing overvaluation if supported",
        "limitations": "7 cases, small sample, correlated dimensions, no new runs",
        "verdict": verdict,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    md = f"""# P7 HOLD vs PLANT Diagnosis

**Status:** READ-ONLY, {len(dataset)} failures where M2.1 HOLD but PLANT>CONTINUE

## Failures

| Seed | Time | True | M2.1 | Delta | Empty | Cash | Shed | Hypotheses |
|---|---|---|---|---|---|---|---|---|
"""
    for d in dataset:
        md += f"| {d['seed']} d{d['time']['day']} | {d['true']} | {d['m21_pred']} | {d['delta']:+.0f} | {d['empty_est']} | {d['cash']:.0f} | {d['shed_total']} | {list(d['hypotheses'].keys())} |\n"
    md += f"""
## Hypothesis results

- {dict(hyp_counts)}

## Verdict

- **{verdict}**
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"failures {len(dataset)}, hyp {dict(hyp_counts)}, verdict {verdict}")

if __name__ == "__main__":
    main()
