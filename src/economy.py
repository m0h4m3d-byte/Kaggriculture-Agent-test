"""
economy.py - Economic engine for the Kaggriculture agent.
Contains the market order logic V15_FIXED production agent.

Parity guarantee: tests/test_market_parity.py replays the monolith agent and
asserts this engine produces IDENTICAL market orders at every step. Any
change to the numbers below must be reflected there or the test fails.
"""

from typing import Dict, List
import os

# ============================================================
# Economy tunables (ported verbatim from src/main.py baseline)
# ============================================================
PLAN = {"COW": 6, "SHEEP": 12, "GOOSE": 0, "MELON": 12, "STRAWBERRY": 45, "WHEAT": 140}
# Phase 6.2 verdict: CARROT burst (days 0..5, PLAN 12) was benchmarked and
# REVERTED. The seed loop re-buys whenever seeds < target, and carrot's 3-day
# cycle made that recycle 3x faster than melon's - 92 plantings against a 12
# seed budget. The field locked into melon/carrot (land buys starved while
# money floated ~$0 until day 12), strawberry plantings fell 183 -> 102 and
# shed clogging blocked deposits (day-15 cash $7,340 -> $994). Avg collapsed
# $81,607 -> $70,053. Carrot flavor stays OUT: baseline wheat/melon/strawberry.
FEED_RESERVE = 4
FERT_RESERVE = 0
# Phase 5 verdict: strict just-in-time pastures (build ONLY for unplaced
# animals, buffer 0) were benchmarked and REVERTED: purchase-wave latency
# shrank the herd (wool 118 -> 69 units, day-15 cash $7,138 -> $438) and
# score fell $81,479 -> $74,982. The empirically best policy stays the
# Phase-4 one: build pens at ordered + PASTURE_BUFFER - purchases arrive in
# a continuous stream, so pens are ready just before animals, and the 2-tile
# buffer is the ONLY empty-pen waste (vs baseline's unbounded empty pens).
PASTURE_BUFFER = 2
# NOTE: the Phase-2 hire law (workers = 2 + day//3) was tried and REVERTED:
# the game RESETS hired hands to zero every day, so baseline's aggressive daily
# ramp (min(HIRE_TARGET, HIRE_RAMP + day)) is required - the slow law left
# the farm with ~37% fewer worker-days and crashed the score to $25.5k
# (vs baseline's $71k). Worker specialization (planner) stays; hiring is baseline.
HIRE_TARGET = 12  # baseline baseline
HIRE_RAMP = 3
# Phase 6/6.1/6.3 verdicts (all benchmarked, ALL REVERTED to baseline's 12):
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
# SELL_HOLD_DAY captures +30-40% vs baseline's sell-on-sight. Melon prices FALL
# after ~day 15 (256->176), so melon keeps baseline's early sell. The shed holds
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
# lost consistently - avg $79,949 / $81,470 (both below earlier's $84,837, r2
# even under previous's $81,607). The banked wheat fills the 100-cap shed
# (d15 usage 52/100 vs 37): it collides with our standing stock (strawberry
# hold to 20, egg to 16, fert) and forces sub-peak force-dumps, throttling
# strawberry plantings 136 -> 101-110. The winner could bank because their
# shed was otherwise empty (everything else sold from d6-8). Lever CLOSED
# until shed capacity stops being the binding constraint.
#
# Phase 9 (2026-08): Phase 9 (pyramidal pens, constants.PASTURE_POS)
# adopted - NINE 83-game runs: $86,266 / $84,703 / $84,156 / $84,291 /
# $87,948 / $87,857 / $82,519 / $83,717 / $85,454 (9-run combined $85,212,
# 100% wins x9, median avg $86,941). Confirmed structural gains vs earlier:
# wool +37%, milk +4%, strawberry plantings +9-36%, day-15 cash +$2.2k,
# travel -8%. BUT the last 3-set averaged $83,897 (< $85k bar; 2 of 3 runs
# below) - the score delta vs earlier is WITHIN run noise (~$1.6k combined) and
# the tail stays heavier (worst $39.1k-57.4k vs earlier's $59.2k).
# CAVEAT: earlier (identical sell gates) rose to 828.7 on the real Kaggle
# leaderboard vs previous's 664.5 - but the starter benchmark does NOT predict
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
# Phase 10 (2026-08): Phase 10 adopted - three 83-game runs $83,750 /
# $87,074 / $85,726 (combined $85,517, 100% wins x3, median avg $86,504).
# Volatility is the headline: std $11,755 vs prior's $15,676 (-25%), p5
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
# and 6 Kaggle bull wins), so the current baseline is untouched in expectation.
# Strawberry/melon are already sold daily (price gates always true), so
# the late strawberry crash (120->1-24 at d25-29) is unavoidable market
# luck for everyone; winners there just held fewer late strawberry seeds
# (26 vs our 40) - Phase 12 candidate: stop strawberry expansion after d16.
#
# Phase 11 (2026-08): Phase 11 adopted - four 83-game runs $84,168 /
# $85,025 / $83,992 / $82,442 (combined $83,907, 100% wins x4, worst floor
# $44.8-56.1k - the highest floor ever seen at $56,109). Honest caveat:
# the bail fired ZERO times in 30 instrumented live games - locally stable is
# behaviorally identical to current, so the benchmark means differ only by
# sampling noise (run-mean SE ~+/-1.7k; current's $85,517 reference was itself
# a lucky 3-run sample - its own r1 was $83,750; pooled mean of all 7 runs
# ~$84.5k). The bail exists purely for the real-ladder late-crash profile
# (93000233/93001169-class games: +5-8k, flipping losses to wins), which
# the starter benchmark cannot generate. Reference for future phases:
# combined-3-run avg >= $85,517 + 100% wins (unchanged from current).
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
# Phase 12 (2026-08): Phase 12 adopted - reference for future phases:
# combined-3-run avg >= $85,517 + 100% wins.
SHED_CAPACITY = 100
SHED_DUMP_AT = 80
# P8 FIX: sell EVERYTHING immediately — in competitive play, holding inventory
# means losing market share. Convert to cash instantly for reinvestment.
SELL_HOLD_DAY = {"MILK": 0, "WOOL": 0, "EGG": 0, "STRAWBERRY": 0}
MILK_BULL_D12 = 180
MILK_BULL_HOLD_DAY = 20
MILK_BAIL_FROM_DAY = 16
MILK_BAIL_FACTOR = 0.85

