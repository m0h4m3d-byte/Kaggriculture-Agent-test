#!/usr/bin/env python3
"""P5 observational sweep: do town.shop compositions predict animal-product
collapses? Runs GB OFF-mode across seeds, records daily town/prices/sells."""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEDS = range(1, 31)

CODE = r'''
import sys, json
sys.path.insert(0, ".")
from src.main import agent as gb_agent
from kaggle_environments import make

trace = []
def wrapped(obs):
    try:
        day = obs.get("day", 0)
        town = obs.get("town", {}) or {}
        shops = list(town.get("unlocked_shops", []))
        prices = dict((obs.get("market", {}) or {}).get("prices", {}))
        trace.append({"day": day, "shops": shops,
                      "yarn": shops.count("YARN_STORE"),
                      "milkshops": sum(shops.count(s) for s in
                                       ("PIZZA_SHOP", "ICE_CREAM_SHOP",
                                        "SMOOTHIE_SHOP")),
                      "WOOL": prices.get("WOOL"), "MILK": prices.get("MILK")})
    except Exception:
        pass
    return gb_agent(obs)

env = make("kaggriculture",
           configuration={"episodeSteps": 720, "seed": SEED},
           debug=False)
env.run([wrapped, "starter"])
# dedupe to last snapshot per day
byday = {}
for t in trace:
    byday[t["day"]] = t
days = [byday[d] for d in sorted(byday)]
print("@@@" + json.dumps({
    "score": int(env.steps[-1][0].reward or 0),
    "days": days,
}))
'''

out_path = os.path.join("tools", "out", "p5_obs_sweep.json")
results = {}
for seed in SEEDS:
    src = "SEED=%d;" % seed + CODE
    p = subprocess.run([sys.executable, "-c", src], capture_output=True,
                       text=True, cwd=HERE)
    line = [l for l in p.stdout.splitlines() if l.startswith("@@@")]
    if line:
        results[seed] = json.loads(line[-1][3:])
        print(f"seed {seed}: score={results[seed]['score']:,} "
              f"final_shops={len(results[seed]['days'][-1]['shops'])}", flush=True)
    else:
        results[seed] = {"error": p.stderr[-300:]}

json.dump(results, open(out_path, "w"), indent=1)
print("WROTE", out_path, flush=True)
