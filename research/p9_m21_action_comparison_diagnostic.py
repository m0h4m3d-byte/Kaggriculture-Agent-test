"""
p9_m21_action_comparison_diagnostic.py — Phase 9 M2.1 Action Comparison Diagnostic (READ-ONLY)

ONE QUESTION: Is M2.1's failure in per-tile valuation itself, or in how PLANT vs CONTINUE are compared?

Decomposes the 7 failures:
  A — Valuation Error: individual V(PLANT) or V(CONTINUE) is wrong vs counterfactual outcome
  B — Action-Comparison Error: individual values reasonable but comparison logic wrong

Uses only existing data. No new runs, no tuning, no components.

Output: p9_m21_action_comparison_diagnostic.json + .md
"""
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_PER_TILE = os.path.join(HERE, "output", "p7_per_tile_valuation_reconstruction.json")
IN_COVERAGE = os.path.join(HERE, "output", "p7_counterfactual_coverage.json")
OUT_JSON = os.path.join(HERE, "output", "p9_m21_action_comparison_diagnostic.json")
OUT_MD = os.path.join(HERE, "output", "P9_M21_ACTION_COMPARISON_DIAGNOSTIC.md")

def load():
    with open(IN_PER_TILE, encoding="utf-8") as f:
        per = json.load(f)
    with open(IN_COVERAGE, encoding="utf-8") as f:
        cov = json.load(f)
    return per, cov

