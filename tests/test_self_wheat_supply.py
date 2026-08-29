"""
test_self_wheat_supply.py - Focused unit tests for the C1 SELF-WHEAT SUPPLY
opt-in gate (KAGG_SELF_WHEAT_SUPPLY). Pins the two guards that make it safe:
  (1) DISTANCE guard - wheat is planted ONLY on empty tiles within Chebyshev
      distance 1 of the shed, never on pasture slots.
  (2) TIME guard - wheat planting is barred whenever pending strawberry care
      (unwatered or harvestable) exceeds KAGG_SELF_WHEAT_BERRY_LOAD, plus the
      day-window and tile-cap constraints.

OFF must stay behavior-identical to baseline (wheat stays in the row-major
rotation). The module constants are patched directly, mirroring the pattern in
test_sentinel_milk_peak.py.
"""
import sys

sys.path.insert(0, ".")

import src.planner as P  # noqa: E402
from src.constants import SHED_TILES, PASTURE_POS  # noqa: E402


def _board_empty():
    return [[None for _ in range(10)] for _ in range(10)]


def _seed_dict(wheat=20, melon=0, strawberry=0):
    return {"WHEAT": wheat, "MELON": melon, "STRAWBERRY": strawberry}


def _wheat_jobs(jobs):
    return [j for j in jobs if j[1] == "PLANT" and j[3] == "WHEAT"]


def _near_shed():
    near = set()
    for (sx, sy) in SHED_TILES:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                px, py = sx + dx, sy + dy
                if 0 <= px < 10 and 0 <= py < 10:
                    near.add((px, py))
    near -= set(SHED_TILES)
    near -= set(PASTURE_POS)
    return near


def _flag(obj):
    def deco(fn):
        def wrap(*a, **kw):
            old = P.SELF_WHEAT_SUPPLY
            P.SELF_WHEAT_SUPPLY = obj
            try:
                return fn(*a, **kw)
            finally:
                P.SELF_WHEAT_SUPPLY = old
        wrap.__name__ = fn.__name__
        return wrap
    return deco


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------
def test_off_keeps_wheat_in_rotation():
    """Flag OFF: wheat stays in the row-major rotation and can reach far tiles.

    NOTE: collect_jobs does NOT decrement seeds itself (the env does on
    execution), so the rotation keeps planting the first available crop
    until plant_target. To prove OFF keeps wheat in the rotation, exhaust
    strawberry (the first-priority crop) so the tuple reaches wheat.
    """
    old = P.SELF_WHEAT_SUPPLY
    P.SELF_WHEAT_SUPPLY = False
    try:
        jobs = P.FarmPlanner().collect_jobs(
            0, _board_empty(), {}, _seed_dict(strawberry=0, wheat=20), [], {})
        wheat = _wheat_jobs(jobs)
        assert wheat, "OFF path must still plant wheat in the rotation"
        far = [j for j in wheat if tuple(j[0]) not in _near_shed()]
        assert far, "OFF path: wheat must appear on tiles outside the near ring"
    finally:
        P.SELF_WHEAT_SUPPLY = old


def test_on_restricts_to_near_shed():
    """Flag ON: every wheat PLANT job lies in the near ring and off pastures."""
    P.SELF_WHEAT_SUPPLY = True
    try:
        jobs = P.FarmPlanner().collect_jobs(
            2, _board_empty(), {}, _seed_dict(), [], {})
        wheat = _wheat_jobs(jobs)
        assert wheat, "ON path: near-shed wheat plot must emit jobs"
        near = _near_shed()
        for j in wheat:
            pos = tuple(j[0])
            assert pos in near, f"wheat planted off-near-shed at {pos}"
            assert pos not in PASTURE_POS, f"wheat planted on pasture slot {pos}"
            assert pos not in SHED_TILES, f"wheat planted on shed slot {pos}"
    finally:
        P.SELF_WHEAT_SUPPLY = False


