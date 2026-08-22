"""Hourly action encoder: DayPlan + FarmState -> env action dict.

The encoder converts the day-level KAWASHIGI decisions into the per-hour
action stream the environment expects:

  {"farmer": [op, ...], "hands": [[op, ...], ...], "market": [[...], ...]}

Design notes (UNKNOWN-level details are simple choices that do not change
the decision-level behavior):

  * market orders need no board position, so they are queued by hour:
    h0 hires/buys, h12 melon dump, h16 animal-product sells, h20 crop sells;
  * units work through a priority job queue (feed/care/collect first, then
    water, harvest, plant, fertilize, dig), moving one step per hour;
  * harvested and collected goods are carried to the shed, from which the
    sell orders commit;
  * unit inventories are read from the observation every hour (the clone
    keeps no private memory).
"""

from ..config.schedule import (
    FEED_BUFFER_DAYS, FEED_BUFFER_FLAT, FERTILIZE_BUFFER,
    FERTILIZE_START_DAY, FINAL_DAY,
    SELL_HOUR_ANIMAL, SELL_HOUR_CROP, MELON_SELL_HOUR,
    USED_ANIMALS,
)

SHED_TILES = [(4, 4), (5, 4), (4, 5), (5, 5)]  # ENV: shed-access tiles (10x10 board)

MAX_ORDERS_PER_TURN = 10  # ENV: maxMarketOrdersPerTurn

WATER_PRIORITY = {"MELON": 0, "STRAWBERRY": 1, "WHEAT": 2, "CARROT": 3, "TOMATO": 4}


class Job:
    __slots__ = ("kind", "x", "y", "need", "arg")

    def __init__(self, kind, x, y, need=None, arg=None):
        self.kind = kind
        self.x = x
        self.y = y
        self.need = need  # item the unit must carry (WHEAT / FERTILIZER)
        self.arg = arg    # crop for PLANT, animal for PICKUP/PLACE


def _dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def nearest_shed(pos):
    return min(SHED_TILES, key=lambda t: _dist(pos, t))


