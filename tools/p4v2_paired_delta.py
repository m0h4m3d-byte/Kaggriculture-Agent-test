#!/usr/bin/env python3
"""BATCH-5 paired per-seed delta: P4-v2 arms vs GOLDEN_BASELINE,
with the batch-4 v1 numbers printed inline for comparison."""
import json

ref = {r["seed"]: r["score"]
       for r in json.load(open("tools/out/ab_golden.json"))["rows"]}


def paired(path, label):
    rows = json.load(open(path))["rows"]
    deltas = [(r["seed"], r["score"] - ref[r["seed"]]) for r in rows]
    worse = sum(1 for _, d in deltas if d < 0)
    better = sum(1 for _, d in deltas if d > 0)
    worst = min(deltas, key=lambda t: t[1])
    mean_delta = sum(d for _, d in deltas) / len(deltas)
    big_losses = [(s, d) for s, d in deltas if d < -2000]
    print(f"{label}: mean delta {mean_delta:+,.0f} | worse {worse}/30 "
          f"better {better}/30 | worst seed {worst[0]} ({worst[1]:+,}) | "
          f">$2k regressions: {len(big_losses)}")
    for s, d in sorted(big_losses, key=lambda t: t[1]):
        print(f"    seed {s}: {d:+,}")
    return {"mean": mean_delta, "worse": worse, "losses2k": len(big_losses)}


print("=== reference: BATCH-4 v1 (starter) ===")
paired("tools/out/p4_ab_starter.json", "v1-starter")
print("=== BATCH-5 v2a arm (floor 8, no self-resume) ===")
starter = paired("tools/out/p4v2a_ab_starter.json", "v2a-starter")
try:
    print("=== BATCH-5 v2a random ===")
    rnd_v1 = paired("tools/out/p4_ab_random.json", "v1-random")
    rnd_v2 = paired("tools/out/p4v2a_ab_random.json", "v2a-random")
except FileNotFoundError:
    pass
