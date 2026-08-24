#!/usr/bin/env python3
"""P5 mechanism probe: daily WOOL sell timing ON vs OFF, seeds 13 (no yarn)
and 3 (yarn from d9). Expect: seed 3 holds longer under ON; seed 13 unchanged."""
import json
import os
import subprocess
import sys

SEEDS = ["13", "3"]

CODE = r'''
import sys, json
sys.path.insert(0, ".")
from src.main import agent_function
from kaggle_environments import make

wool_sells = {}   # day -> units ordered
env = make("kaggriculture",
           configuration={"episodeSteps": 720, "seed": SEED},
           debug=False)
env.run([agent_function, "starter"])
for st in env.steps:
    day = st[0].observation.day
    act = getattr(st[0], "action", None)
    if isinstance(act, dict):
        for o in (act.get("market") or []):
            if isinstance(o, list) and len(o) >= 3 and o[0] == "SELL" and o[1] == "WOOL":
                wool_sells[day] = wool_sells.get(day, 0) + int(o[2])
print("@@@" + json.dumps({"score": int(env.steps[-1][0].reward or 0),
                          "wool_sells": wool_sells}))
'''

results = {}
for toggle in ("off", "on"):
    env_cmd = dict(os.environ)
    if toggle == "on":
        env_cmd["KAGG_P5_RELEASE_V1"] = "1"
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
    off = results["off"][seed]
    on = results["on"][seed]
    print(f"--- seed {seed} ---")
    print(f"  score OFF={off.get('score'):,} ON={on.get('score'):,} "
          f"({on.get('score', 0) - off.get('score', 0):+,})")
    days = sorted(set(off.get("wool_sells", {})) | set(on.get("wool_sells", {})))
    for d in days:
        a, b = off.get("wool_sells", {}).get(d, 0), on.get("wool_sells", {}).get(d, 0)
        flag = "  <-- CHANGED" if a != b else ""
        print(f"  d{d:>2}: OFF={a:>4} ON={b:>4}{flag}")

json.dump(results, open("tools/out/p5_mechanism_probe.json", "w"), indent=1)
print("WROTE tools/out/p5_mechanism_probe.json")
