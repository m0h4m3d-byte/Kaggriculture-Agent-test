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
    MILK_BULL_HOLD_DAY, MILK_BAIL_FROM_DAY, MILK_BAIL_FACTOR, SENTINEL_MILK_PEAK


class Phase3Agent(monolith.Agent):
    """Frozen v11 monolith + the current-phase _sell and _market_orders.
    Mirrors MarketEngine._sell / build_orders exactly: milk/wool/egg held
    to SELL_HOLD_DAY (milk 8, wool 6, egg 16) with the Phase-10 adaptive
    milk hold (bull games detected at d12 -> milk held to
    MILK_BULL_HOLD_DAY 20), the Phase-11 late bail (bull sliding >=15%
    below d12 on days 16-19 dumps immediately), strawberry from day 20,
    and a force-dump of all sellable items once inventory reaches 80% of
    shed capacity (overflow at end-of-day is discarded).
    Phase 13 mirrors: berry-first seed plan (strawberry from day 0,
    melon/wheat d0 caps 8/6), animals bought BEFORE seeds with d0 pairs
    1+1, and fertilizer buys on days 10-24 (price <= 92, stock toward
    berry_count//4, cap 8) with the raised fert sell reserve.
    (Phase 6.5 wheat-hold/strawberry-22 bundle was benchmarked and
     REVERTED - see the docstring in src/economy.py.
     Phase 8 wheat-surplus bank was benchmarked and REVERTED - same
     source, two 83-game runs below baseline.)"""

    def reset(self):
        super().reset()
        self.milk_bull = None
        self.milk_d12_price = None
        self.milk_peak = None

    def _market_orders(self, me, shed, seeds, prices, money, invs):
        orders = []
        pending = 0
        day = self.day
        animals_now, cows, sheep, geese = self._animal_counts(me, shed)
        berry_plants = sum(1 for row in me["tiles"] for t in row
                           if isinstance(t, dict) and t.get("kind") == "PLANT"
                           and t.get("crop") == "STRAWBERRY")

        def can(cost):
            return money - pending - cost >= monolith.RESERVE

        def buy(key, cap, cost, order, floor=monolith.RESERVE, units=1):
            nonlocal pending
            if self.ordered_today.get(key, 0) + units > cap:
                return False
            if money - pending - cost < floor:
                return False
            if len(orders) >= 10:
                return False
            self.ordered_today[key] = self.ordered_today.get(key, 0) + units
            orders.append(order)
            pending += cost
            return True

        self._sell(orders, shed, prices, day, animals_now, berry_plants)

        if day < 30:
            hired = me.get("hires_today", 0)
            target = min(monolith.HIRE_TARGET, monolith.HIRE_RAMP + day)
            if hired < target:
                # Pace hiring across the day (a few per turn) so the 10-order
                # market cap is not exhausted on the first hour.
                step = min(2, 10 - len(orders), 24 - self.hour)
                planned = 0
                while hired + planned < target and planned < step:
                    cost = self._fib(hired + planned)
                    if money - pending - cost < 5:
                        break
                    orders.append(["HIRE"])
                    pending += cost
                    planned += 1

        # Land is the highest-ROI investment; finance it before feed/seeds.
        land_cost = [1000, 2000, 4000]
        land_days = [6, 9, 12]
        unlocked = len(me.get("unlocked_quadrants", []))
        if 0 < unlocked < len(land_cost) + 1 and day >= land_days[unlocked - 1]:
            buy("land", 1, land_cost[unlocked - 1], ["BUY_LAND"])

        wheat_price = prices.get("WHEAT", 25)
        need_reserve = 4 if wheat_price <= 35 else 0
        feed_need = animals_now + need_reserve
        if shed.get("WHEAT", 0) < feed_need and wheat_price <= 70:
            q = min(feed_need - shed.get("WHEAT", 0), 6)
            if q > 0 and q * wheat_price <= money - pending:
                feed_cap = 4 if animals_now <= 2 else 2 if animals_now < 8 else 3
                buy("feed", feed_cap, q * wheat_price, ["BUY_PRODUCT", "WHEAT", q], floor=0)

        # Phase 13: animals buy BEFORE seeds so the day-0 herd survives the
        # berry-first seed budget (see src/economy.py docstring).
        if day <= 24:
            day0_n = {"SHEEP": 1, "COW": 1}
            for animal, target in (("SHEEP", monolith.PLAN["SHEEP"]), ("COW", monolith.PLAN["COW"])):
                have = (cows if animal == "COW" else sheep if animal == "SHEEP" else geese) \
                    + self._unplaced_animal(invs, shed, animal)
                missing = target - have
                if missing <= 0:
                    continue
                n = min(missing, day0_n.get(animal, 1) if day == 0 else 1)
                if self._unplaced_animal(invs, shed, animal) >= 10:
                    n = 0
                cost = monolith.ANIMALS[animal]["cost"]
                if n > 0 and buy("animal_" + animal, n, n * cost, ["BUY_ANIMAL", animal, n], units=n, floor=0):
                    self.animals_ordered[animal] = self.animals_ordered.get(animal, 0) + n

        # Phase 13: berry-first seed plan - strawberry from day 0 and first
        # in the budget; melon/wheat trim their day-0 cap to make room.
        seed_plan = {"STRAWBERRY": (monolith.PLAN["STRAWBERRY"], 22, 10, 0),
                     "MELON": (monolith.PLAN["MELON"], 13, 8 if day == 0 else 6, 0),
                     "WHEAT": (monolith.PLAN["WHEAT"], 28, 6 if day == 0 else 8, 0)}
        for crop, (target, last_day, cap, start_day) in seed_plan.items():
            if day > last_day or day < start_day:
                continue
            have = seeds.get(crop, 0)
            if have < target:
                c = monolith.CROPS[crop]
                q = min(target - have, cap)
                if q > 0:
                    buy("seed_" + crop, cap, q * c["seed"], ["BUY_SEED", crop, q], units=q, floor=0)

        # Phase 13: fertilizer engine - stock the shed toward the berry
        # field's demand while fert stays cheap.
        if 10 <= day <= 24 and berry_plants > 0:
            fert_price = prices.get("FERTILIZER", 100)
            fert_stock = shed.get("FERTILIZER", 0)
            fert_target = min(40, max(4, berry_plants))
            if fert_price <= 99 and fert_stock < fert_target:
                q = min(8, fert_target - fert_stock)
                buy("fert", 8, q * fert_price, ["BUY_PRODUCT", "FERTILIZER", q], units=q, floor=0)

        return orders

    def _sell(self, orders, shed, prices, day, animals_now, berry_plants=0):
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
        # BATCH-V18 mirror: running-peak anchor + unbounded window when the
        # SENTINEL default is armed (must match MarketEngine._sell exactly).
        if SENTINEL_MILK_PEAK and prices.get("MILK") is not None:
            _w = prices["MILK"]
            if self.milk_peak is None or _w > self.milk_peak:
                self.milk_peak = _w
        _m_anchor = self.milk_d12_price
        _m_win = MILK_BAIL_FROM_DAY <= day < MILK_BULL_HOLD_DAY
        if SENTINEL_MILK_PEAK:
            _m_anchor = self.milk_peak or self.milk_d12_price
            _m_win = MILK_BAIL_FROM_DAY <= day
        if (self.milk_bull and _m_anchor
                and _m_win
                and prices.get("MILK", 160) < MILK_BAIL_FACTOR * _m_anchor):
            milk_gate = day
        for p, gate in (("MILK", milk_gate), ("WOOL", SELL_HOLD_DAY["WOOL"]),
                        ("EGG", SELL_HOLD_DAY["EGG"])):
            if shed.get(p, 0) > 0 and (force_dump or day >= gate):
                sell_capped(p, shed[p], 80)

        fert = shed.get("FERTILIZER", 0)
        fert_reserve = min(20, 2 + berry_plants // 4)
        if fert > fert_reserve:
            sell_capped("FERTILIZER", fert - fert_reserve, 80)

        melon = shed.get("MELON", 0)
        if melon > 0 and (force_dump or prices.get("MELON", 250) >= 30 or day >= 12):
            sell_capped("MELON", melon, 80)

        strawberry = shed.get("STRAWBERRY", 0)
        if strawberry > 0 and (force_dump or day >= SELL_HOLD_DAY["STRAWBERRY"]
                               or prices.get("STRAWBERRY", 120) < 110):
            sell_capped("STRAWBERRY", strawberry, 80)

        wheat = shed.get("WHEAT", 0)
        sell_wheat_min = 0 if force_dump else animals_now + monolith.FEED_RESERVE
        if wheat > sell_wheat_min and (force_dump or prices.get("WHEAT", 25) >= 30):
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
