#!/usr/bin/env python3
"""Leader clone simulation: Our agent vs KAWASHIGI and Ryo_Hasegawa.

Each match runs in a subprocess to avoid module conflicts between
the different src/ packages.
"""
import json
import os
import subprocess
import sys
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tools", "out")  # FIX: research/output was archived away

TEMPLATE = r'''
import sys, os, json
sys.path.insert(0, r"{our_path}")
sys.path.insert(0, r"{clone_parent}")

from src.main import agent_function as our_fn

{clone_import}

from kaggle_environments import make

env = make("kaggriculture", configuration={{"episodeSteps": 720, "seed": {seed}}}, debug=False)
env.run([our_fn, clone_fn])
us = int(env.steps[-1][0].reward or 0)
them = int(env.steps[-1][1].reward or 0)
print("@@@" + json.dumps({{"us": us, "them": them, "win": us > them}}))
'''

# NOTE 2026-08-29: leader_behavioral_clones/ deleted by owner decision;
# these imports only resolve if the clones are re-derived from replays.
KAWA_IMPORT = """
import leader_behavioral_clones.KAWASHIGI.agent as kawa_mod
clone_fn = kawa_mod.agent
"""

RYO_IMPORT = """
import leader_behavioral_clones.Ryo_Hasegawa.agent as ryo_mod
clone_fn = ryo_mod.agent_function
"""

def run_match(clone_name, clone_import, seed):
    code = TEMPLATE.format(
        our_path=ROOT,
        clone_parent=ROOT,
        clone_import=clone_import,
        seed=seed,
    )
    tmp = os.path.join(ROOT, "_match_tmp.py")
    with open(tmp, "w") as f:
        f.write(code)

    r = subprocess.run([sys.executable, tmp],
                       capture_output=True, text=True, timeout=120, cwd=ROOT)
    try:
        os.unlink(tmp)
    except:
        pass

    for line in (r.stdout or "").split("\n"):
        if line.startswith("@@@"):
            return json.loads(line[3:])

    err = (r.stderr or "")[-500:]
    print(f"    ERROR seed {seed}: {err}")
    return {"us": 0, "them": 0, "win": False}


def run_batch(clone_name, clone_import, seeds):
    results = []
    for seed in seeds:
        print(f"  seed {seed:>3}...", end=" ", flush=True)
        r = run_match(clone_name, clone_import, seed)
        results.append({"seed": seed, **r})
        w = "W" if r["win"] else "L"
        print(f"us=${r['us']:>8,} vs them=${r['them']:>8,} [{w}]")
    return results


def summarize(label, results):
    scores_us = [r["us"] for r in results]
    scores_them = [r["them"] for r in results]
    wins = sum(1 for r in results if r["win"])
    print(f"\n  --- {label} ---")
    print(f"  Our mean:     ${statistics.mean(scores_us):,.0f}")
    print(f"  Their mean:   ${statistics.mean(scores_them):,.0f}")
    print(f"  Our best:     ${max(scores_us):,.0f}")
    print(f"  Our worst:    ${min(scores_us):,.0f}")
    print(f"  Win rate:     {wins}/{len(results)} ({100*wins/len(results):.0f}%)")
    return {
        "our_mean": round(statistics.mean(scores_us)),
        "their_mean": round(statistics.mean(scores_them)),
        "our_best": max(scores_us),
        "our_worst": min(scores_us),
        "wins": wins,
        "total": len(results),
        "win_rate": round(wins / len(results), 2),
    }


def main():
    all_seeds = sorted([3, 6, 12, 4, 8, 15])
    report = {}

    # ── vs KAWASHIGI ──
    print("=" * 60)
    print("  OUR AGENT vs KAWASHIGI")
    print("=" * 60)
    kawa_results = run_batch("KAWASHIGI", KAWA_IMPORT, all_seeds)
    report["vs_kawashigi"] = summarize("vs KAWASHIGI", kawa_results)
    report["vs_kawashigi"]["per_seed"] = kawa_results

    # ── vs Ryo_Hasegawa ──
    print("\n" + "=" * 60)
    print("  OUR AGENT vs RYO_HASEGAWA")
    print("=" * 60)
    ryo_results = run_batch("RYO", RYO_IMPORT, all_seeds)
    report["vs_ryo"] = summarize("vs Ryo_Hasegawa", ryo_results)
    report["vs_ryo"]["per_seed"] = ryo_results

    # ── Final summary ──
    print("\n" + "=" * 60)
    print("  FINAL SUMMARY")
    print("=" * 60)
    k = report["vs_kawashigi"]
    r = report["vs_ryo"]
    print(f"\n  {'':20s} {'KAWASHIGI':>14s} {'Ryo':>14s}")
    print(f"  {'Our mean':<20s} ${k['our_mean']:>12,}   ${r['our_mean']:>12,}")
    print(f"  {'Their mean':<20s} ${k['their_mean']:>12,}   ${r['their_mean']:>12,}")
    print(f"  {'Win rate':<20s} {k['wins']}/{k['total']:<12d} {r['wins']}/{r['total']:<12d}")
    print(f"  {'Our worst':<20s} ${k['our_worst']:>12,}   ${r['our_worst']:>12,}")

    os.makedirs(OUT, exist_ok=True)
    out_path = os.path.join(OUT, "p11_leader_clone_matches.json")
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
