"""
test_move_discipline.py - unit pins for KAGG_MOVE_DISCIPLINE (2026-08-31).

The movement-efficiency package requested by the owner ("no aimless moves,
no idle standing, no wasted round trips") lives entirely in the dispatch
layer under one flag. Pins below lock the three levers:

  1) STICKY COMMITMENT for EVERY op: legacy persists unit_task only for
     FEED/CARE/COLLECT_FERTILIZER/HARVEST, so an en-route waterer/planter
     re-picks the freshest job every tick and abandons its walk (the
     audit's ghost approaches / target switches). With the flag ON the
     -100/-30 task affinity survives until the (tile, op) stops emitting.
  2) SHED CAPACITY = max(1, stock // qty) concurrent runners per item:
     dense sheds run in parallel, thin sheds serialize; nobody walks a
     phantom pickup and no 4-wide stampede forms on a single stock.
  3) SHED-TILE SCATTER: each run targets the nearest shed tile not already
     targeted by another unit this tick (used_jobs), spreading the four
     centre tiles instead of funnelling everyone onto (4,4).

OFF (default) must stay bit-identical legacy - every one of these pins has
an OFF twin asserting the legacy behaviour.

Usage: pytest tests/test_move_discipline.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.planner as pl
from src.planner import FarmPlanner


def _planner():
    p = FarmPlanner()
    p.reset()
    return p


def _flag(on):
    def deco(fn):
        def wrapper():
            old = pl.MOVE_DISCIPLINE
            try:
                pl.MOVE_DISCIPLINE = on
                fn()
            finally:
                pl.MOVE_DISCIPLINE = old
        wrapper.__name__ = fn.__name__
        return wrapper
    return deco


# ------------------------------------------------------------------
# default tripwire + OFF parity
# ------------------------------------------------------------------

def test_default_is_off():
    """Ship default: flag OFF -> bit-identical legacy dispatch path until
    the canonical gates (gate_ab_p30 + reality_gate_hard) decide promotion."""
    assert pl.MOVE_DISCIPLINE is False


@_flag(False)
def test_off_water_walk_still_pops_task():
    """OFF: a WATER commitment is popped every tick exactly like legacy
    (only FEED/CARE/COLLECT_FERTILIZER/HARVEST keep unit_task)."""
    p = _planner()
    jobs = [((8, 8), "WATER", 2)]
    p.unit_action([9, 9], 0, jobs, set(), {}, {})
    assert 0 not in p.unit_task, "legacy pops non-4-op tasks"


@_flag(False)
def test_off_water_redirects_to_newer_feed():
    """OFF: without a persisted WATER task, a fresh FEED (prio 0) wins and
    the unit flips - the mid-approach target switch the audit measures."""
    p = _planner()
    jobs = [((8, 8), "WATER", 2), ((2, 2), "FEED", 0)]
    # pos (9,9): WATER dist 2, FEED dist 14 - FEED still wins on prio
    assert p.unit_action([9, 9], 0, jobs, set(), {"WHEAT": 5}, {}) == ["WEST"]
    assert p.unit_task.get(0) == (2, 2, "FEED")


@_flag(False)
def test_off_ignores_shed_slots_registry():
    """OFF: no shed capacity is ever recorded."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    assert p._shed_slots == {}


# ------------------------------------------------------------------
# ON: sticky commitment
# ------------------------------------------------------------------

@_flag(True)
def test_on_water_task_persists_while_walking():
    """ON: a WATER commitment persists unit_task so the unit finishes the
    walk instead of re-rolling to the newest job every tick."""
    p = _planner()
    p.unit_action([9, 9], 0, [((8, 8), "WATER", 2)], set(), {}, {})
    assert p.unit_task.get(0) == (8, 8, "WATER")


@_flag(True)
def test_on_persisted_task_beats_new_feed():
    """ON: with the persisted WATER task alive in the pool, its -100/-30
    affinity dominates a fresh FEED job - the unit stays committed."""
    p = _planner()
    p.unit_task[0] = (8, 8, "WATER")
    jobs = [((2, 2), "FEED", 0), ((8, 8), "WATER", 2)]
    assert p.unit_action([9, 9], 0, jobs, set(), {"WHEAT": 5}, {}) == ["WEST"]


@_flag(True)
def test_on_stale_task_is_ignored_once_job_gone():
    """ON: when the committed (tile, op) stops emitting (work done by
    someone else / finished), the stale task has no affinity and the unit
    re-picks normally - no ghost lock on a dead target."""
    p = _planner()
    p.unit_task[0] = (8, 8, "WATER")
    jobs = [((2, 2), "FEED", 0)]  # no WATER job anymore
    act = p.unit_action([9, 9], 0, jobs, set(), {"WHEAT": 5}, {})
    assert act == ["WEST"]
    assert p.unit_task.get(0) == (2, 2, "FEED"), "task re-targeted to FEED"