# ================================================================
# PATCH v18_plus: multi-request set, gated on KAGG_V18_PLUS=1
# (default OFF => bit-identical baseline).
#   req1: peak-tracking sell instead of rigid day gates.
#   req3: no new land buys after day 15.
# ================================================================
V18_PLUS = os.environ.get("KAGG_V18_PLUS", "").strip().lower() in ("1", "true", "on")
V18_PK_FRACTION = 0.80

# ================================================================
# C2 - PEAK BATCH SELL (default OFF) - how we beat the D3 leader leak
# ================================================================
# Leader forensics (KG_LEADER_FORENSICS D3): Ryo batch-sells ~66 melons in
# ONE day at the d10-d11 peak (~$13k), while we dribble smaller harvests
# (25/30/5/25/10) and ride MELON down to $4. Because melon price sits >=30
# in every measured game (PHASE5B C2), the baseline rule ALREADY sells on
# sight - so the leak is SELL TIMING, not the gate.
# Design (explicitly NOT the rejected V18_PLUS req1):
#   * HOLD melon while the price is still at/above the running peak.
#   * BATCH-DUMP in ONE tranche when the price retreats >=15% below the
#     running peak, OR on/after C2_MELON_FORCE_DAY (never ride a slow
#     riser to the end - the peak-timing variant of P9's future-price idea
#     with a hard wall so a climbing market can never be missed).
#   * MILK / BULL-HOLD path is NEVER touched -> the v18 SENTINEL milk-bull
#     hold (d12-d20) and its bail logic stay 100% intact (the guard that
#     killed V18_PLUS req1 the first time).
#   * force_dump (shed-pressure overflow) ALWAYS wins -> the hold can never
#     clog the shed; capacity trumps the batch (the P5 wool-hold lesson).
#   * default OFF => bit-identical v18 baseline path.
C2_PEAK_BATCH_SELL = os.environ.get("KAGG_PEAK_BATCH_SELL", "").strip().lower() in ("1", "true", "on")
C2_PK_FRACTION = 0.85       # release when price <= 85% of the running peak (>=15% retreat)
C2_MELON_FORCE_DAY = 12     # force the batch dump from this day (baseline day-12 gate kept)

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

# ============================================================
# BATCH-2 (P1) ENGINE #2: fertilizer working-stock buyer
# ============================================================
# Keeps a working stock of fertilizer in the shed so the planner's
# strawberry FERTILIZE jobs (ongoing crop: watered+fertilized doubles the
# scheduled yield 1 -> 2) can actually execute. Today GB collects ~10-15
# fert/day from animals but SELLS everything above a 2-unit reserve while
# emitting daily fertilize jobs for ~40+ mature plants - most starve.
# Ladder evidence (Phase-12 decode): leader-2 APPLIES fert to crops
# (5-16/day) instead of selling it.
# Cash priority: this block runs LAST in build_orders - land / seeds /
# animals / hiring always have first claim on capital. Purchases stop at
# FERT_BUY_LAST_DAY because later applications cannot pay back within the
# season.
#
# TOGGLE: default OFF = bit-exact baseline/GOLDEN_BASELINE behaviour (the OFF
# path is guarded by G0 toggle-off parity). Local benchmark arms flip it
# via KAGG_FERT_BUY_V1=1 WITHOUT any source divergence between arms.
FERT_BUY_ENGINE_V1 = os.environ.get("KAGG_FERT_BUY_V1", "").strip().lower() in ("1", "true", "on")
FERT_STOCK_TARGET = 8      # shed units to maintain when engine is ON
FERT_BUY_CAP_PER_DAY = 6   # max units ordered per day (order-cap safety)
FERT_BUY_LAST_DAY = 26     # no purchases that cannot pay back in-season
FERT_BUY_MIN_MONEY = 800   # never buy below this cash level
FERT_BUY_MAX_PRICE = 130   # skip when market price exceeds this

# ============================================================
# BATCH-3 (P5): regime-adaptive WOOL release gate
# ============================================================
# Signal: obs.town.unlocked_shops (shared, updated by the referee every
# day-multiple-of-3; drawn WITH replacement from 8 types, cap 8 copies).
# WOOL has exactly ONE consumer shop type: YARN_STORE. Sweep evidence
# (tools/out/p5_obs_sweep.json, seeds 1-30 OFF-mode):
#   yarn==0 worlds (n=9): score avg $74,050 | wool path slides 218(d6) ->
#     129(d18) -> $1(d22+); our own ~500-unit production floods the market
#     (elasticity -$0.40/unit above I0) and late shears realize ~$0.
#   yarn>=1 worlds (n=21): score avg $89,724 | wool rises to ~$243.
# Gate v1 (evidence-corrected during probe):
#   * YARN_STORE present  -> HOLD wool to P5_WOOL_HOLD_DAY: in these worlds
#     drain lifts wool 206 -> ~243 monotonically, so early selling leaves
#     +$30/unit on ~110 units. Bail: if wool falls >=25% below its season
#     max on/after day 16 (late-crash insurance, MILK_BAIL pattern), dump.
#   * YARN_STORE absent   -> keep the day-6 gate: price peaks ~d6 (218) and
#     the slide is caused by our own flood volume, not timing - early cash
#     and shed space beat a doomed hold.
# TOGGLE: default OFF = bit-exact GB; arms flip via KAGG_P5_RELEASE_V1=1.
P5_RELEASE_V1 = os.environ.get("KAGG_P5_RELEASE_V1", "").strip().lower() in ("1", "true", "on")
P5_WOOL_KEPT_UNITS = 25
P5_WOOL_BAIL_FROM_DAY = 16
P5_WOOL_BAIL_FACTOR = 0.75

