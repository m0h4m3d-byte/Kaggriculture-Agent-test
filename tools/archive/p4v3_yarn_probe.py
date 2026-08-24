#!/usr/bin/env python3
"""Check why V3 had zero behavioral delta. For each seed, run the agent
(Q10-only via obs) and record:
  - each day's unlocked shops (YARN presence) for d3..d24
  - each day's WOOL price for d10..d14 (the V3 decision window)
No source changes - reads env at decision points.
"""
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.main import agent_function  # noqa: E402
from kaggle_environments import make  # noqa: E402


def probe(seed):
    shops_by_day = {}
    wool = {}
    wool_daily = {}
    prev_day = None

    def wrapper(obs, *a, **k):
        nonlocal prev_day
        day = obs.get("day", -1)
        if day != prev_day and day >= 3:
            town = obs.get("town", {}) or {}
            shops = list(town.get("unlocked_shops", [])) or []
            key = "YARN" if "YARN_STORE" in shops else "no-YN"
            shops_by_day[day] = key
            prices = (obs.get("market", {}) or {}).get("prices", {}) or {}
            if 10 <= day <= 14:
                pr = prices.get("WOOL")
                wool.setdefault(day, []).append(pr)
            # record the raw price once per day regardless of window
            if day not in wool_daily:
                wool_daily[day] = prices.get("WOOL")
        prev_day = day
        return agent_function(obs)

    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    env.run([wrapper, "starter"])
    return {"seed": seed, "shops_by_day": shops_by_day,
            "wool_d10_14": {str(k): v for k, v in sorted(wool.items())},
            "wool_daily": {str(k): v for k, v in sorted(wool_daily.items())},
            "score": env.steps[-1][0].reward}


def main():
    out = [probe(int(s)) for s in sys.argv[1:] or (8, 13, 15, 27)]
    print(json.dumps(out, indent=1))
    with open(os.path.join(os.path.dirname(__file__), "out",
                           "p4v3_yarn_probe.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()