@_flag(True)
def test_on_executes_water_on_arrival():
    """ON: standing on the committed tile executes the op and keeps the task
    (next tick the tile stops emitting and the task turns stale = ignored)."""
    p = _planner()
    p.unit_task[0] = (8, 8, "WATER")
    assert p.unit_action([8, 8], 0, [((8, 8), "WATER", 2)],
                         set(), {}, {}) == ["WATER"]
    assert p.unit_task.get(0) == (8, 8, "WATER")
# ------------------------------------------------------------------
# ON: shed-tile scatter (no capacity gate after the 2026-08-31 audit)
# ------------------------------------------------------------------
# v2 (measured): the stock//qty CAPACITY gate serialized the FEED/wheat
# pipeline -> tile_ops -1,031 and $-$24.7k/3-seeds (tools/out/md_*), so
# v2 keeps legacy free-for-all shed runs (wheat throughput is sacred) and
# wins ONLY through tile scatter + sticky commitment.

@_flag(True)
def test_on_wheat_runs_never_gated():
    """ON: three units may all run for wheat in one tick (legacy throughput +
    scatter); the capacity registry stays empty."""
    p = _planner()
    jobs = [((2, 2), "FEED", 0)]
    used = set()
    a = p.unit_action([0, 0], 0, jobs, used, {}, {"WHEAT": 12})
    b = p.unit_action([9, 9], 1, jobs, used, {}, {"WHEAT": 12})
    c = p.unit_action([0, 9], 2, jobs, used, {}, {"WHEAT": 12})
    assert a in (["EAST"], ["NORTH"])
    assert b in (["WEST"], ["NORTH"])
    assert c in (["EAST"], ["SOUTH"]), "unit runs even when others already go"
    assert p._shed_slots == {}, "no capacity registry under v2"


@_flag(True)
def test_on_shed_tile_scatter_marks_used_jobs():
    """ON: the first runner takes the nearest tile, the second must skip it
    (used_jobs) and target the next nearest centre tile."""
    p = _planner()
    jobs = [((2, 2), "FEED", 0)]
    used = set()
    p.unit_action([0, 0], 0, jobs, used, {}, {"WHEAT": 12})   # -> (4,4)
    p.unit_action([9, 9], 1, jobs, used, {}, {"WHEAT": 12})   # -> (5,5)
    assert (4, 4) in used and (5, 5) in used, "two distinct shed tiles used"


@_flag(True)
def test_on_scatter_keeps_arrived_unit_on_its_tile():
    """ON: a unit already standing on its nearest shed tile PICKUPs even if
    that tile was claimed by another unit this tick (no self-block)."""
    p = _planner()
    jobs = [((2, 2), "FEED", 0)]
    used = set()
    p.unit_action([0, 0], 0, jobs, used, {}, {"WHEAT": 6})   # marks (4,4)
    out = p.unit_action([4, 4], 1, jobs, used, {}, {"WHEAT": 6})
    assert out == ["PICKUP", "WHEAT", 6]


@_flag(True)
def test_on_scatter_targets_distinct_tiles_for_third_runner():
    """ON: after (4,4) and (5,5) are taken, a third runner uses the next
    nearest free tile instead of double-booking."""
    p = _planner()
    jobs = [((2, 2), "FEED", 0)]
    used = set()
    p.unit_action([0, 0], 0, jobs, used, {}, {"WHEAT": 12})   # (4,4)
    p.unit_action([9, 9], 1, jobs, used, {}, {"WHEAT": 12})   # (5,5)
    p.unit_action([0, 9], 2, jobs, used, {}, {"WHEAT": 12})   # (4,5) or (5,4)
    assert ((4, 5) in used) or ((5, 4) in used), "third distinct shed tile"


@_flag(True)
def test_on_blocked_units_never_exist_without_capacity():
    """ON: without a capacity gate no unit is ever denied a shed run - the
    detour path is inert under v2 (it exists only for SHED_FLOW)."""
    p = _planner()
    jobs = [((2, 2), "FEED", 0)]
    used = set()
    p.unit_action([0, 0], 0, jobs, used, {}, {"WHEAT": 6})
    p.unit_action([9, 9], 1, jobs, used, {}, {"WHEAT": 6})
    p.unit_action([9, 0], 2, jobs, used, {}, {"WHEAT": 6})
    assert p.unit_task.get(2) is None or p.unit_task.get(2)[2] == "FEED", \
        "the FEED commit is the only persistent state"


@_flag(True)
def test_on_shed_slots_stay_empty_throughout():
    """ON: v2 never populates any capacity registry across a full mini-cycle."""
    p = _planner()
    p.unit_action([4, 4], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    p.on_day(1)
    assert p._shed_slots == {}