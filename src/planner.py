"""
planner.py - Farm planner ported VERBATIM from src/main.py (production baseline).

Ports Agent._collect_jobs + Agent._unit_action + Agent._go_to_shed_and_pickup
+ Agent._step + Agent._count_structs. Deliberate divergences from the frozen
monolith are documented below (Phase 3 maturity gate, Phase 4 layout); the
market side (hiring/seeds/land/sell) stays step-identical to baseline and is
pinned by tests/test_market_parity.py.

Design notes:
  * Jobs and actions keep the monolith's RAW formats (job tuples, action
    lists) - no Task wrapper - to keep the port line-for-line.
  * _step is the monolith's x-first stepper (monolith_ref.py:388-395). The separate
    navigation.get_direction (axis-dominant) is intentionally NOT used here.
  * Crop readiness uses CROP_CONFIG (constants.py) whose "first_yield_day" /
    "is_ongoing" match the monolith's CROPS["fy"] / ["ongoing"] exactly.

Phase 1 & 2 experiments (all benchmarked, ALL reverted to baseline):
  * Row-by-row planting          : peak plants 49 vs 60, no score gain  -> REVERTED
  * DIG priority 1 / containment : -$14k (chasing weeds starves watering) -> REVERTED
  * Hire law 2+day/3             : hands reset daily -> -$45k           -> REVERTED
  * Worker specialization (x2)   : -$11k..-$20k (locked-in animal units,
                                   half the planting/watering)          -> REVERTED
baseline's global priority pool is the empirically best allocator.

Phase 4 (competitor-replay-driven, benchmark-gated):
  * Pasture reduction     : build buffer 4 -> 2 (PASTURE_BUFFER) and the
    baseline cap fixed (it never incremented while emitting, so all 28 pasture
    positions were built, burning ~10 tiles of permanent crop capacity).
    Peak herd measured 11-12 vs the 18-tile plan - every freed tile is
    crop capacity.
  * Center-outward emission TRIED and REVERTED: sorted plant emission
    flooded the field with melons (short season 0-13), peak plants
    59.0 -> 53.8 and avg $72,722 -> $71,767. baseline row-major + nearest-tie
    stays as the empirically best field order.
  * Hiring stays baseline (min(12, 3+day)) - already >= 5 workers by day 3 vs
    the observed competitor pattern of 5 by day 6; the 2+day/3 law crashed.

Phase 5 (leaderboard-driven efficiency, benchmark-gated):
  * Just-in-time pastures  : strict JIT (build ONLY for unplaced animals)
    was tried and REVERTED - purchase latency shrank the herd
    (wool 118 -> 69 units/game, day-15 cash $7,138 -> $438) and score fell
    $81,479 -> $74,982. Ordered + 2-buffer pens (Phase 4) is the measured
    optimum; the 2 empty-pen tiles are the only waste, and geometry proves
    the pipeline cannot stall (pens = ordered+2 > animals >= placed).
  * Dead-end task clear    : clearing stale unit_task was tried with the
    JIT run ($78,272 avg) and REVERTED - mid-approach redirection costs
    more trips than it saves; baseline's approach affinity stays.
"""

import os
from typing import Dict, List, Optional, Set, Tuple

from src.constants import (
    CROP_CONFIG, SHED_TILES, PASTURE_POS, COOP_POS,
)
from src.economy import (PLAN, PASTURE_BUFFER, MarketEngine,
                         D29_LIQUIDATE, D29_LIQUIDATE_DAY)
from src.strategy import strategy

# ============================================================
# SHED-FLOW DEDUP (2026-08-31, KAGG_SHED_FLOW - default OFF)
# ============================================================
# The 2026-08-30 full-coverage movement audit (tools/move_audit.py)
# isolated the movement waste that IS dispatch-driven (the rest is
# structural commute between pens/shed/field): several units race the
# SAME shed item in one tick (FEED wheat / FERTILIZE / PLACE animals),
# re-approach the contested shed tile and ping-pong around it
# (audit: ~300 shed-trip phantom arrivals + ~320 shed ping-pongs per
# game). First cut of this fix (2026-08-30 session, uncommitted) was
# broken: the claim was never released and blocked the CLAIMANT itself
# from its own pickup, and the blocked-unit stepper returned targets
# without committing them (ghost walks). Rebuilt properly below.
#
# ON (KAGG_SHED_FLOW=1):
#   * one unit at a time claims a shed item per dispatch tick; the
#     claimant passes its OWN claim and the claim releases at PICKUP;
#   * a blocked unit takes a PRODUCTIVE detour: it commits (unit_task +
#     used_jobs) to the nearest free, executable, non-shed job, so the
#     waiting turn waters/harvests instead of orbiting the shed;
#   * with no executable detour it holds position - it never re-floods
#     the shed tile another unit owns.
# OFF (default): bit-identical legacy behaviour until the canonical
# gates (gate_ab_p30 + reality_gate_hard) decide promotion.
#
# NOT implemented on purpose (each benchmarked REVERTED, see class
# docstring; audit verdict: aimless dither is only ~1.8% of moves and
# the owner shelved it): mid-approach redirection / stale-task clearing,
# center-outward emission, worker specialization, and the speculative
# tile-cooldown + ghost-idle registry sketched in the 2026-08-30
# session - that registry fought the empirically best global-priority
# allocator and was dropped before ever running (dead constants
# removed 2026-08-31).
SHED_FLOW = os.environ.get("KAGG_SHED_FLOW", "").strip().lower() \
    in ("1", "true", "on")

