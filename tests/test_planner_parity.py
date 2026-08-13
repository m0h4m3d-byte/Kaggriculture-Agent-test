"""
test_planner_parity.py - FULL-PIPELINE parity test.

Replays the entire v11 monolith pipeline through the modular port:
    MarketEngine.build_orders -> FarmPlanner.collect_jobs -> FarmPlanner.unit_action
and asserts the produced action dict {"farmer", "hands", "market"} is
IDENTICAL to the monolith's at every step, plus the internal bookkeeping
(unit_task / ordered_today / sold_today / animals_ordered).

This is the definitive equivalence gate for the planner port.

Usage:
    python tests/test_planner_parity.py --games 5 --opponent starter
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse

from kaggle_environments import make

from tests.monolith_ref import Agent
from src.economy import MarketEngine
from src.planner import FarmPlanner


class ReplayAgent:
    """Runs the monolith, then rebuilds the same step from the modules."""

    def __init__(self):
        self.monolith = Agent()
        self.engine = MarketEngine()
        self.planner = FarmPlanner()
        self.checked = 0
        self.mismatches = []

    def __call__(self, obs):
        action = self.monolith(obs)
        day = obs.get("day", 0)
        hour = obs.get("hour", 0)
        player = obs["player"]
        me = obs["farms"][player]
        private = obs["private"]
        market = obs["market"]
        money = me["money"]
        prices = market["prices"]
        shed = private["shed"]
        seeds = private["seeds"]
        tiles = me["tiles"]
        units = [list(me["farmer"])] + [list(h) for h in me["hands"]]
        invs = private["inventories"]

        orders = self.engine.build_orders(day, hour, me, shed, seeds, prices, money, invs)
        self.planner.on_day(day)
        jobs = self.planner.collect_jobs(day, tiles, shed, seeds, invs,
                                         self.engine.animals_ordered)
        actions = []
        used_jobs = set()
        for u_idx, pos in enumerate(units):
            inv = invs[u_idx] if u_idx < len(invs) else {}
            actions.append(self.planner.unit_action(pos, u_idx, jobs, used_jobs, inv, shed))

        got = {"farmer": actions[0], "hands": actions[1:], "market": orders}
        self.checked += 1
        if got != action:
            self.mismatches.append((day, hour, action, got))
        if self.engine.ordered_today != self.monolith.ordered_today:
            self.mismatches.append((day, hour, "ordered_today",
                                    (self.engine.ordered_today, self.monolith.ordered_today)))
        if self.engine.sold_today != self.monolith.sold_today:
            self.mismatches.append((day, hour, "sold_today",
                                    (self.engine.sold_today, self.monolith.sold_today)))
        if self.engine.animals_ordered != self.monolith.animals_ordered:
            self.mismatches.append((day, hour, "animals_ordered",
                                    (self.engine.animals_ordered, self.monolith.animals_ordered)))
        if self.planner.unit_task != self.monolith.unit_task:
            self.mismatches.append((day, hour, "unit_task",
                                    (self.planner.unit_task, self.monolith.unit_task)))
        return action


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=5)
    ap.add_argument("--opponent", default="starter", choices=["random", "starter", "pass"])
    args = ap.parse_args()

    agent = ReplayAgent()

    def replay_agent(obs):
        return agent(obs)

    wins = 0
    for g in range(1, args.games + 1):
        env = make("kaggriculture", configuration={"episodeSteps": 720}, debug=False)
        env.run([replay_agent, args.opponent])
        status = env.steps[-1][0]["status"]
        if status == "DONE" and env.steps[-1][0]["reward"] > env.steps[-1][1]["reward"]:
            wins += 1
        print(f"Game {g}: status={status}, reward=${env.steps[-1][0]['reward']:.0f}")

    print()
    print(f"Steps checked: {agent.checked}")
    print(f"Mismatches:    {len(agent.mismatches)}")
    if agent.mismatches:
        print("First 5 mismatches (day, hour, field, expected, got):")
        for m in agent.mismatches[:5]:
            print(m)
        sys.exit(1)
    print(f"Wins: {wins}/{args.games}")
    print("PLANNER PARITY OK - full pipeline matches monolith at every step.")


if __name__ == "__main__":
    main()