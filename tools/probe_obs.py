#!/usr/bin/env python3
"""Probe: discover obs structure & action schema for the deep-dive tool."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))

from src.main import agent_function  # noqa: E402
from kaggle_environments import make  # noqa: E402

env = make("kaggriculture",
           configuration={"episodeSteps": 48, "seed": 6}, debug=False)
env.run([agent_function, "starter"])

s0 = env.steps[0][0]
print("=== step0 state attrs:", [a for a in dir(s0) if not a.startswith("_")])
print("=== obs type:", type(s0.observation))
obs = s0.observation
if hasattr(obs, "_asdict"):
    obs = obs._asdict()
if not isinstance(obs, dict):
    try:
        obs = dict(obs)
    except Exception as e:
        print("obs not dict-able:", e)
        obs = {}
print("=== obs keys:", list(obs.keys()))
for k, v in obs.items():
    t = type(v).__name__
    preview = str(v)[:200] if not isinstance(v, (int, float, str, bool)) else v
    print(f"  {k}: {t} -> {preview}")

# sample actions across steps
for t in [1, 5, 10, 25]:
    st = env.steps[t]
    ours = st[0]
    act = getattr(ours, "action", None)
    print(f"\n=== t={t} action={json.dumps(act, default=str)[:400]}")