# ============================================================
# SHED BATCHING (2026-08-31, KAGG_SHED_BATCH - default OFF)
# ============================================================
# The 2026-08-30 movement audit showed pickup=343 vs the leader's
# 114-184 — a shed-trip churn of ~210 excess round-trips per game.
# Most of that gap is structural (the leader buys wheat from market
# instead of the shed), but a measurable slice is pure trip multiplicity:
# a unit walks to the shed for WHEAT, walks back, then later walks to
# the shed again for FERTILIZER / an animal — all within the same hour.
#
# KAGG_SHED_BATCH=1: when a unit commits to a shed run for any item
# (WHEAT / FERTILIZER / COW / SHEEP / GOOSE), pre-scan the live job
# pool for OTHER shed-source items the same unit will plausibly need,
# queue them, and — while the unit is still standing on a shed tile
# after the primary PICKUP — drain that queue one item per turn.
#
# Safety: only items the shed actually holds are queued; claims are
# granted/released per-item via the existing _shed_grant/_shed_release;
# the primary item is handled first so feed throughput is never delayed.
SHED_BATCH = os.environ.get("KAGG_SHED_BATCH", "").strip().lower() \
    in ("1", "true", "on")

# ============================================================
# MOVE-DISCIPLINE (2026-08-31, KAGG_MOVE_DISCIPLINE - default OFF)
# ============================================================
# The user-facing goal behind the leader-gap round: worker movement must
# have a purpose (no aimless moves, no idle standing, no wasted round
# trips). The audit's confirmed wins live in the DISPATCH layer and are
# collected here under one flag:
#   1) STICKY COMMITMENT for EVERY op (legacy persists unit_task only for
#      FEED/CARE/COLLECT_FERTILIZER/HARVEST; WATER/PLANT/DIG/BUILD tasks are
#      popped each tick so the unit re-picks the freshest job -> the audit's
#      mid-approach target flips / ghost approaches). With the flag ON a
#      committed walk KEEPS its -100/-30 task affinity until the (tile, op)
#      stops emitting, so an en-route waterer/harvester/planter actually
#      arrives instead of mirroring to the newest job.
#   2) SHED-TILE SCATTER: each shed trip targets the nearest shed tile NOT
#      already claimed by another unit this tick (used_jobs), spreading the
#      4 shed tiles instead of funnelling everyone onto (4,4).
# measured 2026-08-31 (tools/out/md_*): a third lever (per-item shed CAPACITY
# = stock//qty) was tried and DROPPED after the full-coverage audit showed it
# serializing the FEED/wheat pipeline - tile_ops -1,031, idle_pass +575, net
# -$24.7k/3-seeds despite winning pingpong (-257) and phantom (-98). WHEAT
# runs stay legacy free-for-all: feed throughput is sacred.
# OFF (default) = bit-identical legacy. Gate: gate_ab_p30 + reality_gate_hard.
# ============================================================
MOVE_DISCIPLINE = os.environ.get("KAGG_MOVE_DISCIPLINE", "").strip().lower() \
    in ("1", "true", "on")

# ============================================================
# Phase 3: Maturity Tracker
# ============================================================
# The season is 30 days (obs day 0..29). A crop planted on day d can first
# be harvested from day d + first_yield_day, so any planting with
# d + first_yield_day > LAST_PLAYABLE_DAY can never yield (baseline wasted seeds,
# tiles and labor: wheat planted day 28, strawberry planted days 20-22).
LAST_PLAYABLE_DAY = 29


# ============================================================
# C1 - SELF-WHEAT SUPPLY (opt-in, default OFF)
# ============================================================
# Grow a small wheat plot hugging the shed so the harvest feeds the
# herd directly instead of buying wheat product. Leader forensics
# (D1) measured a ~310-unit wheat BUY leak vs the leader's ~69
# self-grown plants. A 4-8 plant near-shed plot yields ~24-48 feed
# units by mid-game. Distance guard: wheat is planted ONLY within
# Chebyshev distance 1 of the shed (the one-touch crop tolerates
# proximity without competing for daily presence like strawberry).
# Time guard: planting is barred whenever pending strawberry care
# (unwatered / harvestable) exceeds KAGG_SELF_WHEAT_BERRY_LOAD, so
# the near-shed wheat can NEVER starve our_care priority.
# Default cap = 1: strawberry is usually unplanted until d3 and first
# fully ripe around d5-6, so d0-d2 are a clean 100% window for the 5
# near-shed wheat seeds with berry_pending == 0. Cap=1 adds a safe
# margin for any residual d4 watering overlap while still forbidding
# wheat planting once strawberry workload exceeds one unit.
SELF_WHEAT_SUPPLY = os.environ.get("KAGG_SELF_WHEAT_SUPPLY", "").strip().lower() \
    in ("1", "true", "on")
