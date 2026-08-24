#!/usr/bin/env python3
"""P4-v2 mechanism probe: daily SHEEP purchases across arms.
Arms: off / v2a (floor 8) / v2b (floor 4, resume d10) / v2 master AB.
Seeds: 13 (no-yarn v1 winner), 8 (no-yarn v1 loser), 27 (yarn@d18 v1
disaster), 25 (yarn@d3 -> expect bit-exact everywhere), 3 (yarn@d9 edge).
"""
import json
import os
import subprocess
import sys

SEEDS = ["13", "8", "27", "25", "3"]
ARMS = {
    "off": {},
    "v2a": {"KAGG_P4_V2A": "1"},
    "v2b": {"KAGG_P4_V2B": "1"},
    "v2": {"KAGG_P4_SHEEP_CAP_V2": "1"},
}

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

results = {arm: {} for arm in ARMS}
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for arm, extra_env in ARMS.items():
    env_cmd = dict(os.environ)
    env_cmd.update(extra_env)
    for seed in SEEDS:
        src = "SEED=%s;" % seed + CODE
        p = subprocess.run([sys.executable, "-c", src], capture_output=True,
                           text=True, env=env_cmd, cwd=here)
        line = [l for l in p.stdout.splitlines() if l.startswith("@@@")]
        results[arm][seed] = (json.loads(line[-1][3:]) if line
                              else {"error": p.stderr[-300:]})

for seed in SEEDS:
    off = results["off"][seed]
    off_score, off_total = off.get("score"), sum(off.get("sheep_buys", {}).values())
    print(f"--- seed {seed} ---")
    for arm in ("v2a", "v2b", "v2"):
        r = results[arm][seed]
        total = sum(r.get("sheep_buys", {}).values())
        print(f"  {arm:4s}: score {r.get('score'):,} ({r.get('score', 0) - off_score:+,}) "
              f"| sheep {total} vs OFF {off_total}")

json.dump(results, open("tools/out/p4v2_mechanism_probe.json", "w"), indent=1)
print("WROTE tools/out/p4v2_mechanism_probe.json")
