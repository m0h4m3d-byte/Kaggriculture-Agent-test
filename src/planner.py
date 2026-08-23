"""
planner.py - Farm planner ported VERBATIM from src/main.py (v11 monolith).

Ports Agent._collect_jobs + Agent._unit_action + Agent._go_to_shed_and_pickup
+ Agent._step + Agent._count_structs. Deliberate divergences from the frozen
monolith are documented below (Phase 3 maturity gate, Phase 4 layout); the
market side (hiring/seeds/land/sell) stays step-identical to v11 and is
pinned by tests/test_market_parity.py.

Design notes:
  * Jobs and actions keep the monolith's RAW formats (job tuples, action
    lists) - no Task wrapper - to keep the port line-for-line.
  * _step is the monolith's x-first stepper (main.py:388-395). The separate
    navigation.get_direction (axis-dominant) is intentionally NOT used here.
  * Crop readiness uses CROP_CONFIG (constants.py) whose "first_yield_day" /
    "is_ongoing" match the monolith's CROPS["fy"] / ["ongoing"] exactly.

Phase 1 & 2 experiments (all benchmarked, ALL reverted to v11):
  * Row-by-row planting          : peak plants 49 vs 60, no score gain  -> REVERTED
  * DIG priority 1 / containment : -$14k (chasing weeds starves watering) -> REVERTED
  * Hire law 2+day/3             : hands reset daily -> -$45k           -> REVERTED
  * Worker specialization (x2)   : -$11k..-$20k (locked-in animal units,
                                   half the planting/watering)          -> REVERTED
v11's global priority pool is the empirically best allocator.

Phase 4 (competitor-replay-driven, benchmark-gated):
  * Pasture reduction     : build buffer 4 -> 2 (PASTURE_BUFFER) and the
    v11 cap fixed (it never incremented while emitting, so all 28 pasture
    positions were built, burning ~10 tiles of permanent crop capacity).
    Peak herd measured 11-12 vs the 18-tile plan - every freed tile is
    crop capacity.
  * Center-outward emission TRIED and REVERTED: sorted plant emission
    flooded the field with melons (short season 0-13), peak plants
    59.0 -> 53.8 and avg $72,722 -> $71,767. v11 row-major + nearest-tie
    stays as the empirically best field order.
  * Hiring stays v11 (min(12, 3+day)) - already >= 5 workers by day 3 vs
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
    more trips than it saves; v11's approach affinity stays.
"""

from typing import Dict, List, Optional, Set, Tuple

from src.constants import (
    CROP_CONFIG, SHED_TILES, PASTURE_POS, COOP_POS,
)
from src.economy import PLAN, PASTURE_BUFFER, MarketEngine
from src.strategy import strategy
import src.wheat_engine as wheat_engine

# ============================================================
# Phase 3: Maturity Tracker
# ============================================================
# The season is 30 days (obs day 0..29). A crop planted on day d can first
# be harvested from day d + first_yield_day, so any planting with
# d + first_yield_day > LAST_PLAYABLE_DAY can never yield (v11 wasted seeds,
# tiles and labor: wheat planted day 28, strawberry planted days 20-22).
LAST_PLAYABLE_DAY = 29


