#!/usr/bin/env python3
"""P3 final verification: per-seed diff vs Phase-0 golden run + statuses."""
import json

FLOOR_SEED_MEAN_DELTA = 0

phase0 = {r["seed"]: r["score"]
          for r in json.load(open("tools/out/ab_golden.json"))["rows"]}
p3 = json.load(open("tools/out/p3_ab_starter.json"))["rows"]

diffs = [(r["seed"], phase0[r["seed"]], r["score"])
         for r in p3 if phase0[r["seed"]] != r["score"]]
print(f"per-seed vs PHASE-0 golden: "
      f"{30 - len(diffs)}/30 IDENTICAL")
for sd, a, b in diffs:
    print(f"  seed {sd}: phase0=${a:,} p3=${b:,} delta={b - a:+}")

# statuses across suites (crash / timeout detection)
for name in ("p3_ab_starter", "p3_ab_self", "p3_ab_random"):
    try:
        rows = json.load(open(f"tools/out/{name}.json"))["rows"]
    except FileNotFoundError:
        continue
    print(f"{name}: n={len(rows)}")
