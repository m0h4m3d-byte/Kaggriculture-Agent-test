#!/usr/bin/env python3
"""Sandbox A/B comparator: run two arms on same seeds and compare.

Usage:
  python sandbox/run_ab.py --baseline sandbox/baseline --candidate sandbox/path1_workers \
      --label "path1_workers" --seeds 1-10
"""
import argparse, json, os, subprocess, sys, statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "sandbox", "results")

def run_arm(arm_dir, arm_name, seed_start=1, seed_end=30):
    out_file = os.path.join(RESULTS, f"{arm_name}.json")
    runner = os.path.join(ROOT, "sandbox", "phase0_ab_runner.py")
    
    cmd_parts = [
        sys.executable, runner,
        "--arm-dir", arm_dir,
        "--arm-name", arm_name,
        "--seed-start", str(seed_start),
        "--seed-end", str(seed_end),
        "--opponent", "starter",
        "--out", out_file,
    ]
    cmd_str = " ".join(f'"{c}"' if " " in c else c for c in cmd_parts)
    print(f"  Running {arm_name}...")
    r = subprocess.run(cmd_str, shell=True, cwd=arm_dir)

    if os.path.exists(out_file):
        with open(out_file) as f:
            data = json.load(f)
        s = data.get("summary", {})
        rows = data.get("rows", [])
        return {
            "mean": s.get("mean", 0), "median": s.get("median", 0),
            "min": min((r["score"] for r in rows), default=0),
            "max": max((r["score"] for r in rows), default=0),
            "wins_vs_starter": sum(1 for r in rows if r.get("win", False)),
            "rows": {r["seed"]: r["score"] for r in rows},
        }
    print(f"  FAILED: no output")
    return {"mean": 0, "rows": {}}


def compare(base, cand):
    seeds = sorted(set(base["rows"].keys()) & set(cand["rows"].keys()))
    improved = sum(1 for s in seeds if cand["rows"][s] > base["rows"][s])
    regressed = sum(1 for s in seeds if cand["rows"][s] < base["rows"][s])
    same = len(seeds) - improved - regressed
    mean_delta = statistics.mean([cand["rows"][s] - base["rows"][s] for s in seeds]) if seeds else 0
    
    print(f"\n  {'='*50}")
    print(f"  COMPARISON")
    print(f"  {'='*50}")
    print(f"  Baseline mean: ${base['mean']:,.0f}")
    print(f"  Candidate mean: ${cand['mean']:,.0f}")
    print(f"  Mean delta: {mean_delta:+,.0f}")
    print(f"  Improved: {improved} | Same: {same} | Regressed: {regressed}")
    print(f"  Baseline worst: ${base['min']:,} | Candidate worst: ${cand['min']:,}")
    
    return {"improved": improved, "same": same, "regressed": regressed, "mean_delta": round(mean_delta)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", default=os.path.join(ROOT, "sandbox", "baseline"))
    parser.add_argument("--candidate", required=True, help="Path to experimental agent dir")
    parser.add_argument("--label", required=True, help="Name of the experiment")
    parser.add_argument("--seeds", default="1-30", help="Seed range (e.g. 1-30)")
    args = parser.parse_args()

    seed_start, seed_end = map(int, args.seeds.split("-"))
    os.makedirs(RESULTS, exist_ok=True)

    # Run baseline
    base = run_arm(args.baseline, f"BASE_{args.label}", seed_start, seed_end)
    
    # Run candidate
    cand = run_arm(args.candidate, f"CAND_{args.label}", seed_start, seed_end)
    
    # Compare
    comp = compare(base, cand)
    
    # Save results
    out_path = os.path.join(RESULTS, f"{args.label}_comparison.json")
    with open(out_path, "w") as f:
        json.dump({"baseline": base, "candidate": cand, "comparison": comp}, f, indent=2)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
