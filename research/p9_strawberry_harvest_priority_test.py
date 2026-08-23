"""
p9_strawberry_harvest_priority_test.py — Phase 9 Strawberry Harvest Priority Test

ONE change: STRAWBERRY + day∈[10,16] + yield_units>0 → HARVEST prio 1 (instead of 2)
Test on dev seeds → independent seeds. No other changes.

Output: p9_strawberry_harvest_priority_test.json + P9_STRAWBERRY_HARVEST_PRIORITY_TEST.md
"""
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "output", "p9_strawberry_harvest_priority_test.json")
OUT_MD = os.path.join(HERE, "output", "P9_STRAWBERRY_HARVEST_PRIORITY_TEST.md")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kaggle_environments import make  # noqa: E402
import src.main as main_mod  # noqa: E402
import src.planner as planner_mod  # noqa: E402

TURNS = 720
DEV_SEEDS = [3, 6, 12, 15, 17, 21]
DEV_BASELINE = {3: 78430, 6: 80705, 12: 76742, 15: 76664, 17: 58883, 21: 77526}
INDEP_SEEDS = [30, 31, 32, 33, 34]
HOLDOUT_SEEDS = [0, 1, 2, 4, 5, 7, 8, 9, 10, 11]

def run_seed(seed):
    main_mod.agent.reset()
    env = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([main_mod.agent_function, "starter"])
    final = env.steps[-1]
    reward = final[0].reward if final[0].reward is not None else 0

    # Extract strawberry stats from final observation
    obs = final[0].observation
    me = obs.farms[0] if hasattr(obs, "farms") else obs["farms"][0]
    private = obs.private if hasattr(obs, "private") else obs.get("private", {})

    # Count strawberry in shed (harvested and sold)
    straw_sold = private.get("shed", {}).get("STRAWBERRY", 0) if isinstance(private, dict) else 0

    # Count remaining strawberry plants
    straw_plants = 0
    tiles = me.tiles if hasattr(me, "tiles") else me.get("tiles", [])
    for row in tiles:
        for t in row:
            if isinstance(t, dict) and t.get("kind") == "PLANT" and t.get("crop") == "STRAWBERRY":
                straw_plants += 1

    return {
        "reward": reward,
        "straw_in_shed": straw_sold,
        "straw_plants_remaining": straw_plants,
    }

def run_with_priority(priority_val):
    """Monkey-patch planner to use given strawberry harvest priority during d10-16."""
    orig_collect = planner_mod.FarmPlanner.collect_jobs

    def patched_collect(self, day, tiles, shed, seeds, invs, animals_ordered, prices=None):
        jobs = orig_collect(self, day, tiles, shed, seeds, invs, animals_ordered, prices)
        # Apply priority change
        patched = []
        for j in jobs:
            if (isinstance(j, tuple) and len(j) >= 3
                    and j[1] == "HARVEST"
                    and day >= 10 and day <= 16):
                # Check if this tile has strawberry
                x, y = j[0]
                t = tiles[y][x]
                if isinstance(t, dict) and t.get("crop") == "STRAWBERRY" and t.get("yield_units", 0) > 0:
                    # Replace with priority 1
                    new_j = list(j)
                    new_j[2] = priority_val
                    patched.append(tuple(new_j))
                    continue
            patched.append(j)
        return patched

    planner_mod.FarmPlanner.collect_jobs = patched_collect
    return orig_collect

