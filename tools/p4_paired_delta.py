#!/usr/bin/env python3
"""P4 paired per-seed delta: SHEEP-CAP ON vs GOLDEN_BASELINE reference."""
import json

ref = {r["seed"]: r["score"]
       for r in json.load(open("tools/out/ab_golden.json"))["rows"]}

for path, label in (("tools/out/p4_ab_starter.json", "starter"),
                    ("tools/out/p4_ab_random.json", "random")):
    rows = json.load(open(path))["rows"]
    deltas = [(r["seed"], r["score"] - ref[r["seed"]]) for r in rows]
    worse = sum(1 for _, d in deltas if d < 0)
    better = sum(1 for _, d in deltas if d > 0)
    worst = min(deltas, key=lambda t: t[1])
    best = max(deltas, key=lambda t: t[1])
    mean_delta = sum(d for _, d in deltas) / len(deltas)
    print(f"{label}: paired vs GB | ON-worse:{worse}/30 ON-better:{better}/30 | "
          f"mean delta {mean_delta:+,.0f} | ON's worst seed {worst[0]} "
          f"({worst[1]:+,.0f}) | ON's best seed {best[0]} ({best[1]:+,.0f})")
    big_losses = sorted([(s, d) for s, d in deltas if d < -2000],
                        key=lambda t: t[1])
    print(f"  seeds worse by >$2k: {[(s, f'{d:+,}') for s, d in big_losses]}")
