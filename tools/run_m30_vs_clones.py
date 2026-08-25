#!/usr/bin/env python3
"""M30 vs leader clones — run from PROJECT ROOT with proper sys.path."""
import json, os, statistics, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kaggle_environments import make
import src.main as mm
import src.main as our_mod

# Import clones from parent
from leader_behavioral_clones.KAWASHIGI.agent import agent as kawa_agent
from leader_behavioral_clones.Ryo_Hasegawa.agent import agent_function as ryo_fn

def run_match(m30_on, clone_fn, seed):
    """Run one match: our agent (M30 ON/OFF) vs clone."""
    # Reset our agent
    mm.agent.reset()

    # Set toggles
    if m30_on:
        os.environ["KAGG_M30_PHASE1"] = "1"
        os.environ["KAGG_M30_PHASE2"] = "1"
    else:
        os.environ.pop("KAGG_M30_PHASE1", None)
        os.environ.pop("KAGG_M30_PHASE2", None)

    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed

    def our_wrapped(obs):
        return mm.agent_function(obs)

    env.run([our_wrapped, clone_fn])
    final = env.steps[-1]
    us = int(final[0].reward) if final[0].reward is not None else 0
    them = int(final[1].reward) if final[1].reward is not None else 0
    return us, them, us > them


def summarize(label, results):
    scores_us = [r[0] for r in results]
    scores_them = [r[1] for r in results]
    wins = sum(1 for r in results if r[2])
    mean_us = statistics.mean(scores_us) if scores_us else 0
    mean_them = statistics.mean(scores_them) if scores_them else 0
    gaps = [r[0] - r[1] for r in results]
    mean_gap = statistics.mean(gaps) if gaps else 0
    print(f"\n  --- {label} ---")
    print(f"  Our mean:   ${mean_us:,.0f}")
    print(f"  Their mean: ${mean_them:,.0f}")
    print(f"  Mean gap:   {mean_gap:+,.0f}")
    print(f"  Wins:       {wins}/{len(results)} ({100*wins/len(results):.0f}%)")
    return {
        "our_mean": round(mean_us), "their_mean": round(mean_them),
        "mean_gap": round(mean_gap), "wins": wins, "total": len(results),
        "win_rate": round(wins/len(results), 2), "per_seed": results,
    }


def main():
    dev_seeds = sorted([3, 6, 12, 4, 8, 15])
    report = {}

    for m30_on, group_label in [(False, "GB_OFF"), (True, "M30_ON")]:
        state_label = "GOLDEN_BASELINE (M30 OFF)" if not m30_on else "M30 Phase 1+2 ON"

        print("\n" + "=" * 60)
        print(f"  {state_label}")
        print("=" * 60)

        # vs KAWASHIGI
        kawa_results = []
        for seed in dev_seeds:
            print(f"  seed {seed:>3}: ", end="", flush=True)
            us, them, win = run_match(m30_on, kawa_agent, seed)
            kawa_results.append((us, them, win))
            print(f"us=${us:,} vs kawa=${them:,} {'W' if win else 'L'}")

        kawa_sum = summarize(f"{state_label} vs KAWASHIGI", kawa_results)

        # vs RYO
        ryo_results = []
        for seed in dev_seeds:
            print(f"  seed {seed:>3}: ", end="", flush=True)
            us, them, win = run_match(m30_on, ryo_fn, seed)
            ryo_results.append((us, them, win))
            print(f"us=${us:,} vs ryo=${them:,} {'W' if win else 'L'}")

        ryo_sum = summarize(f"{state_label} vs RYO", ryo_results)

        report[group_label] = {
            "vs_kawashigi": kawa_sum,
            "vs_ryo": ryo_sum,
        }

    # ═══ COMPARISON ═══
    print("\n" + "=" * 60)
    print("COMPARISON")
    print("=" * 60)

    gb_k = report["GB_OFF"]["vs_kawashigi"]
    m30_k = report["M30_ON"]["vs_kawashigi"]
    gb_r = report["GB_OFF"]["vs_ryo"]
    m30_r = report["M30_ON"]["vs_ryo"]

    print(f"\n  vs KAWASHIGI:")
    print(f"    GB mean gap:  {gb_k['mean_gap']:+,.0f}")
    print(f"    M30 mean gap: {m30_k['mean_gap']:+,.0f}")
    print(f"    Delta:        {m30_k['mean_gap'] - gb_k['mean_gap']:+,.0f}")

    print(f"\n  vs RYO:")
    print(f"    GB mean gap:  {gb_r['mean_gap']:+,.0f}")
    print(f"    M30 mean gap: {m30_r['mean_gap']:+,.0f}")
    print(f"    Delta:        {m30_r['mean_gap'] - gb_r['mean_gap']:+,.0f}")

    out_path = os.path.join(ROOT, "research", "output", "p13_m30_vs_clones.json")
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False, default=str)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
