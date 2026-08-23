"""
p7_residual_valuation_analysis.py — Phase 7.1D.2 Residual Valuation Error Analysis (READ-ONLY)

Analyzes 7 failures of M2.1 per-tile (16/23) without new runs, no V, no ranking.
Classifies each failure by evidence-based closest explanation.

Output: p7_residual_valuation_analysis.json + P7_RESIDUAL_VALUATION_ANALYSIS.md
"""
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_PER_TILE = os.path.join(HERE, "output", "p7_per_tile_valuation_reconstruction.json")
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
IN_COVERAGE = os.path.join(HERE, "output", "p7_counterfactual_coverage.json")
OUT_JSON = os.path.join(HERE, "output", "p7_residual_valuation_analysis.json")
OUT_MD = os.path.join(HERE, "output", "P7_RESIDUAL_VALUATION_ANALYSIS.md")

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

def classify_failure(cov_rec, state_rec):
    sb = state_rec["state_before"]
    cands = cov_rec["candidates"]
    true_pref = cov_rec["preference_evidence"]
    # Evidence-based classification (no assumption)
    evidence = {}
    # Check portfolio
    cash = sb["cash"]
    shed_total = sum(sb["shed"].values())
    if cash < 500:
        evidence["portfolio_constraint"] = f"cash {cash:.0f} low"
    if shed_total > 85:
        evidence["portfolio_constraint_shed"] = f"shed {shed_total}/100"
    # Temporal
    remaining = (29 - sb["time"]["day"])*24
    if remaining < 5*24 and "PLANT" in cands:
        evidence["temporal_interaction"] = f"remaining {remaining}h short for PLANT"
    # Market
    prices = sb["market"]["prices"]
    if abs(prices.get("STRAWBERRY",120) - 120) > 30 or abs(prices.get("WHEAT",25)-25)>10:
        evidence["market_interaction"] = f"straw {prices.get('STRAWBERRY')} wheat {prices.get('WHEAT')}"
    # Execution
    workers = 1+len(sb["field"]["hands"])
    if workers <= 2:
        evidence["execution_feasibility"] = f"workers {workers} low"
    # Opportunity cost: if strawberry plants many with remaining harvests, PLANT has high opportunity cost
    tiles = sb["tiles_sparse"]
    straw = [t for t in tiles if t.get("crop")=="STRAWBERRY"]
    if len(straw) >= 20 and "PLANT" in cands and "CONTINUE" in str(true_pref):
        evidence["opportunity_cost"] = f"straw {len(straw)} plants with remaining harvests"
    # Missing mechanics: fertilized
    fert = sum(1 for t in tiles if t.get("fertilized_until_day",-1) >= sb["time"]["day"])
    if fert > 5:
        evidence["missing_mechanics"] = f"fertilized {fert} plants"
    # Determine closest single
    # Priority: portfolio if cash/shed, else temporal, else market, else opportunity, else unresolved
    if "portfolio_constraint" in evidence or "portfolio_constraint_shed" in evidence:
        cls = "portfolio_constraint"
    elif "temporal_interaction" in evidence:
        cls = "temporal_interaction"
    elif "market_interaction" in evidence:
        cls = "market_interaction"
    elif "opportunity_cost" in evidence:
        cls = "opportunity_cost"
    elif "execution_feasibility" in evidence:
        cls = "execution_feasibility"
    elif "missing_mechanics" in evidence:
        cls = "missing_mechanics"
    else:
        cls = "unresolved"
    return cls, evidence

def main():
    per, dec, cov = load()
    # Get 7 failures
    failures = [r for r in per["per_state_comparison"] if not r["m21_correct"]]
    print(f"failures {len(failures)}")

    classified = []
    for rec in failures:
        cov_rec = next((r for r in cov.get("results", cov.get("preference_results", [])) if str(r["seed"])==str(rec["seed"]) and r["time"]["day"]==rec["time"]["day"] and r["time"]["hour"]==rec["time"]["hour"]), None)
        if not cov_rec:
            # Try from per rec
            cov_rec = {"candidates": rec["candidates"], "preference_evidence": rec["true"], "time": rec["time"], "seed": rec["seed"]}
        state_rec = get_state(rec["seed"], rec["time"]["day"], rec["time"]["hour"], dec)
        if not state_rec:
            cls, ev = "unresolved", {}
        else:
            cls, ev = classify_failure(cov_rec, state_rec)
        classified.append({"seed": rec["seed"], "time": rec["time"], "true": rec["true"], "m21_pred": rec["m21_pred"], "delta": rec["delta"], "class": cls, "evidence": ev})

    freq = Counter(c["class"] for c in classified)
    # Common patterns
    common = [k for k,v in freq.items() if v>=2]

    # Verdict: if one component explains >=3 of 7 with semantic support, consider adding
    # Else keep M2.1
    if freq.most_common(1) and freq.most_common(1)[0][1] >= 3:
        top, cnt = freq.most_common(1)[0]
        verdict = f"Component {top} explains {cnt}/7 — candidate for single addition, but need semantic justification and not force-fit"
    else:
        verdict = "No single component explains majority — failures heterogeneous, keep M2.1 as best supported with uncertainty, do not add complexity"

    out = {
        "seven_failures": classified,
        "failure_classification": dict(freq),
        "evidence_per_failure": classified,
        "component_frequency": dict(freq),
        "common_patterns": common,
        "unresolved_cases": sum(1 for c in classified if c["class"]=="unresolved"),
        "complexity_justification": "Adding component only if it explains ≥3/7 with game-mechanical support and decision impact",
        "verdict": verdict,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    md = f"""# P7 Residual Valuation Analysis

**Status:** READ-ONLY, 7 failures of M2.1 (16/23)

## Failures

| Seed | Time | True | Pred | Delta | Class | Evidence |
|---|---|---|---|---|---|---|
"""
    for c in classified:
        md += f"| {c['seed']} d{c['time']['day']} | {c['true']} | {c['m21_pred']} | {c['delta']:+.0f} | {c['class']} | {str(c['evidence'])[:50]} |\n"
    md += f"""
## Component frequency

- {dict(freq)}

## Common patterns

- {common if common else 'none — heterogeneous'}

## Unresolved

- {out['unresolved_cases']}/7

## Verdict

- **{verdict}**

## Complexity justification

- {out['complexity_justification']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"freq {dict(freq)}, verdict {verdict}")

if __name__ == "__main__":
    main()
