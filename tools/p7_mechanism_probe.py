#!/usr/bin/env python3
"""P7 mechanism probe: WOOL SELL timing ON vs OFF.

Compares the KAGG_P7_SELL_V1 price-adaptive wool-sell policy against the
shipped V2A default (P7 OFF) on the canonical 4 diagnostic seeds.

Design intent (P7):
  * YARN present  -> hold ALL wool until d22, dump full tranche once.
  * YARN absent   -> early liquidation at V2A's d6 gate (parity with OFF).

Probe signals:
  wool_sells : day -> units sold (shows the timing shift d6 -> d22)
  yarn_first_day : first day YARN_STORE appears (regime classifier)
  score      : final reward

Seeds (chosen to span the regimes):
  13 : no-YARN world (price crater d15+)  -> expect OFF==ON (both d6)
  8  : no-YARN world (classic V1 loser)    -> expect OFF==ON (both d6)
  15 : yarn-d15+ world (late unlock)        -> expect ON sells at d22
  27 : yarn early / d18 world (V1 disaster) -> expect ON sells at d22

Green flag = ON never sells wool into the <$60 crash window on no-YARN seeds
and ON delays the YARN-world sell to d22 (capturing the ~$240 premium).
"""
import json
import os
import subprocess
import sys

SEEDS = ["13", "8", "15", "27"]

# Inline agent runner: identical harness to phase0/g0, just instrumented to
# capture wool SELL events + the YARN unlock day per seed.
CODE = r'''
import sys, json
sys.path.insert(0, ".")
from src.main import agent_function
from kaggle_environments import make

wool_sells = {}
yarn_days = []
env = make("kaggriculture",
           configuration={"episodeSteps": 720, "seed": SEED},
           debug=False)
env.run([agent_function, "starter"])
for st in env.steps:
    day = st[0].observation.day
    town = st[0].observation.get("town") or {}
    shops = set(town.get("unlocked_shops") or [])
    if "YARN_STORE" in shops:
        yarn_days.append(day)
    act = getattr(st[0], "action", None)
    if isinstance(act, dict):
        for o in (act.get("market") or []):
            if (isinstance(o, list) and len(o) >= 3
                    and o[0] == "SELL" and o[1] == "WOOL"):
                wool_sells[day] = wool_sells.get(day, 0) + int(o[2])
yarn_first = min(yarn_days) if yarn_days else None
print("@@@" + json.dumps({"score": int(env.steps[-1][0].reward or 0),
                          "wool_sells": wool_sells,
                          "yarn_first_day": yarn_first,
                          "wool_total": sum(wool_sells.values())}))
'''

results = {arm: {} for arm in ("off", "on")}
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for toggle, extra in (("off", {}), ("on", {"KAGG_P7_SELL_V1": "1"})):
    env_cmd = dict(os.environ)
    env_cmd.update(extra)
    for seed in SEEDS:
        src = "SEED=%s;" % seed + CODE
        p = subprocess.run([sys.executable, "-c", src], capture_output=True,
                           text=True, env=env_cmd, cwd=here)
        line = [l for l in p.stdout.splitlines() if l.startswith("@@@")]
        results[toggle][seed] = (json.loads(line[-1][3:]) if line
                                 else {"error": (p.stderr[-400:] or p.stdout[-400:])})

print("=== P7 MECHANISM PROBE ===")
for seed in SEEDS:
    off = results["off"][seed]
    on = results["on"][seed]
    off_score = off.get("score")
    on_score = on.get("score")
    yarn_d = on.get("yarn_first_day")
    print(f"\n--- seed {seed}  (yarn_first_day={yarn_d}) ---")
    print(f"  score OFF={off_score:,} ON={on_score:,} "
          f"({on_score - off_score:+,})" if off_score is not None and on_score is not None
          else f"  ERROR seed {seed}")
    days = sorted(set(off.get("wool_sells", {})) | set(on.get("wool_sells", {})))
    print(f"  {'day':>4} | {'OFF':>6} {'ON':>6}")
    for d in days:
        a = off.get("wool_sells", {}).get(d, 0)
        b = on.get("wool_sells", {}).get(d, 0)
        flag = "  <-- CHANGED" if a != b else ""
        print(f"  d{d:>2} | {a:>6} {b:>6}{flag}")

json.dump(results, open("tools/out/p7_mechanism_probe.json", "w"), indent=1)
print("\nWROTE tools/out/p7_mechanism_probe.json")