# ============================================================
# BATCH-4 (P4): YARN-gated conditional sheep cap
# ============================================================
# WOOL has a single consumer shop type (YARN_STORE - proven in the P5
# sweep). In yarn-less worlds our own ~500-unit production floods the
# market to the $1 floor regardless of timing, so sheep #5..#12 produce
# near-zero-value wool while consuming $500 each plus daily FEED/CARE
# labor, shed slots and manure-pen tiles.
#
# Gate v1 (progressive, decision refreshes each morning):
#   * YARN_STORE seen            -> full PLAN["SHEEP"] (baseline behaviour)
#   * still absent on day >= 3   -> sheep target floors at
#     P4_NO_YARN_SHEEP_TARGET(4). Day 0-2 waves (2+1+1 = exactly 4 sheep)
#     run BEFORE any shop draw exists, so the floor aligns perfectly with
#     the pre-information accumulation - nothing changes pre-d3 for anyone.
#   * late YARN unlock (d6..d24) -> target snaps back to 12 and the
#     1-sheep/day stream resumes (late sheep still net-positive when a
#     drainer exists).
# Side effects (capped worlds only): pens are JIT-built from actual
# animals_ordered + buffer, so ~6 pasture tiles revert to crops; FEED/
# CARE labor frees up; feed-wheat purchases drop; manure income drops.
# TOGGLE: default OFF = bit-exact GB; arms flip via KAGG_P4_SHEEP_CAP_V1=1.
P4_SHEEP_CAP_V1 = os.environ.get("KAGG_P4_SHEEP_CAP_V1", "").strip().lower() in ("1", "true", "on")
P4_NO_YARN_SHEEP_TARGET = 4

# ============================================================
# BATCH-5 (P4-v2): softer floor (v2a) + deadline resume (v2b)
# ============================================================
# v1 RED-by-rule diagnosis: (a) floor 4 amputated the manure->
# FERTILIZER line and CARE labor in some no-yarn worlds (seed 8 lost
# -$13.8k WITH zero yarn) and (b) late-yarn worlds stayed capped through
# the cash-rich mid-game, then the 8-sheep post-YARN top-up collided
# with end-season order/cash pressure (seed 27 lost -$20.3k).
#
# v2a: floor rises 4 -> 8. Only sheep #9-#12 are ever skipped, keeping
#      the manure/CARE economy largely intact in drainless worlds.
# v2b: from RESUME_DAY(10) the cap lifts entirely even without YARN -
#      the normal 1/day stream finishes the herd inside the cash-rich
#      window, so a late YARN unlock finds us already complete and the
#      end-season collision cannot happen.
# Arms are mutually exclusive; if several flags are set the first match
# in the build_orders resolution order wins (documented precedence):
#   KAGG_P4_SHEEP_CAP_V2  : floor 8 until d9, full resume from d10 (AB)
#   KAGG_P4_V2A           : floor 8, no self-resume            (A)
#   KAGG_P4_V2B           : floor 4 until d9, full resume d10+ (B)
#   KAGG_P4_SHEEP_CAP_V1  : floor 4, no self-resume (batch-4 arm)
P4_SHEEP_CAP_V2 = os.environ.get("KAGG_P4_SHEEP_CAP_V2", "").strip().lower() in ("1", "true", "on")
P4_SHEEP_CAP_V2B = os.environ.get("KAGG_P4_V2B", "").strip().lower() in ("1", "true", "on")
# BATCH-T5/T1 SEED REFORM (2026-08-25, user-spotted + forensically confirmed):
# every measured game ends with a FULL POCKET inventory stranded unspent
# (WHEAT 140 / STRAWBERRY 45 / MELON 7-12 seeds ~= $6.9k dead capital/game;
# tools/out/_seeds_forensics.txt, 5 ladder replays + local sim). Root cause:
# seed_plan sizes the POCKET (have = private.seeds only), not the FIELD.
# Both leader clones refute the design: KAWASHIGI nets the field target
# against plants()+seeds() (decisions.py:96-100); RYO buys melon on day 0
# ONLY (RYO_SEED_PLAN MELON last_day=0, cap=11).
#   KAGG_T5_FIELD_SEEDS=1 : need = target - planted_alive - stock - inflight;
#                           wheat buys stop after d24 (a d25+ planting cannot
#                       be harvested before the d27 liquidation -> pure waste);
#                       in-flight orders tracked via observed landings so
#                       re-submissions can never stack.
#   KAGG_T1_MELON_D0=1    : melon seeds bought ONCE on day 0 (cap 12), never
#                       again - shifts ripening ~2d earlier into the d10-13
#                       price peak and zeroes end-of-game melon seed strand.
T5_FIELD_SEED_TARGETING = os.environ.get("KAGG_T5_FIELD_SEEDS", "").strip().lower() in ("1", "true", "on")
T1_MELON_DAY0_ONLY = os.environ.get("KAGG_T1_MELON_D0", "").strip().lower() in ("1", "true", "on")
# BATCH-T5b LITE (2026-08-25): the 30-gate showed FULL pocket elimination
# (T5) kills the replant pipeline - private.seeds==0 blocks ALL plant jobs
# for the crop (env drops them wholesale), fields idle between buy cycles,
# reward collapsed ~-$17..-40k on paired smoke seeds despite $0 dead seeds.
# Lesson: the pocket is WORKING CAPITAL. Lite keeps the original refill law
# and applies only mechanically-proven trims:
#   KAGG_T5B_WHEAT_D24=1 : no wheat seed buys after d24 (a d25+ wheat cannot
#                       reach harvest before the d27 liquidation - pure loss)
#   KAGG_T5B_BERRY_LATE=1: strawberry target tapers to T5B_BERRY_LATE_TARGET
#                       (26) after d20 - leaders hold 26 late berry seeds vs
#                       our 45 (Phase-11 replay note + KAWASHIGI schedule).
T5B_WHEAT_D24_STOP = os.environ.get("KAGG_T5B_WHEAT_D24", "").strip().lower() in ("1", "true", "on")
T5B_BERRY_TAPER = os.environ.get("KAGG_T5B_BERRY_LATE", "").strip().lower() in ("1", "true", "on")
T5B_BERRY_LATE_TARGET = 26
# BATCH-T5c FRACTIONAL POCKET (2026-08-25): middle design between baseline
# (pocket=target: $6.8k stranded) and T5-full (pocket=0: -$7.3k, replant
# starvation). Refill target scales by KAGG_T5C_BUFFER_FRAC (e.g. 0.5) for
# WHEAT/STRAWBERRY only - melon deliberately untouched for isolation.
# Halves steady-state dead capital AND frees ~$2.2k of berry-seed cash from
# day ~3 for land/animal expansion, while stock stays >0 so plant jobs never
# hit the env's wholesale-drop rule.
T5C_BUFFER_FRAC = float(os.environ.get("KAGG_T5C_BUFFER_FRAC", "0") or 0)
# BATCH-SENTINEL (2026-08-26): the shared-market deep-dive (tools/ladder_deep_dive.py,
# commit 30a5fec) proved LIVE regimes local-vs-starter sims never produce: melon
# crashes from d12 (ladder 113@d15->1@d18 while local never breaks before d20),
# and milk bleeds PAST the Phase-11 bail window (Joratos 214@d15 -> 68@d27 - the
# window closes at d20, the bleed does not).
#   KAGG_SENTINEL_MELON_FLOOR=N : once day>=12 and MELON price < N, stop new
#                       melon seed buys (stop planting into a crashed market;
#                       land/labor flow to strawberry/wheat via existing rules).
# BATCH-V18 PROMOTION (2026-08-26): KAGG_SENTINEL_MILK_PEAK flipped to the
# SHIPPED DEFAULT (opt-OUT via KAGG_SENTINEL_MILK_PEAK=0).
# MECHANICS (pinned by tests/test_sentinel_milk_peak.py): bulls hold milk to
# d20 in BOTH paths, so the sentinel's live edge is concentrated in the
# d16-19 window - late-forming peaks collapsing there bail on the RUNNING
# peak (legacy's frozen-d12 anchor misses them and rides to d20 deeper
# crash prices). Evidence for the flip:
#   1) recorded-ladder-curve backtest positive counterfactuals
#      (tools/backtest_sentinel.py; its +$17k headline upper-bounds the true
#      gain by pricing post-trigger sales at trigger price);
#   2) LIVE no-harm x2: ep99781149 (Leonid, won +$43) was an all-game milk
#      RISER 160->297 - running-peak anchor never fires on monotone rise;
#   3) LOCAL no-harm: smoke seeds(1,8) bit-identical OFF vs ON.
# MELON_FLOOR stays OFF: backtest measured ZERO saved seeds in all 5 games
# (crash-trigger d>=12 & price<100 never precedes our seed buys there).
# T1 melon arms stay PARKED: Phase-7 local gates REJECTED h3oneshot/h3exit;
# live crash-map counterfactuals (+$5.5k ep99781149) await the T2 crash-fixture
# harness before any re-promotion attempt.
SENTINEL_MILK_PEAK = os.environ.get("KAGG_SENTINEL_MILK_PEAK", "1").strip().lower() \
    not in ("0", "false", "off", "no")