SELF_WHEAT_MAX_TILES = int(os.environ.get("KAGG_SELF_WHEAT_MAX_TILES", "8") or 8)
SELF_WHEAT_LAST_DAY = int(os.environ.get("KAGG_SELF_WHEAT_LAST_DAY", "10") or 10)
SELF_WHEAT_BERRY_LOAD_CAP = int(os.environ.get("KAGG_SELF_WHEAT_BERRY_LOAD", "1") or 1)

# ============================================================
# BATCH-D-DEP (2026-08-30, full-coverage movement audit): DEPOSIT
# shed-tile choice. The monolith picked the deposit tile by distance
# FROM THE ORIGIN (abs(sx)+abs(sy) - no pos term), so every depositor
# in every quadrant aims at (4,4), over-walking up to 2 tiles from the
# SE/SW corners and funneling all shed traffic onto one tile.
# KAGG_DEPOSIT_NEAREST=1 retargets the deposit to the unit's OWN nearest
# shed tile at dispatch time (unit_action). OFF = bit-identical legacy.
# Gate before promotion: gate_ab_p30 + reality_gate_hard.
# ============================================================
DEPOSIT_NEAREST = os.environ.get("KAGG_DEPOSIT_NEAREST", "").strip().lower() \
    in ("1", "true", "on")


def expected_ready_day(crop: str, planted_day: int) -> int:
    """Maturity Tracker: the day a crop first becomes harvestable."""
    return planted_day + CROP_CONFIG[crop]["first_yield_day"]


