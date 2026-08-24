#!/usr/bin/env python3
"""G0 REPLAY PARITY harness (GOLDEN_BASELINE workspace).

Proves that ONE arm is bit-reproducible on fixed episode seeds:
the same agent directory is run TWICE per seed with the same
configuration={"episodeSteps": 720, "seed": N}; PASS requires

  * identical full-trajectory action fingerprint  (sha256 chain over
    every emitted action of every agent at every step), and
  * identical final reward.

This is the oracle future changes are judged against: any candidate
change merged with its toggle OFF must reproduce these fingerprints
exactly (100% parity with the pristine GOLDEN_BASELINE behaviour).
"""
import argparse
import hashlib
import json
import os
import sys


def trajectory_fingerprint(steps):
    """sha256 over every (step, agent-index, action) triple."""
    h = hashlib.sha256()
    for i, step_states in enumerate(steps):
        for j, st in enumerate(step_states):
            action = getattr(st, "action", None)
            h.update(f"{i}|{j}|".encode())
            h.update(json.dumps(action, sort_keys=True,
                                default=str).encode("utf-8"))
            h.update(b"\x00")
    return h.hexdigest()[:32]


def run_once(agent_function, seed, turns, opponent):
    from kaggle_environments import make
    env = make("kaggriculture",
               configuration={"episodeSteps": turns, "seed": seed},
               debug=False)
    env.run([agent_function, opponent])
    score = env.steps[-1][0].reward
    return {
        "traj": trajectory_fingerprint(env.steps),
        "score": int(score) if score is not None else 0,
        "n_steps": len(env.steps),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm-dir", required=True)
    ap.add_argument("--arm-name", default="GOLDEN_BASELINE")
    ap.add_argument("--seed-start", type=int, default=1)
    ap.add_argument("--seed-end", type=int, default=10)
    ap.add_argument("--turns", type=int, default=720)
    ap.add_argument("--opponent", default="starter")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    # Ensure the output directory exists BEFORE burning minutes on runs.
    out_path = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    sys.path.insert(0, os.path.abspath(args.arm_dir))
    from src.main import agent_function  # noqa: E402

    rows, all_match = [], True
    for seed in range(args.seed_start, args.seed_end + 1):
        a = run_once(agent_function, seed, args.turns, args.opponent)
        b = run_once(agent_function, seed, args.turns, args.opponent)
        match = (a["traj"] == b["traj"] and a["score"] == b["score"]
                 and a["n_steps"] == b["n_steps"])
        all_match &= match
        rows.append({"seed": seed, "run_a": a, "run_b": b,
                     "match": bool(match)})
        print(f"seed {seed:>3}: traj_a={a['traj']} score_a=${a['score']:,} | "
              f"match={'OK' if match else 'MISMATCH'}", flush=True)

    verdict = {
        "arm": args.arm_name,
        "arm_dir": os.path.abspath(args.arm_dir),
        "seed_range": [args.seed_start, args.seed_end],
        "parity_pass": bool(all_match),
        "rows": rows,
    }
    out_path = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(verdict, f, indent=1)
    print("G0 VERDICT: " + ("PASS (bit-identical replay)"
                            if all_match else "FAIL"), flush=True)


if __name__ == "__main__":
    main()
