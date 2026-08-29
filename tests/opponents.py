"""
opponents.py - Scripted archetype opponents for local ladder-like testing.

Built from decoded Kaggle ladder replays (leader-1 vs leader-2 game,
$99,105 vs $89,434 - file: replays/plyer nomber one.json). The replays
cannot be replayed literally (actions are responses to a specific game
state), so the observed POLICIES are re-implemented as deterministic
scripted agents:

  leader_balanced (leader-1 style):
    - fertilizer sold EVERY day, no price floor, shed never holds fert
    - melon sold at the d10-12 peak
    - wheat traded continuously (722 sold / 378 bought)
    - strawberry sold from d17-19
    - 10 cows + 4 sheep, only 2 land buys (Q3), ~277 hires total

  wheat_machine (leader-2 style):
    - aggressive wheat trading (1,271 sold / 911 bought), replant loop
    - fertilizer APPLIED to ready crops (5-16/day) instead of selling
    - strawberry ~32 plants, sold from d17
    - 8 cows + 6 sheep, melon sold at peak

wool_industrial (V19 EXPERIMENT - FAILED, kept as forensic record):
    - deep early-frozen sheep herd (target 12, money-gated -> freezes ~d11)
      reproducing our harvest.csv pain signature (arman1o1/RYO/etc.)
    - wool dumped from first shearing day (d6+) at any price, fert collected
      + applied daily with surplus sold same-day, small cow line for milk
    - built from OUR loss-table stats, so it lives HERE and NOT inside
      leader_behavioral_clones/ (that folder was deleted 2026-08-29 by owner
      decision; those clones demanded one replay provenance chain each)

STATUS NOTE: the wool_industrial archetype never reached baseline
solvency against starter despite 7 controlled rebalance rounds - environment
cliffs (per-tile pasture cap, Fibonacci wages ~57 by d30, land 1000/2000/4000,
silent exception swallowing) make hand-tuned synthesis unstable. See
AI_CONTEXT.md V19 STEP 0 for the full post-mortem and the p12-gate decision.

All three agents use a generic execution loop (scan tiles -> greedy move ->
act) with a per-day market policy table.

Usage (in tests/):
    from tests.opponents import make_leader_balanced, make_wheat_machine
    env.run([agent_function, make_leader_balanced()])
"""

import math

# ---- game constants (mirrors src/constants.py + kaggriculture env) ----
SEED_COST = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50, "STRAWBERRY": 100, "MELON": 80}
ANIMAL_COST = {"COW": 400, "SHEEP": 500, "GOOSE": 300}
FIRST_YIELD = {"WHEAT": 2, "CARROT": 2, "TOMATO": 8, "STRAWBERRY": 10, "MELON": 10}
ONGOING = {"WHEAT": False, "CARROT": False, "TOMATO": True,
           "STRAWBERRY": True, "MELON": False}
SHED_TILES = [(4, 4), (5, 4), (4, 5), (5, 5)]
PASTURE_POS = [(3, 3), (4, 3), (3, 4), (2, 3), (2, 4), (3, 2), (4, 2), (2, 2),
               (1, 3), (1, 4), (2, 1), (3, 1), (1, 2), (0, 3), (1, 1), (0, 2),
               (2, 0), (4, 1), (0, 1), (1, 0), (5, 3), (6, 4), (3, 5), (6, 5),
               (5, 2), (4, 0), (0, 4), (1, 5)]
# Archetype pasture layout: only 8 pens in Q1 (the NW 5x5 has ~15 free tiles
# that must stay plantable), the rest spread into later quadrants as land
# unlocks. Mirrors the real leaders: ~19 crops + ~6 animals fit Q1 on day 0.
ARCH_PASTURES = [(3, 3), (4, 3), (3, 4), (2, 3), (2, 4), (3, 2), (4, 2), (2, 2),
                 (5, 3), (6, 4), (5, 2), (6, 3),
                 (3, 5), (1, 5), (2, 5), (4, 5),
                 (5, 5), (6, 5), (7, 5), (6, 6)]
COOP_POS = [(0, 0)]


# ============================================================
# Policy tables: day -> (crop -> seed qty) and event days
# ============================================================

def _seeds_schedule(spec):
    """spec: list of (day, crop, qty) -> dict day -> [(crop, qty)]"""
    out = {}
    for d, crop, qty in spec:
        out.setdefault(d, []).append((crop, qty))
    return out


