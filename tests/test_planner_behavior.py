"""
test_planner_behavior.py - Targeted tests pinning the v11 planner rules in
src/planner.py after all Phase 1/2 experiments were benchmarked and reverted.

Experiment history (all measured on the 83-game benchmark, ALL REVERTED):
  * row-by-row planting      : peak plants 49 vs 60 -> reverted
  * DIG priority 1           : -$14k               -> reverted
  * early weed containment   : -$14k               -> reverted
  * hire law (2 + day/3)     : -$45k (hands reset daily) -> reverted
  * worker specialization x2 : -$11k..-$20k        -> reverted

These tests pin the restored v11 deterministic rules:
  * all job ties          -> nearest distance
  * harvest -> plant sync : a harvested tile is immediately replanted
  * dig -> plant sync     : a dug weed tile is replanted in place
    (weed removal is a side effect of planting; DIG stays prio 3)
  * plant jobs            -> capped at the day's plant target (75)

Phase 3/4/5 additions pinned here (benchmark-gated, see src/planner.py):
  * maturity tracker      : no planting whose first yield lands after day 29
  * pasture build cap     : Phase 4 fixed the v11 cap (never incremented
    while emitting -> all 28 positions built). Phase 5 strict JIT (build
    only for unplaced animals) was benchmarked and REVERTED: herd shrank,
    $81,479 -> $74,982; ordered + 2 buffer stays
  * center-outward emission was tried in Phase 4 and REVERTED (melons
    flooded the field, peak plants 59.0 -> 53.8); row-major stays.
    Phase 6.4 re-gauged it and replicated the loss exactly: avg $72,018
    vs $81,607, strawberry plantings 183 -> 60, day-15 cash $323.
    v11 row-major emission stays - the shed-adjacent ring belongs to the
    fixed pasture positions (the center-first hierarchy IS the layout)
  * stale unit_task       : tried clearing a committed task the moment its
    tile stops emitting (Phase 5); benchmarked NEGATIVE with JIT ($78,272)
    and reverted - mid-approach redirection costs more than it saves
  * pasture build cap     : Phase 4 fixed the v11 cap (never incremented
    while emitting -> all 28 positions built). Phase 5 strict JIT (build
    only for unplaced animals) was benchmarked and REVERTED: herd shrank,
    $81,479 -> $74,982; ordered + 2 buffer stays

Usage:
    python tests/test_planner_behavior.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.planner import FarmPlanner
from src.constants import PASTURE_POS

def check(name, got, expected):
    """Assert immediately (see test_strategy_parity.py: the old FAILURES
    accumulation reported green under pytest despite real mismatches)."""
    assert got == expected, f"{name}: got {got!r}, expected {expected!r}"


def planner_on(day=0):
    p = FarmPlanner()
    p.on_day(day)
    return p


# ---------------- v11 nearest tie-break ----------------

def test_plant_tie_prefers_nearest():
    """Unit at (5,5): plant at (5,4) is closer than plant at (4,3)."""
    p = planner_on()
    jobs = [((4, 3), "PLANT", 2, "WHEAT"),  # dist 2
            ((5, 4), "PLANT", 2, "WHEAT")]  # dist 1 <- nearest
    act = p.unit_action([5, 5], 0, jobs, set(), {}, {})
    check("PLANT tie -> nearest (moves NORTH toward (5,4))", act, ["NORTH"])


def test_plant_tie_falls_back_when_equal():
    """Equal-distance plants keep list order (first in queue wins)."""
    p = planner_on()
    jobs = [((4, 5), "PLANT", 2, "WHEAT"),  # dist 1
            ((5, 4), "PLANT", 2, "WHEAT")]  # dist 1, later in list
    act = p.unit_action([5, 5], 0, jobs, set(), {}, {})
    check("equal-distance tie -> first in queue (moves WEST)", act, ["WEST"])


def test_non_plant_tie_keeps_nearest():
    p = planner_on()
    jobs = [((5, 4), "HARVEST", 2),   # dist 1 from (5,5)
            ((3, 4), "HARVEST", 2)]   # dist 2
    act = p.unit_action([5, 5], 0, jobs, set(), {}, {})
    check("HARVEST tie -> nearest (moves NORTH)", act, ["NORTH"])


def test_mixed_tie_keeps_nearest():
    """WATER vs PLANT tie must keep the v11 nearest rule."""
    p = planner_on()
    jobs = [((5, 4), "WATER", 2),     # dist 1 from (5,5)
            ((0, 0), "PLANT", 2, "WHEAT")]  # dist 10
    act = p.unit_action([5, 5], 0, jobs, set(), {}, {})
    check("WATER(nearest) beats far PLANT (moves NORTH)", act, ["NORTH"])


def test_feed_highest_priority():
    """FEED (prio 0) beats any prio-2 job regardless of distance."""
    p = planner_on()
    jobs = [((0, 0), "PLANT", 2, "WHEAT"),   # dist 0, farm
            ((3, 3), "FEED", 0)]             # dist 6, but prio 0
    act = p.unit_action([0, 0], 0, jobs, set(), {"WHEAT": 3}, {})
    check("FEED beats PLANT (moves EAST toward feed)", act, ["EAST"])


# ---------------- harvest / dig -> plant sync ----------------

def build_board(ready_at):
    """10x10 board: 18 pre-built pastures (satisfies build_target), a READY
    wheat plant at `ready_at`, everything else empty."""
    tiles = [[None for _ in range(10)] for _ in range(10)]
    for x, y in PASTURE_POS[:18]:
        tiles[y][x] = {"kind": "PASTURE"}
    x, y = ready_at
    tiles[y][x] = {"kind": "PLANT", "crop": "WHEAT", "planted_day": 0,
                   "yield_units": 1, "watered_today": True,
                   "fertilized_until_day": -1}
    return tiles


def test_harvest_then_replant_same_tile():
    p = planner_on(day=2)
    tiles = build_board((0, 0))
    shed = {}
    animals = {"COW": 0, "SHEEP": 0, "GOOSE": 0}

    # 1) ready plant is harvested first (no seeds -> no plant jobs)
    jobs = p.collect_jobs(2, tiles, shed, {"WHEAT": 0}, [{}], animals)
    act = p.unit_action([0, 0], 0, jobs, set(), {}, shed)
    check("ready plant -> HARVEST", act, ["HARVEST"])

    # 2) harvested tile is replanted in place
    tiles[0][0] = None
    jobs = p.collect_jobs(2, tiles, shed, {"WHEAT": 10}, [{}], animals)
    act = p.unit_action([0, 0], 0, jobs, set(), {}, shed)
    check("harvested tile replanted (0,0)", act, ["PLANT", "WHEAT"])


def test_dig_then_plant_same_tile():
    """Weed removal is a planting side effect: the weed tile gets a DIG job
    (prio 3, v11); once dug (tile becomes empty) the SAME tile gets the
    PLANT job - the sequence of a unit digging then planting in place."""
    p = planner_on(day=5)
    tiles = [[None for _ in range(10)] for _ in range(10)]
    # inside the 75-tile plant emission window (row-major)
    tiles[6][6] = {"kind": "WEED"}
    animals = {"COW": 0, "SHEEP": 0, "GOOSE": 0}

    # 1) the weed tile has a DIG job
    jobs = p.collect_jobs(5, tiles, {}, {"WHEAT": 100}, [{}], animals)
    digs = [(j[0], j[1], j[2]) for j in jobs if j[1] == "DIG"]
    check("weed tile has DIG job (prio 3)", digs, [((6, 6), "DIG", 3)])

    # 2) after the dig, the same tile is planted in place
    tiles[6][6] = None
    jobs = p.collect_jobs(5, tiles, {}, {"WHEAT": 100}, [{}], animals)
    plants_at_weed = [(j[0], j[1]) for j in jobs
                      if j[1] == "PLANT" and j[0] == (6, 6)]
    check("dug weed tile replanted (6,6)", plants_at_weed, [((6, 6), "PLANT")])


# ---------------- structural smoke ----------------

def test_maturity_tracker_gates_late_planting():
    """Phase 3 Maturity Tracker: crops whose first yield lands after the
    last playable day (29) must not be planted (wasted seeds/tiles/labor).
    WHEAT fy=2 -> ok until day 27; STRAWBERRY fy=10 -> ok until day 19."""
    from src.planner import expected_ready_day, LAST_PLAYABLE_DAY
    animals = {"COW": 0, "SHEEP": 0, "GOOSE": 0}

    check("wheat planted d27 matures d29",
          expected_ready_day("WHEAT", 27), 29)
    check("wheat planted d28 matures past end",
          expected_ready_day("WHEAT", 28), 30)
    check("strawberry planted d19 matures d29",
          expected_ready_day("STRAWBERRY", 19), 29)
    check("strawberry planted d20 matures past end",
          expected_ready_day("STRAWBERRY", 20), 30)

    # day 28: wheat plant jobs must NOT appear (28 + 2 > 29)
    p = planner_on(day=28)
    tiles = [[None for _ in range(10)] for _ in range(10)]
    jobs = p.collect_jobs(28, tiles, {}, {"WHEAT": 100}, [{}], animals)
    wheats = [j for j in jobs if j[1] == "PLANT" and j[3] == "WHEAT"]
    check("day 28: no wheat plant jobs", len(wheats), 0)

    # day 21: strawberry plant jobs must NOT appear (21 + 10 > 29)
    p = planner_on(day=21)
    jobs = p.collect_jobs(21, tiles, {}, {"STRAWBERRY": 100, "WHEAT": 100}, [{}], animals)
    straws = [j for j in jobs if j[1] == "PLANT" and j[3] == "STRAWBERRY"]
    check("day 21: no strawberry plant jobs", len(straws), 0)

    # day 19: strawberry still allowed (19 + 10 == 29)
    p = planner_on(day=19)
    jobs = p.collect_jobs(19, tiles, {}, {"STRAWBERRY": 100, "WHEAT": 100}, [{}], animals)
    straws = [j for j in jobs if j[1] == "PLANT" and j[3] == "STRAWBERRY"]
    check("day 19: strawberry plant jobs allowed", len(straws) > 0, True)


def test_plant_jobs_respect_plant_target():
    """collect_jobs must not emit more PLANT jobs than the day's target."""
    p = planner_on(day=5)
    tiles = [[None for _ in range(10)] for _ in range(10)]
    jobs = p.collect_jobs(5, tiles, {}, {"WHEAT": 100}, [{}],
                          {"COW": 0, "SHEEP": 0, "GOOSE": 0})
    plants = [j for j in jobs if j[1] == "PLANT"]
    check("plant jobs <= 75 target", len(plants) <= 75, True)


