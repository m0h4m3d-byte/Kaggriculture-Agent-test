#!/usr/bin/env python3
"""Print daily WOOL price path + yarn timing for given seeds."""
import json
import sys

data = json.load(open("tools/out/p5_obs_sweep.json"))
for seed in (sys.argv[1:] or ["13", "3"]):
    days = data[seed]["days"]
    first_yarn = next((d["day"] for d in days if d["yarn"] > 0), None)
    print(f"--- seed {seed} (first YARN day: {first_yarn}) ---")
    for d in days:
        if d["day"] % 2 == 0 or d["day"] > 24:
            print(f"  d{d['day']:>2} wool={str(d['WOOL']):>4} "
                  f"milk={str(d['MILK']):>4} shops={len(d['shops'])}")
