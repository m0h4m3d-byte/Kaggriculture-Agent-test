"""
test_market_parity.py - Per-step parity check between the v11 monolith and
the MarketEngine port in src/economy.py.

The oracle is Phase3Agent: the frozen v11 monolith with ONLY _sell changed
to the Phase-3 sales logic (hold windows for rising prices + 80% shed
overflow dump) - the engine's deliberate divergences, reproduced inside the
oracle so strict step-equality (including SELL orders) holds everywhere.

Every game step: feed the Phase3Agent's exact inputs into
economy.MarketEngine.build_orders() and assert the output is identical.
Any other logic/number drift fails loudly.

Usage:
    python tests/test_market_parity.py --games 5 --opponent starter
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse

from kaggle_environments import make

import tests.monolith_ref as monolith
from src.economy import MarketEngine, SHED_DUMP_AT, SELL_HOLD_DAY, MILK_BULL_D12, \
    MILK_BULL_HOLD_DAY, MILK_BAIL_FROM_DAY, MILK_BAIL_FACTOR


class Phase3Agent(monolith.Agent):
    """Frozen v11 monolith + the current-phase _sell. Mirrors
    MarketEngine._sell exactly: milk/wool/egg held to SELL_HOLD_DAY
    (milk 8, wool 6, egg 16) with the Phase-10 adaptive milk hold (bull
    games detected at d12 -> milk held to MILK_BULL_HOLD_DAY 20) and the
    Phase-11 late bail (bull sliding >=15% below d12 on days 16-19 dumps
    immediately),
    strawberry from day 20, and a force-dump of all sellable items once
    inventory reaches 80% of shed capacity (overflow at end-of-day is
    discarded).
    (Phase 6.5 wheat-hold/strawberry-22 bundle was benchmarked and
     REVERTED - see the docstring in src/economy.py.
     Phase 8 wheat-surplus bank was benchmarked and REVERTED - same
     source, two 83-game runs below baseline.)"""

    def reset(self):
        super().reset()
        self.milk_bull = None
        self.milk_d12_price = None

    def _sell(self, orders, shed, prices, day, animals_now):
        sold = self.sold_today

        def sell_capped(item, amount, cap):
            amount = min(amount, cap - sold.get(item, 0))
            if amount > 0 and len(orders) < 10:
                sold[item] = sold.get(item, 0) + amount
                orders.append(["SELL", item, amount])

        sellable = ("MILK", "WOOL", "EGG", "FERTILIZER", "MELON",
                    "STRAWBERRY", "WHEAT", "CARROT", "TOMATO")
        force_dump = sum(shed.get(p, 0) for p in sellable) >= SHED_DUMP_AT

        if day == 12 and self.milk_bull is None:
            self.milk_bull = prices.get("MILK", 160) >= MILK_BULL_D12
            self.milk_d12_price = prices.get("MILK", 160)
        milk_gate = MILK_BULL_HOLD_DAY if self.milk_bull else SELL_HOLD_DAY["MILK"]
        if (self.milk_bull and self.milk_d12_price
                and MILK_BAIL_FROM_DAY <= day < MILK_BULL_HOLD_DAY
                and prices.get("MILK", 160) < MILK_BAIL_FACTOR * self.milk_d12_price):
            milk_gate = day
        for p, gate in (("MILK", milk_gate), ("WOOL", SELL_HOLD_DAY["WOOL"]),
                        ("EGG", SELL_HOLD_DAY["EGG"])):
            if shed.get(p, 0) > 0 and (force_dump or day >= gate):
                sell_capped(p, shed[p], 80)

        fert = shed.get("FERTILIZER", 0)
        if fert > 2 and (force_dump or prices.get("FERTILIZER", 100) >= 40):
            sell_capped("FERTILIZER", fert - 2, 80)

        melon = shed.get("MELON", 0)
        if melon > 0 and (force_dump or prices.get("MELON", 250) >= 30 or day >= 12):
            sell_capped("MELON", melon, 80)

        strawberry = shed.get("STRAWBERRY", 0)
        if strawberry > 0 and (force_dump or prices.get("STRAWBERRY", 120) >= 30
                               or day >= SELL_HOLD_DAY["STRAWBERRY"]):
            sell_capped("STRAWBERRY", strawberry, 80)

        wheat = shed.get("WHEAT", 0)
        sell_wheat_min = 0 if force_dump else animals_now + monolith.FEED_RESERVE
        if wheat > sell_wheat_min and (force_dump or prices.get("WHEAT", 25) >= 25):
            sell_capped("WHEAT", wheat - sell_wheat_min, 150)

        for p in ("CARROT", "TOMATO"):
            if shed.get(p, 0) > 0:
                sell_capped(p, shed[p], 40)

        if day >= 27:
            for p, q in list(shed.items()):
                if p not in ("COW", "SHEEP", "GOOSE") and q > 0:
                    sell_capped(p, q, 999)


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
    """Runs the Phase3Agent (v11 + Phase-3 sales), then replays the same
    inputs through MarketEngine and asserts IDENTICAL orders every step."""

    def __init__(self):
        self.monolith = Phase3Agent()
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
    print("PARITY OK - MarketEngine matches the Phase-3 sales oracle at every step.")


if __name__ == "__main__":
    main()
