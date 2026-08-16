"""
economy.py - Economic engine for the Kaggriculture agent.
Contains the market order logic ported verbatim from main.py (v11 monolith).

Parity guarantee: tests/test_market_parity.py replays the monolith agent and
asserts this engine produces IDENTICAL market orders at every step. Any
change to the numbers below must be reflected there or the test fails.
"""

from typing import Dict, List

# ============================================================
# Economy tunables (ported verbatim from src/main.py v11)
# ============================================================
PLAN = {"COW": 6, "SHEEP": 12, "GOOSE": 0, "MELON": 12, "STRAWBERRY": 45, "WHEAT": 140}
# Phase 14 (v15): COW 6 -> 8 tried and REVERTED (83 games: avg $68,220 ->
# $66,278, -1.9k). The 12-animal herd starved on feed: 36 wheat/day needed
# vs ~21-28 own + <=18 bought (buy cap 6), and the herd never even
# completed (peak 9.8 animals). The replay's 12 cows were fed by a wheat
# TRADING line (buy 911/sell 1271) we do not run. Milk expansion needs a
# wheat/feed foundation first; the 6-cow optimum stays.
# Phase 6.2 verdict: CARROT burst (days 0..5, PLAN 12) was benchmarked and
# REVERTED. The seed loop re-buys whenever seeds < target, and carrot's 3-day
# cycle made that recycle 3x faster than melon's - 92 plantings against a 12
# seed budget. The field locked into melon/carrot (land buys starved while
# money floated ~$0 until day 12), strawberry plantings fell 183 -> 102 and
# shed clogging blocked deposits (day-15 cash $7,340 -> $994). Avg collapsed
# $81,607 -> $70,053. Carrot flavor stays OUT: v11 wheat/melon/strawberry.
FEED_RESERVE = 4
FERT_RESERVE = 0
# E1 experiment (2026-08): COMPLETE DAILY FEEDING. Baseline keeps the small
# per-day feed buy cap (2-4) that starved the herd in the live replays
# (fed only 9-13 of 13-14 animals on many days). With FEED_FULL_NEED=True
# the agent buys up to the full daily feed need (animals_now + reserve),
# so every animal can be fed every day. EVERYTHING else is unchanged.
# NOTE (measured from local engine): on the LOCAL engine feeding only
# affects CARE bonuses + escape risk (fert collection is unconditional
# per animal); the live-server fert-accrual hypothesis cannot be
# validated locally - E1 measures the non-fert effects only.
# Phase 5 FDE (Feed Demand Engine) guards: with FEED_FULL_NEED=True the
# buy scales to the full daily need, but ONLY while (a) the shed keeps
# headroom below the 80 force-dump (E1: shed peaked 98.9 and the
# force-dumps crushed the milk/berry holds, net -$5,440) and (b) the
# expansion ramp keeps its cash (E1: day-15 cash collapsed to $1.3k and
# the herd under-completed). The guards live INSIDE the FEED_FULL_NEED
# branch, so the baseline path stays byte-identical (parity oracle).
FEED_FULL_NEED = False  # E1/FDE toggle
FEED_SHED_BUDGET = 70   # FDE: stop buying wheat when sellable shed usage would exceed this
FEED_CASH_FLOOR = 600   # FDE: keep this much cash after a feed buy
# Phase 5 verdict: strict just-in-time pastures (build ONLY for unplaced
# animals, buffer 0) were benchmarked and REVERTED: purchase-wave latency
# shrank the herd (wool 118 -> 69 units, day-15 cash $7,138 -> $438) and
# score fell $81,479 -> $74,982. The empirically best policy stays the
# Phase-4 one: build pens at ordered + PASTURE_BUFFER - purchases arrive in
# a continuous stream, so pens are ready just before animals, and the 2-tile
# buffer is the ONLY empty-pen waste (vs v11's unbounded empty pens).
PASTURE_BUFFER = 2
# NOTE: the Phase-2 hire law (workers = 2 + day//3) was tried and REVERTED:
# the game RESETS hired hands to zero every day, so v11's aggressive daily
# ramp (min(HIRE_TARGET, HIRE_RAMP + day)) is required - the slow law left
# the farm with ~37% fewer worker-days and crashed the score to $25.5k
# (vs v11's $71k). Worker specialization (planner) stays; hiring is v11.
HIRE_TARGET = 12  # v11 baseline
HIRE_RAMP = 3
# Phase 6/6.1/6.3 verdicts (all benchmarked, ALL REVERTED to v11's 12):
#   - flat 14        : cost doubled, avg $74,000
#   - surge 14 18-22 : cost +$3.1k, avg $78,808
#   - surge 13 18-22 : avg $80,244 then $79,360 (2 runs) vs baseline
#                      $81,607/$81,479 - a consistent -$1.5k made the hand
#                      unprofitable even at ~$720. PEAK PLANTS rose
#                      59.7 -> 60.7 in both, i.e. hiring is NOT the binding
#                      constraint; labor surpluses cost more than they add.
# The hire lever is CLOSED. Any future capacity gain must come from
# allocation (sell timing / order mix), not more hands.
RESERVE = 15

