"""Day-level decision planner: FarmState -> DayPlan.

This is the KAWASHIGI behavioral model. It reproduces the leader's
decisions as observed in the two LEADER DATA replays:

  * days 0-15 follow a fixed expansion script (MEASURED: both seats
    produced identical values for every decision on these days);
  * days 16-29 follow the INFERRED operating rules (daily feeding and
    care, watering, harvesting, fertilizing strawberry, digging dead
    plants, replanting wheat/carrot, selling the excess stock).

Every rule cites its provenance tag; see config/schedule.py.
"""

from ..config.schedule import (
    DAY0_HIRES, DAY0_ANIMALS, DAY0_SEEDS, DAY0_WHEAT_PRODUCT,
    DAY0_PLANTS, DAY0_SELL_WHEAT,
    HIRE_SCHEDULE, WORKER_TARGET, DAY29_HIRES,
    ANIMAL_SCHEDULE, DAY11_ANIMALS,
    LAND_SCHEDULE,
    SEED_SCHEDULE, WHEAT_SEED_SCHEDULE, CARROT_SEED_SCHEDULE,
    WHEAT_FIELD_TARGET,
    WHEAT_PRODUCT_SCHEDULE, FEED_BUFFER_DAYS, FEED_BUFFER_FLAT,
    WHEAT_BUY_BUFFER_DAYS, WHEAT_BUY_BUFFER_FLAT,
    MELON_DUMP_DAY, MELON_DUMP_DAY2,
    FERTILIZE_START_DAY, FERTILIZE_MAX_PER_DAY,
    FINAL_DAY,
)

# First day each product can possibly exist (ENV first_yield_day).
MILK_START_DAY = 8     # COW first_yield_day
WOOL_START_DAY = 6     # SHEEP first_yield_day
STRAWBERRY_SELL_DAY = 16  # INFERRED: first strawberry sells observed d16
# The leader's animal-product and wheat sells are not daily from the first
# possible yield day; observed first-sell days (MEASURED in both games):
MILK_FIRST_SELL_DAYS = {8, 11}   # d8 opening yield, then daily from d11
WHEAT_FIRST_SELL_DAYS = {5, 9, 10}  # d5 stock blowout, d9-10 harvest window
# Days with no fertilizer / wheat sells (UNKNOWN-level pauses).
NO_FERT_SELL_DAYS = {2, 11}
NO_WHEAT_SELL_DAYS = {11, 12}


class DayPlan:
    """One day's decisions: what to hire/buy/plant/sell/fertilize."""

    def __init__(self, day):
        self.day = day
        self.hires = 0
        self.land = None
        self.animals = {}       # item -> qty to BUY_ANIMAL
        self.seeds = {}         # crop -> qty to BUY_SEED
        self.wheat_product = 0  # BUY_PRODUCT WHEAT qty
        self.sell_items = []    # items to sell that day (qty decided at sell hour)
        self.wheat_sell_override = None  # fixed qty (day-0 opener)
        self.fertilize = 0      # strawberry tiles to FERTILIZE
        self.sell_everything = False  # day 29 final liquidation

    def __repr__(self):
        return (
            f"DayPlan(d{self.day} hires={self.hires} land={self.land} "
            f"animals={self.animals} seeds={self.seeds} "
            f"wheat={self.wheat_product} sells={self.sell_items} "
            f"fertilize={self.fertilize})"
        )


