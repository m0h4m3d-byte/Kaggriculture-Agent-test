"""Instrumented micro-check of the patch propagation chain."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import kaggle_environments.envs.kaggriculture.kaggriculture as K
import engine_server_patch as esp

print("engine file:", K.__file__)
print("id(K.module) =", hex(id(K)))
print("STOCK  EGG@inv=200 :", K.market_price("EGG", 200))
print("STOCK  CARROT@9000 :", K.market_price("CARROT", 9000))
esp.activate()
print("patched flag:", getattr(K, "_KAGG_SP_PATCHED", False))
print("PATCH  EGG@inv=200 :", K.market_price("EGG", 200))
print("PATCH  CARROT@9000 :", K.market_price("CARROT", 9000))

from kaggle_environments import make

env = make("kaggriculture", configuration={"episodeSteps": 4}, debug=False)
for s in env.run(["starter", "starter"]):
    pass
# introspect last-state market structure
last = env.steps[-1][0]["observation"]
try:
    mk = last.get("market", {})
    print("obs prices:", {k: mk.get("prices", {}).get(k) for k in ("EGG", "CARROT", "TOMATO")})
except Exception as e:
    print("obs read err:", e)

# does any stored params snapshot exist in raw state?
import json

raw = json.dumps(env.toJSON() if hasattr(env, "toJSON") else {})
idx = raw.find('"params"')
print("state has params key:", idx >= 0, ("..." + raw[max(0, idx - 80): idx + 120]) if idx >= 0 else "")