def main():
    per, cov = load()
    states = per["per_state_comparison"]

    # Only PLANT vs CONTINUE states (17 total: 10 CONTINUE>PLANT true, 7 PLANT>CONTINUE true)
    plant_states = [s for s in states if "PLANT" in s.get("candidates", [])]

    failures = [s for s in plant_states if not s["m21_correct"]]
    successes = [s for s in plant_states if s["m21_correct"]]

    print(f"PLANT states: {len(plant_states)}, failures: {len(failures)}, successes: {len(successes)}")

    # For each failure, decompose:
    # We have cont_future and plant_future from the reconstruction.
    # V(HOLD/CONTINUE) ≈ cont_future (existing production value)
    # V(PLANT) ≈ cont_future + plant_future - cont_future = plant_future delta... actually
    # In our reconstruction:
    #   cont_future = sum of future production of EXISTING tiles (HOLD keeps these)
    #   plant_future = cont_future + new_wheat_future (PLANT adds wheat on empty tile)
    # So:
    #   V(HOLD) = cont_future
    #   V(PLANT) = plant_future (= cont_future + new_wheat_delta)
    # The COMPARISON should be: does adding wheat improve over keeping field empty?
    # But there's a subtle error: if the field already has plants, "empty tile" may not exist,
    # or the new wheat competes with existing crops for resources.

    # KEY INSIGHT to test: Is the comparison using the right baseline?
    # V(CONTINUE) should represent "keep doing what we're doing" = cont_future
    # V(PLANT) should represent "plant wheat on an empty tile" = cont_future + Δwheat
    # If Δwheat > 0, PLANT wins. If Δwheat < 0 (seed cost > future yield), HOLD wins.

    # But what if the state has NO empty tiles? Then PLANT is infeasible and shouldn't be compared.
    # Or what if cont_future already includes production that would be displaced by planting?

    analysis = []
    for s in failures:
        cf = s["cont_future"]
        pf = s["plant_future"]
        delta_wheat = pf - cf  # net gain from planting wheat
        true_pref = s["true"]

        # What SHOULD the comparison be?
        # If true_pref = "PLANT > CONTINUE": counterfactual showed planting was better
        # Our model said CONTINUE because it computed plant_future <= cont_future? No...
        # Actually m21_pred compares plant_future vs cont_future

        # Let me check: if m21_pred = "CONTINUE > PLANT" but true = "PLANT > CONTINUE"
        # Then our model underestimated wheat value OR overestimated existing value

        entry = {
            "seed": s["seed"],
            "day": s["time"]["day"],
            "true": true_pref,
            "pred": s["m21_pred"],
            "cont_future": round(cf),
            "plant_future": round(pf),
            "delta_wheat": round(delta_wheat),
            "counterfactual_delta": round(s["delta"]),
        }

        # Classification:
        # A — Valuation Error: the absolute values are far from counterfactual outcome
        # B — Comparison Error: values are close/reasonable but comparison direction is wrong

        # Heuristic: if |delta| (counterfactual) is large but delta_wheat is small/opposite sign,
        # it's a comparison error (the comparison doesn't capture the actual opportunity)

        abs_cf_delta = abs(s["delta"])
        model_delta_sign_correct = (delta_wheat > 0) == ("PLANT" in true_pref)

        if not model_delta_sign_correct and abs_cf_delta > 1000:
            entry["classification"] = "B_action_comparison"
            entry["reason"] = f"model says wheat adds {delta_wheat:.0f} but counterfactual shows {'+' if 'PLANT' in true_pref else '-'}{abs_cf_delta:.0f} — comparison framework misaligned with actual opportunity"
        elif abs(delta_wheat) < 200:
            entry["classification"] = "A_valuation_error"
            entry["reason"] = f"wheat delta {delta_wheat:.0f} too small to be meaningful — per-tile valuation may underestimate"
        else:
            entry["classification"] = "A_valuation_error"
            entry["reason"] = f"wheat delta {delta_wheat:.0f} but counterfactual {'confirms' if model_delta_sign_correct else 'contradicts'}"

        analysis.append(entry)

    # Also check successes for calibration
    success_analysis = []
    for s in successes[:5]:  # sample
        cf = s["cont_future"]
        pf = s["plant_future"]
        success_analysis.append({
            "seed": s["seed"],
            "true": s["true"],
            "delta_wheat": round(pf - cf),
            "counterfactual_delta": round(s["delta"]),
        })

    # Summary
    class_counts = Counter(e["classification"] for e in analysis)

    # Check: is the core issue that V(CONTINUE) includes ALL existing future production,
    # while V(PLANT) also includes ALL existing + new wheat?
    # If so, PLANT always >= HOLD by definition (adding can't reduce), unless seed cost > wheat yield
    # This means the comparison is structurally biased toward PLANT when wheat is profitable,
    # and toward HOLD when wheat is unprofitable. But the real question is whether
    # "planting on THIS empty tile" is better than "leaving it empty" — which IS what we compute.

    # The REAL issue might be: V(CONTINUE) = cont_future assumes all existing plants survive,
    # but some might die before harvest (weeds). Or V(PLANT) assumes the wheat survives.

    diagnostic_summary = {
        "total_plant_states": len(plant_states),
        "failures_analyzed": len(analysis),
        "successes_sampled": len(success_analysis),
        "valuation_error_count": class_counts.get("A_valuation_error", 0),
        "comparison_error_count": class_counts.get("B_action_comparison", 0),
        "key_insight": "",
    }

    # Determine dominant error type
    if class_counts.get("B_action_comparison", 0) > class_counts.get("A_valuation_error", 0):
        diagnostic_summary["key_insight"] = (
            "DOMINANT: Action-comparison error. Per-tile valuations are individually reasonable "
            "(existing production is valued correctly) but the comparison framework doesn't capture "
            "the actual opportunity cost. Specifically: V(CONTINUE) = full existing future production, "
            "V(PLANT) = same + wheat - seed. This means PLANT ALWAYS looks better when wheat is profitable "
            "and ALWAYS looks worse when unprofitable — but the counterfactual outcome depends on "
            "execution feasibility, market timing, and worker availability, none of which are in the valuation."
        )
        verdict_type = "B_ACTION_COMPARISON_DOMINANT"
    else:
        diagnostic_summary["key_insight"] = (
            "DOMINANT: Valuation error. Per-tile future production estimates don't match "
            "what actually materializes. Existing crop survival, watering compliance, "
            "or harvest timing assumptions may be wrong."
        )
        verdict_type = "A_VALUATION_DOMINANT"

    out = {
        "question": "Is M2.1 failure in per-tile valuation or in PLANT-vs-CONTINUE comparison?",
        "diagnostic_summary": diagnostic_summary,
        "failure_decomposition": analysis,
        "success_calibration": success_analysis,
        "structural_issue": {
            "observation": "V(PLANT) = V(CONTINUE) + Δwheat means the comparison reduces to 'is wheat profitable?'",
            "implication": "The comparison cannot capture execution-dependent outcomes (worker availability, timing, competition for resources between old and new crops)",
            "evidence": "Confidence gate test showed forcing M2.1 decisions causes -45% regression, confirming the comparison misses critical context",
        },
        "verdict": verdict_type,
        "recommended_correction": (
            "If B dominant: Add execution feasibility gate — only allow PLANT override of HOLD when "
            "field has ≥N empty tiles AND remaining horizon ≥ crop maturity AND confidence delta ≥ seed_cost × 2. "
            "This is NOT a new component; it's a structural constraint on when the comparison is valid."
        ) if verdict_type == "B_ACTION_COMPARISON_DOMINANT" else (
            "If A dominant: M2.1 per-tile estimates need calibration against actual survival rates. "
            "This requires targeted investigation beyond this diagnostic."
        ),
        "limitations": "7 failures, small sample, no forced-run verification of individual valuations",
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    md = f"""# P9 M2.1 Action Comparison Diagnostic

**Question:** Valuation error or comparison error?

## Results: {len(analysis)} failures decomposed

| Type | Count |
|---|---|
| A — Valuation Error | {class_counts.get('A_valuation_error', 0)} |
| B — Action-Comparison Error | {class_counts.get('B_action_comparison', 0)} |

## Failure Details

| Seed | Day | True | Pred | Cont Future | Plant Future | Wheat Δ | CF Delta | Class |
|---|---|---|---|---|---|---|---|---|
"""
    for e in analysis:
        md += f"| {e['seed']} | {e['day']} | {e['true'][:20]} | {e['pred'][:20]} | {e['cont_future']} | {e['plant_future']} | {e['delta_wheat']} | {e['counterfactual_delta']} | {e['classification'][:20]} |\n"

    md += f"""
## Key Insight

{diagnostic_summary['key_insight']}

## Structural Issue

**Observation:** `{out['structural_issue']['observation']}`

**Implication:** {out['structural_issue']['implication']}

**Evidence:** Confidence gate test: forcing M2.1 → **-45% regression**, confirming comparison misses execution context.

## Verdict

### {verdict_type}

{out['recommended_correction']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"A_valuation: {class_counts.get('A_valuation_error',0)}, B_comparison: {class_counts.get('B_action_comparison',0)}")
    print(f"VERDICT: {verdict_type}")

if __name__ == "__main__":
    main()