class Encoder:
    def __init__(self, plan, state):
        self.plan = plan
        self.field_jobs = []   # hands' queue
        self.shed_jobs = []    # farmer's queue
        self.task = {}         # unit index -> active Job or None
        self.pending_market = []
        self._build(plan, state)

    # ------------------------------------------------------------------ build
    def _build(self, plan, state):
        # Feed / care / collect for every animal, every day (MEASURED).
        for x, y, tile in state.animals():
            self.field_jobs.append(Job("CARE", x, y))
            self.field_jobs.append(Job("FEED", x, y, need="WHEAT"))
            self.field_jobs.append(Job("COLLECT", x, y))

        # Water every unwatered plant (MEASURED discipline), melon first.
        plants = sorted(
            state.unwatered_plants(),
            key=lambda t: (WATER_PRIORITY.get(t[2]["crop"], 9), t[1], t[0]),
        )
        for x, y, _t in plants:
            self.field_jobs.append(Job("WATER", x, y))

        # Harvest every ready plant and animal. Wheat is only harvested once
        # its yield reaches 2+ units (MEASURED: no wheat harvest on days 2-5).
        for x, y, t in state.ready_harvest_plants():
            if t.get("crop") == "WHEAT" and t.get("yield_units", 0) < 2:
                continue
            self.field_jobs.append(Job("HARVEST", x, y))
        for x, y, _t in state.ready_harvest_animals():
            self.field_jobs.append(Job("HARVEST", x, y))

        # Plant the day's seeds on free tiles nearest the shed.
        self._plant_jobs(plan, state)

        # Fertilize strawberry (MEASURED start day; INFERRED target).
        straw = state.unfertilized_strawberries()
        for x, y in straw[: plan.fertilize]:
            self.field_jobs.append(Job("FERTILIZE", x, y, need="FERTILIZER"))

        # Dig weeds and dead plants (MEASURED: digging happens d17-28; the
        # leader never digs before day 17 or on the final day).
        if 17 <= state.day < FINAL_DAY:
            for x, y in state.weeds():
                self.field_jobs.append(Job("DIG", x, y))

        # Farmer jobs: pastures for the bought animals, then place them.
        self._animal_jobs(plan, state)

        # First-hour market orders: hires, land, buys.
        self.pending_market = self._buy_orders(plan)

    def _plant_jobs(self, plan, state):
        free = sorted(state.free_tiles(), key=lambda p: (_dist(p, (4, 4)), p[1], p[0]))
        # The leader also plants leftover seeds from previous days (MEASURED:
        # e.g. the day-11 strawberry surplus is planted over days 12-14).
        available = dict(state.seeds())
        for crop, qty in plan.seeds.items():
            available[crop] = available.get(crop, 0) + qty
        # Crop priority matches the leader's emphasis (melon/strawberry get
        # the prime tiles; wheat/carrot fill the rest).
        order = [c for c in ("MELON", "STRAWBERRY", "WHEAT", "CARROT") if available.get(c, 0)]
        for crop in order:
            qty = min(available.get(crop, 0), len(free))
            for i in range(qty):
                x, y = free[i]
                self.field_jobs.append(Job("PLANT", x, y, arg=crop))
            free = free[qty:]

    def _animal_jobs(self, plan, state):
        to_buy = sum(plan.animals.values())
        if not to_buy:
            return
        pastures = sum(
            1 for _x, _y, t in state.iter_tiles()
            if isinstance(t, dict) and t.get("kind") == "PASTURE"
        )
        free = sorted(state.free_tiles(), key=lambda p: _dist(p, (4, 4)))
        # Build missing pastures, then PICKUP + PLACE pairs per animal.
        need = to_buy - pastures
        i = 0
        for _ in range(need):
            x, y = free[i]
            self.shed_jobs.append(Job("BUILD_PASTURE", x, y))
            i += 1
        for animal, qty in plan.animals.items():
            for _ in range(qty):
                x, y = free[i]
                self.shed_jobs.append(Job("PICKUP_ANIMAL", SHED_TILES[0][0], SHED_TILES[0][1],
                                          arg=animal))
                self.shed_jobs.append(Job("PLACE_ANIMAL", x, y, arg=animal))
                self.shed_jobs.append(Job("DROP", SHED_TILES[0][0], SHED_TILES[0][1]))
                i += 1

    def _buy_orders(self, plan):
        orders = []
        orders += [["HIRE"]] * plan.hires
        if plan.land:
            orders.append(["BUY_LAND"])
        for item in USED_ANIMALS:
            if plan.animals.get(item):
                orders.append(["BUY_ANIMAL", item, plan.animals[item]])
        for crop, qty in plan.seeds.items():
            if qty:
                orders.append(["BUY_SEED", crop, qty])
        if plan.wheat_product:
            orders.append(["BUY_PRODUCT", "WHEAT", plan.wheat_product])
        return orders

    # ------------------------------------------------------------------ step
    def encode(self, state):
        hour = state.hour
        market = self._market(hour, state)
        farmer = self._unit_action(0, state)
        hands = [self._unit_action(i + 1, state) for i in range(len(state.hands()))]
        return {"farmer": farmer, "hands": hands, "market": market}

    def _market(self, hour, state):
        out = []
        # Morning buys/hires drain at any hour until exhausted (10 max/turn).
        if self.pending_market:
            out += self.pending_market[:MAX_ORDERS_PER_TURN]
            self.pending_market = self.pending_market[MAX_ORDERS_PER_TURN:]
        if hour == MELON_SELL_HOUR and "MELON" in self.plan.sell_items:
            q = max(0, state.stock("MELON"))
            if q:
                out.append(["SELL", "MELON", q])
        if hour == SELL_HOUR_ANIMAL:
            for item in ("MILK", "WOOL", "FERTILIZER"):
                if item in self.plan.sell_items:
                    q = self._sell_qty(item, state)
                    if q:
                        out.append(["SELL", item, q])
        if hour == SELL_HOUR_CROP:
            for item in ("WHEAT", "STRAWBERRY", "CARROT", "MELON"):
                if item in self.plan.sell_items:
                    q = self._sell_qty(item, state)
                    if q:
                        out.append(["SELL", item, q])
        return out[:MAX_ORDERS_PER_TURN]

    def _sell_qty(self, item, state):
        stock = state.stock(item)
        keep = 0
        if item == "WHEAT":
            if self.plan.wheat_sell_override is not None:
                return min(self.plan.wheat_sell_override, stock)
            if not self.plan.sell_everything:
                keep = int(state.herd_size() * FEED_BUFFER_DAYS)
        elif item == "FERTILIZER" and not self.plan.sell_everything \
                and state.day >= FERTILIZE_START_DAY:
            keep = FERTILIZE_BUFFER
        return max(0, stock - keep)

    # ------------------------------------------------------------------ units
    def _unit_action(self, idx, state):
        job = self.task.get(idx)
        if job is None:
            job = self._next_job(idx)
            if job is None:
                return ["PASS"]
            self.task[idx] = job
        pos = state.farmer_pos() if idx == 0 else tuple(state.hands()[idx - 1])

        if (job.x, job.y) == pos:
            return self._execute(idx, job, pos, state)
        return self._move_step(pos, (job.x, job.y))

    def _next_job(self, idx):
        queue = self.shed_jobs if idx == 0 else self.field_jobs
        return queue.pop(0) if queue else None

    def _move_step(self, pos, target):
        dx = target[0] - pos[0]
        if dx > 0:
            return ["EAST"]
        if dx < 0:
            return ["WEST"]
        dy = target[1] - pos[1]
        if dy > 0:
            return ["SOUTH"]
        if dy < 0:
            return ["NORTH"]
        return ["PASS"]

    def _execute(self, idx, job, pos, state):
        # Staged jobs: the unit must carry the required item first.
        if job.need:
            inv = self._unit_inv(idx, state)
            if inv.get(job.need, 0) <= 0:
                shed = nearest_shed(pos)
                if shed == pos:
                    return ["PICKUP", job.need, 1]
                return self._move_step(pos, shed)

        self.task[idx] = None
        if job.kind in ("HARVEST", "COLLECT"):
            # Carry the goods to the shed after collecting/harvesting.
            shed = nearest_shed((job.x, job.y))
            self.task[idx] = Job("DROP", shed[0], shed[1])

        return {
            "FEED": ["FEED"],
            "CARE": ["CARE"],
            "COLLECT": ["COLLECT_FERTILIZER"],
            "WATER": ["WATER"],
            "HARVEST": ["HARVEST"],
            "PLANT": ["PLANT", job.arg or "WHEAT"],
            "FERTILIZE": ["FERTILIZE"],
            "DIG": ["DIG"],
            "BUILD_PASTURE": ["BUILD_PASTURE"],
            "PICKUP_ANIMAL": ["PICKUP", job.arg, 1],
            "PLACE_ANIMAL": ["PLACE", job.arg],
            "DROP": ["DROP"],
        }[job.kind]

    def _unit_inv(self, idx, state):
        invs = state.inventories()
        return invs[idx] if 0 <= idx < len(invs) else {}