def test_pasture_build_capped_by_ordered_plus_buffer():
    """Phase 4/5: pasture builds are capped at animals_ORDERED +
    PASTURE_BUFFER (2). Strict JIT (build ONLY for unplaced) was measured
    and reverted: purchase latency shrank the herd, $81,479 -> $74,982."""
    from src.economy import PASTURE_BUFFER
    p = planner_on(day=5)
    tiles = [[None for _ in range(10)] for _ in range(10)]

    jobs = p.collect_jobs(5, tiles, {}, {"WHEAT": 100}, [{}],
                          {"COW": 0, "SHEEP": 0, "GOOSE": 0})
    builds = [j for j in jobs if j[1] == "BUILD_PASTURE"]
    check("no animals ordered -> builds == PASTURE_BUFFER",
          len(builds), PASTURE_BUFFER)

    jobs = p.collect_jobs(5, tiles, {}, {"WHEAT": 100}, [{}],
                          {"COW": 3, "SHEEP": 2, "GOOSE": 0})
    builds = [j for j in jobs if j[1] == "BUILD_PASTURE"]
    check("5 animals ordered -> builds == 5 + PASTURE_BUFFER",
          len(builds), 5 + PASTURE_BUFFER)

    # deadlock-free geometry: a full pen can never stall the pipeline
    # (pens = ordered+2 > animals >= placed, so an unplaced animal always
    # has a build to fill)
    tiles[3][3] = {"kind": "PASTURE", "animal": "COW"}
    jobs = p.collect_jobs(5, tiles, {"COW": 1}, {"WHEAT": 100}, [{}],
                          {"COW": 1, "SHEEP": 0, "GOOSE": 0})
    builds = [j for j in jobs if j[1] == "BUILD_PASTURE"]
    check("occupied pen + pending animal -> builds continue",
          len(builds) > 0, True)


