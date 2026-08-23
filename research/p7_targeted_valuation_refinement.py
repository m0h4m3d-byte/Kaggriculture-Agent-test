"""
p7_targeted_valuation_refinement.py — Phase 7.1D.4 Targeted Valuation Refinement (READ-ONLY)

Compares M2.1 vs M2.1 + constraint guard on same 23 states.
No ranking, no src/ changes, no tuning.

Output: p7_targeted_valuation_refinement.json + P7_TARGETED_VALUATION_REFINEMENT.md
Verdict: REFINEMENT_SUPPORTED / NO_MEANINGFUL_GAIN / REFINEMENT_REJECTED
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
IN_PER_TILE = os.path.join(HERE, "output", "p7_per_tile_valuation_reconstruction.json")
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
IN_COVERAGE = os.path.join(HERE, "output", "p7_counterfactual_coverage.json")
OUT_JSON = os.path.join(HERE, "output", "p7_targeted_valuation_refinement.json")
OUT_MD = os.path.join(HERE, "output", "P7_TARGETED_VALUATION_REFINEMENT.md")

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

def is_plant_feasible(state_before):
    """Constraint guard: cash, seed, field, shed — from game rules, not tuned."""
    sb = state_before
    # Need WHEAT seed (or cash to buy) and field empty and shed space for future
    seeds = sb["seeds"].get("WHEAT",0)
    cash = sb["cash"]
    # Need seed or cash to buy seed (10)
    if seeds <=0 and cash < 10:
        return False, "no seed and cash<10"
    # Need field empty
    unlocked = len(sb["field"]["unlocked_quadrants"])*25
    empty = unlocked - len(sb["tiles_sparse"])
    if empty <= 0:
        return False, "field full"
    # Need shed space for future harvest (6 units) — if shed >94, future harvest may overflow
    shed_total = sum(sb["shed"].values())
    if shed_total > 94:
        return False, f"shed {shed_total}/100 near-full"
    return True, "feasible"

def main():
    per, dec, cov = load()
    # per has per_state_comparison with m1/m2/m21 etc.
    results = []
    for rec in per["per_state_comparison"]:
        seed = rec["seed"]
        day = rec["time"]["day"]
        hour = rec["time"]["hour"]
        true_pref = rec["true"]
        m21_pred = rec["m21_pred"]
        # Get full state for guard check
        state_rec = get_state(seed, day, hour, dec)
        if not state_rec:
            continue
        sb = state_rec["state_before"]
        cands = state_rec["legal_farm"]["farmer"]  # not needed
        # Determine if candidate is PLANT vs CONTINUE
        is_plant = "PLANT" in m21_pred
        # Check feasibility for PLANT
        feasible, reason = is_plant_feasible(sb)
        # Refined prediction: if M2.1 says PLANT but infeasible, flip to CONTINUE
        if m21_pred == "PLANT > CONTINUE" and not feasible:
            refined_pred = "CONTINUE > PLANT"
        else:
            refined_pred = m21_pred
        # For SELL vs CONTINUE, SELL always feasible if shed has item (which it does when SELL legal)
        # So no guard for SELL
        correct_baseline = (m21_pred == true_pref)
        correct_refined = (refined_pred == true_pref)
        results.append({
            "seed": seed,
            "time": rec["time"],
            "true": true_pref,
            "m21_pred": m21_pred,
            "refined_pred": refined_pred,
            "feasible": feasible,
            "reason": reason,
            "correct_baseline": correct_baseline,
            "correct_refined": correct_refined,
            "delta": rec["delta"],
        })

    correct_baseline = sum(1 for r in results if r["correct_baseline"])
    correct_refined = sum(1 for r in results if r["correct_refined"])
    changed = sum(1 for r in results if r["m21_pred"] != r["refined_pred"])
    improved = sum(1 for r in results if not r["correct_baseline"] and r["correct_refined"])
    worsened = sum(1 for r in results if r["correct_baseline"] and not r["correct_refined"])

    if correct_refined > correct_baseline and improved > worsened:
        verdict = "REFINEMENT_SUPPORTED"
    elif correct_refined == correct_baseline:
        verdict = "NO_MEANINGFUL_GAIN"
    else:
        verdict = "REFINEMENT_REJECTED"

    out = {
        "baseline_model": "M2.1 per-tile future production (16/23)",
        "refinement_definition": "M2.1 + constraint guard (cash<10 or field full or shed>94 → PLANT infeasible → CONTINUE)",
        "semantic_basis": "game rules: PLANT requires seed+cash+field+shed (kaggriculture.py:404, shed 100), not tuned threshold (shed 94 = 100-6 wheat yield)",
        "correct_baseline": f"{correct_baseline}/{len(results)}",
        "correct_refined": f"{correct_refined}/{len(results)}",
        "changed_predictions": changed,
        "improved": improved,
        "worsened": worsened,
        "unchanged_failures": len(results) - correct_refined,
        "failure_analysis": "guard flipped PLANT to CONTINUE when infeasible; check if those flips were correct",
        "complexity_cost": "1 additional feasibility check, no new V parameters",
        "verdict": verdict,
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    md = f"""# P7 Targeted Valuation Refinement

**Status:** READ-ONLY, 23 states

## Baseline

- {out['baseline_model']}

## Refinement

- {out['refinement_definition']}
- Basis: {out['semantic_basis']}

## Results

| Metric | Count |
|---|---|
| Baseline correct | {correct_baseline}/{len(results)} |
| Refined correct | {correct_refined}/{len(results)} |
| Changed | {changed} |
| Improved | {improved} |
| Worsened | {worsened} |
| Unchanged failures | {len(results)-correct_refined}/{len(results)} |

## Verdict

- **{verdict}**
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"baseline {correct_baseline}/{len(results)}, refined {correct_refined}/{len(results)}, improved {improved}, verdict {verdict}")

if __name__ == "__main__":
    main()
