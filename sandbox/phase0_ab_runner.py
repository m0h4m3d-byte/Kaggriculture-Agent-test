#!/usr/bin/env python3
"""PHASE 0 - A/B runner (GOLDEN_BASELINE workspace).

Runs ONE agent arm (a directory exposing `src/main.py::agent_function`)
against an opponent on fixed episode seeds, using the exact protocol of
tests/test_benchmark.py:

    make("kaggriculture", configuration={"episodeSteps": 720, "seed": N})
    env.run([agent_function, opponent])
    score = env.steps[-1][0].reward

Each arm MUST run in its own process (this script is invoked once per arm)
because both arms expose a top-level package named `src`.

Output: JSON with per-seed scores + aggregate summary.
"""
import argparse
import json
import os
import statistics
import sys
import time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm-dir", required=True,
                    help="Directory whose `src` package provides the agent")
    ap.add_argument("--arm-name", required=True, help="Label for the arm")
    ap.add_argument("--seed-start", type=int, default=1)
    ap.add_argument("--seed-end", type=int, default=30)
    ap.add_argument("--turns", type=int, default=720, help="24h * 30 days")
    ap.add_argument("--opponent", default="starter")
    ap.add_argument("--self", action="store_true",
                    help="Mirror match: run this arm against ITSELF "
                         "(overrides --opponent)")
    ap.add_argument("--set", action="append", default=[],
                    metavar="KEY=VALUE",
                    help="Env var set BEFORE importing the arm "
                         "(engine toggles); repeatable")
    ap.add_argument("--out", required=True, help="Output JSON path")
    args = ap.parse_args()

    # Env toggles MUST be applied BEFORE the arm import reads them.
    for kv in args.set:
        key, _, value = kv.partition("=")
        os.environ[key] = value

    # Arm directory FIRST on sys.path so `src` resolves to THIS arm only.
    sys.path.insert(0, os.path.abspath(args.arm_dir))
    from src.main import agent_function  # noqa: E402
    from kaggle_environments import make  # noqa: E402

    opponent = agent_function if args.self else args.opponent
    rows = []
    for seed in range(args.seed_start, args.seed_end + 1):
        t0 = time.time()
        env = make("kaggriculture",
                   configuration={"episodeSteps": args.turns, "seed": seed},
                   debug=False)
        env.run([agent_function, opponent])
        final = env.steps[-1]
        us = final[0].reward if final[0].reward is not None else 0
        them = final[1].reward if final[1].reward is not None else 0
        dt = time.time() - t0
        rows.append({"seed": seed, "score": int(us), "opp": int(them),
                     "win": bool(us > them), "secs": round(dt, 2)})
        print(f"[{args.arm_name}] seed {seed:>3}: ${us:,} "
              f"(opp ${them:,}) {'W' if us > them else 'L/T'} {dt:.1f}s",
              flush=True)

    scores = [r["score"] for r in rows]
    summary = {
        "arm": args.arm_name,
        "arm_dir": os.path.abspath(args.arm_dir),
        "opponent": ("SELF(mirror)" if args.self else args.opponent),
        "env_overrides": {k: v for k, _, v in
                          (s.partition("=") for s in args.set)},
        "turns": args.turns,
        "seed_range": [args.seed_start, args.seed_end],
        "n": len(rows),
        "mean": round(statistics.mean(scores), 2),
        "median": statistics.median(scores),
        "min": min(scores),
        "max": max(scores),
        "std": round(statistics.pstdev(scores), 2),
        "wins": sum(1 for r in rows if r["win"]),
        "total_secs": round(sum(r["secs"] for r in rows), 1),
    }
    out_path = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "rows": rows}, f, indent=1)
    print("SUMMARY " + json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