SENTINEL_MELON_FLOOR = float(os.environ.get("KAGG_SENTINEL_MELON_FLOOR", "0") or 0)
# BATCH-6a PROMOTION: V2A won its GREEN gate (mean $86,355, paired
# +$1,333, tails thinner than GB) and is now the SHIPPED default. The
# env var flipped to an opt-OUT: KAGG_P4_V2A=0 restores pristine GB
# behaviour for parity/replay harnesses.
_p4v2a_raw = os.environ.get("KAGG_P4_V2A", "1").strip().lower()
P4_SHEEP_CAP_V2A = _p4v2a_raw not in ("0", "false", "off", "no")
P4V2_FLOOR = 8
P4V2_RESUME_DAY = 10

# BATCH-6 (P4-v3): PRICE-ADAPTIVE sheep floor (experimental, default OFF).
# If no YARN_STORE is visible and the d10-d14 WOOL price is low, cap the
# herd at 4 (the v1 floor) instead of 8 (the V2A floor). Rationale: in
# drainless worlds a rock-bottom WOOL price is a *leading* signal that the
# drainer never arrives; the remaining #9-#12 sheep then only burn cash,
# feed labor and pen tiles. Worlds with YARN (or WOOL still healthy on the
# decision window) keep the V2A floor 8. Mutually exclusive with the other
# P4 arms (checked in coded precedence order below). Default OFF.
P4_V3_ADAPTIVE = os.environ.get("KAGG_P4_V3_ADAPTIVE", "").strip().lower() in ("1", "true", "on")
P4V3_QUIET_WINDOW0 = 10
P4V3_QUIET_WINDOW1 = 14
# WOOL < this on days 10-14 (no-YARN world) -> drop floor 8 -> 4.

