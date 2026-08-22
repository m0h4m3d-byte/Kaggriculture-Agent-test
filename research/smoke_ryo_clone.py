"""smoke_ryo_clone.py -- local smoke run of the Ryo_Hasegawa clone.

READ-ONLY research harness (nothing in src/ or tests/ is touched).
Runs ONE kaggriculture episode: Ryo_Hasegawa clone vs the env's built-in
starter agent, and dumps basic telemetry to research/output/ryo_smoke.json.

Purpose: prove the clone runs locally as a benchmark opponent. This is NOT
a validation of behavior fidelity (see the clone's decision_trace for that)
and NOT a comparison against OUR agent.

Usage:
    python research/smoke_ryo_clone.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402
import kaggle_environments.envs.kaggriculture.kaggriculture as kg  # noqa: E402

from leader_behavioral_clones.Ryo_Hasegawa.agent import agent as _ryo, reset as _ryo_reset  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output", "ryo_smoke.json")


def ryo_agent(obs, _config=None):
    if int(obs.get("step", obs.get("hour", 0)) or 0) == 0:
        _ryo_reset()
    return _ryo(obs)


def starter_agent(obs, _config=None):
    return list(kg.agents.values())[0](obs) if callable(list(kg.agents.values())[0]) else "PASS"


def main():
    names = list(kg.agents.keys())
    print("registered env agents:", names)
    opponent = "starter" if "starter" in names else names[0]
    env = make("kaggriculture", debug=True)
    env.run([ryo_agent, opponent])
    rewards = [s["reward"] for s in env.state]
    statuses = [s["status"] for s in env.state]
    money_curve = []
    for step in env.steps:
        frame = step[0].get("observation") or {}
        farms = frame.get("farms") or []
        if farms:
            money_curve.append(farms[0].get("money"))
    out = {
        "opponent": opponent,
        "rewards": rewards,
        "statuses": statuses,
        "clone_money_curve_sample": money_curve[::120],
        "steps": len(env.steps),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("rewards:", rewards, "statuses:", statuses)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