# ============================================================
# Phase 6.5 verdict: hold-wheat / later-strawberry REVERTED
# ============================================================
# Probe showed wheat $25->$49 and strawberry $120->$307 rising all season,
# but the 83-game run collapsed: avg $70,824 vs $81,607. Deferring ALL
# wheat sales until price >= 42 starved the mid-game cashflow (day-15 cash
# $3,051 vs $7,340) - the expansion ramp (strawberry seeds $100, land,
# animals) stalled: strawberry plantings 183 -> 121, peak animals 13.1 ->
# 11.1, feed purchases 295 vs ~80. Lesson: sell-timing must NEVER gate the
# early cash flow; only the SURPLUS after expenses can be held. Any retry
# needs a day>=12-ish floor so expansion capital keeps flowing.
# Market prices RISE as the season drains the shared market inventory
# (strawberry 128->256 over a game), so holding premium products until
# SELL_HOLD_DAY captures +30-40% vs v11's sell-on-sight. Melon prices FALL
# after ~day 15 (256->176), so melon keeps v11's early sell. The shed holds
# at most SHED_CAPACITY items - overflow at end-of-day is DISCARDED - so
# once sellable inventory reaches SHED_DUMP_AT (80%), everything is
# force-sold regardless of price or hold windows.
#
# Phase 7 (dominant-player replay, 2026-08): the ladder #1 seat's actual
# price events REFUTE the "milk/wool rise" half of the Phase-3 claim -
# milk 169->1 and wool 206->1 (glut collapse after ~day 15), while egg
# rises monotonically 50->59. The winner sells milk from day 8 ($158-199)
# and wool from day 6 ($183-217); we held both to day 16 and sold into the
# collapse. Gates updated: MILK 8, WOOL 6, EGG stays 16 (rising).
#
# Phase 8 (surplus-only wheat bank, 2026-08) tried and REVERTED: banking
# wheat from day 12 until price >= 42 (winner-replay trick, 807u @ $44-51)
# lost consistently - avg $79,949 / $81,470 (both below v13's $84,837, r2
# even under v12's $81,607). The banked wheat fills the 100-cap shed
# (d15 usage 52/100 vs 37): it collides with our standing stock (strawberry
# hold to 20, egg to 16, fert) and forces sub-peak force-dumps, throttling
# strawberry plantings 136 -> 101-110. The winner could bank because their
# shed was otherwise empty (everything else sold from d6-8). Lever CLOSED
# until shed capacity stops being the binding constraint.
#
# V14 BASELINE (2026-08): Phase 9 (pyramidal pens, constants.PASTURE_POS)
# adopted - NINE 83-game runs: $86,266 / $84,703 / $84,156 / $84,291 /
# $87,948 / $87,857 / $82,519 / $83,717 / $85,454 (9-run combined $85,212,
# 100% wins x9, median avg $86,941). Confirmed structural gains vs v13:
# wool +37%, milk +4%, strawberry plantings +9-36%, day-15 cash +$2.2k,
# travel -8%. BUT the last 3-set averaged $83,897 (< $85k bar; 2 of 3 runs
# below) - the score delta vs v13 is WITHIN run noise (~$1.6k combined) and
# the tail stays heavier (worst $39.1k-57.4k vs v13's $59.2k).
# CAVEAT: v13 (identical sell gates) rose to 828.7 on the real Kaggle
# leaderboard vs v12's 664.5 - but the starter benchmark does NOT predict
# real opponents. Reference: 9-run combined >= $85,212 + 100% wins.
# Phase 10 (2026-08): adaptive milk hold. Per-day price traces across 24
# games show milk is IDENTICAL through d8 (169->186) in every seed, so
# herd/buy-side adaptation is impossible (cows finish by d4, sheep by d10).
# From d12 the paths diverge: bear games collapse to 22-116 by d20-29
# (holding = disaster), bull games keep RISING 195->250-356 (selling from
# d8 leaves +30-60% on the table - corr(score, milk end price) = +0.79 is
# the single biggest tail driver). Detect at d12: price >= MILK_BULL_D12
# (180) -> hold milk to MILK_BULL_HOLD_DAY (20), dumping at 235-268; else
# keep the d8 gate. Bears are never held. Wool's d12 price does NOT
# separate bull/bear (195 in both) and wool crashes late in ~3/16 games -
# holding wool adds variance without mean: unchanged.
#
# V15 BASELINE (2026-08): Phase 10 adopted - three 83-game runs $83,750 /
# $87,074 / $85,726 (combined $85,517, 100% wins x3, median avg $86,504).
# Volatility is the headline: std $11,755 vs v14's $15,676 (-25%), p5
# $66,611 vs $49,961 (+$16.6k), worst $36.7-52.6k vs $39.1-57.4k (highest
# floor ever at $52,553). Milk corr fell 0.79 -> 0.64 (bull upside now
# captured: sold at 235-268 instead of 195-226). Known cost: day-15 cash
# -$3.5k ($7.9-8.1k) and shed usage +16-19pts (46-49/100 at d15) while
# milk is held; force-dump in bulls is benign (dumps at high prices).
# WOOL corr rose 0.37 -> 0.47: wool is now the largest unhedged driver.
# Reference for future phases: combined-3-run avg >= $85,517 + 100% wins.
# Phase 11 (2026-08): late-game milk bail. Kaggle ladder replays (10 games,
# 6W/4L) show a SECOND crash mode the d12 check cannot see: milk stays bull
# through d15 (181-196) then slides to 112-40 by d20 and 1-22 by d29
# (93000233, 93001169 - both losses; Phase 10's hold-to-20 sold at 112 vs
# ~150 available at d17 when the -22% drop from d12 was already visible).
# Rule: in bull games, if milk falls >=15% below its d12 value on days
# 16-19, dump the whole herd output immediately. Never fires in true bulls
# (milk rises monotonically 250-356 there, verified across 24 local games
# and 6 Kaggle bull wins), so the v15 baseline is untouched in expectation.
# Strawberry/melon are already sold daily (price gates always true), so
# the late strawberry crash (120->1-24 at d25-29) is unavoidable market
# luck for everyone; winners there just held fewer late strawberry seeds
# (26 vs our 40) - Phase 12 candidate: stop strawberry expansion after d16.
#
# V16 BASELINE (2026-08): Phase 11 adopted - four 83-game runs $84,168 /
# $85,025 / $83,992 / $82,442 (combined $83,907, 100% wins x4, worst floor
# $44.8-56.1k - the highest floor ever seen at $56,109). Honest caveat:
# the bail fired ZERO times in 30 instrumented live games - locally v16 is
# behaviorally identical to v15, so the benchmark means differ only by
# sampling noise (run-mean SE ~+/-1.7k; v15's $85,517 reference was itself
# a lucky 3-run sample - its own r1 was $83,750; pooled mean of all 7 runs
# ~$84.5k). The bail exists purely for the real-ladder late-crash profile
# (93000233/93001169-class games: +5-8k, flipping losses to wins), which
# the starter benchmark cannot generate. Reference for future phases:
# combined-3-run avg >= $85,517 + 100% wins (unchanged from v15).
#
# Phase 12 (2026-08): fertilizer price floor removed. Leader replay
# (leader-1 vs leader-2, $99,105 vs $89,434 - a mid-bull game: milk
# 160->183, wool crashed 200->11, strawberry crashed 120->1-57) decoded
# the ladder blueprint: leader-1's biggest revenue line is FERTILIZER -
# ~1970 units at ~$50 avg, sold DAILY with zero price floor and a shed
# that never holds fert; he also sells melon at the d10 peak (66 units),
# trades wheat (722 sold), sells strawberry from d17-19, buys only 2
# lands (Q3) and hires ~277. Leader-2 runs a wheat machine instead (buy
# 911 / sell 1271) and APPLIES fert to crops (5-16/day) instead of
# selling. Our >=40 fert floor was the real-ladder bug: in crash games
# fert falls to 4-27, stock never sells, shed clogs and the cascade
# force-dumps held milk/strawberry/wheat at cratered prices (the
# catastrophic losses). Locally fert stays >=40 (avg_min 47.5), so the
# starter benchmark is behavior-neutral (shed keeps its 2-unit reserve).
# NOTE: leader-1's ~65 fert/day vs our ~10-15/day at identical collect
# rates (10.2 vs 9.2 COLLF/day) is NOT explained by the data (fert piles
# spawn off-tiles); likely map-luck - not replicated blind.
#
# V17 (2026-08): Phase 12 adopted - reference for future phases:
# combined-3-run avg >= $85,517 + 100% wins.
#
# Phase 13 (2026-08): berry-first opening + fertilizer engine (leader
# replay 93002124, $89,353 - the best game in our 10-replay set):
#   * strawberry seeds from day 0 (start 3 -> 0), strawberry FIRST in the
#     seed budget; melon d0 cap 12 -> 8, wheat d0 cap 8 -> 6 (the d0 money
#     cannot fit all four); animals buy BEFORE seeds with d0 pairs 1+1
#     (not 2+2) so the herd still starts on day 0 (milk from d8).
#   * FERTILIZER BUYS on days 10-24 while price <= 92, stocking the shed
#     toward berry_count//4 (cap 12/day, cap 8). The engine's fertilizer
#     bonus is +2 vs +1 yield per production day, and one application on
#     day ~9-10 covers the day-10 AND day-12 production events of an
#     ongoing strawberry tile: ~+2 berries (~$420-512) per fert bought at
#     67-92 = ROI 5-7x (the replay buys 44 fert for exactly this).
#   * fert sell reserve raised from 2 to 2 + berry_count//4 (cap 20) so
#     bought fert is applied, not re-sold into a falling price.
#   * strawberry selling: Phase 14 (v15) made the d13 hold LIVE (see the
#     SELL_HOLD_DAY note) - Phase 13 kept the daily sell it inherited.
# Phase 14 (v15, 2026-08): berry sell timing. The replay's winning line
# (93002124) held the first production events (d10+d12) and started
# selling from d13 at ~190-220 instead of dumping the d11 batch at ~173
# (the price >= 30 gate below was always true, making the old STRAWBERRY
# hold day dead code). SELL_HOLD_DAY["STRAWBERRY"] is now the LIVE gate:
# hold through d12, then sell continuously from d13. The < 110 floor is a
# pure safety net (never binds locally - strawberry min stays ~120) for a
# hypothetical early crater.
SHED_CAPACITY = 100
SHED_DUMP_AT = 80
SELLABLE = ("MILK", "WOOL", "EGG", "FERTILIZER", "MELON",
            "STRAWBERRY", "WHEAT", "CARROT", "TOMATO")
