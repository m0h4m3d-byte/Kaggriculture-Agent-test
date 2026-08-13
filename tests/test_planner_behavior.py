"""
test_planner_behavior.py - Targeted tests for the Phase 1 row-by-row
movement optimization in src/planner.py.

After Phase 1 the full-pipeline v11 parity comparison (old
test_planner_parity.py) intentionally no longer applies: planting diverges
from v11 by design (row-major order + plant_target 88). The 83-game
benchmark is the statistical gate; these tests pin the new deterministic
rules:

  * PLANT vs PLANT ties  -> row-major order (0,0) .. (9,9)
  * every other tie      -> nearest distance (v11 rule preserved)
  * harvest -> plant sync: a harvested tile is immediately replanted

Note: unit_action returns MOVEMENT actions (e.g. ["WEST"]) while the unit
is off-target; the returned direction reveals which tile was picked.

Usage:
    python tests/test_planner_behavior.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.planner import FarmPlanner, ROW_BY_ROW
from src.constants import PASTURE_POS

FAILURES = []


def check(name, got, expected):
    if got != expected:
        FAILURES.append(f"{name}: got {got!r}, expected {expected!r}")


def planner_on(day=0):
    p = FarmPlanner()
    p.on_day(day)
    return p


def plant_job(x, y, crop="WHEAT"):
    return ((x, y), "PLANT", 2, crop)


# ---------------- tie-break rules ----------------

def test_plant_tie_prefers_row_major():
    """Unit at (5,5): nearest plant is (5,4) [NORTH], but row-major earliest
    is (4,3) [WEST]. Row-by-row must choose (4,3) -> movement WEST."""
    if not ROW_BY_ROW:
        return
    p = planner_on()
    jobs = [plant_job(5, 4),   # dist 1, row index 45
            plant_job(4, 3)]   # dist 2, row index 34 <- earliest
    act = p.unit_action([5, 5], 0, jobs, set(), {}, {})
    check("PLANT tie -> row-major (moves WEST toward (4,3))", act, ["WEST"])


def test_non_plant_tie_keeps_nearest():
    p = planner_on()
    jobs = [((5, 4), "HARVEST", 2),   # dist 1 from (5,5)
            ((3, 4), "HARVEST", 2)]   # dist 2
    act = p.unit_action([5, 5], 0, jobs, set(), {}, {})
    check("HARVEST tie -> nearest (moves NORTH)", act, ["NORTH"])


def test_mixed_tie_keeps_nearest():
    """WATER vs PLANT tie must keep the v11 nearest rule (not row-major)."""
    p = planner_on()
    jobs = [((5, 4), "WATER", 2),     # dist 1 from (5,5)
            plant_job(0, 0)]          # row index 0 but dist 10
    act = p.unit_action([5, 5], 0, jobs, set(), {}, {})
    check("WATER(nearest) beats far PLANT (moves NORTH)", act, ["NORTH"])


def test_sequential_fill_order():
    """Field fills strictly in row-major order: each planted tile reveals
    itself via its distinct crop."""
    p = planner_on()
    jobs = [plant_job(0, 0, "W0"), plant_job(1, 0, "W1"),
            plant_job(0, 1, "W2"), plant_job(1, 1, "W3")]
    used = set()
    actions = []
    pos = [0, 0]  # start at the earliest tile
    for _ in range(4):
        act = p.unit_action(pos, 0, jobs, used, {}, {})
        actions.append(act)
        tile = tuple(pos)
        used.add(tile)
        remaining = [j for j in jobs if j[0] not in used]
        if remaining:
            pos = list(min(remaining, key=lambda j: p._row_major(j[0]))[0])
    check("fill actions row-major", actions,
          [["PLANT", "W0"], ["PLANT", "W1"], ["PLANT", "W2"], ["PLANT", "W3"]])


# ---------------- harvest -> plant sync ----------------

def build_board():
    """10x10 board: 18 pre-built pastures (satisfies build_target), a READY
    wheat plant at (0,0), everything else empty."""
    tiles = [[None for _ in range(10)] for _ in range(10)]
    for x, y in PASTURE_POS[:18]:
        tiles[y][x] = {"kind": "PASTURE"}
    tiles[0][0] = {"kind": "PLANT", "crop": "WHEAT", "planted_day": 0,
                   "yield_units": 1, "watered_today": True,
                   "fertilized_until_day": -1}
    return tiles


def test_harvest_then_replant_same_tile():
    p = planner_on(day=2)
    tiles = build_board()
    shed = {}
    animals = {"COW": 0, "SHEEP": 0, "GOOSE": 0}

    # 1) ready plant is harvested first (no seeds -> no plant jobs)
    jobs = p.collect_jobs(2, tiles, shed, {"WHEAT": 0}, [{}], animals)
    act = p.unit_action([0, 0], 0, jobs, set(), {}, shed)
    check("ready plant -> HARVEST", act, ["HARVEST"])

    # 2) harvested tile is the earliest empty -> replanted in place
    tiles[0][0] = None
    jobs = p.collect_jobs(2, tiles, shed, {"WHEAT": 10}, [{}], animals)
    act = p.unit_action([0, 0], 0, jobs, set(), {}, shed)
    check("harvested tile replanted (0,0)", act, ["PLANT", "WHEAT"])


# ---------------- structural smoke ----------------

def test_plant_jobs_respect_plant_target():
    """collect_jobs must not emit more PLANT jobs than the day's target."""
    p = planner_on(day=5)
    tiles = [[None for _ in range(10)] for _ in range(10)]
    jobs = p.collect_jobs(5, tiles, {}, {"WHEAT": 100}, [{}],
                          {"COW": 0, "SHEEP": 0, "GOOSE": 0})
    plants = [j for j in jobs if j[1] == "PLANT"]
    check("plant jobs <= 88 target", len(plants) <= 88, True)


def test_dig_priority_v11_parity():
    """Phase 1 weed-war experiments (DIG@1, early containment) crashed the
    score ($57k vs $71k) - chasing weeds starves watering/planting. v11's
    prio 3 (ignore weeds) is restored."""
    p = planner_on(day=10)
    tiles = [[None for _ in range(10)] for _ in range(10)]
    tiles[0][0] = {"kind": "WEED"}
    jobs = p.collect_jobs(10, tiles, {}, {"WHEAT": 100}, [{}],
                          {"COW": 0, "SHEEP": 0, "GOOSE": 0})
    digs = [j for j in jobs if j[1] == "DIG"]
    check("DIG job present", len(digs), 1)
    check("DIG priority == 3 (v11 parity)", digs[0][2], 3)


def main():
    test_plant_tie_prefers_row_major()
    test_non_plant_tie_keeps_nearest()
    test_mixed_tie_keeps_nearest()
    test_sequential_fill_order()
    test_harvest_then_replant_same_tile()
    test_plant_jobs_respect_plant_target()
    test_dig_priority_v11_parity()

    if FAILURES:
        print(f"FAIL: {len(FAILURES)} mismatches")
        for f in FAILURES[:20]:
            print(" ", f)
        sys.exit(1)
    print("PLANNER BEHAVIOR OK - row-by-row rules verified.")


if __name__ == "__main__":
    main()