def plan_day(state):
    """Compute the KAWASHIGI decision plan for the current day."""
    d = state.day
    plan = DayPlan(d)

    # ---- workers (MEASURED schedule; INFERRED maintenance) ----
    if d == FINAL_DAY:
        plan.hires = DAY29_HIRES
    else:
        plan.hires = HIRE_SCHEDULE.get(d, WORKER_TARGET)

    # ---- land (MEASURED) ----
    if d in LAND_SCHEDULE:
        plan.land = LAND_SCHEDULE[d]

    # ---- animals (MEASURED days 0-9; day 11 mix INFERRED) ----
    if d in ANIMAL_SCHEDULE:
        plan.animals = dict(ANIMAL_SCHEDULE[d])
    elif d == 11:
        # INFERRED: buy the animal whose product currently prices higher.
        milk = state.price("MILK") or 0
        wool = state.price("WOOL") or 0
        plan.animals = {"COW": DAY11_ANIMALS} if milk >= wool else {"SHEEP": DAY11_ANIMALS}

    # ---- seeds (MEASURED schedule + INFERRED field/wheat rules) ----
    plan.seeds = dict(SEED_SCHEDULE.get(d, {}))
    # Wheat: late replanting follows the measured schedule (d16-27);
    # early days top the field up to its per-day target (small amounts).
    if d in WHEAT_SEED_SCHEDULE:
        plan.seeds["WHEAT"] = max(plan.seeds.get("WHEAT", 0),
                                  WHEAT_SEED_SCHEDULE[d])
    elif d not in (FINAL_DAY, 28):
        wheat_now = state.plants().get("WHEAT", 0) + state.seeds().get("WHEAT", 0)
        target = WHEAT_FIELD_TARGET.get(d, 0)
        plan.seeds["WHEAT"] = max(plan.seeds.get("WHEAT", 0),
                                  min(2, max(0, target - wheat_now)))
    # Carrot: measured late buys only.
    plan.seeds["CARROT"] = max(plan.seeds.get("CARROT", 0),
                               CARROT_SEED_SCHEDULE.get(d, 0))

    # ---- wheat product (feed): MEASURED schedule d0-15, buffer rule after ----
    if d <= 15:
        plan.wheat_product = WHEAT_PRODUCT_SCHEDULE.get(d, 0)
    elif d < FINAL_DAY:
        herd = state.herd_size()
        target = int(herd * WHEAT_BUY_BUFFER_DAYS + WHEAT_BUY_BUFFER_FLAT)
        plan.wheat_product = max(0, target - state.stock("WHEAT"))

    # ---- sells: only items that can actually exist today (INFERRED set) ----
    if d == 0:
        plan.wheat_sell_override = DAY0_SELL_WHEAT
    if d >= 1 and d not in NO_FERT_SELL_DAYS:
        plan.sell_items.append("FERTILIZER")
    if (d == 8 or d >= 11) and any(t["animal"] == "COW" and t.get("yield_units", 0) > 0
                                    for _x, _y, t in state.animals()):
        plan.sell_items.append("MILK")
    if d >= WOOL_START_DAY and any(t["animal"] == "SHEEP" and t.get("yield_units", 0) > 0
                                   for _x, _y, t in state.animals()):
        plan.sell_items.append("WOOL")
    if d >= STRAWBERRY_SELL_DAY and state.plants().get("STRAWBERRY", 0) > 0:
        plan.sell_items.append("STRAWBERRY")
    if d == FINAL_DAY or (d >= 25 and state.stock("CARROT") > 0):
        plan.sell_items.append("CARROT")
    herd = state.herd_size()
    wheat_ready = any(
        t.get("crop") == "WHEAT" and t.get("yield_units", 0) >= 2
        for _x, _y, t in state.ready_harvest_plants()
    )
    keep = int(herd * FEED_BUFFER_DAYS + FEED_BUFFER_FLAT)
    if d == 0 or d in WHEAT_FIRST_SELL_DAYS or (
        d >= 13 and d not in NO_WHEAT_SELL_DAYS
        and (wheat_ready or state.stock("WHEAT") > keep)
    ):
        plan.sell_items.append("WHEAT")
    if d in (MELON_DUMP_DAY, MELON_DUMP_DAY2):
        plan.sell_items.append("MELON")
    if d == FINAL_DAY:
        plan.sell_everything = True

    # ---- fertilize (MEASURED start day; INFERRED target) ----
    if FERTILIZE_START_DAY <= d < FINAL_DAY:
        plan.fertilize = min(FERTILIZE_MAX_PER_DAY,
                             len(state.unfertilized_strawberries()))

    return plan
