#!/usr/bin/env python3
"""P1 engine-#2 mechanism probe: one full game per toggle state."""
import json
import os
import subprocess
import sys

SEEDS = [int(s) for s in (sys.argv[1:] or ["3", "6"])]

CODE = r'''
import sys, json
sys.path.insert(0, ".")
from src.main import agent_function
from kaggle_environments import make
env = make("kaggriculture",
           configuration={"episodeSteps": 720, "seed": SEED},
           debug=False)
env.run([agent_function, OPP])
counts = {}
for st in env.steps:
    for side in st[:1]:
        act = getattr(side, "action", None)
        if not isinstance(act, dict):
            continue
        acts = [act.get("farmer")]
        hands = act.get("hands")
        if isinstance(hands, list):
            acts.extend(hands)
        for a in acts:
            if isinstance(a, list) and a:
                counts[a[0]] = counts.get(a[0], 0) + 1
        for o in (act.get("market") or []):
            if isinstance(o, list) and o:
                key = "MK:" + str(o[0]) + ((" " + str(o[1])) if len(o) > 1 else "")
                counts[key] = counts.get(key, 0) + 1
print("@@@" + json.dumps({"score": int(env.steps[-1][0].reward or 0),
                          "status": env.steps[-1][0].status,
                          "actions": counts}))
'''

results = {}
for toggle in ("off", "on"):
    env_cmd = dict(os.environ)
    if toggle == "on":
        env_cmd["KAGG_FERT_BUY_V1"] = "1"
    results[toggle] = {}
    for seed in SEEDS:
        src = ("SEED=%d;OPP=%r;" % (seed, "starter")) + CODE
        p = subprocess.run([sys.executable, "-c", src], capture_output=True,
                           text=True, env=env_cmd, cwd=os.path.dirname(
                               os.path.dirname(os.path.abspath(__file__))))
        line = [l for l in p.stdout.splitlines() if l.startswith("@@@")]
        data = json.loads(line[-1][3:]) if line else {"error": p.stderr[-400:]}
        results[toggle][seed] = data

for seed in SEEDS:
    off, on = results["off"][seed], results["on"][seed]
    print(f"--- seed {seed} ---")
    print(f"  score OFF=${off.get('score', 0):,}  ON=${on.get('score', 0):,} "
          f"(delta {on.get('score', 0) - off.get('score', 0):+,})")
    keys = ("FERTILIZE", "PICKUP", "COLLECT_FERTILIZER",
            "MK:BUY_PRODUCT FERTILIZER")
    for k in keys:
        print(f"  {k:<28} OFF={off.get('actions', {}).get(k, 0):<4} "
              f"ON={on.get('actions', {}).get(k, 0)}")

with open(os.path.join("tools", "out", "p1_mechanism_probe.json"), "w") as f:
    json.dump(results, f, indent=1)