SELL_HOLD_DAY = {"MILK": 8, "WOOL": 6, "EGG": 16, "STRAWBERRY": 13}
MILK_BULL_D12 = 180
MILK_BULL_HOLD_DAY = 20
MILK_BAIL_FROM_DAY = 16
MILK_BAIL_FACTOR = 0.85
# Phase 13 fertilizer engine constants. The buy window opens on day 10
# (one day before the first strawberry yield event) and closes on day 24;
# fert is bought while it stays near/under its base price of 100 - the
# replay's winning line bought 44 units at 67-92, and a slow-falling
# price ladder (d10=97 in one game) would otherwise starve the gate
# entirely. One fert = +2 strawberries across two production events
# (~$400-500 at day-12+ prices) for ~100 -> ROI 4-5x even at the top of
# the gate.
FERT_BUY_FROM_DAY = 10
FERT_BUY_TO_DAY = 24
FERT_BUY_MAX_PRICE = 99
FERT_BUY_CAP = 8

# ---- Shed Reservation Awareness (SRA) - Experiment 1 (PHASE 5.2) ----
# Single-variable test: does making the BUY decisions aware of the shed's
# projected near-term occupancy reduce the cross-resource damage seen in
# E1/FDE/H2? OFF = byte-identical baseline; ON gates only the two
# shed-consuming BUY decisions (feed wheat, fertilizer stock) before they
# push the projected sellable occupancy past a fixed reservation budget.
# The projection is deliberately crude (no valuation/forecasting):
#   projected = current sellable occupancy
#             + this decision's units
#             + ready plants that will ACCUMULATE in the shed (melon;
#               strawberry only while its sell gate is still closed)
#             - units already committed to sell today
# WHEAT plants are excluded: harvested wheat is consumed by feed or sold
# the same day (>= 30 gate), so it flows through the shed, it does not
# accumulate. The feed buy's q is counted at full value (it sits in the
# shed until fed) - conservative for the feed, as the formula requires.
# SHED_RESERVE_BUDGET = 75 sits between the baseline's measured d12
# morning occupancy (63-69) and the 80 force-dump trigger; chosen ONCE,
# no tuning loop.
SHED_RESERVATION = False
SHED_RESERVE_BUDGET = 75

