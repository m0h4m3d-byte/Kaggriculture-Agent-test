#!/usr/bin/env python3
"""P4 mechanism probe: daily SHEEP purchases ON vs OFF.
Seeds: 13 (no yarn -> expect cap at 4), 25 (yarn@d3 -> expect identical
to OFF), 3 (yarn@d9 -> pause d3-8 then resume), 2 (yarn@d18 -> long pause).
"""
import json
import os
import subprocess
import sys

SEEDS = ["13", "25", "3", "2"]

CODE = r'''
import sys, json
sys.path.insert(0, ".")
from src.main import agent_function
from kaggle_environments import make

sheep_buys = {}
env = make("kaggriculture",
           configuration={"episodeSteps": 720, "seed": SEED},
           debug=False)
env.run([agent_function, "starter"])
for st in env.steps:
    day = st[0].observation.day
    act = getattr(st[0], "action", None)
    if isinstance(act, dict):
        for o in (act.get("market") or []):
            if (isinstance(o, list) and len(o) >= 3
                    and o[0] == "BUY_ANIMAL" and o[1] == "SHEEP"):
                sheep_buys[day] = sheep_buys.get(day, 0) + int(o[2])
print("@@@" + json.dumps({"score": int(env.steps[-1][0].reward or 0),
                          "sheep_buys": sheep_buys}))
'''

results = {}
for toggle in ("off", "on"):
    env_cmd = dict(os.environ)
    if toggle == "on":
        env_cmd["KAGG_P4_SHEEP_CAP_V1"] = "1"
    results[toggle] = {}
    for seed in SEEDS:
        src = "SEED=%s;" % seed + CODE
        p = subprocess.run([sys.executable, "-c", src], capture_output=True,
                           text=True, env=env_cmd,
                           cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        line = [l for l in p.stdout.splitlines() if l.startswith("@@@")]
        results[toggle][seed] = (json.loads(line[-1][3:]) if line
                                 else {"error": p.stderr[-300:]})

for seed in SEEDS:
    off, on = results["off"][seed], results["on"][seed]
    off_total = sum(off.get("sheep_buys", {}).values())
    on_total = sum(on.get("sheep_buys", {}).values())
    print(f"--- seed {seed} ---")
    print(f"  score OFF={off.get('score'):,} ON={on.get('score'):,} "
          f"({on.get('score', 0) - off.get('score', 0):+,}) | "
          f"sheep OFF={off_total} ON={on_total}")
    days = sorted(set(off.get("sheep_buys", {})) | set(on.get("sheep_buys", {})))
    diff_days = [d for d in days
                 if off.get("sheep_buys", {}).get(d, 0)
                 != on.get("sheep_buys", {}).get(d, 0)]
    print(f"  changed buy-days: {diff_days}")

json.dump(results, open("tools/out/p4_mechanism_probe.json", "w"), indent=1)
print("WROTE tools/out/p4_mechanism_probe.json")