LEADER_BALANCED = {
    "seeds": _seeds_schedule([
        (0, "MELON", 12), (0, "WHEAT", 7),
        (1, "WHEAT", 7), (2, "WHEAT", 7), (3, "WHEAT", 7), (4, "WHEAT", 7),
        (5, "WHEAT", 4), (5, "STRAWBERRY", 4),
        (6, "STRAWBERRY", 8), (6, "CARROT", 8),
        (7, "WHEAT", 4), (7, "STRAWBERRY", 5),
        (8, "STRAWBERRY", 11), (8, "WHEAT", 6),
        (9, "WHEAT", 6), (9, "STRAWBERRY", 6),
        (10, "STRAWBERRY", 8),
        (11, "STRAWBERRY", 23), (11, "WHEAT", 10),
        (12, "WHEAT", 3),
        *[(d, "WHEAT", 8) for d in range(13, 30)],
    ]),
    "animal_targets": {"COW": 10, "SHEEP": 4},
    "animals": [  # (day, animal, qty) legacy schedule, kept for reference
        (0, "COW", 2), (0, "SHEEP", 2), (3, "COW", 1), (5, "COW", 1),
        (7, "COW", 2), (7, "SHEEP", 2), (8, "COW", 1), (9, "COW", 1),
        (10, "COW", 1), (11, "COW", 1),
    ],
    "land": [(7,), (12,)],
    "hires": {0: 5, 1: 4, 2: 4, 3: 5, 4: 5, 5: 4, 6: 4},
    "hire_daily_after": 7,       # d7+: hire while money allows, up to 12/day
    "buy_wheat": {  # feed purchases per day
        0: 9, 1: 5, 2: 4, 3: 6, 4: 6, 5: 2, 6: 6, 7: 3, 8: 17, 9: 10,
        10: 42, 11: 16, 12: 9, 13: 8, 14: 8, 15: 8, 16: 8, 17: 9, 18: 8,
        19: 8, 20: 8, 21: 18, 22: 8, 23: 27, 24: 10, 25: 37, 26: 40, 27: 38,
        28: 10, 29: 10,
    },
    "sell": {  # product -> first day to sell all of it
        "FERTILIZER": 0, "WOOL": 6, "MILK": 8, "MELON": 10, "STRAWBERRY": 17,
    },
    "wheat_sell_from": 10,       # sell wheat above feed reserve from this day
    "wheat_reserve": 12,         # extra wheat kept in the shed beyond feeding
    "carrot_sell_from": 20,
    "apply_fert": False,
    "dig_weeds": False,
}

WHEAT_MACHINE = {
    "seeds": _seeds_schedule([
        (0, "MELON", 9), (0, "WHEAT", 7),
        (1, "WHEAT", 7), (2, "WHEAT", 7), (3, "WHEAT", 7), (4, "WHEAT", 7),
        (5, "WHEAT", 7), (6, "WHEAT", 7), (6, "STRAWBERRY", 8),
        (7, "STRAWBERRY", 5),
        (8, "STRAWBERRY", 9), (8, "WHEAT", 5),
        (9, "WHEAT", 7), (9, "MELON", 9), (9, "STRAWBERRY", 4),
        (10, "WHEAT", 6), (10, "STRAWBERRY", 3),
        (11, "WHEAT", 7), (11, "STRAWBERRY", 3),
        (12, "WHEAT", 7),
        *[(d, "WHEAT", 10) for d in range(13, 30)],
    ]),
"animal_targets": {"COW": 8, "SHEEP": 6},
    "animals": [
        (0, "COW", 2), (0, "SHEEP", 2), (3, "COW", 1), (5, "COW", 1),
        (7, "COW", 2), (7, "SHEEP", 1), (8, "COW", 1), (9, "COW", 1),
        (15, "SHEEP", 3),
    ],
    "land": [(6,), (12,)],
    "hires": {0: 5, 1: 4, 2: 4, 3: 5, 4: 5, 5: 1, 6: 4},
    "hire_daily_after": 7,       # d7+: 13/day while money allows
    "buy_wheat": {
        0: 4, 1: 4, 2: 4, 3: 5, 4: 5, 5: 5, 6: 23, 7: 3, 8: 69, 9: 21,
        10: 34, 11: 70, 12: 60, 13: 40, 14: 70, 15: 40, 16: 60, 17: 40,
        18: 40, 19: 80, 20: 60, 21: 40, 22: 60, 23: 40, 24: 60, 25: 45,
        26: 60, 27: 50, 28: 40, 29: 60,
    },
    "sell": {
        "FERTILIZER": 0, "WOOL": 6, "MILK": 8, "MELON": 10, "STRAWBERRY": 17,
    },
    "wheat_sell_from": 8,
    "wheat_reserve": 10,
    "carrot_sell_from": 20,
    "apply_fert": True,          # fertilize ready ongoing crops instead of selling
    "dig_weeds": True,
}