# ============================================================
# BATCH-V19 CANDIDATE (P4-family extension): conditional no-yarn
# herd EXPANSION when the wool regime proves persistently HOT.
# Ladder forensics (harvest.csv, 2026-08-25): every -$20k+ defeat
# shares one signature - the opponent froze a deeper sheep herd
# early (wool units ~1.7x ours @ flat $200+) while B8 proved
# unconditional shrink hurts. Opposite direction, gated:
#   d4..d10 with WOOL >= trigger on N consecutive day-starts lifts
#   the no-yarn cap 8 -> target (default 12). Semantics:
#   * latch forms ONLY inside the window; a non-hot day inside the
#     window resets the streak (cool-down reverts the cap);
#   * live YARN_STORE sighting pins/resets everything (yarn exempt);
#   * purchase cadence/day stays baseline (1/day post-d0);
#   * expansion units beyond the shipped 8-cap buy with the EXISTING
#     RESERVE logic (buy floor=RESERVE); base demand keeps floor=0;
#   * all OFF paths (default) stay byte-identical.
# GATE before any default-ON: p12_full_30seed.py paired A/B
# (mean +$500, worst seed >= -$2k). Synthetic-mock route CLOSED
# (AI_CONTEXT.md V19 STEP 0).
WOOL_HERD_BOOST = os.environ.get(
    "KAGG_WOOL_HERD_BOOST", "").strip().lower() in ("1", "true", "on")
WOOL_BOOST_TRIGGER_PRICE = float(
    os.environ.get("KAGG_WOOL_BOOST_PRICE", "200") or 200)
WOOL_BOOST_STREAK_N = int(
    os.environ.get("KAGG_WOOL_BOOST_STREAK", "3") or 3)
WOOL_BOOST_WINDOW0 = 4    # inclusive: first day counting toward the streak
WOOL_BOOST_WINDOW1 = 10   # inclusive: last day the latch can form
WOOL_BOOST_TARGET = int(
    os.environ.get("KAGG_WOOL_BOOST_TARGET", "12") or 12)

