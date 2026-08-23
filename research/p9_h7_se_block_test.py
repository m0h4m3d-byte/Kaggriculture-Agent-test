"""
p9_h7_se_block_test.py — H7 SE-Block Test

ONE hypothesis: Blocking SE quadrant ($4k) improves reward because leaders don't buy it.
Test: Monkey-patch economy to strip BUY_LAND when 3 quadrants already owned.
Compare against frozen baseline on dev seeds → independent → holdout.

No src/ changes. Read-only diagnostic with in-memory patch.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "output", "p9_h7_se_block_test.json")
OUT_MD = os.path.join(HERE, "output", "P9_H7_SE_BLOCK_TEST.md")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kaggle_environments import make
import src.main as mm
import src.economy as econ_mod

TURNS = 720
DEV_SEEDS = [3, 6, 12, 15, 17, 21]
INDEP_SEEDS = [30, 31, 32, 33, 34]
HOLDOUT_SEEDS = [0, 1, 2, 4, 5, 7, 8, 9, 10, 11]

# Baseline rewards (from P8/P9 records)
BASELINE_DEV = {3: 78430, 6: 80705, 12: 76742, 15: 76664, 17: 58883, 21: 77526}
BASELINE_HOLDOUT_MEAN = 65825

def run_with_se_block(seeds):
    """Run games with SE purchase blocked."""
    orig_build = econ_mod.MarketEngine.build_orders

    def patched_build(self, day, hour, me, shed, seeds, prices, money, invs):
        orders = orig_build(self, day, hour, me, shed, seeds, prices, money, invs)
        # Block BUY_LAND if we'd be buying SE (i.e., already have 3 quadrants)
        unlocked = me.get("unlocked_quadrants", ["NW"])
        if len(unlocked) >= 3:
            # Next purchase would be SE ($4000) — strip it
            orders = [o for o in orders if not (isinstance(o, list) and o[0] == "BUY_LAND")]
        return orders

    econ_mod.MarketEngine.build_orders = patched_build

    results = {}
    import src.main as mm
    for seed in seeds:
        mm.agent.reset()
        env = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
        if hasattr(env, "info"):
            env.info["seed"] = seed
        env.run([mm.agent_function, "starter"])
        results[seed] = int(env.steps[-1][0].reward) if env.steps[-1][0].reward is not None else 0

    econ_mod.MarketEngine.build_orders = orig_build
    return results

def main():
    print("=== H7 SE-BLOCK TEST ===\n")

    # Development seeds
    print("Development seeds:")
    dev_results = run_with_se_block(DEV_SEEDS)
    dev_deltas = {}
    for seed in DEV_SEEDS:
        delta = dev_results[seed] - BASELINE_DEV[seed]
        dev_deltas[seed] = delta
        flag = " *** COLLAPSE" if delta < -3000 else (" + IMPROVED" if delta > 1000 else "")
        print(f"  seed {seed}: {BASELINE_DEV[seed]} -> {dev_results[seed]} ({delta:+d}){flag}")

    dev_mean_delta = sum(dev_deltas.values()) / len(dev_deltas)

    # Independent seeds
    print("\nIndependent seeds:")
    indep_results = run_with_se_block(INDEP_SEEDS)
    indep_rewards = list(indep_results.values())
    indep_mean = sum(indep_rewards) / len(indep_rewards)

    # Holdout seeds
    print("Holdout seeds:")
    holdout_results = run_with_se_block(HOLDOUT_SEEDS)
    holdout_rewards = list(holdout_results.values())
    holdout_mean = sum(holdout_rewards) / len(holdout_rewards)
    holdout_worst = min(holdout_rewards)

    # Summary
    any_collapse = any(d < -3000 for d in dev_deltas.values())
    improved_count = sum(1 for d in dev_deltas.values() if d > 500)
    no_holdout_regression = holdout_mean >= 65000

    print(f"\n=== SUMMARY ===")
    print(f"Dev mean delta: {dev_mean_delta:+.0f}")
    print(f"Indep mean: {indep_mean:.0f}")
    print(f"Holdout mean: {holdout_mean:.0f} (baseline was {BASELINE_HOLDOUT_MEAN})")
    print(f"Holdout worst: {holdout_worst}")
    print(f"Improved seeds: {improved_count}/6")
    print(f"Any collapse (<-3000): {any_collapse}")

    # Verdict
    if dev_mean_delta >= 1000 and not any_collapse and no_holdout_regression:
        verdict = "SUPPORTED — SE-block improves performance"
    elif abs(dev_mean_delta) < 1000 and not any_collapse and no_holdout_regression:
        verdict = "NEUTRAL — no significant difference, but saves $4k capital"
    elif any_collapse or not no_holdout_regression:
        verdict = "NOT_SUPPORTED — regression detected"
    else:
        verdict = "NOT_SUPPORTED"

    print(f"\nVERDICT: {verdict}")

    out = {
        "hypothesis": "Blocking SE quadrant purchase ($4k) improves performance",
        "evidence_basis": "7/7 leaders stop at 3 quadrants (NE+SW only), never buy SE",
        "results": {
            "dev": {"rewards": dev_results, "deltas": dev_deltas, "mean_delta": round(dev_mean_delta)},
            "indep": {"rewards": indep_results, "mean": round(indep_mean)},
            "holdout": {"rewards": holdout_results, "mean": round(holdout_mean), "worst": holdout_worst},
        },
        "success_criteria": {
            "no_collapse": not any_collapse,
            "holdout_ok": no_holdout_regression,
            "improved_count": improved_count,
        },
        "verdict": verdict,
        "note": "$4k saved can be reinvested in strawberry/wheat seeds even if reward delta is neutral",
    }

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    md = f"""# P9 H7 SE-Block Test

**Hypothesis:** Blocking SE quadrant purchase ($4k) improves performance.
**Evidence basis:** 7/7 leaders stop at 3 quadrants (NE+SW), never buy SE.

## Development Seeds

| Seed | Baseline | SE-Blocked | Delta |
|---|---|---|---|
"""
    for seed in DEV_SEEDS:
        md += f"| {seed} | {BASELINE_DEV[seed]} | {dev_results[seed]} | {dev_deltas[seed]:+d} |\n"
    md += f"| **Mean** | **{sum(BASELINE_DEV.values())//6}** | **{sum(dev_results.values())//6}** | **{dev_mean_delta:+.0f}** |\n"

    md += f"""
## Independent Seeds

| Seed | Reward |
|---|---|
"""
    for seed in INDEP_SEEDS:
        md += f"| {seed} | {indep_results[seed]} |\n"
    md += f"| **Mean** | **{indep_mean:.0f}** |\n"

    md += f"""
## Holdout Seeds

| Seed | Reward |
|---|---|
"""
    for seed in HOLDOUT_SEEDS:
        md += f"| {seed} | {holdout_results[seed]} |\n"
    md += f"| **Mean** | **{holdout_mean:.0f}** |\n"
    md += f"| **Worst** | **{holdout_worst}** |\n"

    md += f"""
## Success Criteria

| Criterion | Pass |
|---|---|
| No collapse (<-$3000) | {not any_collapse} |
| Holdout ≥65k | {no_holdout_regression} |
| Improved seeds | {improved_count}/6 |

## Verdict

### **{verdict}**

**Note:** Even if reward delta is neutral, saving $4k means more capital available for seeds/animals throughout the game. The indirect benefit may not show in terminal reward but improves financial resilience.
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"\nwrote {OUT_JSON} and {OUT_MD}")

if __name__ == "__main__":
    main()
