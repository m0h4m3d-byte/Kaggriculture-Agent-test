"""KAWASHIGI behavioral-clone: schedule and parameters.

Every parameter carries a provenance tag:

  MEASURED   extracted verbatim from the two KAWASHIGI replays
             (replays/LEADER DATA/0KAWASHIGI.json seat P0 and
             replays/LEADER DATA/1KAWASHIGI.json seat P1); both seats
             produced identical values on the tagged days.
  INFERRED   consistent with both replays but not uniquely determined
             by them; an assumption of the model.
  UNKNOWN    not determinable from the replays alone.
  ENV        game constants copied from the kaggriculture environment
             (kaggle_environments/envs/kaggriculture/kaggriculture.py).

The clone must never be updated from "OUR DATA" or from any source
other than the two LEADER DATA files listed above.
"""

# ---------------------------------------------------------------------------
# Day 0 opening (MEASURED: byte-identical in both leader seats)
# ---------------------------------------------------------------------------
DAY0_HIRES = 5
DAY0_ANIMALS = {"COW": 2, "SHEEP": 2}
DAY0_SEEDS = {"MELON": 12, "WHEAT": 7}
DAY0_WHEAT_PRODUCT = 9
DAY0_PLANTS = {"WHEAT": 7, "MELON": 12}
DAY0_SELL_WHEAT = 3

# ---------------------------------------------------------------------------
# Worker hiring (MEASURED days 0-9; maintenance thereafter INFERRED)
# ---------------------------------------------------------------------------
# Hands are cleared at every end-of-day, so the leader re-hires daily.
FINAL_DAY = 29             # ENV: the game ends after day 29
HIRE_SCHEDULE = {
    0: 5, 1: 0, 2: 4, 3: 5, 4: 5, 5: 4, 6: 4, 7: 8, 8: 11, 9: 12,
    14: 8,   # MEASURED (both games): the leader drops to 8 hires on day 14
}
WORKER_TARGET = 12          # INFERRED: maintained from day 9 onward
DAY29_HIRES = 8             # MEASURED: final-day hiring

# ---------------------------------------------------------------------------
# Animals (MEASURED days 0-9; day 11 mix INFERRED)
# ---------------------------------------------------------------------------
ANIMAL_SCHEDULE = {
    0: {"COW": 2, "SHEEP": 2},
    3: {"COW": 1},
    5: {"COW": 1},
    7: {"COW": 2, "SHEEP": 2},
    9: {"COW": 2},
}
DAY11_ANIMALS = 2           # MEASURED: two more animals on day 11
# INFERRED: prefer COW when MILK price >= WOOL price, else SHEEP.
# Game 1 (MILK 230 >= WOOL 151): 2 cows; game 0 (MILK 133 < WOOL 161): 2 sheep.
# (Day 8 shows no animal order in the replays: the day-7 animals are
#  placed on that day, which the extraction can confuse with a purchase.)

# ---------------------------------------------------------------------------
# Land (MEASURED: NE on day 6, SW on day 11, SE never unlocked)
# ---------------------------------------------------------------------------
LAND_SCHEDULE = {6: "NE", 11: "SW"}

# ---------------------------------------------------------------------------
# Seeds (MEASURED: identical in both seats on these days). Days 12-14 have
# no strawberry order: the leftover day-11 seeds cover those plantings.
# ---------------------------------------------------------------------------
SEED_SCHEDULE = {
    0: {"MELON": 12, "WHEAT": 7},
    4: {"WHEAT": 7},
    5: {"STRAWBERRY": 4},
    6: {"STRAWBERRY": 3, "CARROT": 8},
    7: {"STRAWBERRY": 1, "WHEAT": 4},
    8: {"STRAWBERRY": 11, "WHEAT": 5},
    9: {"WHEAT": 2},
    10: {"WHEAT": 1},
    11: {"STRAWBERRY": 23, "WHEAT": 11},
    12: {"WHEAT": 3},
    13: {},
    14: {"WHEAT": 1},
    15: {"WHEAT": 9},
}
# Late replanting of the dying strawberry field (MEASURED order quantities,
# game-0 values; game 1 shows the same plant pattern).
WHEAT_SEED_SCHEDULE = {
    16: 5, 17: 1, 18: 3, 19: 3, 20: 6, 21: 5, 22: 8, 23: 6, 24: 3,
    25: 16, 26: 7, 27: 11,
}
CARROT_SEED_SCHEDULE = {22: 1, 23: 2, 25: 3, 27: 1}
# Wheat field target per day (INFERRED from the wheat plant counts):
WHEAT_FIELD_TARGET = {
    0: 7, 1: 7, 2: 7, 3: 7, 4: 10, 5: 7, 6: 7, 7: 7, 8: 7, 9: 7, 10: 7,
    11: 19, 12: 19, 13: 19, 14: 19, 15: 19,
    16: 25, 17: 25, 18: 25, 19: 25, 20: 25, 21: 25,
    22: 33, 23: 33, 24: 33, 25: 33, 26: 33, 27: 33, 28: 0, 29: 0,
}

