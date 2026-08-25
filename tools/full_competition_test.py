#!/usr/bin/env python3
"""Full competition simulation: agent vs diverse opponents across all conditions."""
import json, os, sys, statistics

sys.path.insert(0, ".")
from kaggle_environments import make
from src.main import agent_function

def run_game(agent_fn, opponent, seed, turns=720):
    agent = None
    # Fresh agent instance per game
    import src.main as mm
    mm.agent.reset()
    env = make("kaggriculture", configuration={"episodeSteps": turns, "seed": seed}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([agent_fn, opponent])
    final = env.steps[-1]
    us = int(final[0].reward) if final[0].reward is not None else 0
    them = int(final[1].reward) if final[1].reward is not None else 0
    return us, them, us > them

def summarize(label, results):
    scores = [r[0] for r in results]
    wins = sum(1 for r in results if r[2])
    print(f"\n  {label}:")
    print(f"    Mean: {statistics.mean(scores):,.0f}")
    print(f"    Median: {statistics.median(scores):,.0f}")
    print(f"    Min: {min(scores):,}")
    print(f"    Max: {max(scores):,}")
    print(f"    StdDev: {statistics.stdev(scores):,.0f}" if len(scores) > 1 else "")
    print(f"    Wins: {wins}/{len(results)} ({100*wins/len(results):.0f}%)")
    print(f"    Scores: {sorted(scores)}")
    return {"mean": statistics.mean(scores), "median": statistics.median(scores),
            "min": min(scores), "max": max(scores), "wins": wins,
            "win_rate": wins/len(results), "scores": sorted(scores)}

def main():
    all_seeds = list(range(1, 31))  # 30 seeds for comprehensive testing
    
    print("=" * 60)
    print("  FULL COMPETITION SIMULATION")
    print("  Agent vs Starter + Random across 30 seeds each")
    print("=" * 60)
    
    report = {}
    
    # ═══ Test 1: vs STARTER (30 seeds) ═══
    print("\n--- TEST 1: vs STARTER (30 seeds) ---")
    starter_results = []
    for seed in all_seeds:
        us, them, win = run_game(agent_function, "starter", seed)
        starter_results.append((us, them, win))
        print(f"  seed {seed:>3}: ${us:>8,} vs ${them:>8,} {'W' if win else 'L'}")
    report["vs_starter"] = summarize("vs STARTER (30 seeds)", starter_results)
    
    # ═══ Test 2: vs RANDOM (30 seeds) ═══
    print("\n--- TEST 2: vs RANDOM (30 seeds) ---")
    random_results = []
    for seed in all_seeds:
        us, them, win = run_game(agent_function, "random", seed)
        random_results.append((us, them, win))
        print(f"  seed {seed:>3}: ${us:>8,} vs ${them:>8,} {'W' if win else 'L'}")
    report["vs_random"] = summarize("vs RANDOM (30 seeds)", random_results)
    
    # ═══ Test 3: SELF-PLAY mirror (10 representative seeds) ═══
    print("\n--- TEST 3: SELF-PLAY MIRROR (10 seeds) ---")
    self_seeds = [1, 5, 8, 13, 15, 20, 25, 27, 28, 30]
    import src.main as mm
    self_results = []
    for seed in self_seeds:
        mm.agent.reset()
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        if hasattr(env, "info"):
            env.info["seed"] = seed
        # Same agent both sides — tests determinism
        env.run([agent_function, agent_function])
        p0 = int(env.steps[-1][0].reward or 0)
        p1 = int(env.steps[-1][1].reward or 0)
        deterministic = (p0 == p1)  # same agent should produce same result
        self_results.append((p0, p1, deterministic))
        det_str = "DETERMINISTIC" if deterministic else f"DIVERGED (${p0:,} vs ${p1:,})"
        print(f"  seed {seed:>3}: P0=${p0:>8,} P1=${p1:>8,} {det_str}")
    det_count = sum(1 for r in self_results if r[2])
    report["self_play"] = {
        "seeds": self_seeds,
        "deterministic_count": det_count,
        "total": len(self_seeds),
        "note": "Self-play tests engine reproducibility"
    }
    print(f"  Deterministic: {det_count}/{len(self_seeds)}")
    
    # ═══ FINAL ANALYSIS ═══
    print("\n" + "=" * 60)
    print("  FINAL ANALYSIS")
    print("=" * 60)
    
    s = report["vs_starter"]
    r = report["vs_random"]
    
    overall_pass = (
        s["win_rate"] >= 0.95 and
        s["mean"] >= 70000 and
        r["win_rate"] >= 0.95 and
        r["mean"] >= 70000 and
        s["min"] >= 40000 and
        r["min"] >= 40000
    )
    
    print(f"""
  ┌─────────────────────────────────────────────────┐
  │ vs Starter: mean=${s['mean']:>8,.0f}  wins={s['wins']}/30  min=${s['min']:,}
  │ vs Random:  mean=${r['mean']:>8,.0f}  wins={r['wins']}/30  min=${r['min']:,}
  │ Self-play:  {report['self_play']['deterministic_count']}/{report['self_play']['total']} deterministic
  ├─────────────────────────────────────────────────┤
  │ Overall:    {'✅ PASS' if overall_pass else '❌ FAIL'}
  └─────────────────────────────────────────────────┘
""")
    
    # Regime analysis
    print("  Performance by seed regime:")
    early = [starter_results[i][0] for i in range(min(10))]
    mid = [starter_results[i][0] for i in range(10, min(20))]
    late = [starter_results[i][0] for i in range(20, min(30))]
    print(f"    Seeds 1-10:  mean=${statistics.mean(early):,.0f}")
    print(f"    Seeds 11-20: mean=${statistics.mean(mid):,.0f}")
    print(f"    Seeds 21-30: mean=${statistics.mean(late):,.0f}")

    # Save full report
    out_path = os.path.join(".", "tools", "out", "full_competition_simulation.json")
    with open(out_path, "w") as f:
        json.dump({
            "vs_starter": {"summary": report["vs_starter"],
                           "per_seed": [{"seed": s, "score": r[0], "opp": r[1], "win": r[2]} 
                                        for s, r in zip(all_seeds, starter_results)]},
            "vs_random": {"summary": report["vs_random"],
                          "per_seed": [{"seed": s, "score": r[0], "opp": r[1], "win": r[2]} 
                                       for s, r in zip(all_seeds, random_results)]},
            "self_play": report["self_play"],
            "overall_pass": overall_pass,
        }, f, indent=2, ensure_ascii=False)
    print(f"\nSaved: {out_path}")

if __name__ == "__main__":
    main()