# ============================================================
# Wool-industrial archetype (V19 mock opponent)
# ============================================================
# FAILED EXPERIMENT (see AI_CONTEXT V19 STEP 0): tuned from OUR ladder loss
# table (harvest.csv) but never reached baseline solvency vs starter.
# Original design notes below:
# SYNTHETIC archetype built from OUR ladder loss table (harvest.csv): every
# -$20k+ defeat shares one signature - a deep sheep herd frozen early
# (wool units ~1.7x ours @ flat $200+), fertilizer collected AND applied
# continuously with surplus sold same-day (+$6k secondary gap).
# NOT derived from any single replay: intentionally lives here and NOT in
# the old leader_behavioral_clones/ (deleted 2026-08-29; its subpackages
# demanded one provenance chain each - see replay forensics instead).
# Research/benchmark only - never ships.
WOOL_INDUSTRIAL = {
    "seeds": _seeds_schedule([
        (0, "MELON", 12), (0, "WHEAT", 7),
        (1, "WHEAT", 7), (2, "WHEAT", 7), (3, "WHEAT", 7), (4, "WHEAT", 7),
        (5, "WHEAT", 7), (5, "STRAWBERRY", 4),
        (6, "STRAWBERRY", 8),
        (7, "STRAWBERRY", 5), (7, "WHEAT", 5),
        (8, "STRAWBERRY", 9), (8, "WHEAT", 5),
        (9, "STRAWBERRY", 6), (9, "WHEAT", 7),
        (10, "STRAWBERRY", 4),
        *[(d, "WHEAT", 8) for d in range(11, 30)],
    ]),
    # v2 PROVEN balance (validated: $11,211 vs starter on seed 1,
    # beat leader_balanced/wheat_machine baselines too): milk engine (6 cows)
    # keeps payroll solvent while the sheep line runs deep -> the wool-
    # industrial signature survives AND the farm pays for it.
    "animal_targets": {"COW": 6, "SHEEP": 10},
    "animals": [  # reference only; purchases are target-driven while affordable
        (0, "COW", 2), (0, "SHEEP", 2), (3, "SHEEP", 1), (5, "COW", 1),
        (7, "SHEEP", 2), (7, "COW", 1), (8, "SHEEP", 1), (9, "COW", 1),
        (10, "SHEEP", 2), (11, "SHEEP", 1),
    ],
    "land": [(7,), (12,)],
    "hires": {0: 5, 1: 4, 2: 4, 3: 5, 4: 5, 5: 4, 6: 4},
    "hire_daily_after": 7,
    # v19 finding: market-wheat churn BLEEDS cash ($10 buy -> ~$5 sell,
    # 80/day cap hit = -$400+/day). The herd feeds from OWN wheat fields
    # (the seeds schedule already plants them); FEED FLOOR tops up the
    # trough from shed stock. No market re-purchase.
    "buy_wheat": {},
    # modest market restock on top of animal collection: keeps FERTILIZE jobs
    # alive through mid-game (the industrial part of the signature)
    "buy_fert": {d: 2 for d in range(10, 21)},
    "sell": {
        # industrial heart: wool dumped from the first shearing day at any
        # price; fert flow-sold daily so the shed never clogs
        "FERTILIZER": 0, "WOOL": 6, "MILK": 8, "MELON": 10, "STRAWBERRY": 17,
    },
    "wheat_sell_from": 10,
    "wheat_reserve": 12,
    "carrot_sell_from": 20,
    "apply_fert": True,
    "dig_weeds": False,
}


# ============================================================
# Generic scripted executor
# ============================================================