# ---------------------------------------------------------------------------
# Wheat product (feed) purchases (MEASURED order quantities d0-15;
# d16+ governed by the INFERRED buffer rule). The quantities are the
# BUY_PRODUCT orders only (seed orders are separate, see SEED_SCHEDULE).
# ---------------------------------------------------------------------------
WHEAT_PRODUCT_SCHEDULE = {
    0: 9, 1: 5, 2: 4, 3: 0, 4: 6, 5: 2, 6: 6, 7: 2, 8: 14, 9: 11,
    10: 42, 11: 16, 12: 9, 13: 8, 14: 8, 15: 8,
}
FEED_BUFFER_DAYS = 2.0      # INFERRED: end-of-day shed wheat stayed ~0-17
FEED_BUFFER_FLAT = 5        # INFERRED: flat margin added to the buffer
# Wheat product purchases from d16 follow a bigger forward buffer
# (INFERRED: buy = herd * 3.5 - current stock, observed range 6-101).
WHEAT_BUY_BUFFER_DAYS = 3.5
WHEAT_BUY_BUFFER_FLAT = 0

# ---------------------------------------------------------------------------
# Melon liquidation (MEASURED)
# ---------------------------------------------------------------------------
# The melon price peaks at ~270-271 on day 10 and collapses on day 11;
# the leader sells the full melon stock on day 10 and the remainder on
# day 11 in both games.
MELON_DUMP_DAY = 10
MELON_DUMP_DAY2 = 11

# ---------------------------------------------------------------------------
# Fertilizer discipline (INFERRED)
# ---------------------------------------------------------------------------
# Collect from every animal daily; fertilize strawberry plants; keep a
# buffer for the fertilize rounds; sell the excess.
FERTILIZE_START_DAY = 14            # MEASURED: first FERTILIZE on day 14
FERTILIZE_BUFFER = 5                # INFERRED (post-fertilize-start only)
FERTILIZE_MAX_PER_DAY = 20          # INFERRED cap (observed 1-17/day)

# ---------------------------------------------------------------------------
# Daily sells (INFERRED sell set; MEASURED that selling is daily)
# ---------------------------------------------------------------------------
SELL_HOUR_ANIMAL = 16       # MILK / WOOL / FERTILIZER orders (INFERRED hour)
SELL_HOUR_CROP = 20         # STRAWBERRY / CARROT / WHEAT orders (INFERRED hour)
MELON_SELL_HOUR = 12        # INFERRED hour for the day-10 melon dump

# ---------------------------------------------------------------------------
# Environment constants (ENV -- not measured; copied from the env)
# ---------------------------------------------------------------------------
CROPS = {
    "WHEAT":      {"seed": 10, "first_yield_day": 2, "max_yield_day": 4, "max_yield": 6, "ongoing": False},
    "CARROT":     {"seed": 20, "first_yield_day": 2, "max_yield_day": 3, "max_yield": 4, "ongoing": False},
    "TOMATO":     {"seed": 50, "first_yield_day": 8, "max_yield_day": 8, "max_yield": 4, "ongoing": True},
    "STRAWBERRY": {"seed": 100, "first_yield_day": 10, "max_yield_day": 10, "max_yield": 4, "ongoing": True},
    "MELON":      {"seed": 80, "first_yield_day": 10, "max_yield_day": 12, "max_yield": 6, "ongoing": False},
}
ANIMALS = {
    "COW":   {"cost": 400, "structure": "PASTURE", "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "product": "WOOL"},
}
# Animals the clone ever buys (GOOSE/TOMATO are never used by the leader).
USED_ANIMALS = ("COW", "SHEEP")
USED_CROPS = ("WHEAT", "MELON", "STRAWBERRY", "CARROT")