# ============================================================
# BATCH-7 (P7): price-adaptive WOOL SELL timing gated on the
# YARN signal. Independent of the P5 tranche gate; when ON it
# fully replaces the wool HOLD/SELL logic with a simpler,
# price-adaptive timing. Mutually exclusive in spirit with P5
# wool logic (P7 wins, P5 wins otherwise; both OFF == V2A GB).
#   * YARN present  -> the d22+ premium (~$240) is the high-water
#     mark of the rising-regime price curve; hold ALL wool until
#     d22 and dump the full tranche once (late full-tranche). The
#     P5 probe variant held 25 units at d6 - that missed the d22
#     premium entirely, leaving ~$840/unit of value on the table.
#   * YARN absent   -> d15+ glut collapses WOOL to $1-5 (proven by
#     the P4-v3 yarn probe: WOOL stays 181-200 through d10-14 then
#     craters only AFTER d15). Liquidate the standard early gate
#     (V2A's d6) = bit-identical to V2A on the no-yarn side; the
#     entire expected gain is concentrated in YARN worlds.
# TOGGLE: default OFF = bit-identical GB (P5 OFF path untouched).
# Arms flip via KAGG_P7_SELL_V1=1.
P7_RELEASE_V1 = os.environ.get("KAGG_P7_SELL_V1", "").strip().lower() in ("1", "true", "on")
P7_WOOL_HOLD_DAY = 22            # YARN world: hold-all until the late premium
P7_WOOL_EARLY_DAY = SELL_HOLD_DAY["WOOL"]  # 6; no-YARN world: early liquidation
P7_WOOL_SELL_CAP = 80            # full-shed dump (matches the existing sell_capped cap)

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

    Ported verbatim from Agent._market_orders + Agent._sell in src/main.py (baseline).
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
        # T5 (inert while flag off): units ordered-but-not-yet-landed per crop,
        # reconciled each call against observed pocket-stock increases.
        self.seed_inflight = {}
        self.prev_seeds = {}
        self.milk_d12_price = None
        self.bail_fires = 0
        self.wool_season_max = None
        # BATCH-V19 (inert while flag off): hot-wool streak/latch state.
        self.boost_streak = 0
        self.boost_latched = False
        self.boost_day_seen = None
        self.peak_track = {}
        self.c2_melon_peak = 0   # C2 peak anchor (inert while C2 flag off)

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

    def _wool_boost_tick(self, day, prices, unlocked_shops):
        """BATCH-V19: once-per-day hot-wool streak evaluation + latch.

        Window d[WINDOW0..WINDOW1]; a non-hot day inside the window resets
        the streak; the latch persists after the window closes; a live
        YARN_STORE sighting pins/resets everything (yarn worlds untouched).
        Inert (single early return) while WOOL_HERD_BOOST is off.
        """
        if not WOOL_HERD_BOOST or self.boost_day_seen == day:
            return
        self.boost_day_seen = day
        hot = prices.get("WOOL", 0) >= WOOL_BOOST_TRIGGER_PRICE
        in_window = WOOL_BOOST_WINDOW0 <= day <= WOOL_BOOST_WINDOW1
        yarn = unlocked_shops is not None and "YARN_STORE" in unlocked_shops
        if yarn:
            self.boost_streak = 0
            self.boost_latched = False
            return
        if in_window and not hot:
            self.boost_streak = 0
            return
        if in_window and hot:
            self.boost_streak += 1
            if self.boost_streak >= WOOL_BOOST_STREAK_N:
                self.boost_latched = True

    def build_orders(self, day: int, hour: int, me, shed, seeds, prices, money, invs,
                     unlocked_shops=None) -> List[list]:
        """Return the market orders list. Mirrors Agent._market_orders exactly.

        unlocked_shops: obs.town.unlocked_shops (P5 signal); None/absent on
        the OFF path so behaviour stays bit-identical to GOLDEN_BASELINE.
        """
        self._on_day(day)
        orders = []
        pending = 0
        animals_now, cows, sheep, geese = self._animal_counts(me)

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

        self._sell(orders, shed, prices, day, animals_now,
                   unlocked_shops=unlocked_shops)

        if day < 30:
            hired = me.get("hires_today", 0)
            target = min(HIRE_TARGET, HIRE_RAMP + day)  # baseline: hands reset daily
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
        # PATCH v18_plus: NO new land buys after day 15 — frees cash for
        # hiring + fast production to avoid debt spirals (request #3).
        # CRITICAL GATE SHAPE: the V18_PLUS flag may only RESTRICT the
        # baseline rule; flag OFF must stay bit-identical to shipped v18
        # (land bought at d6/9/12 whenever due). Forensics 2026-08-27
        # caught the earlier `V18_PLUS and (...)` wrap silently disabling
        # land purchases on the OFF path too.
        unlocked = len(me.get("unlocked_quadrants", []))
        if (0 < unlocked < len(LAND_COSTS) + 1
                and day >= LAND_DAYS[unlocked - 1]
                and (not V18_PLUS or day <= 15)):
            buy("land", 1, LAND_COSTS[unlocked - 1], ["BUY_LAND"])

        wheat_price = prices.get("WHEAT", 25)
        need_reserve = 4 if wheat_price <= 35 else 0
        feed_need = animals_now + need_reserve
        if shed.get("WHEAT", 0) < feed_need and wheat_price <= 70:
            q = min(feed_need - shed.get("WHEAT", 0), 6)
            if q > 0 and q * wheat_price <= money - pending:
                feed_cap = 4 if animals_now <= 2 else 2 if animals_now < 8 else 3
                buy("feed", feed_cap, q * wheat_price, ["BUY_PRODUCT", "WHEAT", q], floor=0)

        seed_plan = {"WHEAT": (PLAN["WHEAT"], 28, 8, 0),
                     "MELON": (PLAN["MELON"], 0 if T1_MELON_DAY0_ONLY else 13,
                               12 if day == 0 else 6, 0),
                     "STRAWBERRY": (PLAN["STRAWBERRY"], 22, 10, 3)}
        # T5 bookkeeping (no-op while flag off): reconcile in-flight seed
        # orders with observed landings so re-submissions cannot stack.
        if T5_FIELD_SEED_TARGETING:
            for _crop in ("WHEAT", "MELON", "STRAWBERRY"):
                _have_now = seeds.get(_crop, 0)
                _landed = max(0, _have_now - self.prev_seeds.get(_crop, 0))
                self.seed_inflight[_crop] = max(0, self.seed_inflight.get(_crop, 0) - _landed)
                self.prev_seeds[_crop] = _have_now
        for crop, (target, last_day, cap, start_day) in seed_plan.items():
            if day > last_day or day < start_day:
                continue
            # T5b-lite surgical trims (inert while flags off); independent of
            # the T5 targeting mode so any future combination stays legal.
            if T5B_WHEAT_D24_STOP and crop == "WHEAT" and day > 24:
                continue
            # BATCH-SENTINEL: crash-detected melon market -> no new plantings.
            if (SENTINEL_MELON_FLOOR > 0 and crop == "MELON" and day >= 12
                    and prices.get("MELON", 250) < SENTINEL_MELON_FLOOR):
                continue
            if T5B_BERRY_TAPER and crop == "STRAWBERRY" and day > 20:
                target = min(target, T5B_BERRY_LATE_TARGET)
            if T5C_BUFFER_FRAC > 0 and crop in ("WHEAT", "STRAWBERRY"):
                target = max(1, int(round(target * T5C_BUFFER_FRAC)))
            have = seeds.get(crop, 0)
            if T5_FIELD_SEED_TARGETING:
                if crop == "WHEAT" and day > 24:
                    continue  # d25+ wheat can never be harvested pre-liquidation
                planted_n = 0
                for row in me["tiles"]:
                    for t in row:
                        if isinstance(t, dict) and t.get("kind") == "PLANT" \
                                and t.get("crop") == crop:
                            planted_n += 1
                need = target - planted_n - have - int(self.seed_inflight.get(crop, 0))
                q = max(0, min(need, cap))
            else:
                q = min(target - have, cap) if have < target else 0
            if q > 0:
                if T5_FIELD_SEED_TARGETING:
                    self.seed_inflight[crop] = self.seed_inflight.get(crop, 0) + q
                buy("seed_" + crop, cap, q * SEED_COST[crop], ["BUY_SEED", crop, q], units=q, floor=0)

        if day <= 24:
            day0_n = {"SHEEP": 2, "COW": 2}
            # BATCH-4/5 (P4 family): YARN-gated sheep-cap arms. Day-0-2
            # waves (exactly 4 sheep) precede the first shop draw, so
            # gating only from d3 keeps every world identical until
            # information exists. Arms (mutually exclusive, precedence
            # order as coded - see constants block):
            #   V2  master : floor 8 until d9, full resume from d10
            #   V2A        : floor 8, never self-resumes
            #   V2B        : floor 4 until d9, full resume from d10
            #   V1         : floor 4, never self-resumes (batch-4 arm)
            # Any YARN_STORE sighting snaps the target back to PLAN.
            sheep_target = PLAN["SHEEP"]
            _cap_floor, _cap_resume = None, None
            if P4_SHEEP_CAP_V2:
                _cap_floor, _cap_resume = P4V2_FLOOR, P4V2_RESUME_DAY
            elif P4_SHEEP_CAP_V2A:
                _cap_floor = P4V2_FLOOR
            elif P4_SHEEP_CAP_V2B:
                _cap_floor, _cap_resume = (P4_NO_YARN_SHEEP_TARGET,
                                           P4V2_RESUME_DAY)
            elif P4_V3_ADAPTIVE:
                # price-adaptive floor: 8 normally, 4 on a d10-d14 dip
                _cap_floor = P4V2_FLOOR
                if (P4V3_QUIET_WINDOW0 <= day <= P4V3_QUIET_WINDOW1
                        and prices.get("WOOL", 200) < P4V3_WOOL_THRESHOLD):
                    _cap_floor = P4_NO_YARN_SHEEP_TARGET
            elif P4_SHEEP_CAP_V1:
                _cap_floor = P4_NO_YARN_SHEEP_TARGET
            if (_cap_floor is not None
                    and unlocked_shops is not None
                    and day >= 3
                    and "YARN_STORE" not in unlocked_shops
                    and (_cap_resume is None or day < _cap_resume)):
                sheep_target = min(sheep_target, _cap_floor)
            # BATCH-V19: conditional EXPANSION above any P4 compression -
            # latched persistent-hot-wool no-yarn worlds lift the target;
            # the live YARN check keeps yarn worlds bit-identical to OFF.
            self._wool_boost_tick(day, prices, unlocked_shops)
            if (WOOL_HERD_BOOST and self.boost_latched
                    and unlocked_shops is not None
                    and "YARN_STORE" not in unlocked_shops):
                sheep_target = max(sheep_target, WOOL_BOOST_TARGET)
            for animal, target in (("SHEEP", sheep_target), ("COW", PLAN["COW"])):
                have = (cows if animal == "COW" else sheep if animal == "SHEEP" else geese) \
                    + self._unplaced_animal(invs, shed, animal)
                missing = target - have
                if missing <= 0:
                    continue
                n = min(missing, day0_n.get(animal, 1) if day == 0 else 1)
                if self._unplaced_animal(invs, shed, animal) >= 10:
                    n = 0
                cost = ANIMALS[animal]["cost"]
                # BATCH-V19: units beyond the shipped no-yarn 8-cap exist
                # ONLY via the lift -> they clear the standard RESERVE like
                # every other capital claim; base demand stays floor=0.
                _afloor = 0
                if (animal == "SHEEP" and WOOL_HERD_BOOST
                        and sheep_target > P4V2_FLOOR
                        and have >= P4V2_FLOOR):
                    _afloor = RESERVE
                if n > 0 and buy("animal_" + animal, n, n * cost, ["BUY_ANIMAL", animal, n], units=n, floor=_afloor):
                    self.animals_ordered[animal] = self.animals_ordered.get(animal, 0) + n

        # BATCH-2 (P1) ENGINE #2: refill the fertilizer working stock.
        # Deliberately LAST: expansion capital (land/seeds/animals) has
        # first claim; this only spends flush cash. One multi-unit order
        # per turn at most; the day gate stops purchases that cannot pay
        # back before the season ends.
        if FERT_BUY_ENGINE_V1 and day <= FERT_BUY_LAST_DAY:
            have_fert = shed.get("FERTILIZER", 0)
            want = FERT_STOCK_TARGET - have_fert
            price_ok = prices.get("FERTILIZER", 100) <= FERT_BUY_MAX_PRICE
            if want > 0 and price_ok:
                q = min(want, FERT_BUY_CAP_PER_DAY)
                cost = q * BASE["FERTILIZER"]
                # floor guarantees POST-purchase cash stays >= the reserve,
                # so tomorrow's seed/land/animal buys are never crowded out.
                buy("fert_stock", FERT_BUY_CAP_PER_DAY, cost,
                    ["BUY_PRODUCT", "FERTILIZER", q], units=q,
                    floor=FERT_BUY_MIN_MONEY)

        return orders

    def _sell(self, orders, shed, prices, day, animals_now, unlocked_shops=None):
        sold = self.sold_today

        def sell_capped(item, amount, cap):
            amount = min(amount, cap - sold.get(item, 0))
            if amount > 0 and len(orders) < 10:
                sold[item] = sold.get(item, 0) + amount
                orders.append(["SELL", item, amount])

        # Phase 3: overflow guard - sellable inventory at 80% of shed
        # capacity means end-of-day overflow discards are imminent; force
        # everything out (capacity trumps hold windows and feed reserves).
        sellable = ("MILK", "WOOL", "EGG", "FERTILIZER", "MELON",
                    "STRAWBERRY", "WHEAT", "CARROT", "TOMATO")
        force_dump = sum(shed.get(p, 0) for p in sellable) >= SHED_DUMP_AT

        # Phase 10: adaptive milk hold - classify the market once on d12
        # (prices are constant per day, so the hour-0 snapshot is exact).
        if day == 12 and self.milk_bull is None:
            self.milk_bull = prices.get("MILK", 160) >= MILK_BULL_D12
            self.milk_d12_price = prices.get("MILK", 160)
        milk_gate = MILK_BULL_HOLD_DAY if self.milk_bull else SELL_HOLD_DAY["MILK"]
        # BATCH-SENTINEL: track the running peak (lazy attr, harmless when OFF).
        if SENTINEL_MILK_PEAK and prices.get("MILK") is not None:
            _mp = getattr(self, "milk_peak", None)
            _w = prices["MILK"]
            self.milk_peak = _w if _mp is None or _w > _mp else _mp
        # Phase 11: late-game bail - bulls that start sliding at d16+ (the
        # d12 check cannot see a d21-29 collapse) dump at the visible
        # -15% level instead of riding the hold to crash prices.
        # SENTINEL variant anchors on the running peak and has NO upper
        # day bound; OFF keeps the original window/anchor bit-exact.
        _m_anchor = self.milk_d12_price
        _m_win = MILK_BAIL_FROM_DAY <= day < MILK_BULL_HOLD_DAY
        if SENTINEL_MILK_PEAK:
            _m_anchor = getattr(self, "milk_peak", None) or self.milk_d12_price
            _m_win = MILK_BAIL_FROM_DAY <= day
        if (self.milk_bull and _m_anchor
                and _m_win
                and prices.get("MILK", 160) < MILK_BAIL_FACTOR * _m_anchor):
            milk_gate = day
            self.bail_fires += 1
        # BATCH-3 (P5): regime-adaptive wool tranche. Track season max
        # price every day (harmless state when OFF).
        # FIX: initialize wool_gate BEFORE conditional to prevent
        # UnboundLocalError on subsequent calls when price <= season max.
        wool_gate = SELL_HOLD_DAY["WOOL"]
        if prices.get("WOOL") is not None:
            w = prices["WOOL"]
            if self.wool_season_max is None or w > self.wool_season_max:
                self.wool_season_max = w
        wool_keep = 0
        yarn_present = (unlocked_shops is not None
                        and "YARN_STORE" in unlocked_shops)
        # BATCH-7 (P7): price-adaptive wool SELL timing. ON replaces the
        # P5/default wool hold+gate with a simple YARN-regime timing:
        #   - YARN present -> hold ALL wool until d22, full tranche dump.
        #   - YARN absent  -> early liquidation at V2A's d6 gate.
        # OFF leaves the P5 / default path untouched -> bit-identical GB.
        if P7_RELEASE_V1:
            wool_keep = 0
            if yarn_present:
                wool_gate = P7_WOOL_HOLD_DAY
            else:
                wool_gate = P7_WOOL_EARLY_DAY
        elif P5_RELEASE_V1 and yarn_present:
            # Rising regime (drain lifts wool 206 -> ~243): hold a SMALL
            # tranche back for the climb but flow everything above it, so
            # the 100-slot shed never crowds out strawberry (the full-hold
            # probe variant cost -$2.9k on seed 3 via shed collisions).
            # Bail: a >=25% slide off the season max releases the tranche
            # immediately (late-crash insurance, MILK_BAIL analog).
            wool_keep = P5_WOOL_KEPT_UNITS
            wool_gate = SELL_HOLD_DAY["WOOL"]
            if (day >= P5_WOOL_BAIL_FROM_DAY and self.wool_season_max
                    and prices.get("WOOL", 200)
                    < P5_WOOL_BAIL_FACTOR * self.wool_season_max):
                wool_keep = 0
                self.bail_fires += 1
        if V18_PLUS:
            for _pp in ("MILK", "WOOL", "EGG", "STRAWBERRY"):
                _pv = prices.get(_pp)
                if _pv is None:
                    continue
                _ph = self.peak_track.get(_pp, 0)
                if _pv > _ph:
                    self.peak_track[_pp] = _pv
                if _ph > 0 and _pv >= V18_PK_FRACTION * _ph:
                    if _pp == "MILK":
                        milk_gate = 0
                    elif _pp == "WOOL":
                        wool_gate = 0
        for p, gate in (("MILK", milk_gate), ("WOOL", wool_gate),
                        ("EGG", SELL_HOLD_DAY["EGG"])):
            amt = shed.get(p, 0)
            if p == "WOOL" and not force_dump:
                amt -= wool_keep
            if amt > 0 and (force_dump or day >= gate):
                sell_capped(p, amt, 80)

        fert = shed.get("FERTILIZER", 0)
        # Phase 12: no fertilizer price floor - sell everything above the
        # reserve every day. The >=40 floor was a real-ladder bug: in
        # crash games fert falls to 4-27, the stock never sells, the shed
        # clogs and the cascade force-dumps milk/strawberry/wheat at
        # cratered prices (leader-1 of the real ladder sells ~1970 fert
        # at ~$50 avg = their single biggest revenue line). Locally the
        # price rarely drops below 40, so this is behavior-neutral in the
        # starter benchmark (shed stays ~2 units either way).
        # BATCH-2 (P1) engine #2: when ON, the reserve becomes the working
        # stock (collected surplus above it is still sold); OFF keeps the
        # exact baseline reserve of 2.
        fert_reserve = FERT_STOCK_TARGET if FERT_BUY_ENGINE_V1 else 2
        if fert > fert_reserve:
            sell_capped("FERTILIZER", fert - fert_reserve, 80)

        melon = shed.get("MELON", 0)
        if C2_PEAK_BATCH_SELL and not force_dump:
            # Track the running peak (day-constant price -> one update/day).
            _mpv = prices.get("MELON", 250)
            if _mpv > self.c2_melon_peak:
                self.c2_melon_peak = _mpv
            _retreat = (self.c2_melon_peak > 0
                        and _mpv <= C2_PK_FRACTION * self.c2_melon_peak)
            # BATCH-DUMP the whole inventory in ONE tranche on a >=15%
            # retreat from the running peak, or on/after the force day.
            # While climbing we HOLD (no sell): melon piles up in the shed
            # so the single dump realizes the highest batch revenues
            # (the D3 leader signature: ~66 melons sold in one day at the
            # peak). force_dump above always wins - the hold can never clog.
            if melon > 0 and (_retreat or day >= C2_MELON_FORCE_DAY):
                sell_capped("MELON", melon, 80)
        elif melon > 0 and (force_dump or prices.get("MELON", 250) >= 30 or day >= 12):
            sell_capped("MELON", melon, 80)

        strawberry = shed.get("STRAWBERRY", 0)
        if strawberry > 0 and (force_dump or prices.get("STRAWBERRY", 120) >= 30
                               or day >= SELL_HOLD_DAY["STRAWBERRY"]):
            sell_capped("STRAWBERRY", strawberry, 80)

        wheat = shed.get("WHEAT", 0)
        sell_wheat_min = 0 if force_dump else animals_now + FEED_RESERVE
        if wheat > sell_wheat_min and (force_dump or prices.get("WHEAT", 25) >= 25):
            sell_capped("WHEAT", wheat - sell_wheat_min, 150)

        for p in ("CARROT", "TOMATO"):
            if shed.get(p, 0) > 0:
                sell_capped(p, shed[p], 40)

        if day >= 27:
            for p, q in list(shed.items()):
                if p not in ("COW", "SHEEP", "GOOSE") and q > 0:
                    sell_capped(p, q, 999)


# NOTE (2026-08-25 audit): the legacy EconomyEngine heuristic class and the
# module-global instances (`economy`, `market`) were removed. They were
# orphaned since the planner port (the class docstring itself said "will be
# wired or removed"), had ZERO importers anywhere in the repo, and neither
# global was ever read (every consumer constructs its own engine instance).
# MarketEngine above is the sole production engine.