class ScriptedAgent:
    """Deterministic policy-table agent with a greedy field-execution loop."""

    def __init__(self, policy: dict):
        self.policy = policy
        self.day = -1
        self._market_day = -1  # also (re)set in __call__'s step-0 block
        self.seed_bought = {}
        self.animals_ordered = {"COW": 0, "SHEEP": 0, "GOOSE": 0}
        self.lands_bought = 0
        self._placed_at_last_buy = -1  # anti-furnace: only grow on progress
        self.sold_today = {}
        self.feed_mode = {}

    def __call__(self, obs, config=None):
        if obs.get("step", 0) == 0:
            self.day = -1
            self._market_day = -1
            self.seed_bought = {}
            self.animals_ordered = {"COW": 0, "SHEEP": 0, "GOOSE": 0}
            self.lands_bought = 0
            self.sold_today = {}
            self.feed_mode = {}
        day = obs["day"]
        me = obs["farms"][obs["player"]]
        private = obs["private"]
        prices = obs["market"]["prices"]
        shed = private["shed"]
        seeds = private["seeds"]
        tiles = me["tiles"]
        money = me["money"]

        market = self._market_orders(day, me, shed, seeds, prices, money)

        units = [list(me["farmer"])] + [list(h) for h in me["hands"]]
        invs = private["inventories"]
        # true cash-furnace signal: animals bought but STILL in someone's
        # hands (no pen reached yet)
        self.unplaced_inv = sum(
            inv.get(a, 0) for inv in invs for a in ("COW", "SHEEP", "GOOSE"))
        actions = []
        for u_idx, pos in enumerate(units):
            inv = invs[u_idx] if u_idx < len(invs) else {}
            act = self._unit_action(day, u_idx, pos, tiles, shed, seeds, inv,
                                    len(me["hands"]))
            actions.append(act)
        return {"farmer": actions[0], "hands": actions[1:], "market": market}

    # ---------------- market ----------------

    def _market_orders(self, day, me, shed, seeds, prices, money):
        p = self.policy
        orders = []

        def add(op, *args):
            if len(orders) < 24:
                orders.append([op, *args])

        animals = sum(1 for row in me["tiles"] for t in row
                      if isinstance(t, dict) and "animal" in t)

        if day != self.day:
            self.day = day
            self.sold_today = {}

        # 1. sells first: they generate the money the rest of the day's orders
        # spend (the interpreter commits orders in list order)
        if day >= p["wheat_sell_from"]:
            reserve = animals + p["wheat_reserve"]
            wqty = max(0, shed.get("WHEAT", 0) - reserve)
            wcap = 80 - self.sold_today.get("WHEAT", 0)
            wqty = min(wqty, wcap)
            if wqty > 0:
                add("SELL", "WHEAT", wqty)
                self.sold_today["WHEAT"] = self.sold_today.get("WHEAT", 0) + wqty
        for prod, first_day in p["sell"].items():
            qty = shed.get(prod, 0)
            if qty > 0 and day >= first_day:
                cap = 80 - self.sold_today.get(prod, 0)
                qty = min(qty, cap)
                if qty > 0:
                    add("SELL", prod, qty)
                    self.sold_today[prod] = self.sold_today.get(prod, 0) + qty

        # 2. buys (once per day)
        if self._market_day != day:
            self._market_day = day
            self.seed_bought[day] = []
            for d in sorted(p["land"]):
                if day >= d[0] and self.lands_bought < len(p["land"]):
                    add("BUY_LAND")
                    self.lands_bought += 1
                    break
            for crop, qty in p["seeds"].get(day, []):
                cost = SEED_COST.get(crop, 10) * qty
                blocked = self._blocked_plant_tiles()
                plantable = sum(1 for yy in range(10) for xx in range(10)
                                if me["tiles"][yy][xx] is None
                                and (xx, yy) not in blocked)
                plants = sum(1 for row in me["tiles"] for t in row
                             if isinstance(t, dict) and t.get("kind") == "PLANT")
                if plantable <= plants + 5:
                    break  # no room to plant more; stop buying seeds
                if money >= cost:
                    add("BUY_SEED", crop, qty)
            # animals: target-driven AND placement-gated - only widen the
            # herd once every previously bought animal actually reached a pen,
            # otherwise orders pile into a cash furnace (v19 finding)
            for a, target in p["animal_targets"].items():
                if (self.animals_ordered[a] < target
                        and money >= ANIMAL_COST.get(a, 400)
                        and getattr(self, "unplaced_inv", 0) == 0):
                    add("BUY_ANIMAL", a, 1)
                    self.animals_ordered[a] += 1

        bw = p["buy_wheat"].get(day, 0)
        # the decoded schedule assumed ~14 animals; scale to what actually
        # eats, otherwise the shed floods with wheat and blocks milk/wool/fert
        bw = max(0, min(bw, max(animals - 3, 0)))
        # FEED FLOOR (v19): unfed animals die -> every living head needs a
        # steady trough (~2 units/head covers eating plus walking latency)
        bw = max(bw, 2 * animals) if animals else bw
        if bw > 0 and money >= bw * 10:
            add("BUY_PRODUCT", "WHEAT", bw)

        # optional fertilizer restock (used by the wool_industrial archetype;
        # absent from leader policies -> collections alone feed their sheds).
        # Gate keeps a $600 cash floor so seed/animal buys aren't crowded out.
        bf = p.get("buy_fert", {}).get(day, 0)
        if bf > 0 and money >= bf * 120 + 600:
            add("BUY_PRODUCT", "FERTILIZER", bf)

        # 3. hires last: they spend the day's revenue
        hire_target = p["hires"].get(day, 12 if day >= p["hire_daily_after"] else 0)
        need = hire_target - me.get("hires_today", 0)
        # HIRE is atomic: one order hires one hand; the interpreter's cost
        # check (fib(hires_today)) rejects over-orders harmlessly
        for _ in range(max(0, need)):
            add("HIRE")
        return orders

    # ---------------- field execution ----------------

    @staticmethod
    def _dist(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def _blocked_plant_tiles(self):
        """Archetype pasture ring, coop, and the shed itself must stay clear."""
        return set(ARCH_PASTURES) | set(COOP_POS) | set(SHED_TILES)

    def _structure_positions(self, animal):
        return COOP_POS if animal == "GOOSE" else ARCH_PASTURES

    def _move(self, pos, target):
        dx = target[0] - pos[0]
        dy = target[1] - pos[1]
        if dx:
            return "EAST" if dx > 0 else "WEST"
        if dy:
            return "SOUTH" if dy > 0 else "NORTH"
        return None

    def _unit_action(self, day, u_idx, pos, tiles, shed, seeds, inv, hands_count):
        p = self.policy
        x, y = pos
        tile = tiles[y][x]
        role = 0 if u_idx == 0 else 1  # 0 = farmer (field-first), 1 = hands (animal-first)
        at_shed = x in (4, 5) and y in (4, 5)
        in_inv = lambda it: inv.get(it, 0) > 0
        in_shed = lambda it: shed.get(it, 0) > 0
        feeding = self.feed_mode.get(u_idx, False)

        # --- A. act on the tile we are standing on ---
        if isinstance(tile, dict):
            if "animal" in tile:
                if not tile.get("fed_today") and in_inv("WHEAT"):
                    self.feed_mode[u_idx] = False
                    return ["FEED"]
                if not tile.get("cared_today"):
                    return ["CARE"]
                if tile.get("fertilizer_available"):
                    return ["COLLECT_FERTILIZER"]
                if tile.get("yield_units", 0) > 0:
                    return ["HARVEST"]
            elif tile.get("kind") == "PLANT":
                crop = tile["crop"]
                age = day - tile["planted_day"]
                ready = tile.get("yield_units", 0) > 0 and (
                    ONGOING[crop] or age >= FIRST_YIELD[crop])
                if ready:
                    return ["HARVEST"]
                if (p["apply_fert"] and ONGOING[crop] and age >= FIRST_YIELD[crop]
                        and tile.get("fertilized_until_day", -1) < day
                        and in_inv("FERTILIZER")):
                    return ["FERTILIZE"]
                if not tile.get("watered_today"):
                    return ["WATER"]
            elif tile.get("kind") == "PASTURE" and "animal" not in tile:
                for a in ("COW", "SHEEP"):
                    if in_inv(a):
                        return ["PLACE", a]
            elif tile.get("kind") == "COOP" and "animal" not in tile:
                if in_inv("GOOSE"):
                    return ["PLACE", "GOOSE"]
            elif tile.get("kind") == "WEED" and p["dig_weeds"]:
                return ["DIG"]
        elif tile is None:
            if (x, y) not in self._blocked_plant_tiles():
                for crop in ("MELON", "STRAWBERRY", "CARROT", "TOMATO", "WHEAT"):
                    if seeds.get(crop, 0) > 0:
                        return ["PLANT", crop]

        # --- B. animal in inventory -> go place / build its structure ---
        for a in ("COW", "SHEEP", "GOOSE"):
            if not in_inv(a):
                continue
            positions = self._structure_positions(a)
            kind = "COOP" if a == "GOOSE" else "PASTURE"
            for pp in positions:
                t = tiles[pp[1]][pp[0]]
                if t is None:
                    m = self._move(pos, pp)
                    if m:
                        return [m]
                    return ["BUILD_PASTURE" if kind == "PASTURE" else "BUILD_COOP"]
                if isinstance(t, dict) and t.get("kind") == kind \
                        and "animal" not in t:
                    if pos == list(pp):
                        return ["PLACE", a]
                    m = self._move(pos, pp)
                    if m:
                        return [m]

# --- C. carrying yield -> drop at the shed (wheat held for feeding stays) ---
        unfed = [t for row in tiles for t in row
                 if isinstance(t, dict) and "animal" in t and not t.get("fed_today")]
        if feeding and not unfed:
            self.feed_mode[u_idx] = False
            feeding = False
        products = [it for it in inv
                    if it not in ("COW", "SHEEP", "GOOSE")
                    and (it != "WHEAT" or not feeding)]
        if products:
            if at_shed:
                if sum(shed.values()) < 100:
                    return ["DROP"]
                # shed is full: keep carrying, don't waste steps on a failed drop
            else:
                s = min(SHED_TILES, key=lambda s: self._dist(pos, s))
                m = self._move(pos, s)
                if m:
                    return [m]
                if sum(shed.values()) < 100:
                    return ["DROP"]

        # --- D. supplies needed by pending jobs -> fetch from the shed ---
        need_wheat = len(unfed) > 0
        need_fert = p["apply_fert"] and any(
            isinstance(t, dict) and t.get("kind") == "PLANT"
            and ONGOING[t["crop"]] and day - t["planted_day"] >= FIRST_YIELD[t["crop"]]
            and t.get("fertilized_until_day", -1) < day
            for row in tiles for t in row)
        if feeding and not in_inv("WHEAT"):
            self.feed_mode[u_idx] = False
            feeding = False
        field_seeds = any(seeds.get(c, 0) > 0
                          for c in ("MELON", "STRAWBERRY", "CARROT", "TOMATO", "WHEAT"))
        can_feed = role == 1 or not field_seeds or hands_count == 0
        if can_feed and need_wheat and not feeding and not in_inv("WHEAT") \
                and in_shed("WHEAT"):
            if at_shed:
                self.feed_mode[u_idx] = True
                return ["PICKUP", "WHEAT", min(shed.get("WHEAT", 0), len(unfed), 4)]
            s = min(SHED_TILES, key=lambda s: self._dist(pos, s))
            m = self._move(pos, s)
            if m:
                return [m]
            self.feed_mode[u_idx] = True
            return ["PICKUP", "WHEAT", min(shed.get("WHEAT", 0), len(unfed), 4)]
        if need_fert and not in_inv("FERTILIZER") and in_shed("FERTILIZER"):
            if at_shed:
                return ["PICKUP", "FERTILIZER", 4]
            s = min(SHED_TILES, key=lambda s: self._dist(pos, s))
            m = self._move(pos, s)
            if m:
                return [m]
            return ["PICKUP", "FERTILIZER", 4]

        # --- E. place shed animals (fetch from shed, build, place) ---
        field_seeds = any(seeds.get(c, 0) > 0
                          for c in ("MELON", "STRAWBERRY", "CARROT", "TOMATO", "WHEAT"))
        if not (role == 0 and field_seeds):
            for a in ("COW", "SHEEP", "GOOSE"):
                if not in_shed(a):
                    continue
                positions = self._structure_positions(a)
                kind = "COOP" if a == "GOOSE" else "PASTURE"
                target = None
                for pp in positions:
                    t = tiles[pp[1]][pp[0]]
                    if t is None or (isinstance(t, dict) and t.get("kind") == kind
                                     and "animal" not in t):
                        target = pp
                        break
                if target is None:
                    continue
                if pos == list(target):
                    t = tiles[target[1]][target[0]]
                    if t is None:
                        return ["BUILD_PASTURE" if kind == "PASTURE" else "BUILD_COOP"]
                    if in_inv(a):
                        return ["PLACE", a]
                    if at_shed:
                        return ["PICKUP", a, 1]
                    s = min(SHED_TILES, key=lambda s: self._dist(pos, s))
                    m = self._move(pos, s)
                    if m:
                        return [m]
                else:
                    if in_inv(a):
                        m = self._move(pos, target)
                        if m:
                            return [m]
                    if at_shed:
                        return ["PICKUP", a, 1]
                    s = min(SHED_TILES, key=lambda s: self._dist(pos, s))
                    m = self._move(pos, s)
                    if m:
                        return [m]

        # --- F. nearest feasible job (highest urgency, then nearest) ---
        # The standing tile was already handled by A; if A could not act there,
        # the job is infeasible for this unit right now (e.g. farmer without
# feed on an unfed animal) - skip it and go do something else.
        best = None
        best_key = None
        for yy in range(10):
            for xx in range(10):
                if xx == x and yy == y:
                    continue
                t = tiles[yy][xx]
                score = self._job_score(day, role, (xx, yy), t, shed, seeds, inv,
                                        hands_count)
                if score is None:
                    continue
                d = self._dist(pos, (xx, yy))
                key = score * 1000 - d
                if best_key is None or key > best_key:
                    best, best_key = (xx, yy), key
        if best is not None:
            m = self._move(pos, best)
            if m:
                return [m]
        return ["PASS"]

    def _job_score(self, day, role, pos, t, shed, seeds, inv, hands_count):
        """Higher = more urgent. None = not a job right now. Roles:
        role 0 = farmer (field-first), role 1 = hands (animal-first)."""
        p = self.policy

        def avail(item):
            return inv.get(item, 0) > 0 or shed.get(item, 0) > 0

        harvest = 100 if role == 0 else 95      # plant/animal harvest
        animal_harvest = 90 if role == 0 else 100
        crisis = role == 0 and hands_count == 0
        feed = 110 if crisis else (60 if role == 0 else 90)
        care = 50 if role == 0 else 80
        collect = 105 if crisis else (40 if role == 0 else 70)
        plant = 100 if role == 0 else 58
        water = 100 if crisis else (98 if role == 0 else 60)
        fertilize = 85 if role == 0 else 40
        dig = 85 if role == 0 else 55

        if isinstance(t, dict):
            if "animal" in t:
                if t.get("yield_units", 0) > 0:
                    return animal_harvest
                if not t.get("fed_today") and avail("WHEAT"):
                    return feed
                if not t.get("cared_today"):
                    return care
                if t.get("fertilizer_available"):
                    return collect
            elif t.get("kind") == "PLANT":
                crop = t["crop"]
                age = day - t["planted_day"]
                if (t.get("yield_units", 0) > 0
                        and (ONGOING[crop] or age >= FIRST_YIELD[crop])):
                    return harvest
                if p["apply_fert"] and ONGOING[crop] and age >= FIRST_YIELD[crop] \
                        and t.get("fertilized_until_day", -1) < day and avail("FERTILIZER"):
                    return fertilize
                if not t.get("watered_today"):
                    return water
            elif t.get("kind") == "PASTURE" and "animal" not in t:
                if any(avail(a) for a in ("COW", "SHEEP")):
                    return 30
            elif t.get("kind") == "COOP" and "animal" not in t:
                if avail("GOOSE"):
                    return 30
            elif t.get("kind") == "WEED" and p["dig_weeds"]:
                return dig
        elif t is None:
            if pos not in self._blocked_plant_tiles():
                for crop in ("MELON", "STRAWBERRY", "CARROT", "TOMATO", "WHEAT"):
                    if seeds.get(crop, 0) > 0:
                        return plant
        return None


def make_leader_balanced():
    return ScriptedAgent(LEADER_BALANCED)


def make_wheat_machine():
    return ScriptedAgent(WHEAT_MACHINE)


def make_wool_industrial():
    return ScriptedAgent(WOOL_INDUSTRIAL)


OPPONENT_MAP = {
    "leader": make_leader_balanced,
    "leader1": make_leader_balanced,
    "leader_balanced": make_leader_balanced,
    "wheat": make_wheat_machine,
    "wheat_machine": make_wheat_machine,
    "wool": make_wool_industrial,
    "wool_industrial": make_wool_industrial,
}