# ---- Anticipatory Exit (PHASE 5.3) - Discriminating Experiment ----
# Interpretation A (decision-side coordination): the shed's danger is a
# morning (h0) occupancy built overnight by HOLD decisions (strawberry
# held to its SELL_HOLD_DAY gate, milk held in bull games) plus the
# overnight balance of sold-daily items (melon/wheat/fert). The missing
# capability is a DECISION that acts on the awareness: sell the held
# strawberry EARLY (pre-emptive, at h0 of the day before) when the
# morning occupancy is projected to breach the budget - freeing shed
# room for the higher-value milk/melon instead of letting the force-dump
# choose the sacrifices. OFF = byte-identical baseline; ON adds ONE rule:
#   projected = current sellable occupancy + measured overnight growth
# if projected > EXIT_BUDGET, sell the held strawberry up to the excess.
# The growth rate is the engine's OWN measured h0-to-h0 net sellable
# change (clamped >= 0) - a measurement from history, no forecasting and
# no valuation. No buy-side / force-dump / gate / planner changes.
# EXIT_BUDGET = 75: same budget as SRA, between the avg d12 morning
# occupancy (~62) and the 80 force-dump trigger; chosen ONCE, no tuning.
# Cost check (measured, 20 baseline games): strawberry price RISES
# 167->193 through d12 then STALLS at d13 (avg 190, min drops to 108),
# so exiting on d12 costs ~0 (d12 price >= d13 average).
ANTICIPATORY_EXIT = False
EXIT_BUDGET = 75

