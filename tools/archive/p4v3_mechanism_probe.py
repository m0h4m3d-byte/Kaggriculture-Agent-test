#!/usr/bin/env python3
"""P4-v3 mechanism probe (batch-6). Verify the adaptive floor actually fires
and only where intended. Records d8-d15 sheep count + WOOL price + YARN
signal per seed under two arms (V2A default vs V3-on). Deterministic; no
repo changes (wrapper-level only)."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402
from src.main import agent  # noqa: E402


def _wrapper(obs):
    return agent(obs)


def _run_one(seed, env):
    os.environ.update(env)
    agent.reset()
    trace = {}
    orig_call = agent.__class__.__call__

    def _traced(self, obs):
        out = orig_call(self, obs)
        day = int(obs.get("day", 0))
        if 8 <= day <= 15:
            me = obs.get("farms", {}).get(obs.get("player", 0), {})
            trace["sheep"] = sum(1 for a in me.get("animals", []) if a == "SHEEP")
            trace["wool"] = obs.get("market", {}).get("prices", {}).get("WOOL")
            trace["yarn"] = "YARN_STORE" in (obs.get("town", {}).get("unlocked_shops") or [])
        return out

    agent.__class__.__call__ = _traced
    try:
        env = make("kaggriculture",
                   configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        env.run([_wrapper, "starter"])
        reward = env.steps[-1][0].reward
        return {"score": round(float(reward or 0), 1), "trace": trace}
    finally:
        agent.__class__.__call__ = orig_call


def main():
    seeds = [8, 13, 15, 27]
    out = []
    for s in seeds:
        row = {"seed": s}
        row["V2A"] = _run_one(s, {"KAGG_P4_V2A": "1", "KAGG_P4_V3_ADAPTIVE": "0"})
        row["V3"] = _run_one(s, {"KAGG_P4_V2A": "0", "KAGG_P4_V3_ADAPTIVE": "1"})
        out.append(row)
    json.dump(out, open("tools/out/p4v3_probe.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()