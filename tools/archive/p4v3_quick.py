#!/usr/bin/env python3
"""
Quick P4-v3 gate: v2a vs v3 on seeds 8,13,15,27 (via phase0_ab_runner).
Output: tools/out/p4v3_quick_summary.json
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
SEEDS = [8, 13, 15, 27]
RUNNER = os.path.join(HERE, "phase0_ab_runner.py")
ARM_DIR = os.path.abspath(os.path.join(HERE, ".."))

ARMS = {
    # v3 is a REPLACEMENT for V2A (branch takes V2A unless it is turned
    # off): default flower 8, dipping to 4 when WOOL dips < threshold
    # during the d10-d14 window in a YARN-less world.
    "v2a": {"set": []},  # default shipped arm (KAGG_P4_V2A defaults 1)
    "v3": {"set": ["KAGG_P4_V2A=0", "KAGG_P4_V3_ADAPTIVE=1"]},
}


def main():
    results = {}
    for arm, cfg in ARMS.items():
        rows = []
        for seed in SEEDS:
            outp = os.path.join(OUT, f"p4v3quick_{arm}_s{seed}.json")
            cmd = [sys.executable, RUNNER,
                   "--arm-dir", ARM_DIR,
                   "--arm-name", arm,
                   "--seed-start", str(seed), "--seed-end", str(seed),
                   "--opponent", "starter",
                   "--out", outp]
            for kv in cfg["set"]:
                cmd += ["--set", kv]
            print(f"[{arm}] seed {seed} start", flush=True)
            subprocess.run(cmd, check=True)
            with open(outp, encoding="utf-8") as f:
                data = json.load(f)
            s = data["summary"]
            row = {"seed": seed, "score": data["rows"][0]["score"],
                   "opp": data["rows"][0]["opp"], "win": data["rows"][0]["win"]}
            rows.append(row)
            print(f"[{arm}] seed {seed}: ${row['score']:,} "
                  f"(opp ${row['opp']:,})", flush=True)
        results[arm] = rows

    # paired comparison (same seeds)
    paired = []
    for r2, r3 in zip(results["v2a"], results["v3"]):
        paired.append({"seed": r2["seed"],
                       "v2a": r2["score"], "v3": r3["score"],
                       "delta": r3["score"] - r2["score"]})
    v2a_mean = sum(p["v2a"] for p in paired) / len(paired)
    v3_mean = sum(p["v3"] for p in paired) / len(paired)
    total_delta = sum(p["delta"] for p in paired)
    summary = {
        "seeds": SEEDS,
        "v2a_mean": round(v2a_mean, 2),
        "v3_mean": round(v3_mean, 2),
        "total_paired_delta": total_delta,
        "better_in_v3": [p["seed"] for p in paired if p["delta"] > 0],
        "worse_in_v3": [p["seed"] for p in paired if p["delta"] < 0],
        "pairs": paired,
    }
    out_path = os.path.join(OUT, "p4v3_quick_summary.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "arms": results}, f, indent=1)
    print("SUMMARY " + json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()