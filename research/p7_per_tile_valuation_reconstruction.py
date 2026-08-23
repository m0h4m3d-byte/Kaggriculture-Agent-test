"""
p7_per_tile_valuation_reconstruction.py — Phase 7.1D.1 Per-State Future Production (READ-ONLY)

Compares M1, M2 (generic), M2.1 (per-tile) on 23 states with known preference.
No ranking, no src/ changes.

Output: p7_per_tile_valuation_reconstruction.json + P7_PER_TILE_VALUATION_RECONSTRUCTION.md
"""
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_COVERAGE = os.path.join(HERE, "output", "p7_counterfactual_coverage.json")
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p7_per_tile_valuation_reconstruction.json")
OUT_MD = os.path.join(HERE, "output", "P7_PER_TILE_VALUATION_RECONSTRUCTION.md")

# Crop mechanics from kaggriculture.py
CROPS = {
    "WHEAT": {"first": 2, "max": 4, "yield": 6, "ongoing": False},
    "STRAWBERRY": {"first": 10, "max": 16, "yield": 4, "ongoing": True, "harvests": [10,12,14,16]},
    "MELON": {"first": 10, "max": 12, "yield": 6, "ongoing": False},
    "CARROT": {"first": 2, "max": 3, "yield": 4, "ongoing": False},
    "TOMATO": {"first": 8, "max": 8, "yield": 4, "ongoing": True},
}
PRICE = {"WHEAT":25, "STRAWBERRY":120, "MELON":250, "CARROT":35, "TOMATO":60}

def per_tile_future(tiles, day):
    """Deterministic future production from existing tiles (optimal watering, no new fertilizer)."""
    total = 0
    for t in tiles:
        if t.get("kind")!="PLANT":
            continue
        crop = t.get("crop")
        if crop not in CROPS:
            continue
        planted = t.get("planted_day", day)
        age = day - planted
        # For ongoing strawberry
        if CROPS[crop]["ongoing"]:
            for hd in CROPS[crop].get("harvests", []):
                h_day = planted + hd
                if h_day >= day and h_day <= 29:
                    # Yield 1, or 2 if fertilized and will be watered (assume 1 for now)
                    y = 2 if t.get("fertilized_until_day", -1) >= h_day else 1
                    total += y * PRICE.get(crop, 60)
        else:
            # One-time: if not yet harvested and age <= max, yield
            if t.get("yield_units",0) > 0 and age >= CROPS[crop]["first"]:
                # Can harvest now or soon
                y = t.get("yield_units", 1)
                # If in window and not yet max, could add water bonus
                if age >= (CROPS[crop]["max"]+1)//2 and age <= CROPS[crop]["max"]:
                    y = min(CROPS[crop]["yield"], y + 1)
                total += y * PRICE.get(crop, 25)
            elif age < CROPS[crop]["first"]:
                # Will be harvestable in future
                total += CROPS[crop]["yield"] * PRICE.get(crop, 25) * 0.5  # discounted for time
    return total

def new_wheat_future(day):
    remaining = (29 - day)*24
    if remaining >= 4*24:
        return CROPS["WHEAT"]["yield"] * PRICE["WHEAT"] - 10
    return -10