def test_berry_load_gate_blocks_wheat():
    """Time guard: pending berry care above the cap bars wheat (cap=0)."""
    board = _board_empty()
    board[6][0] = {"kind": "PLANT", "crop": "STRAWBERRY",
                   "planted_day": 1, "watered_today": False,
                   "yield_units": 0, "fertilized_until_day": -1}
    old_load = P.SELF_WHEAT_BERRY_LOAD_CAP
    P.SELF_WHEAT_SUPPLY = True
    P.SELF_WHEAT_BERRY_LOAD_CAP = 0
    try:
        jobs = P.FarmPlanner().collect_jobs(
            2, board, {}, _seed_dict(), [], {})
        assert _wheat_jobs(jobs) == [], "cap=0 must forbid wheat with pending berry care"
    finally:
        P.SELF_WHEAT_SUPPLY = False
        P.SELF_WHEAT_BERRY_LOAD_CAP = old_load


def test_default_cap_one_allows_wheat_with_one_pending_berry():
    """Default cap=1: wheat coexists with a single pending strawberry."""
    board = _board_empty()
    board[6][0] = {"kind": "PLANT", "crop": "STRAWBERRY",
                   "planted_day": 1, "watered_today": False,
                   "yield_units": 0, "fertilized_until_day": -1}
    P.SELF_WHEAT_SUPPLY = True
    P.SELF_WHEAT_BERRY_LOAD_CAP = 1
    try:
        jobs = P.FarmPlanner().collect_jobs(
            2, board, {}, _seed_dict(), [], {})
        assert _wheat_jobs(jobs), "default cap=1 must allow wheat beside one pending berry"
    finally:
        P.SELF_WHEAT_SUPPLY = False
        P.SELF_WHEAT_BERRY_LOAD_CAP = 1


def test_berry_load_cap_relaxed_allows_wheat():
    """Time guard window: cap=1 permits wheat alongside one pending berry."""
    board = _board_empty()
    board[6][0] = {"kind": "PLANT", "crop": "STRAWBERRY",
                   "planted_day": 1, "watered_today": False,
                   "yield_units": 0, "fertilized_until_day": -1}
    old_load = P.SELF_WHEAT_BERRY_LOAD_CAP
    P.SELF_WHEAT_SUPPLY = True
    P.SELF_WHEAT_BERRY_LOAD_CAP = 1
    try:
        jobs = P.FarmPlanner().collect_jobs(
            2, board, {}, _seed_dict(), [], {})
        assert _wheat_jobs(jobs), "cap=1 must allow wheat beside one pending berry"
    finally:
        P.SELF_WHEAT_SUPPLY = False
        P.SELF_WHEAT_BERRY_LOAD_CAP = old_load


def test_day_window_forbids_late_wheat():
    """Time guard: past SELF_WHEAT_LAST_DAY no wheat is planted."""
    old_day = P.SELF_WHEAT_LAST_DAY
    P.SELF_WHEAT_SUPPLY = True
    P.SELF_WHEAT_LAST_DAY = 10
    try:
        jobs = P.FarmPlanner().collect_jobs(
            11, _board_empty(), {}, _seed_dict(), [], {})
        assert _wheat_jobs(jobs) == [], "day > window must forbid wheat planting"
    finally:
        P.SELF_WHEAT_SUPPLY = False
        P.SELF_WHEAT_LAST_DAY = old_day


def test_max_tiles_cap():
    """Tile cap: near-shed ring (minus PASTURE_POS slots) = exactly 5 tiles."""
    P.SELF_WHEAT_SUPPLY = True
    try:
        jobs = P.FarmPlanner().collect_jobs(
            2, _board_empty(), {}, _seed_dict(), [], {})
        wheat = _wheat_jobs(jobs)
        assert len(wheat) == 5, f"near ring should yield exactly 5 wheat tiles, got {len(wheat)}"
        # sanity: ring matches the computed free slots
        assert {tuple(j[0]) for j in wheat} == _near_shed()
    finally:
        P.SELF_WHEAT_SUPPLY = False


def test_no_wheat_without_seeds():
    """No wheat jobs when seeds are exhausted."""
    P.SELF_WHEAT_SUPPLY = True
    try:
        jobs = P.FarmPlanner().collect_jobs(
            2, _board_empty(), {}, _seed_dict(wheat=0), [], {})
        assert _wheat_jobs(jobs) == [], "must not plant without seed stock"
    finally:
        P.SELF_WHEAT_SUPPLY = False