ANIMALS = {
    "COW": {"cost": 400, "struct": "PASTURE", "product": "MILK"},
    "SHEEP": {"cost": 500, "struct": "PASTURE", "product": "WOOL"},
    "GOOSE": {"cost": 300, "struct": "COOP", "product": "EGG"},
}

# Seed cost per crop (matches src/constants.CROP_CONFIG[..]["seed_cost"]).
SEED_COST = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50, "STRAWBERRY": 100, "MELON": 80}

# Base (reference) sale price per product.
BASE = {"WHEAT": 25, "CARROT": 35, "TOMATO": 60, "STRAWBERRY": 120, "MELON": 250,
        "EGG": 50, "MILK": 160, "WOOL": 200, "FERTILIZER": 100}

LAND_COSTS = [1000, 2000, 4000]
LAND_DAYS = [6, 9, 12]


def _fib(n: int) -> int:
    """Fibonacci with _fib(0)=1, _fib(1)=1, _fib(2)=2..."""
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


class MarketEngine:
    """
    Builds the market orders (sell / hire / land / feed / seeds / animals).

    Ported verbatim from Agent._market_orders + Agent._sell in src/main.py (v11).
    Accepts the same raw observation slices the monolith passes around,
    so the port is a line-for-line move with no number changes.

    State kept here mirrors the monolith's Agent attributes:
        ordered_today: per-day BUY dedupe (reset on day change / new game)
        sold_today:    per-day SELL dedupe (reset on day change / new game)
        animals_ordered: cumulative animal purchases (reset only per game)
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = -1
        self.ordered_today = {}
        self.sold_today = {}
        self.animals_ordered = {"COW": 0, "SHEEP": 0, "GOOSE": 0}
        self.milk_bull = None
        self.milk_d12_price = None
        self.bail_fires = 0
        self.reservation_blocks = 0
        self.rate_day = -1
        self.prev_h0_sellable = None
        self.accum_rate = 0
        self.anticipatory_exits = 0

    def _on_day(self, day: int):
        """Roll over day-trackers; a fresh game looks like a day reset."""
        if day == self.day:
            return
        if day == 0 or day < self.day:
            self.reset()
            self.day = 0
        else:
            self.day = day
            self.ordered_today = {}
            self.sold_today = {}

    @staticmethod
    def _animal_counts(me):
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
    def _unplaced_animal(invs, shed, animal):
        total = shed.get(animal, 0)
        for inv in invs:
            total += inv.get(animal, 0)
        return total

    def _shed_projection(self, day, me, shed, sell_qty):
        """Approximate the shed's sellable occupancy at the next sell point
        (tomorrow morning): current occupancy + this decision's units +
        units of ready plants that will ACCUMULATE in the shed (not sold
        the same day) - units already committed to sell today."""
        proj = sum(shed.get(p, 0) for p in SELLABLE) + sell_qty
        for row in me["tiles"]:
            for t in row:
                if not (isinstance(t, dict) and t.get("kind") == "PLANT"):
                    continue
                y = t.get("yield_units", 0)
                if y <= 0:
                    continue
                crop = t["crop"]
                if crop == "WHEAT":
                    continue
                if crop == "STRAWBERRY" and day >= SELL_HOLD_DAY["STRAWBERRY"]:
                    continue
                proj += y
        proj -= sum(self.sold_today.values())
        return proj

    def _reserve_qty(self, day, me, shed, q):
        """Cap q so the projected shed stays within the reservation budget.
        Records every reduction in reservation_blocks (per-game counter)."""
        if not SHED_RESERVATION or q <= 0:
            return q
        proj = self._shed_projection(day, me, shed, q)
        room = SHED_RESERVE_BUDGET - (proj - q)
        if room >= q:
            return q
        capped = max(0, min(q, room))
        if capped < q:
            self.reservation_blocks += 1
        return capped

    def _measure_rate(self, day, shed):
        """Once per day (h0): record the overnight net sellable growth."""
        if not ANTICIPATORY_EXIT:
            return
        if day == self.rate_day:
            return
        self.rate_day = day
        cur = sum(shed.get(p, 0) for p in SELLABLE)
        if self.prev_h0_sellable is not None:
            self.accum_rate = max(0, cur - self.prev_h0_sellable)
        self.prev_h0_sellable = cur

    def _anticipatory_exit_qty(self, day, shed, strawberry, force_dump):
        """Pre-emptive strawberry sell qty, or 0. Only while the strawberry
        is being HELD (not force-dumped, before its sell gate) and the
        projected morning occupancy breaches the exit budget."""
        if not ANTICIPATORY_EXIT:
            return 0
        if self.accum_rate <= 0 or strawberry <= 0:
            return 0
        if force_dump or day >= SELL_HOLD_DAY["STRAWBERRY"]:
            return 0
        projected = sum(shed.get(p, 0) for p in SELLABLE) + self.accum_rate
        excess = projected - EXIT_BUDGET
        if excess <= 0:
            return 0
        q = min(strawberry, excess)
        if q > 0:
            self.anticipatory_exits += 1
        return q

    def build_orders(self, day: int, hour: int, me, shed, seeds, prices, money, invs) -> List[list]:
        """Return the market orders list. Mirrors Agent._market_orders exactly."""
        self._on_day(day)
        self._measure_rate(day, shed)
        orders = []
        pending = 0
        animals_now, cows, sheep, geese = self._animal_counts(me)
        berry_plants = sum(1 for row in me["tiles"] for t in row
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

        self._sell(orders, shed, prices, day, animals_now, berry_plants)

        if day < 30:
            hired = me.get("hires_today", 0)
            target = min(HIRE_TARGET, HIRE_RAMP + day)  # v11: hands reset daily
            if hired < target:
                # Pace hiring across the day (a few per turn) so the 10-order
                # market cap is not exhausted on the first hour.
                step = min(2, 10 - len(orders), 24 - hour)
                planned = 0
                while hired + planned < target and planned < step:
                    cost = _fib(hired + planned)
                    if money - pending - cost < 5:
                        break
                    orders.append(["HIRE"])
                    pending += cost
                    planned += 1

        # Land is the highest-ROI investment; finance it before feed/seeds.
        unlocked = len(me.get("unlocked_quadrants", []))
        if 0 < unlocked < len(LAND_COSTS) + 1 and day >= LAND_DAYS[unlocked - 1]:
            buy("land", 1, LAND_COSTS[unlocked - 1], ["BUY_LAND"])

        wheat_price = prices.get("WHEAT", 25)
        need_reserve = 4 if wheat_price <= 35 else 0
        feed_need = animals_now + need_reserve
        if shed.get("WHEAT", 0) < feed_need and wheat_price <= 70:
            q = min(feed_need - shed.get("WHEAT", 0), 6)
            if q > 0 and q * wheat_price <= money - pending:
                if FEED_FULL_NEED:
                    feed_cap = min(12, feed_need)
                    # FDE guards (E1 lessons): the full-feed buy must not
                    # crowd the shed toward the 80 force-dump (which crushes
                    # the milk/berry holds) nor starve the expansion ramp.
                    if sum(shed.get(p, 0) for p in SELLABLE) \
                            + self.ordered_today.get("feed", 0) + q > FEED_SHED_BUDGET:
                        q = 0
                    if q > 0 and money - pending - q * wheat_price < FEED_CASH_FLOOR:
                        q = 0
                else:
                    feed_cap = 4 if animals_now <= 2 else 2 if animals_now < 8 else 3
                if q > 0:
                    q = self._reserve_qty(day, me, shed, q)
                if q > 0:
                    buy("feed", feed_cap, q * wheat_price, ["BUY_PRODUCT", "WHEAT", q], floor=0)

        # Phase 13: animals buy BEFORE seeds so the day-0 herd survives the
        # berry-first seed budget (see module docstring).
        if day <= 24:
            day0_n = {"SHEEP": 1, "COW": 1}
            for animal, target in (("SHEEP", PLAN["SHEEP"]), ("COW", PLAN["COW"])):
                have = (cows if animal == "COW" else sheep if animal == "SHEEP" else geese) \
                    + self._unplaced_animal(invs, shed, animal)
                missing = target - have
                if missing <= 0:
                    continue
                n = min(missing, day0_n.get(animal, 1) if day == 0 else 1)
                if self._unplaced_animal(invs, shed, animal) >= 10:
                    n = 0
                cost = ANIMALS[animal]["cost"]
                if n > 0 and buy("animal_" + animal, n, n * cost, ["BUY_ANIMAL", animal, n], units=n, floor=0):
                    self.animals_ordered[animal] = self.animals_ordered.get(animal, 0) + n

        # Phase 13: berry-first seed plan - strawberry from day 0 and first
        # in the budget; melon/wheat trim their day-0 cap to make room.
        seed_plan = {"STRAWBERRY": (PLAN["STRAWBERRY"], 22, 10, 0),
                     "MELON": (PLAN["MELON"], 13, 8 if day == 0 else 6, 0),
                     "WHEAT": (PLAN["WHEAT"], 28, 6 if day == 0 else 8, 0)}
        for crop, (target, last_day, cap, start_day) in seed_plan.items():
            if day > last_day or day < start_day:
                continue
            have = seeds.get(crop, 0)
            if have < target:
                q = min(target - have, cap)
                if q > 0:
                    buy("seed_" + crop, cap, q * SEED_COST[crop], ["BUY_SEED", crop, q], units=q, floor=0)

        # Phase 13: fertilizer engine - stock the shed toward the berry
        # field's demand while fert stays cheap (price falls 100 -> ~56 over
        # the season; the replay buys at 67-92 on days 10-24).
        if FERT_BUY_FROM_DAY <= day <= FERT_BUY_TO_DAY and berry_plants > 0:
            fert_price = prices.get("FERTILIZER", 100)
            # Shed-only stock: units already carried by hands are committed
            # to the field and never come back; counting them kept the gate
            # permanently closed (0 buys across an 83-game run) because
            # animal collection (2-4/day) masked the shed's true level.
            fert_stock = shed.get("FERTILIZER", 0)
            fert_target = min(40, max(4, berry_plants))
            if fert_price <= FERT_BUY_MAX_PRICE and fert_stock < fert_target:
                q = min(FERT_BUY_CAP, fert_target - fert_stock)
                q = self._reserve_qty(day, me, shed, q)
                if q > 0:
                    buy("fert", FERT_BUY_CAP, q * fert_price, ["BUY_PRODUCT", "FERTILIZER", q], units=q, floor=0)

        return orders

    def _sell(self, orders, shed, prices, day, animals_now, berry_plants=0):
        sold = self.sold_today

        def sell_capped(item, amount, cap):
            amount = min(amount, cap - sold.get(item, 0))
            if amount > 0 and len(orders) < 10:
                sold[item] = sold.get(item, 0) + amount
                orders.append(["SELL", item, amount])

        # Phase 3: overflow guard - sellable inventory at 80% of shed
        # capacity means end-of-day overflow discards are imminent; force
        # everything out (capacity trumps hold windows and feed reserves).
        force_dump = sum(shed.get(p, 0) for p in SELLABLE) >= SHED_DUMP_AT

        # Phase 10: adaptive milk hold - classify the market once on d12
        # (prices are constant per day, so the hour-0 snapshot is exact).
        if day == 12 and self.milk_bull is None:
            self.milk_bull = prices.get("MILK", 160) >= MILK_BULL_D12
            self.milk_d12_price = prices.get("MILK", 160)
        milk_gate = MILK_BULL_HOLD_DAY if self.milk_bull else SELL_HOLD_DAY["MILK"]
        # Phase 11: late-game bail - bulls that start sliding at d16+ (the
        # d12 check cannot see a d21-29 collapse) dump at the visible
        # -15% level instead of riding the hold to crash prices.
        if (self.milk_bull and self.milk_d12_price
                and MILK_BAIL_FROM_DAY <= day < MILK_BULL_HOLD_DAY
                and prices.get("MILK", 160) < MILK_BAIL_FACTOR * self.milk_d12_price):
            milk_gate = day
            self.bail_fires += 1
        for p, gate in (("MILK", milk_gate), ("WOOL", SELL_HOLD_DAY["WOOL"]),
                        ("EGG", SELL_HOLD_DAY["EGG"])):
            if shed.get(p, 0) > 0 and (force_dump or day >= gate):
                sell_capped(p, shed[p], 80)

        fert = shed.get("FERTILIZER", 0)
        # Phase 12: no fertilizer price floor. Phase 13: keep a working
        # stock for the berry fertilizer engine - bought fert must be
        # applied (see module docstring), not re-sold into the falling
        # price; the reserve scales with the strawberry field.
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

        # PHASE 5.3 Anticipatory Exit: pre-emptive strawberry sell when the
        # projected morning occupancy (current + measured overnight growth)
        # breaches the exit budget - before the force-dump picks the
        # sacrifices. Fires only while the strawberry is being held.
        eq = self._anticipatory_exit_qty(day, shed, strawberry, force_dump)
        if eq > 0:
            sell_capped("STRAWBERRY", eq, 80)

        wheat = shed.get("WHEAT", 0)
        sell_wheat_min = 0 if force_dump else animals_now + FEED_RESERVE
        # Phase 14 (v15): wheat timing gate >= 30 (was >= 25 - always true,
        # dead code). Wheat starts at 25 and climbs to ~50 (avg 38, above
        # base ~100% of turns): holding only the sub-30 early batches
        # tightens the sell window without gating the mid-game cashflow
        # (the Phase-6.5 lesson: never defer the expansion capital).
        if wheat > sell_wheat_min and (force_dump or prices.get("WHEAT", 25) >= 30):
            sell_capped("WHEAT", wheat - sell_wheat_min, 150)

        for p in ("CARROT", "TOMATO"):
            if shed.get(p, 0) > 0:
                sell_capped(p, shed[p], 40)

        if day >= 27:
            for p, q in list(shed.items()):
                if p not in ("COW", "SHEEP", "GOOSE") and q > 0:
                    sell_capped(p, q, 999)


class EconomyEngine:
    """
    Legacy heuristic value estimates (kept for the planner migration).
    These are NOT used by MarketEngine and will be wired or removed
    when the planner port lands.
    """

    def __init__(self):
        self.day = 0
        self.hour = 0
        self.money = 3000
        self.season_days = 30
        self.turns_per_day = 24

    def update_state(self, state):
        self.day = state.day
        self.hour = state.hour
        self.money = state.money

    def get_remaining_days(self) -> int:
        return self.season_days - self.day

    def get_remaining_turns(self) -> int:
        remaining_hours = self.turns_per_day - self.hour
        remaining_days = self.season_days - self.day - 1
        return remaining_days * self.turns_per_day + remaining_hours

    def crop_profit_estimate(self, crop: str, state) -> float:
        from src.constants import CROP_CONFIG

        config = CROP_CONFIG.get(crop)
        if not config:
            return -9999
        remaining_days = self.get_remaining_days()
        growth_time = config.get("first_yield_day", 10)
        if remaining_days < growth_time:
            return -9999
        seed_cost = config.get("seed_cost", 10)
        price = state.prices.get(crop, config.get("base_price", 25))
        max_yield = config.get("max_yield", 4)
        expected_revenue = max_yield * price
        profit = expected_revenue - seed_cost
        return profit

    def harvest_value(self, tile, state) -> float:
        if not tile.yield_units:
            return 0
        crop = tile.crop
        price = state.prices.get(crop, 25)
        return tile.yield_units * price

    def fertilizer_value(self, state) -> float:
        remaining_days = self.get_remaining_days()
        if remaining_days < 8:
            return -100
        if state.money < 200:
            return -50
        for _, _, tile in state.iter_plants():
            if tile.is_plant:
                age = state.day - tile.planted_day
                if age <= 2 and tile.crop in ["CARROT", "WHEAT"]:
                    return 60
        return -20

    def land_value(self, state) -> float:
        unlocked = len(state.unlocked_quadrants)
        if unlocked >= 4:
            return -9999
        remaining_days = self.get_remaining_days()
        if remaining_days < 10:
            return -9999
        cost = LAND_COSTS[unlocked] if unlocked < len(LAND_COSTS) else 4000
        return 2000 - cost

    def worker_value(self, state) -> float:
        remaining_days = self.get_remaining_days()
        if remaining_days < 5:
            return -9999
        if state.get_plant_count() < 3:
            return -100
        return 200


# Global instances
economy = EconomyEngine()
market = MarketEngine()