def main():
    with open(IN_COVERAGE, encoding="utf-8") as f:
        cov = json.load(f)
    with open(IN_DECISION, encoding="utf-8") as f:
        dec = json.load(f)
    # Build lookup for decision states
    lookup = {}
    for seed, states in dec["games"].items():
        for rec in states:
            key = (str(seed), rec["state_before"]["time"]["day"], rec["state_before"]["time"]["hour"])
            lookup[key] = rec

    cov_results = cov.get("preference_results", cov.get("results", []))
    test_cases = [r for r in cov_results if "UNKNOWN" not in r["preference_evidence"]]
    # Also include from targeted? Use coverage
    results = []
    for cov_rec in test_cases:
        key = (str(cov_rec["seed"]), cov_rec["time"]["day"], cov_rec["time"]["hour"])
        rec = lookup.get(key)
        if not rec:
            continue
        sb = rec["state_before"]
        tiles = sb["tiles_sparse"]
        day = sb["time"]["day"]
        # M1: immediate only (SELL)
        # For PLANT vs CONTINUE, immediate 0 for both, so M1 predicts tie -> CONTINUE (by default)
        # M2 generic: remaining harvests * yield (generic 2 harvests)
        # M2.1 per-tile: actual per-tile future
        # Compute per-tile futures
        cont_future = per_tile_future(tiles, day)
        # PLANT adds new wheat
        plant_future = cont_future + new_wheat_future(day)
        # For SELL vs CONTINUE, immediate matters
        # Determine candidate pair
        cands = cov_rec["candidates"]
        if "PLANT" in cands:
            # M1: both 0 -> tie -> CONTINUE
            m1_pred = "CONTINUE"
            # M2 generic: 2*4*120=960 for CONTINUE vs 140 for PLANT -> CONTINUE
            m2_pred = "CONTINUE" if 960 > 140 else "PLANT"
            # M2.1 per-tile: compare plant_future vs cont_future
            m21_pred = "PLANT > CONTINUE" if plant_future > cont_future else "CONTINUE > PLANT"
            # Map to preference labels
            m1_label = "CONTINUE > PLANT"
            m2_label = "CONTINUE > PLANT" if m2_pred=="CONTINUE" else "PLANT > CONTINUE"
            m21_label = m21_pred
        else:  # SELL
            # SELL immediate = shed*price
            shed_amt = sum(v for k,v in sb["shed"].items() if k in ["MELON","STRAWBERRY","WHEAT"])
            m1_label = "SELL > CONTINUE" if shed_amt>0 else "CONTINUE > SELL"
            m2_label = m1_label
            m21_label = m1_label
            cont_future = 0
            plant_future = 0

        true_pref = cov_rec["preference_evidence"]
        # Check correctness
        results.append({
            "seed": cov_rec["seed"],
            "time": cov_rec["time"],
            "candidates": cands,
            "true": true_pref,
            "m1_pred": m1_label,
            "m2_pred": m2_label,
            "m21_pred": m21_label,
            "m1_correct": m1_label==true_pref,
            "m2_correct": m2_label==true_pref,
            "m21_correct": m21_label==true_pref,
            "cont_future": cont_future,
            "plant_future": plant_future,
            "delta": cov_rec["raw_delta_by_horizon"]["terminal"],
        })

    # Compare
    m1_c = sum(1 for r in results if r["m1_correct"])
    m2_c = sum(1 for r in results if r["m2_correct"])
    m21_c = sum(1 for r in results if r["m21_correct"])
    changed = sum(1 for r in results if r["m2_pred"] != r["m21_pred"])
    improved = sum(1 for r in results if not r["m2_correct"] and r["m21_correct"])
    worsened = sum(1 for r in results if r["m2_correct"] and not r["m21_correct"])

    out = {
        "M1_baseline": f"{m1_c}/{len(results)} correct (immediate only)",
        "M2_generic": f"{m2_c}/{len(results)} correct (generic remaining harvests)",
        "M2_1_per_tile": f"{m21_c}/{len(results)} correct (per-tile future from EconomicState)",
        "per_state_comparison": results,
        "changed_predictions": f"{changed} states where M2 -> M2.1 changed prediction",
        "improved": improved,
        "worsened": worsened,
        "unchanged_failures": len(results) - m21_c,
        "evidence": "per-tile future uses crop, maturity, yield_units, fertilization, deadlines from tiles_sparse hour 0",
        "uncertainty": "assumes optimal watering, no price evolution, no fertilizer beyond current",
        "limitations": "23 states, small sample, future production heuristic still simplified, no market/temporal interaction",
        "verdict": f"M2.1 {m21_c}/{len(results)} vs M2 {m2_c}/{len(results)} — {'improved' if m21_c>m2_c else 'no improvement' if m21_c==m2_c else 'worsened'}; per-tile granularity {'helps' if improved>0 else 'does not help'}",
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    md = f"""# P7 Per-Tile Valuation Reconstruction

**Status:** READ-ONLY, no ranking, 23 states

## Comparison

| Model | Correct |
|---|---|
| M1 immediate | {m1_c}/{len(results)} |
| M2 generic future | {m2_c}/{len(results)} |
| M2.1 per-tile future | {m21_c}/{len(results)} |

## Changed predictions (M2 -> M2.1): {changed} states

| Seed | Time | True | M2 | M2.1 | Cont future | Plant future | Delta |
|---|---|---|---|---|---|---|---|
"""
    for r in results:
        if r["m2_pred"] != r["m21_pred"]:
            md += f"| {r['seed']} d{r['time']['day']} | {r['true']} | {r['m2_pred']} | {r['m21_pred']} | {r['cont_future']:.0f} | {r['plant_future']:.0f} | {r['delta']:+.0f} |\n"
    if changed==0:
        md += f"| — | — | — | — | — | — | — |\n"
    md += f"""
## Improved: {improved} (M2 wrong -> M2.1 correct), Worsened: {worsened}

## Unchanged failures: {len(results)-m21_c}/{len(results)}

## Evidence

- {out['evidence']}

## Uncertainty

- {out['uncertainty']}

## Verdict

- **{out['verdict']}**

## Limitations

- {out['limitations']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"M1 {m1_c}/{len(results)}, M2 {m2_c}/{len(results)}, M2.1 {m21_c}/{len(results)}, changed {changed}, improved {improved}")

if __name__ == "__main__":
    main()
