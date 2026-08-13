"""
test_market_parity.py - Per-step parity check between the v11 monolith and
the MarketEngine port in src/economy.py.

Every game step: feed the monolith agent's exact inputs into
economy.MarketEngine.build_orders() and assert the output is identical to
the monolith's market orders. Any number change / logic drift fails loudly.

Note: the Phase-2 hire law (2 + day//3) was tried and reverted - the game
resets hired hands daily, so hiring is back to v11's min(12, 3 + day) and
full strict parity (including HIRE) holds again.

Usage:
    python tests/test_market_parity.py --games 5 --opponent starter
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse

from kaggle_environments import make

from tests.monolith_ref import Agent
from src.economy import MarketEngine


def _parse_obs(obs):
    """Duplicate of Agent.__call__ parsing - inputs fed to MarketEngine."""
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
    invs = private["inventories"]
    return day, hour, me, shed, seeds, prices, money, invs


class ParityAgent:
    """Runs the monolith, then replays the same inputs through MarketEngine."""

    def __init__(self):
        self.monolith = Agent()
        self.engine = MarketEngine()
        self.checked = 0
        self.mismatches = []

    def __call__(self, obs):
        action = self.monolith(obs)
        day, hour, me, shed, seeds, prices, money, invs = _parse_obs(obs)
        orders = self.engine.build_orders(day, hour, me, shed, seeds, prices, money, invs)
        self.checked += 1
        expected = action["market"]
        if orders != expected:
            self.mismatches.append((day, hour, expected, orders))
        return action


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=5)
    ap.add_argument("--opponent", default="starter", choices=["random", "starter", "pass"])
    args = ap.parse_args()

    agent = ParityAgent()

    def parity_agent(obs):
        return agent(obs)

    wins = 0
    for g in range(1, args.games + 1):
        env = make("kaggriculture", configuration={"episodeSteps": 720}, debug=False)
        env.run([parity_agent, args.opponent])
        status = env.steps[-1][0]["status"]
        if status == "DONE" and env.steps[-1][0]["reward"] > env.steps[-1][1]["reward"]:
            wins += 1
        print(f"Game {g}: status={status}, reward=${env.steps[-1][0]['reward']:.0f}")

    print()
    print(f"Steps checked: {agent.checked}")
    print(f"Mismatches:   {len(agent.mismatches)}")
    if agent.mismatches:
        print("First 5 mismatches (day, hour, expected, engine):")
        for m in agent.mismatches[:5]:
            print(m)
        sys.exit(1)
    print(f"Wins: {wins}/{args.games}")
    print("PARITY OK - MarketEngine matches monolith at every step.")


if __name__ == "__main__":
    main()