class FarmPlanner:
    """
    Builds the farm job queue and resolves each unit's next action.

    State kept here mirrors the monolith's Agent attributes:
        unit_task: per-unit in-flight task (pos + op), reset each day.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = 0
        self.unit_task = {}
        # KAGG_SHED_FLOW: shed item -> u_idx currently running its pickup.
        # One claimant per item per dispatch tick; the claim passes the
        # owner and releases at PICKUP (_go_to_shed_and_pickup). Unused
        # (always empty) while the flag is OFF.
        self._shed_claim = {}
        # KAGG_MOVE_DISCIPLINE: shed item -> list of unit indexes currently
        # granted a pickup slot (capacity = stock // qty). Unused while OFF.
        self._shed_slots = {}
        # KAGG_SHED_BATCH: per-unit queue of (item, qty) tuples representing
        # additional shed pickups to perform during the current shed visit.
        # Populated when a primary shed run is dispatched, drained turn-by-turn
        # while the unit stands on a shed tile after the primary PICKUP.
        self._shed_batch_queue = {}

    def on_day(self, day: int):
        """Roll over the day; a fresh game (day 0) resets everything."""
        if day != self.day:
            self.day = day
            self.unit_task = {}
            self._shed_claim = {}
            self._shed_slots = {}
            self._shed_batch_queue = {}

    @staticmethod
    def _count_structs(tiles, kind: str) -> int:
        return sum(1 for row in tiles for t in row
                   if isinstance(t, dict) and t.get("kind") == kind)

    def collect_jobs(self, day: int, tiles, shed, seeds, invs,
                     animals_ordered: Dict[str, int]) -> List[tuple]:
        """Build the priority-sorted job queue. Mirrors Agent._collect_jobs."""
        jobs = []
        melon_cap = 28
        melon_on_field = sum(1 for row in tiles for t in row
                             if isinstance(t, dict) and t.get("kind") == "PLANT"
                             and t.get("crop") == "MELON")
        wheat_available = shed.get("WHEAT", 0) > 0 or any(i.get("WHEAT", 0) > 0 for i in invs)
        for y in range(10):
            for x in range(10):
                t = tiles[y][x]
                if isinstance(t, dict) and "animal" in t:
                    pos = (x, y)
                    if not t.get("fed_today") and wheat_available:
                        jobs.append((pos, "FEED", 0))
                    if not t.get("cared_today"):
                        jobs.append((pos, "CARE", 1))
                    if t.get("fertilizer_available"):
                        jobs.append((pos, "COLLECT_FERTILIZER", 1))
                    if t.get("yield_units", 0) > 0:
                        jobs.append((pos, "HARVEST", 2))
                elif isinstance(t, dict) and t.get("kind") == "PLANT":
                    pos = (x, y)
                    cd = CROP_CONFIG[t["crop"]]
                    age = day - t["planted_day"]
                    ready = t.get("yield_units", 0) > 0 and (cd["is_ongoing"] or age >= cd["first_yield_day"])
                    if ready:
                        jobs.append((pos, "HARVEST", 2))
                    elif not t.get("watered_today"):
                        jobs.append((pos, "WATER", 2))
                    if t.get("fertilized_until_day", -1) < day:
                        if cd["is_ongoing"] and age >= cd["first_yield_day"]:
                            jobs.append((pos, "FERTILIZE", 5))
                elif isinstance(t, dict) and t.get("kind") == "WEED":
                    # Phase 1 experiments (DIG@1, early containment @<=12)
                    # BOTH crashed score ($57k vs $71k): chasing weeds starves
                    # watering/planting. baseline's prio 3 (ignoring weeds) wins.
                    # Restored to baseline parity.
                    jobs.append(((x, y), "DIG", 3))

                # Phase 5 verdict: strict JIT (build ONLY for unplaced animals) was
        # benchmarked and REVERTED - purchase-wave latency shrank the herd
        # (wool 118 -> 69 units/game) and score fell $81,479 -> $74,982.
        # Empirically best: pens = animals ORDERED + PASTURE_BUFFER (2).
        # Purchases arrive in a continuous stream, so pens are ready just
        # before animals; the 2-tile buffer is the only empty-pen waste.
        # Geometry note: total pens can never sit full while an animal is
        # unplaced (pens > placed and pens = ordered+2 > animals >= placed),
        # so the count below (existing pens of ANY occupancy) is deadlock-free.
        build_target = min(PLAN["COW"] + PLAN["SHEEP"],
                           sum(animals_ordered.get(k, 0) for k in ("COW", "SHEEP")) + PASTURE_BUFFER)
        total_pastures = self._count_structs(tiles, "PASTURE")
        # Phase 4 fix: baseline's cap counted only EXISTING pastures and never
        # incremented while emitting, so every PASTURE_POS got a build job
        # (up to 28 pastures!) - ~10 tiles of permanent crop capacity burned.
        # pasture_jobs = existing + queued builds, so the cap actually binds.
        pasture_jobs = total_pastures
        for p in PASTURE_POS:
            t = tiles[p[1]][p[0]]
            if t is None and pasture_jobs < build_target:
                jobs.append((p, "BUILD_PASTURE", 2))
                pasture_jobs += 1
            elif isinstance(t, dict) and t.get("kind") == "PASTURE" and "animal" not in t:
                for a in ("COW", "SHEEP"):
                    if MarketEngine._unplaced_animal(invs, shed, a) > 0:
                        jobs.append((p, "PLACE", 2, a))
                        break

        coop_target = 1 if animals_ordered.get("GOOSE", 0) > 0 else 0
        if self._count_structs(tiles, "COOP") < coop_target:
            for p in COOP_POS:
                if tiles[p[1]][p[0]] is None:
                    jobs.append((p, "BUILD_COOP", 2))
        for p in COOP_POS:
            t = tiles[p[1]][p[0]]
            if isinstance(t, dict) and t.get("kind") == "COOP" and "animal" not in t:
                if MarketEngine._unplaced_animal(invs, shed, "GOOSE") > 0:
                    jobs.append((p, "PLACE", 2, "GOOSE"))

        active = {"WHEAT": True, "MELON": strategy.is_melon_season(day),
                  "STRAWBERRY": strategy.is_strawberry_season(day)}
        shed_tiles = set(SHED_TILES)
        plant_count = sum(1 for row in tiles for t in row
                          if isinstance(t, dict) and t.get("kind") == "PLANT")
        plant_target = strategy.plant_target(day)
        # Phase 4 verdict: center-outward plant emission (distance-sorted)
        # was benchmarked and REVERTED - it flipped the crop mix to melon
        # (peak plants 59.0 -> 53.8, avg $72,722 -> $71,767). baseline's row-major
        # emission + nearest-tie dispatch is the empirically best order;
        # the pasture cap fix (28 -> ordered+2) is kept separately.
        # Phase 6.4 verdict: center-out emission was gauged AGAIN (user
        # requested "use the center ring first") and REPRODUCED Phase 4's
        # loss exactly: avg $72,018 vs $81,607, strawberry plantings
        # 183 -> 60, day-15 cash $323, peak plants 55.1. Near-first put
        # day-0-13 melons on the best tiles and froze strawberry's field.
        # baseline row-major stays - the shed-adjacent ring belongs to the
        # fixed pasture positions already (the hierarchy IS implemented).
        # C1 (SELF-WHEAT SUPPLY): when ON, WHEAT leaves the row-major
        # rotation entirely and is planted ONLY on the near-shed plot
        # below. OFF => identical original tuple (bit-parity).
        _plant_crops = ("STRAWBERRY", "MELON", "WHEAT") \
            if not SELF_WHEAT_SUPPLY else ("STRAWBERRY", "MELON")
        for y in range(10):
            for x in range(10):
                if (x, y) in shed_tiles or tiles[y][x] == "LOCKED":
                    continue
                if tiles[y][x] is None:
                    if plant_count >= plant_target:
                        break
                    # Strawberry is the premium ongoing crop; let melon only fill
                    # an early cash-burst quota so it does not starve strawberry.
                    for crop in _plant_crops:
                        if not active.get(crop) or seeds.get(crop, 0) <= 0:
                            continue
                        if crop == "MELON" and melon_on_field >= melon_cap:
                            continue
                        # Maturity Tracker: skip crops whose first yield lands
                        # after the last playable day (day 29) - e.g. wheat
                        # planted on day 28 or strawberry planted after day 19
                        # can never be harvested, wasting seeds, tiles and labor.
                        if day + CROP_CONFIG[crop]["first_yield_day"] > LAST_PLAYABLE_DAY:
                            continue
                        jobs.append(((x, y), "PLANT", 2, crop))
                        plant_count += 1
                        if crop == "MELON":
                            melon_on_field += 1
                        break

        # C1 (SELF-WHEAT SUPPLY): grow wheat ONLY on empty tiles within
        # Chebyshev distance 1 of the shed, and ONLY while the core-crop
        # care load (strawberry water/harvest pending) is at or under the
        # cap - so wheat planting can never starve our_care. OFF => no-op.
        if SELF_WHEAT_SUPPLY and active.get("WHEAT"):
            berry_pending = sum(
                1 for row in tiles for t in row
                if isinstance(t, dict) and t.get("kind") == "PLANT"
                and t.get("crop") == "STRAWBERRY"
                and (not t.get("watered_today") or t.get("yield_units", 0) > 0)
            )
            if (berry_pending <= SELF_WHEAT_BERRY_LOAD_CAP
                    and day <= SELF_WHEAT_LAST_DAY
                    and seeds.get("WHEAT", 0) > 0
                    and day + CROP_CONFIG["WHEAT"]["first_yield_day"] <= LAST_PLAYABLE_DAY):
                near = set()
                for (sx, sy) in SHED_TILES:
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            px, py = sx + dx, sy + dy
                            if 0 <= px < 10 and 0 <= py < 10:
                                near.add((px, py))
                near -= set(SHED_TILES)      # shed itself is never plantable
                near -= set(PASTURE_POS)     # pasture slots are sacred
                wheat_plants = sum(
                    1 for row in tiles for t in row
                    if isinstance(t, dict) and t.get("kind") == "PLANT"
                    and t.get("crop") == "WHEAT"
                )
                for (px, py) in sorted(near,
                                       key=lambda p: abs(p[0] - 4) + abs(p[1] - 4)):
                    if wheat_plants >= SELF_WHEAT_MAX_TILES \
                            or plant_count >= plant_target:
                        break
                    if tiles[py][px] is None:
                        jobs.append(((px, py), "PLANT", 2, "WHEAT"))
                        plant_count += 1
                        wheat_plants += 1

        for u_idx, inv in enumerate(invs):
            depositable = [k for k, v in inv.items() if v > 0 and k not in ("WHEAT", "COW", "SHEEP", "GOOSE")]
            if inv.get("WHEAT", 0) > 6:
                depositable.append("WHEAT")
            if depositable:
                near = min(SHED_TILES, key=lambda s: abs(s[0]) + abs(s[1]))
                jobs.append((near, "DEPOSIT", 2, depositable[0], u_idx))

        # PATCH v18_plus (req2) REMOVED 2026-08-30: the final-5-days wind-down
        # filter (HARVEST/FEED/CARE only) was a RED gate (V18_PLUS_GATE.md) and
        # its planner branch is deleted so no dead flag can influence runs.
        # (BUILD_PASTURE/PLACE/COLLECT_FERTILIZER/WATER stays baseline allowed.)

        # BATCH-D29 (flag-OFF): on the season's last day only same-day
        # convertible work remains - HARVEST (sellable yield), DEPOSIT
        # (shed -> market via the d27+ dump loop) and COLLECT_FERTILIZER
        # (1/animal/day, sells). FEED/CARE bank d30+ value that can never
        # exist; WATER/PLANT grow d30+ yield; BUILD/PLACE/DIG spend labor
        # on dead capital. OFF path untouched.
        if D29_LIQUIDATE and day >= D29_LIQUIDATE_DAY:
            jobs = [j for j in jobs if j[1] in ("HARVEST", "DEPOSIT",
                                                "COLLECT_FERTILIZER")]
        jobs.sort(key=lambda j: j[2])
        return jobs

    def unit_action(self, pos, u_idx: int, jobs, used_jobs: Set, inv, shed) -> List[str]:
        """Pick a job for one unit and return its action list. Mirrors
        Agent._unit_action, including unit_task bookkeeping.

        2026-08-31 repair note: the 2026-08-30 session inserted an
        alternative "best job" selector here that returned a nested
        action format ([["MOVE", [x, y]]]) the entrypoint never emits,
        with the real dispatch body stranded below it as dead code and
        a never-cleared claim set that would have idled every unit
        within days. The selector is removed; the legacy dispatch body
        below is again the live path, plus the KAGG_SHED_FLOW-gated
        shed-run dedup (see module header)."""
        # Phase 5 verdict: clearing stale unit_task the moment its tile
        # stops emitting was benchmarked and REVERTED with the strict JIT
        # run (avg $78,272 vs the $81,479 Phase-4 baseline): redirecting a
        # worker mid-approach costs more trips than it saves (it abandons
        # near-complete walks for far jobs). baseline's approach affinity stays.
        #
        # SHED BATCHING: if this unit is standing on a shed tile with pending
        # batch pickups (queued when its primary shed run was dispatched),
        # drain the next one BEFORE normal dispatch.  This lets a single
        # shed visit satisfy multiple item needs (e.g. grab FERTILIZER while
        # already at the shed for WHEAT) instead of forcing a second trip.
        if SHED_BATCH and self._shed_batch_queue.get(u_idx):
            batch_action = self._drain_shed_batch(pos, u_idx, shed)
            if batch_action is not None:
                return batch_action
        task = self.unit_task.get(u_idx)
        task_tile = (task[0], task[1]) if task else None
        task_op = task[2] if task else None
        pick = None
        pick_prio = None
        for j in jobs:
            if j[1] == "DEPOSIT" and len(j) > 4 and j[4] != u_idx:
                continue
            if j[0] in used_jobs:
                continue
            if j[1] == "FEED" and inv.get("WHEAT", 0) <= 0 and shed.get("WHEAT", 0) <= 0:
                continue
            prio = j[2]
            if j[0] == task_tile:
                prio -= 100
            if j[1] == task_op:
                prio -= 30
            if pick is None or prio < pick_prio or (prio == pick_prio and self._prefer_tie(j, pick, pos)):
                pick = j
                pick_prio = prio
        if pick is None:
            return ["PASS"]
        target, op = pick[0], pick[1]
        if op == "DEPOSIT":
            # BATCH-D-DEP: walk to the unit's OWN nearest shed tile (the
            # legacy job tile is origin-nearest (4,4) for everyone).
            if DEPOSIT_NEAREST or MOVE_DISCIPLINE:
                target = min(SHED_TILES,
                             key=lambda s: abs(s[0] - pos[0]) + abs(s[1] - pos[1]))
                if MOVE_DISCIPLINE:
                    # shed-tile scatter: nearest free shed tile this tick
                    for s in sorted(SHED_TILES, key=lambda s:
                                    abs(s[0] - pos[0]) + abs(s[1] - pos[1])):
                        if tuple(s) not in used_jobs:
                            target = s
                            used_jobs.add(tuple(s))
                            break
            if pos == list(target) and inv.get(pick[3], 0) > 0:
                self.unit_task.pop(u_idx, None)
                return ["PLACE", pick[3], inv[pick[3]]]
            if inv.get(pick[3], 0) <= 0:
                return ["PASS"]
            self.unit_task.pop(u_idx, None)
            return self._step(pos, target)
        if op == "FEED" and inv.get("WHEAT", 0) <= 0:
            if shed.get("WHEAT", 0) > 0:
                if self._shed_grant("WHEAT", min(6, shed.get("WHEAT", 0)),
                                    u_idx, shed.get("WHEAT", 0)):
                    # SHED BATCHING: queue other shed-source items this unit
                    # also needs so they can be picked up during this visit.
                    if SHED_BATCH and u_idx not in self._shed_batch_queue:
                        batch = self._scan_for_batch_pickups(
                            "WHEAT", jobs, inv, shed)
                        if batch:
                            self._shed_batch_queue[u_idx] = batch
                    return self._go_to_shed_and_pickup(
                        pos, "WHEAT", min(6, shed.get("WHEAT", 0)), used_jobs, u_idx)
                # another unit owns the shed-run capacity this tick: take a
                # productive detour instead of re-approaching the shed tile
                # (the shed_pingpong / phantom-arrival source).
                return self._shed_flow_detour(pos, u_idx, jobs, used_jobs, inv)
            return ["PASS"]
        if op == "FERTILIZE" and inv.get("FERTILIZER", 0) <= 0:
            if shed.get("FERTILIZER", 0) > 0:
                if self._shed_grant("FERTILIZER", min(6, shed.get("FERTILIZER", 0)),
                                    u_idx, shed.get("FERTILIZER", 0)):
                    # SHED BATCHING: queue other shed-source items.
                    if SHED_BATCH and u_idx not in self._shed_batch_queue:
                        batch = self._scan_for_batch_pickups(
                            "FERTILIZER", jobs, inv, shed)
                        if batch:
                            self._shed_batch_queue[u_idx] = batch
                    return self._go_to_shed_and_pickup(
                        pos, "FERTILIZER", min(6, shed.get("FERTILIZER", 0)),
                        used_jobs, u_idx)
                return self._shed_flow_detour(pos, u_idx, jobs, used_jobs, inv)
            return ["PASS"]
        if op == "PLACE" and inv.get(pick[3], 0) <= 0:
            item = pick[3]
            if shed.get(item, 0) > 0:
                if self._shed_grant(item, 1, u_idx, shed.get(item, 0)):
                    # SHED BATCHING: queue other shed-source items.
                    if SHED_BATCH and u_idx not in self._shed_batch_queue:
                        batch = self._scan_for_batch_pickups(
                            item, jobs, inv, shed)
                        if batch:
                            self._shed_batch_queue[u_idx] = batch
                    return self._go_to_shed_and_pickup(pos, item, 1, used_jobs, u_idx)
                return self._shed_flow_detour(pos, u_idx, jobs, used_jobs, inv)
            return ["PASS"]
        if pos != list(target):
            if MOVE_DISCIPLINE or op in ("FEED", "CARE", "COLLECT_FERTILIZER",
                                         "HARVEST"):
                self.unit_task[u_idx] = tuple(target) + (op,)
            else:
                self.unit_task.pop(u_idx, None)
            used_jobs.add(pick[0])
            return self._step(pos, target)
        if MOVE_DISCIPLINE or op in ("FEED", "CARE", "COLLECT_FERTILIZER",
                                     "HARVEST"):
            self.unit_task[u_idx] = tuple(target) + (op,)
        else:
            self.unit_task.pop(u_idx, None)
        used_jobs.add(pick[0])
        if op == "PLACE":
            return ["PLACE", pick[3]]
        if op == "PLANT":
            return ["PLANT", pick[3]]
        return [op]

    def _prefer_tie(self, j, pick, pos) -> bool:
        """baseline tie-break between two equal-priority jobs: nearest distance."""
        return (abs(j[0][0] - pos[0]) + abs(j[0][1] - pos[1]) <
                abs(pick[0][0] - pos[0]) + abs(pick[0][1] - pos[1]))

    # ---------------------------------------------------------------
    # SHED BATCHING helpers (KAGG_SHED_BATCH)
    # ---------------------------------------------------------------
    def _scan_for_batch_pickups(self, primary_item: str, jobs,
                                inv, shed) -> List[Tuple[str, int]]:
        """Scan the live job pool for shed-source items the unit also needs
        so they can be picked up during the *same* shed visit as <primary_item>.

        Only items the unit lacks (``inv.get(item, 0) <= 0``) AND the shed
        holds (``shed.get(item, 0) > 0``) are queued.  The primary item is
        never re-added.  At most 2 bonus items are queued to keep carry-weight
        reasonable (matching the 4×4 inventory grid).

        Returns a list of ``(item, qty)`` tuples.
        """
        if not SHED_BATCH:
            return []
        batch = []
        shed_items_needed = set()
        for job in jobs:
            op = job[1]
            if op == "FEED" and inv.get("WHEAT", 0) <= 0:
                shed_items_needed.add("WHEAT")
            elif op == "FERTILIZE" and inv.get("FERTILIZER", 0) <= 0:
                shed_items_needed.add("FERTILIZER")
            elif op == "PLACE" and len(job) > 3 and inv.get(job[3], 0) <= 0:
                shed_items_needed.add(job[3])
        shed_items_needed.discard(primary_item)
        for item in shed_items_needed:
            if len(batch) >= 2:
                break
            stock = shed.get(item, 0)
            if stock <= 0:
                continue
            if item in ("COW", "SHEEP", "GOOSE"):
                batch.append((item, min(1, stock)))
            else:
                batch.append((item, min(6, stock)))
        return batch

    def _drain_shed_batch(self, pos, u_idx: int, shed) -> Optional[List[str]]:
        """If the unit is standing on a shed tile with pending batch pickups,
        process the next one.  Returns the action list if a batch pickup was
        performed, or ``None`` to fall through to normal dispatch.

        Each batch item is granted via ``_shed_grant`` and released via
        ``_shed_release`` so it interoperates with SHED_FLOW /
        MOVE_DISCIPLINE.  If a claim is denied the item is silently dropped
        from the queue and the next one is tried.
        """
        queue = self._shed_batch_queue.get(u_idx)
        if not queue:
            return None
        # Must be on a shed tile to perform a batch pickup.
        on_shed = any(tuple(pos) == tuple(s) for s in SHED_TILES)
        if not on_shed:
            return None
        while queue:
            item, qty = queue.pop(0)
            stock = shed.get(item, 0)
            if stock <= 0:
                continue
            actual_qty = min(qty, stock)
            if self._shed_grant(item, actual_qty, u_idx, stock):
                self._shed_release(item, u_idx)
                return ["PICKUP", item, actual_qty]
        # Queue exhausted (or all claims denied) — clean up.
        if u_idx in self._shed_batch_queue:
            del self._shed_batch_queue[u_idx]
        return None

    def _shed_grant(self, item: str, qty: int, u_idx: int, shed_stock: int) -> bool:
        """KAGG_SHED_FLOW / KAGG_MOVE_DISCIPLINE: may this unit START a shed
        run for <item> this tick?
          * both flags OFF (legacy): always True - every unit walks its own
            run, exactly like the monolith;
          * SHED_FLOW: one claimant per item; the OWNER passes its own claim;
          * MOVE_DISCIPLINE: capacity = max(1, stock // qty) concurrent
            runners per item. Dense sheds run in parallel, thin sheds
            serialize - nobody walks a phantom pickup and no 4-wide
            stampede forms on a single 6-unit stock."""
        if not (MOVE_DISCIPLINE or SHED_FLOW):
            return True
        if MOVE_DISCIPLINE:
            # v2 (2026-08-31 measurement): the capacity gate (stock//qty)
            # silently serialized the FEED/wheat pipeline -> herd starvation:
            # tile_ops -1,031, idle_pass +575, net -$24.7k/3-seeds on the
            # full-coverage audit, even though pingpong -257 and phantom -98.
            # WHEAT runs stay legacy free-for-all (feed throughput is sacred);
            # the win in this leverset comes from STICKY COMMITMENT + SHED
            # TILE SCATTER, not from throttling who may enter the shed.
            return True
        owner = self._shed_claim.get(item)
        if owner is None or owner == u_idx:
            self._shed_claim[item] = u_idx
            return True
        return False

    def _shed_release(self, item: str, u_idx: int):
        """Release a shed-run slot/claim when the unit arrives on the shed
        tile (PICKUP completes the run). NO-OP while both flags are OFF."""
        if MOVE_DISCIPLINE:
            active = self._shed_slots.get(item)
            if active and u_idx in active:
                active.remove(u_idx)
            if active is not None and not active:
                self._shed_slots.pop(item, None)
        elif SHED_FLOW:
            if self._shed_claim.get(item) == u_idx:
                self._shed_claim.pop(item, None)

    def _go_to_shed_and_pickup(self, pos, item: str, n: int,
                               used_jobs: Optional[Set] = None,
                               u_idx: int = None) -> List[str]:
        near = min(SHED_TILES, key=lambda s: abs(s[0] - pos[0]) + abs(s[1] - pos[1]))
        if MOVE_DISCIPLINE and used_jobs is not None:
            # shed-tile scatter: a unit ALREADY ON a shed tile picks up on
            # the spot (never walk AWAY from the shed to a "free" tile - that
            # is exactly the wasted movement this package is supposed to kill);
            # otherwise take the nearest shed tile not already targeted by
            # another unit THIS tick, marked so the next unit skips it.
            if not any(pos == list(s) for s in SHED_TILES):
                for s in sorted(SHED_TILES,
                                key=lambda s: abs(s[0] - pos[0]) + abs(s[1] - pos[1])):
                    if tuple(s) not in used_jobs:
                        near = s
                        used_jobs.add(tuple(s))
                        break
        if pos == list(near):
            # run complete -> release the slot/claim so the next waiting
            # unit can start its own (2026-08-31 fix: the first cut never
            # released, starving the whole pipeline).
            if MOVE_DISCIPLINE or SHED_FLOW:
                self._shed_release(item, u_idx)
            return ["PICKUP", item, n]
        return self._step(pos, near)

    def _shed_flow_detour(self, pos, u_idx: int, jobs, used_jobs: Set,
                          inv) -> List[str]:
        """KAGG_SHED_FLOW: productive detour for a unit blocked from a
        shed run another unit already owns this tick.

        Instead of orbiting the contested shed tile (the audit's
        shed_pingpong + phantom-arrival source), the blocked unit commits
        (unit_task + used_jobs, exactly like the legacy dispatch body) to
        the nearest free, EXECUTABLE, non-shed job and works it until the
        claim releases at the owner's PICKUP. Only jobs executable RIGHT
        NOW qualify - a detour to a job the unit cannot perform (FEED
        without wheat in hand, PLACE without the animal, FERTILIZE
        without fertilizer, DEPOSIT, anything on a shed tile) would just
        relocate the idling. With no such job the unit holds ground.
        """
        shed_tiles = set(SHED_TILES)
        best = None
        best_key = None
        for j in jobs:
            if j[0] in used_jobs:
                continue
            op = j[1]
            if op == "DEPOSIT" or tuple(j[0]) in shed_tiles:
                continue   # shed trips are the contested zone, never a detour
            if op == "FEED" and inv.get("WHEAT", 0) <= 0:
                continue   # unexecutable without wheat in hand
            if op == "FERTILIZE" and inv.get("FERTILIZER", 0) <= 0:
                continue
            if op == "PLACE" and inv.get(j[3], 0) <= 0:
                continue
            key = (j[2], abs(j[0][0] - pos[0]) + abs(j[0][1] - pos[1]))
            if best is None or key < best_key:
                best = j
                best_key = key
        if best is None:
            # nothing executable to progress toward: hold ground instead
            # of re-approaching the shed tile another unit owns.
            return ["PASS"]
        target, op = best[0], best[1]
        used_jobs.add(target)
        # v2 (2026-08-31): the detour commitment is STICKY for EVERY op.
        # The first cut persisted unit_task only for the 4 affinity ops
        # and popped it for WATER/PLANT - the 3-seed measurement then
        # showed the blocked unit re-rolling to FEED every tick (shed
        # block -> new detour -> churn: idle_pass 292->569, tile_ops
        # -206, -$13.7k on s1). A persisted task feeds the -100/-30
        # affinity discounts in the NEXT dispatch, so the unit FINISHES
        # its detour before re-joining the shed queue (the task clears
        # naturally at the day rollover / when the job stops emitting).
        self.unit_task[u_idx] = tuple(target) + (op,)
        if pos == list(target):
            if op == "PLACE":
                return ["PLACE", best[3]]
            if op == "PLANT":
                return ["PLANT", best[3]]
            return [op]
        return self._step(pos, target)

    def _step(self, pos, target) -> List[str]:
        tx, ty = target
        fx, fy = pos
        if fx != tx:
            return ["EAST" if tx > fx else "WEST"]
        if fy != ty:
            return ["SOUTH" if ty > fy else "NORTH"]
        return ["PASS"]


# Global instance
planner = FarmPlanner()
