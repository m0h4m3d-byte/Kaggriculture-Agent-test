"""
price_curve.py - Log per-day market prices + our shed/money for N quick games.

Used to time when milk/wool crashes happen relative to our sell gates
(d8 milk / d6 wool). Prints one table per game.

Usage:
    python tests/price_curve.py [--games 3]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make
from src.main import agent_function

GAMES = 3
if "--games" in sys.argv:
    GAMES = int(sys.argv[sys.argv.index("--games") + 1])


def daily_prices(step):
    p = step[0]["observation"]["market"]["prices"]
    return dict(p)


def run_one():
    env = make("kaggriculture", configuration={"episodeSteps": 720}, debug=False)
    env.run([agent_function, "starter"])
    steps = env.steps
    days = {}
    for s in steps:
        me = s[0]
        ob = me["observation"]
        d = ob["day"]
        rec = days.setdefault(d, {"prices": {}, "shed": {}, "money": 0})
        rec["prices"] = daily_prices(s)
        rec["shed"] = ob["private"]["shed"]
        # FIX: money lives on the farm object, not in the price dict
        rec["money"] = ob["farms"][ob["player"]].get("money", 0)
    return days, steps[-1][0]["reward"]


for g in range(GAMES):
    days, reward = run_one()
    print(f"\n===== game {g + 1}: final ${reward:,.0f} =====")
    p0 = days[0]["prices"]
    print(f"SUMMARY milk d0={p0.get('MILK')} d5={days[5]['prices'].get('MILK')} "
          f"d8={days[8]['prices'].get('MILK')} d12={days[12]['prices'].get('MILK')} "
          f"d16={days[16]['prices'].get('MILK')} d20={days[20]['prices'].get('MILK')} "
          f"d29={days[29]['prices'].get('MILK')} | "
          f"wool d0={p0.get('WOOL')} d12={days[12]['prices'].get('WOOL')} "
          f"d20={days[20]['prices'].get('WOOL')} d29={days[29]['prices'].get('WOOL')}")
    print(f"{'day':>3} | {'MILK':>6} {'WOOL':>6} {'EGG':>5} {'STR':>5} | "
          f"shed MILK/WOOL/EGG/STR/WH | money")
    for d in sorted(days):
        p = days[d]["prices"]
        sh = days[d]["shed"]
        print(f"{d:>3} | {p.get('MILK', 0):>6} {p.get('WOOL', 0):>6} "
              f"{p.get('EGG', 0):>5} {p.get('STRAWBERRY', 0):>5} | "
              f"{sh.get('MILK', 0):>4}/{sh.get('WOOL', 0):>4}/"
              f"{sh.get('EGG', 0):>3}/{sh.get('STRAWBERRY', 0):>3}/"
              f"{sh.get('WHEAT', 0):>3} | ${days[d].get('money', 0)}")
