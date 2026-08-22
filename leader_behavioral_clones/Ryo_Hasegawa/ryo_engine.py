"""Ryo-specific market engine: handles ALL market orders.

Uses the SAME architectural pattern as src/economy.py::MarketEngine
(proven execution correctness) but with Ryo_Hasegawa behavioral parameters.

MEASURED parameters extracted from:
  replays/LEADER DATA/Ryo Hasegawa-8-22-2026.json (seat P1)

Key differences from OUR production agent:
  * Different seed mix: melon one-shot d0, strawberry d6-d10, wheat sprint
  * Different sell timing: melon dump d10 h12+, wool d6+, milk d8+
  * Different animal schedule: staged batches ending at d11
  * Land: NE+SW only, never SE
"""
import math
from typing import Dict, List


def _fib(n):
    """fib(0)=1, fib(1)=1, fib(2)=2..."""
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


# MEASURED from replay: Ryo's daily seed purchase plan
RYO_SEED_PLAN = {
    "STRAWBERRY": {"target": 30, "last_day": 10, "cap_per_day": 16, "start_day": 6},
    "MELON":      {"target": 11, "last_day": 0,  "cap_per_day": 11, "start_day": 0},
    "WHEAT":      {"target": 140, "last_day": 26, "cap_per_day": 23, "start_day": 0},
    "CARROT":     {"target": 12, "last_day": 25, "cap_per_day": 7, "start_day": 21},
}

# MEASURED: animal purchase batches (staged growth, frozen after d11)
RYO_ANIMAL_SCHEDULE = {
    0: {"SHEEP": 2, "COW": 2},
    4: {"SHEEP": 1},
    5: {"COW": 1},
    6: {"COW": 1},
    8: {"COW": 1, "SHEEP": 1},
    9: {"COW": 1, "SHEEP": 2},
    10: {"SHEEP": 2},
    11: {"SHEEP": 1},
}
RYO_HERD_FREEZE_DAY = 11

# MEASURED: worker hiring schedule (including d1 dip to 1)
RYO_HIRE_SCHEDULE = {
    0: 5, 1: 1, 2: 3, 3: 4, 4: 4, 5: 3, 6: 7, 7: 7,
    8: 10, 9: 10, 10: 12, 11: 12, 28: 11,
}
RYO_WORKER_TARGET = 12   # INFERRED: maintained d12-d27
RYO_DAY29_HIRES = 8      # MEASURED final day

# MEASURED: land unlock days (NE+SW; SE NEVER bought)
RYO_LAND_SCHEDULE = {6: 1000, 10: 2000}  # day -> cost

# INFERRED from replay sell patterns
RYO_SELL_HOLD_DAY = {
    "MILK": 8,         # MEASURED (= COW first yield day)
    "WOOL": 6,         # MEASURED (= SHEEP first yield day)
    "EGG": 999,        # UNKNOWN: Ryo doesn't seem to use geese
    "STRAWBERRY": 16,  # MEASURED first sell day
}
RYO_MELON_DUMP_DAY = 10
RYO_MELON_TRANCHE = 12
RYO_WHEAT_FLOW_START = 15  # MEASURED: continuous wheat selling starts d15
RYO_FERT_FLOW_START = 2    # MEASURED: fertilizer selling starts d2

ANIMAL_COSTS = {"COW": 400, "SHEEP": 500, "GOOSE": 300}
SEED_COSTS = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50, "STRAWBERRY": 100, "MELON": 80}

SELLABLE = ("MILK", "WOOL", "EGG", "FERTILIZER", "MELON",
            "STRAWBERRY", "WHEAT", "CARROT", "TOMATO")
SHED_CAPACITY = 100
SHED_DUMP_AT = 80
RESERVE = 15