def main():
    results = {}

    for variant_name, prio in [("baseline_prio2", 2), ("treated_prio1", 1)]:
        print(f"\n=== {variant_name} (strawberry harvest prio={prio}) ===")
        orig = run_with_priority(prio)

        dev_results = {}
        for seed in DEV_SEEDS:
            r = run_seed(seed)
            dev_results[seed] = r
            print(f"  dev seed {seed}: reward={r['reward']:.0f} straw_shed={r['straw_in_shed']}")

        indep_results = {}
        for seed in INDEP_SEEDS:
            r = run_seed(seed)
            indep_results[seed] = r
            print(f"  indep seed {seed}: reward={r['reward']:.0f}")

        holdout_rewards = []
        for seed in HOLDOUT_SEEDS:
            r = run_seed(seed)
            holdout_rewards.append(r["reward"])

        holdout_avg = sum(holdout_rewards) / len(holdout_rewards) if holdout_rewards else 0

        planner_mod.FarmPlanner.collect_jobs = orig  # restore

        import statistics
        dev_mean = statistics.mean([r["reward"] for r in dev_results.values()])
        indep_mean = statistics.mean([r["reward"] for r in indep_results.values()])
        total_straw = sum(r["straw_in_shed"] for r in dev_results.values())

        results[variant_name] = {
            "priority": prio,
            "dev_rewards": {s: r["reward"] for s, r in dev_results.items()},
            "dev_mean": dev_mean,
            "dev_total_straw": total_straw,
            "indep_rewards": {s: r["reward"] for s, r in indep_results.items()},
            "indep_mean": indep_mean,
            "holdout_rewards": holdout_rewards,
            "holdout_mean": holdout_avg,
            "holdout_worst": min(holdout_rewards),
        }
        print(f"  dev mean {dev_mean:.0f}, indep mean {indep_mean:.0f}, holdout mean {holdout_avg:.0f}")

    # Comparison
    base = results["baseline_prio2"]
    treat = results["treated_prio1"]

    dev_delta = treat["dev_mean"] - base["dev_mean"]
    indep_delta = treat["indep_mean"] - base["indep_mean"]
    holdout_delta = treat["holdout_mean"] - base["holdout_mean"]

    per_seed_delta = {}
    any_collapse = False
    for seed in DEV_SEEDS:
        d = treat["dev_rewards"][seed] - base["dev_rewards"][seed]
        per_seed_delta[seed] = d
        baseline_own = DEV_BASELINE.get(seed, base["dev_rewards"][seed])
        if treat["dev_rewards"][seed] < baseline_own - 3000:
            any_collapse = True

    # Verdict
    meaningful_improvement = dev_delta >= 1000 or indep_delta >= 1000
    no_collapse = not any_collapse
    no_holdout_regression = treat["holdout_mean"] >= 65000
    repeated_across_seeds = sum(1 for d in per_seed_delta.values() if d > 500) >= 3

    if meaningful_improvement and no_collapse and no_holdout_regression and repeated_across_seeds:
        verdict = "SUPPORTED"
    elif not meaningful_improvement:
        verdict = "NOT_SUPPORTED — no meaningful improvement"
    elif any_collapse:
        verdict = "NOT_SUPPORTED — seed collapse detected"
    elif not no_holdout_regression:
        verdict = "NOT_SUPPORTED — holdout regression"
    else:
        verdict = "NOT_SUPPORTED — improvement not consistent across seeds"

    out = {
        "hypothesis": "STRAWBERRY harvest prio 1 during d10-16 increases captured yield without regression",
        "one_change": "planner.py collect_jobs: STRAWBERRY+day[10-16]+yield>0 → prio 1",
        "results": results,
        "comparison": {
            "dev_delta": round(dev_delta),
            "indep_delta": round(indep_delta),
            "holdout_delta": round(holdout_delta),
            "per_seed_delta": per_seed_delta,
            "any_collapse": any_collapse,
        },
        "success_criteria": {
            "meaningful_improvement": meaningful_improvement,
            "no_collapse": no_collapse,
            "no_holdout_regression": no_holdout_regression,
            "repeated_across_seeds": repeated_across_seeds,
        },
        "verdict": verdict,
    }

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    md = f"""# P9 Strawberry Harvest Priority Test

**One change:** STRAWBERRY + day∈[10,16] + yield_units>0 → HARVEST prio 1 (instead of 2)

## Results

| Metric | Baseline (prio 2) | Treated (prio 1) | Delta |
|---|---|---|---|
| Dev mean | {base['dev_mean']:.0f} | {treat['dev_mean']:.0f} | {dev_delta:+.0f} |
| Indep mean | {base['indep_mean']:.0f} | {treat['indep_mean']:.0f} | {indep_delta:+.0f} |
| Holdout mean | {base['holdout_mean']:.0f} | {treat['holdout_mean']:.0f} | {holdout_delta:+.0f} |
| Holdout worst | {base['holdout_worst']:.0f} | {treat['holdout_worst']:.0f} | — |
| Total strawberry (shed) | {base['dev_total_straw']} | {treat['dev_total_straw']} | {treat['dev_total_straw']-base['dev_total_straw']:+d} |

## Per-seed delta (development)

| Seed | Baseline | Treated | Delta |
|---|---|---|---|
"""
    for seed in DEV_SEEDS:
        b = base["dev_rewards"][seed]
        t = treat["dev_rewards"][seed]
        md += f"| {seed} | {b:.0f} | {t:.0f} | {t-b:+.0f} |\n"

    md += f"""
## Success criteria

| Criterion | Pass |
|---|---|
| Meaningful improvement (≥+$1000) | {meaningful_improvement} |
| No seed collapse (<-$3000) | {no_collapse} |
| No holdout regression (≥65k) | {no_holdout_regression} |
| Repeated across ≥3 seeds | {repeated_across_seeds} |

## Verdict

### **{verdict}**
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"VERDICT: {verdict}")
    print(f"Dev delta: {dev_delta:+.0f}, Indep: {indep_delta:+.0f}, Holdout: {holdout_delta:+.0f}")

if __name__ == "__main__":
    main()
