"""
exit_verify.py - PHASE 5.3 toggle verification (Anticipatory Exit):
  OFF: exit_fires must be 0, strawberry behavior baseline.
  ON : exit_fires > 0, strawberry sells before d13, shed pressure down.
Checks the toggle reaches the agent and actually changes SELL decisions.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402
import src.economy as economy_mod  # noqa: E402
from src.main import agent_function, agent  # noqa: E402

TURNS = 720


def run(toggle: bool, games: int):
    economy_mod.ANTICIPATORY_EXIT = toggle
    print("ANTICIPATORY_EXIT =", toggle)
    rows = []
    for g in range(1, games + 1):
        env = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
        env.run([agent_function, "starter"])
        final = env.steps[-1]
        score = final[0].reward if final[0].reward is not None else 0
        exits = agent.market.anticipatory_exits
        first_straw_sell = None
        straw_sold_by_day = {}
        straw_price_d12 = None
        for st in env.steps:
            o = st[0].observation if hasattr(st[0], "observation") else {}
            a = st[0].action if hasattr(st[0], "action") else {}
            d = o.get("day", 0)
            mp = o.get("market", {}).get("prices", {}) or {}
            if d == 12 and straw_price_d12 is None:
                straw_price_d12 = mp.get("STRAWBERRY")
            for order in a.get("market", []) or []:
                if order and len(order) >= 3 and order[0] == "SELL" and order[1] == "STRAWBERRY":
                    straw_sold_by_day[d] = straw_sold_by_day.get(d, 0) + order[2]
                    if first_straw_sell is None:
                        first_straw_sell = d
        rows.append({"game": g, "score": score, "exits": exits,
                     "first_straw_sell_day": first_straw_sell,
                     "straw_sold_by_day": straw_sold_by_day,
                     "straw_price_d12": straw_price_d12})
    for r in rows:
        print("  game %d: score=%d exits=%d first_straw_sell=%s straw_price_d12=%s sold=%s" % (
            r["game"], r["score"], r["exits"], r["first_straw_sell_day"],
            r["straw_price_d12"], r["straw_sold_by_day"]))
    return rows


if __name__ == "__main__":
    run(False, 4)
    print("-" * 60)
    run(True, 4)