# H2 (Phase 5, 2026-08): MELON EARLY EXIT. Ready melons get a harvest
# priority boost (1 vs 2) while the melon price is at the season peak
# (>= MELON_EARLY_PRICE, replay-measured d10-13: 271/272/245/213), so the
# units reach the shed and sell through the existing economy gate
# (price >= 30 or day >= 12) on the ready day instead of trickling out
# afterwards. Probe: does the earlier exit relieve shed pressure and
# protect higher-value resources (milk/wool/fert/berry)? No economy change.
MELON_EARLY_EXIT = False  # H2 toggle
MELON_EARLY_PRICE = 200
MELON_EARLY_PRIORITY = 1  # above WATER/PLANT/DEPOSIT (2), below FEED (0)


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

    def on_day(self, day: int):
        """Roll over the day; a fresh game (day 0) resets everything."""
        if day != self.day:
            self.day = day
            self.unit_task = {}

    @staticmethod
    def _count_structs(tiles, kind: str) -> int:
        return sum(1 for row in tiles for t in row
                   if isinstance(t, dict) and t.get("kind") == kind)

    def collect_jobs(self, day: int, tiles, shed, seeds, invs,
                     animals_ordered: Dict[str, int], prices=None) -> List[tuple]:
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
                        prio = 2
                        if t["crop"] == "MELON" and MELON_EARLY_EXIT and prices is not None \
                                and prices.get("MELON", 250) >= MELON_EARLY_PRICE:
                            prio = MELON_EARLY_PRIORITY
                        jobs.append((pos, "HARVEST", prio))
                    elif not t.get("watered_today"):
                        jobs.append((pos, "WATER", 2))
                    if t.get("fertilized_until_day", -1) < day:
                        # Phase 13: allow fertilize ONE day before first
                        # yield - an application on day fy-1 keeps the tile
                        # fertilized through the first TWO production events
                        # (+2 vs +1 each, ~+2 berries per fert on
                        # strawberry), which the fy-gate missed by one day.
                        # Phase 14 (v15): priority 5 -> 2 was tried and
                        # REVERTED (83-game run: avg $68,219 -> $51,791).
                        # Fert at 2 floods the queue with 45 refills at the
                        # same priority as WATER/PLANT; the dispatcher's
                        # nearest-tie starves planting and watering, cash
                        # flow collapses (Phase-1 lesson repeats). v11's
                        # priority 5 (field otherwise idle) is the
                        # empirically best allocator - fert applies when
                        # hands are free, never at the field's expense.
                        if cd["is_ongoing"] or (t["crop"] == "WHEAT"
                                                and wheat_engine.ENABLED
                                                and day >= wheat_engine.WHEAT_ENGINE_DAY):
                            if age >= cd["first_yield_day"] - 1:
                                jobs.append((pos, "FERTILIZE", 5))
                elif isinstance(t, dict) and t.get("kind") == "WEED":
                    # Phase 1: DIG@1 crashed. P10: DIG@2 causes -4k to -13k on
                    # seeds 12/15/21 (workers diverted from watering/harvesting).
                    # v11's prio 3 confirmed optimal — weeds are an accepted cost.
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
        # Phase 4 fix: v11's cap counted only EXISTING pastures and never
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
        # (peak plants 59.0 -> 53.8, avg $72,722 -> $71,767). v11's row-major
        # emission + nearest-tie dispatch is the empirically best order;
        # the pasture cap fix (28 -> ordered+2) is kept separately.
        # Phase 6.4 verdict: center-out emission was gauged AGAIN (user
        # requested "use the center ring first") and REPRODUCED Phase 4's
        # loss exactly: avg $72,018 vs $81,607, strawberry plantings
        # 183 -> 60, day-15 cash $323, peak plants 55.1. Near-first put
        # day-0-13 melons on the best tiles and froze strawberry's field.
        # v11 row-major stays - the shed-adjacent ring belongs to the
        # fixed pasture positions already (the hierarchy IS implemented).
        # Wheat Engine (experiment): from day 14 the reserved zone is
        # scanned FIRST so its field is planted before the strawberry/
        # melon budget fills the board (without this the zone starves -
        # row-major emits it after rows 0-4 hit the plant target).
        if wheat_engine.ENABLED and day >= wheat_engine.WHEAT_ENGINE_DAY:
            scan = list(wheat_engine.WHEAT_ZONE)
            scan += [(x, y) for y in range(10) for x in range(10)
                     if (x, y) not in wheat_engine.WHEAT_ZONE_SET]
        else:
            scan = [(x, y) for y in range(10) for x in range(10)]
        for (x, y) in scan:
            if (x, y) in shed_tiles or tiles[y][x] == "LOCKED":
                continue
            # Wheat Engine: the reserved zone must stay EMPTY until the
            # engine day - otherwise the day-6+ strawberry wave fills it
            # (NE unlocks first) and the field is unreclaimable until the
            # strawberries die around day 24.
            if wheat_engine.ENABLED and day < wheat_engine.WHEAT_ENGINE_DAY \
                    and (x, y) in wheat_engine.WHEAT_ZONE_SET:
                continue
            if tiles[y][x] is None:
                if plant_count >= plant_target:
                    break
                if (x, y) in wheat_engine.WHEAT_ZONE_SET \
                        and wheat_engine.ENABLED and day >= wheat_engine.WHEAT_ENGINE_DAY:
                    crops = ("WHEAT", "STRAWBERRY", "MELON")
                else:
                    # P10 tested wheat-first at d17+: -1242 mean (displaces strawberry
                    # which yields $480/tile vs wheat $150). v11 order confirmed optimal.
                    crops = ("STRAWBERRY", "MELON", "WHEAT")
                # Strawberry is the premium ongoing crop; let melon only fill
                # an early cash-burst quota so it does not starve strawberry.
                for crop in crops:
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

        for u_idx, inv in enumerate(invs):
            depositable = [k for k, v in inv.items() if v > 0 and k not in ("WHEAT", "COW", "SHEEP", "GOOSE")]
            if inv.get("WHEAT", 0) > 6:
                depositable.append("WHEAT")
            if depositable:
                near = min(SHED_TILES, key=lambda s: abs(s[0]) + abs(s[1]))
                jobs.append((near, "DEPOSIT", 2, depositable[0], u_idx))
        jobs.sort(key=lambda j: j[2])
        return jobs

    def unit_action(self, pos, u_idx: int, jobs, used_jobs: Set, inv, shed) -> List[str]:
        """Pick a job for one unit and return its action list. Mirrors
        Agent._unit_action, including unit_task bookkeeping."""
        # Phase 5 verdict: clearing stale unit_task the moment its tile
        # stops emitting was benchmarked and REVERTED with the strict JIT
        # run (avg $78,272 vs the $81,479 Phase-4 baseline): redirecting a
        # worker mid-approach costs more trips than it saves (it abandons
        # near-complete walks for far jobs). v11's approach affinity stays.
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
            if pos == list(target) and inv.get(pick[3], 0) > 0:
                self.unit_task.pop(u_idx, None)
                return ["PLACE", pick[3], inv[pick[3]]]
            if inv.get(pick[3], 0) <= 0:
                return ["PASS"]
            self.unit_task.pop(u_idx, None)
            return self._step(pos, target)
        if op == "FEED" and inv.get("WHEAT", 0) <= 0:
            if shed.get("WHEAT", 0) > 0:
                return self._go_to_shed_and_pickup(pos, "WHEAT", min(6, shed.get("WHEAT", 0)))
            return ["PASS"]
        if op == "FERTILIZE" and inv.get("FERTILIZER", 0) <= 0:
            if shed.get("FERTILIZER", 0) > 0:
                return self._go_to_shed_and_pickup(pos, "FERTILIZER", min(6, shed.get("FERTILIZER", 0)))
            return ["PASS"]
        if op == "PLACE" and inv.get(pick[3], 0) <= 0:
            if shed.get(pick[3], 0) > 0:
                return self._go_to_shed_and_pickup(pos, pick[3], 1)
            return ["PASS"]
        if pos != list(target):
            if op in ("FEED", "CARE", "COLLECT_FERTILIZER", "HARVEST"):
                self.unit_task[u_idx] = tuple(target) + (op,)
            else:
                self.unit_task.pop(u_idx, None)
            used_jobs.add(pick[0])
            return self._step(pos, target)
        if op in ("FEED", "CARE", "COLLECT_FERTILIZER", "HARVEST"):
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
        """v11 tie-break between two equal-priority jobs: nearest distance."""
        return (abs(j[0][0] - pos[0]) + abs(j[0][1] - pos[1]) <
                abs(pick[0][0] - pos[0]) + abs(pick[0][1] - pos[1]))

    def _go_to_shed_and_pickup(self, pos, item: str, n: int) -> List[str]:
        near = min(SHED_TILES, key=lambda s: abs(s[0] - pos[0]) + abs(s[1] - pos[1]))
        if pos == list(near):
            return ["PICKUP", item, n]
        return self._step(pos, near)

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