class RyoMarketEngine:
    """Handles ALL market orders using Ryo's economic policy."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = -1
        self.ordered_today = {}
        self.sold_today = {}
        self.animals_ordered = {"COW": 0, "SHEEP": 0, "GOOSE": 0}
        self.melon_sold_this_season = False

    def _on_day(self, day):
        """Roll over day-trackers; fresh game looks like a day reset."""
        if day == self.day:
            return
        if day == 0 or day < self.day:
            self.reset()
            self.day = 0
        else:
            self.day = day
            self.ordered_today = {}
            self.sold_today = {}

    def build_orders(self, day, hour, me, shed, seeds, prices, money, invs) -> List[list]:
        self._on_day(day)
        orders = []
        pending = 0

        # Count animals on field
        animals_now, cows, sheep, _geese = self._animal_counts(me)
        berry_plants = sum(
            1 for row in me["tiles"] for t in row
            if isinstance(t, dict) and t.get("kind") == "PLANT"
            and t.get("crop") == "STRAWBERRY")

        def can(cost):
            return money - pending - cost >= RESERVE

        def buy(key, cap, cost, order, floor=RESERVE, units=1):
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

        def sell_capped(item, amount, cap=999):
            amount = min(amount, cap - self.sold_today.get(item, 0))
            if amount > 0 and len(orders) < 10:
                self.sold_today[item] = self.sold_today.get(item, 0) + amount
                orders.append(["SELL", item, amount])

        # === SELLS (first priority — generates revenue for later buys) ===
        
        # Force dump if shed is nearly full
        force_dump = sum(shed.get(p, 0) for p in SELLABLE) >= SHED_DUMP_AT
        
        # Animal products (flow-selling when available)
        milk_gate = RYO_SELL_HOLD_DAY["MILK"]
        if shed.get("MILK", 0) > 0 and (force_dump or day >= milk_gate):
            sell_capped("MILK", shed["MILK"], 80)
        
        wool_gate = RYO_SELL_HOLD_DAY["WOOL"]
        if shed.get("WOOL", 0) > 0 and (force_dump or day >= wool_gate):
            sell_capped("WOOL", shed["WOOL"], 80)

        # Fertilizer: flow-sell surplus starting d2
        if day >= RYO_FERT_FLOW_START:
            fert_reserve = min(20, 2 + berry_plants // 4)
            fert = shed.get("FERTILIZER", 0)
            if fert > fert_reserve:
                sell_capped("FERTILIZER", fert - fert_reserve, 80)

        # Melon dump: ALL melon sold on d10 in tranches
        melon = shed.get("MELON", 0)
        if day == RYO_MELON_DUMP_DAY and melon > 0:
            sell_capped("MELON", melon, 80)
        elif melon > 0 and (force_dump or day > RYO_MELON_DUMP_DAY):
            sell_capped("MELON", melon, 80)

        # Strawberry flow-selling from d16
        straw = shed.get("STRAWBERRY", 0)
        if straw > 0 and (force_dump or day >= RYO_SELL_HOLD_DAY["STRAWBERRY"]):
            sell_capped("STRAWBERRY", straw, 80)

        # Wheat flow-selling from d15 (keep feed buffer before that)
        wheat = shed.get("WHEAT", 0)
        feed_buffer = animals_now if day < RYO_WHEAT_FLOW_START else 0
        sellable_wheat = max(0, wheat - feed_buffer)
        if sellable_wheat > 0 and (force_dump or day >= RYO_WHEAT_FLOW_START or day in (4, 5)):
            sell_capped("WHEAT", min(sellable_wheat, 150))

        # Carrot from d25
        carrot = shed.get("CARROT", 0)
        if carrot > 0 and day >= 25:
            sell_capped("CARROT", carrot, 40)

        # Final liquidation d27+
        if day >= 27:
            for p, q in list(shed.items()):
                if p not in ("COW", "SHEEP", "GOOSE") and q > 0:
                    sell_capped(p, q, 999)

        # === HIRES ===
        if day < 30:
            if day == 29:
                hire_target = RYO_DAY29_HIRES
            elif day in RYO_HIRE_SCHEDULE:
                hire_target = RYO_HIRE_SCHEDULE[day]
            else:
                hire_target = RYO_WORKER_TARGET
            
            hired = me.get("hires_today", 0)
            step_size = min(2, 10 - len(orders), 24 - hour)
            planned = 0
            while hired + planned < hire_target and planned < step_size:
                cost = _fib(hired + planned)
                if money - pending - cost < 5:
                    break
                orders.append(["HIRE"])
                pending += cost
                planned += 1

        # === LAND (MEASURED: NE ~d6, SW ~d10; never SE) ===
        unlocked = len(me.get("unlocked_quadrants", []))
        if unlocked < 3:  # Can still expand (NW+NE+SW=3, not counting SE)
            land_cost = [1000, 2000][unlocked - 1] if unlocked >= 1 else 1000
            if can(land_cost):
                buy("land", 1, land_cost, ["BUY_LAND"])

        # === ANIMAL BUY (MEASURED staged schedule) ===
        if day <= RYO_HERD_FREEZE_DAY:
            today_animals = RYO_ANIMAL_SCHEDULE.get(day, {})
            day0_n = {"SHEEP": 2, "COW": 2} if day == 0 else {}
            
            for animal, target_qty in today_animals.items():
                actual_n = day0_n.get(animal, 1) if day == 0 else 1
                if actual_n <= 0:
                    continue
                unplaced = self._unplaced(invs, shed, animal)
                if unplaced >= 10:
                    continue
                cost = ANIMAL_COSTS[animal] * actual_n
                if can(cost):
                    buy(f"animal_{animal}", actual_n,
                        cost, ["BUY_ANIMAL", animal, actual_n], units=actual_n, floor=0)
                    self.animals_ordered[animal] = \
                        self.animals_ordered.get(animal, 0) + actual_n

        # === SEED BUYING (MEASURED per-crop schedule) ===
        for crop, cfg in RYO_SEED_PLAN.items():
            if day > cfg["last_day"] or day < cfg["start_day"]:
                continue
            have = seeds.get(crop, 0)
            target = cfg["target"]
            if have < target:
                q = min(target - have, cfg["cap_per_day"])
                price = SEED_COSTS[crop]
                cost = q * price
                if q > 0 and money - pending - cost >= 0:
                    buy(f"seed_{crop}", q, cost, 
                        ["BUY_SEED", crop, q], units=q, floor=0)

        # === WHEAT PRODUCT (feed purchases d0-15) ===
        wheat_product_schedule = {
            0: 8, 1: 4, 2: 4, 3: 4, 4: 4, 5: 0, 6: 1, 7: 0,
            8: 8, 9: 14, 10: 11, 11: 12, 12: 6, 13: 15, 14: 15, 15: 9,
        }
        wp_qty = wheat_product_schedule.get(day, 0)
        if wp_qty > 0:
            wheat_price = prices.get("WHEAT", 25)
            cost = wp_qty * wheat_price
            if money - pending - cost >= 0:
                orders.append(["BUY_PRODUCT", "WHEAT", wp_qty])

        return orders

    def _sell(self, orders, shed, prices, day, animals_now, berry_plants=0):
        """Legacy sell method (not used — sells handled inline above)."""
        pass

    def _animal_counts(self, me):
        animal_tiles = []
        for row in me["tiles"]:
            for t in row:
                if isinstance(t, dict) and "animal" in t:
                    animal_tiles.append(t)
        cows = sum(1 for t in animal_tiles if t["animal"] == "COW")
        sheep = sum(1 for t in animal_tiles if t["animal"] == "SHEEP")
        geese = sum(1 for t in animal_tiles if t["animal"] == "GOOSE")
        return len(animal_tiles), cows, sheep, geese

    @staticmethod
    def _unplaced(invs, shed, animal):
        total = shed.get(animal, 0)
        for inv in invs:
            total += inv.get(animal, 0) if inv else 0
        return total
