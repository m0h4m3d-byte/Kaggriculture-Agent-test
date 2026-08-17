"""
coord/config.py - Coordination Layer engineering configuration.

This module holds:
  1. COORD_LAYER: the master toggle. False = the layer is NEVER built and the
     agent is byte-identical to the committed PHASE 5 baseline (parity guard).
  2. Engineering parameters (documented, replaceable, source = configuration):
     HORIZON_DAYS (projection horizon), TREND_WINDOW_DAYS (price direction
     window). SHED_BUDGET is the PHASE 5 EXIT_BUDGET generalization - it is a
     TRIGGER for the future allocation stages, never a decision rule; it is
     not bound to a commodity, day, or market path.
  3. The environment's production tables, copied verbatim from
     kaggle_environments/envs/kaggriculture/kaggriculture.py (CROPS / ANIMALS).
     These are GAME SPEC (configuration), not agent policy - the projection
     uses them to derive arrival schedules. src/constants.CROP_CONFIG does not
     carry intervals/animal schedules, so the env spec is the single source.
"""

# ============================================================
# Master toggle (parity gate)
# ============================================================
COORD_LAYER = False

# ============================================================
# Engineering parameters (replaceable; provenance documented)
# ============================================================
# Projection horizon in days. Chosen as the longest window over which the
# deterministic arrival schedules (crop maturity days, animal production
# intervals) stay reliable without modeling the cash path.
HORIZON_DAYS = 5
# Last trading day of the season (configuration): the standard episode is
# 720 steps at 24 turns/day, so day 29 is the final day; the market stops
# there and no price exists beyond it. The valuation caps its horizon at
# this day (days beyond it are not valued).
SEASON_END_DAY = 29
# Price-direction window in days (state.price_direction derives the sign of
# the price change over this window from the registry's measured history).
TREND_WINDOW_DAYS = 3
# PHASE 6 generalization of the PHASE 5 EXIT_BUDGET=75 / SHED_RESERVE_BUDGET=75
# engineering trigger (both chosen ONCE from the measured d12 h0 occupancy
# ~62-69 vs the 80 force-dump). The allocation stages use it only to decide
# WHEN to consider exits; WHAT to exit comes from the future value ranking.
SHED_BUDGET = 75

# ============================================================
# R2: the day's event slots, in execution order (event slots as DATA)
# ============================================================
# The projection applies a day's events per slot; the ordering below is the
# documented env timing model (verified on replays at the hour level):
#   H0_ACTION: the day's first check - the force-dump gate on the h0 shed
#              (pre-collection), plus any h0-committed sells
#   MID_DAY:   deposits that the SAME day's sells react to (fert collection)
#   EOD:       deposits landing at the NEXT h0 (harvests, animal products,
#              worker inventories)
DAY_SLOTS = ("H0_ACTION", "MID_DAY", "EOD")

# Deposit slot per item (an item absent here defaults to EOD). This is the
# measured timing of each flow, expressed as data - not a per-crop policy.
DEPOSIT_SLOT = {
    "FERTILIZER": "MID_DAY",
    "WHEAT": "EOD", "CARROT": "EOD", "TOMATO": "EOD",
    "STRAWBERRY": "EOD", "MELON": "EOD",
    "MILK": "EOD", "WOOL": "EOD", "EGG": "EOD",
}

# ============================================================
# Source classification vocabulary (every input carries one)
# ============================================================
SOURCE_MEASURED = "measured"            # read directly from the observation
SOURCE_DERIVED = "derived"              # computed from measured + configuration
SOURCE_CONFIG = "configuration"         # game spec / documented engineering choice

# ============================================================
# Environment production tables (verbatim from kaggriculture.py)
# ============================================================
# one-time crops: first_yield_day = first harvestable day; max_yield_day =
# last day of the watering-bonus window; yield grows +1 per watered day in
# [ceil(max_yield_day/2) .. max_yield_day] (or +2 while fertilized).
# ongoing crops: yield events on planted+first_yield_day+k*interval, capped
# at max_yield events; event = +1 unit, or +2 if watered the day before AND
# fertilized_until_day >= that day.
ENV_CROPS = {
    "WHEAT":      {"seed": 10, "first_yield_day": 2,  "max_yield_day": 4,  "interval": 0, "max_yield": 6, "ongoing": False},
    "CARROT":     {"seed": 20, "first_yield_day": 2,  "max_yield_day": 3,  "interval": 0, "max_yield": 4, "ongoing": False},
    "TOMATO":     {"seed": 50, "first_yield_day": 8,  "max_yield_day": 8,  "interval": 1, "max_yield": 4, "ongoing": True},
    "STRAWBERRY": {"seed": 100, "first_yield_day": 10, "max_yield_day": 10, "interval": 2, "max_yield": 4, "ongoing": True},
    "MELON":      {"seed": 80, "first_yield_day": 10, "max_yield_day": 12, "interval": 0, "max_yield": 6, "ongoing": False},
}
# Animals produce 1 (+care bonus) per event day (placed+first_yield_day +
# k*interval) while fed; max_held caps the tile's accumulated units.
ENV_ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP",    "first_yield_day": 4, "interval": 1, "max_held": 4, "product": "EGG"},
    "COW":   {"cost": 400, "structure": "PASTURE", "first_yield_day": 8, "interval": 2, "max_held": 6, "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "first_yield_day": 6, "interval": 3, "max_held": 6, "product": "WOOL"},
}
ENV_LAND_ORDER = ["NE", "SW", "SE"]
ENV_LAND_COSTS = [1000, 2000, 4000]
# Hire cost curve: fib(0)=1, fib(1)=1, fib(2)=2, fib(3)=3, fib(4)=5, ...
ENV_FIB = (1, 1, 2, 3, 5, 8, 13, 21)