def test_dig_priority_v11_parity():
    """DIG stays at v11's prio 3 (weed-war experiments reverted)."""
    p = planner_on(day=10)
    tiles = [[None for _ in range(10)] for _ in range(10)]
    tiles[0][0] = {"kind": "WEED"}
    jobs = p.collect_jobs(10, tiles, {}, {"WHEAT": 100}, [{}],
                          {"COW": 0, "SHEEP": 0, "GOOSE": 0})
    digs = [j for j in jobs if j[1] == "DIG"]
    check("DIG job present", len(digs), 1)
    check("DIG priority == 3 (v11 parity)", digs[0][2], 3)


def main():
    test_plant_tie_prefers_nearest()
    test_plant_tie_falls_back_when_equal()
    test_non_plant_tie_keeps_nearest()
    test_mixed_tie_keeps_nearest()
    test_feed_highest_priority()
    test_harvest_then_replant_same_tile()
    test_dig_then_plant_same_tile()
    test_plant_jobs_respect_plant_target()
    test_dig_priority_v11_parity()
    test_maturity_tracker_gates_late_planting()
    test_pasture_build_capped_by_ordered_plus_buffer()

    # All asserts already passed if we reach this line.
    print("PLANNER BEHAVIOR OK - v11 rules restored after Phase 1/2 reverts.")


if __name__ == "__main__":
    main()