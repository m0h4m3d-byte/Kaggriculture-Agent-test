"""FORENSIC v18_sentinel DISSECTION (local-only, rule-9 safe).

Simulates THE UPLOADED ARTIFACT ITSELF: imports the agent from an extraction
of submissions/v18_sentinel.tar.gz (NOT from the mutable working tree), runs
one full 720-step match vs the REAL-replay clone Ryo_Hasegawa on the harsh
seed s14, under server-hinge curves (same hard conditions as reality_gate).

Telemetry captured per day (hour-0 snapshot) + full order ledger:
  money_us / money_foe / prices / shed_totals / hires / land_buys /
  animal_buys / seeds_bought / sold_qty_per_item
Output: single @@@{json} line on stdout -> caller redirects to file.
"""
import json
import os
import sys

ROOT = r"C:\Users\muham\OneDrive\Desktop\test-kaggriculture"
EXTRACT = os.path.join(ROOT, "tools", "out", "_v18_extract")
TOOLS = os.path.join(ROOT, "tools")
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 14

for p in (EXTRACT, TOOLS):
    if p not in sys.path:
        sys.path.insert(0, p)

import engine_server_patch as esp
esp.activate()

from src.main import agent_function as shipped_fn  # noqa: E402  (extracted bits)
# NOTE 2026-08-29: leader_behavioral_clones/ was DELETED by owner decision.
# This archived dissect tool needs the Ryo clone re-derived from a replay
# (provenance rule) or a scripted stand-in from tests/opponents.py to run.
from leader_behavioral_clones.Ryo_Hasegawa.agent import (  # noqa: E402
    agent_function as ryo_fn)

from kaggle_environments import make  # noqa: E402

PRICE_KEYS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
              "EGG", "MILK", "WOOL", "FERTILIZER")

daily = {}          # day -> ledger


def rec(day):
    return daily.setdefault(day, {
        "sold": {}, "buy_seed": 0, "buy_animal": {}, "hire": 0,
        "land": 0, "money": None, "money_foe": None, "prices": {},
        "shed": {}, "hands": 0})


def wrap(fn):
    def inner(obs):
        try:
            me = obs["farms"][obs["player"]]
            foe = obs["farms"][1 - obs["player"]]
            day = obs.get("day", 0)
            hour = obs.get("hour", 0)
            d = rec(day)
            if hour == 0 or d["money"] is None:
                d["money"] = round(float(me.get("money", 0)))
                d["money_foe"] = round(float(foe.get("money", 0)))
                pr = obs.get("market", {}).get("prices") or {}
                d["prices"] = {k: pr[k] for k in PRICE_KEYS if k in pr}
                shed = (obs.get("private") or {}).get("shed") or {}
                d["shed"] = {k: v for k, v in shed.items()
                             if isinstance(v, (int, float)) and v}
                d["hands"] = len(me.get("hands") or [])
        except Exception:
            pass
        act = fn(obs)
        try:
            day = obs.get("day", 0)
            d = rec(day)
            for o in ((act or {}).get("market") or []):
                op = o[0]
                if op == "SELL":
                    item, q = o[1], o[2]
                    d["sold"][item] = d["sold"].get(item, 0) + int(q)
                elif op == "BUY_SEED":
                    d["buy_seed"] += int(o[2])
                elif op == "BUY_ANIMAL":
                    a, n = o[1], o[2]
                    d["buy_animal"][a] = d["buy_animal"].get(a, 0) + int(n)
                elif op == "HIRE":
                    d["hire"] += int(o[2])
                elif op == "BUY_LAND":
                    d["land"] += 1
        except Exception:
            pass
        return act
    return inner


try:
    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": SEED},
               debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = SEED
    env.run([wrap(shipped_fn), ryo_fn])
    us = int(env.steps[-1][0].reward or 0)
    them = int(env.steps[-1][1].reward or 0)
    print("@@@" + json.dumps({"ok": True, "us": us, "them": them,
                              "seed": SEED, "days": daily}), flush=True)
except Exception:
    import traceback
    print("@@@" + json.dumps({"ok": False,
                              "err": traceback.format_exc()[-800:]}),
          flush=True)
