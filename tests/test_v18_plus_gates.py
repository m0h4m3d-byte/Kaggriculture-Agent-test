"""
test_v18_plus_gates.py - regression tests for the KAGG_V18_PLUS opt-in
(owner 3-patch request), written AFTER the 2026-08-27 forensic session:

  1. LAND GATE (economy.py): the flag may only RESTRICT the baseline rule.
     OFF  -> land bought at d6/9/12 whenever due (bit-identical to shipped
             v18). The earlier `V18_PLUS and (...)` wrap silently disabled
             land purchases on the OFF path (caught by paired forensics:
             OFF arm bought ZERO land on s8/s20).
     ON   -> same rule but no NEW land after day 15.
  2. ENDGAME FILTER (planner.py, day>24): allowed jobs must include the
     full animal-care chain (HARVEST/FEED/CARE/COLLECT_FERTILIZER) plus
     housing (BUILD_PASTURE/PLACE), shed logistics (DEPOSIT) and WATER for
     crops already in the ground; only PLANT/FERTILIZE/DIG are excluded.
     (The earlier 5-type list stranded 53 fertilizer units, 12 unplaced
     animals and 18 waterings in d25-29 -> force-dump cascade.)

Usage: pytest tests/test_v18_plus_gates.py -q
"""

import os
import sys

sys.path.insert(0, ".")

import pytest

import src.economy as econ
from src.economy import MarketEngine
from src.planner import planner as farm_planner
from src.constants import PASTURE_POS, COOP_POS, SHED_TILES

FLAG = "KAGG_V18_PLUS"


def _set_flag(val):
    if val is None:
        os.environ.pop(FLAG, None)
    else:
        os.environ[FLAG] = val


# ------------------------------------------------------------- land gate
def _me(unlocked=1, money=50_000):
    return {"tiles": [[None] * 10 for _ in range(10)], "money": money,
            "hires_today": 99,  # skip hiring entirely
            "unlocked_quadrants": ["NW"] * unlocked}


def _orders_for(flag_val, day, unlocked, money=50_000):
    old = econ.V18_PLUS
    econ.V18_PLUS = flag_val
    try:
        eng = MarketEngine()
        return eng.build_orders(
            day, 0, _me(unlocked=unlocked, money=money), {}, {},
            {"MILK": 160, "WOOL": 210, "WHEAT": 25}, money, [{}],
            unlocked_shops=set())
    finally:
        econ.V18_PLUS = old


@pytest.mark.parametrize("day,unlocked", [(6, 1), (9, 2), (12, 3)])
def test_land_off_buys_when_due(day, unlocked):
    """Flag OFF: baseline rule intact - land bought the day it is due."""
    orders = _orders_for(False, day, unlocked)
    assert ["BUY_LAND"] in orders, (day, unlocked, orders)


def test_land_off_never_blocked_late():
    """Flag OFF: a d16 buy (3rd quadrant, due d12, delayed by cash) fires."""
    orders = _orders_for(False, 16, 3)
    assert ["BUY_LAND"] in orders, orders


def test_land_on_blocks_after_day15():
    """Flag ON: the SAME due buy at d16+ is suppressed."""
    orders = _orders_for(True, 16, 3)
    assert ["BUY_LAND"] not in orders, orders


@pytest.mark.parametrize("day,unlocked", [(6, 1), (9, 2), (12, 3)])
def test_land_on_still_buys_when_due_early(day, unlocked):
    """Flag ON: due buys on/before d15 are untouched (the cap is only a cap)."""
    orders = _orders_for(True, day, unlocked)
    assert ["BUY_LAND"] in orders, (day, unlocked, orders)
# ------------------------------------------------------- endgame filter
def _free_pos(used):
    """Pick a board position not reserved for shed/pasture/coop structures."""
    reserved = set(PASTURE_POS) | set(COOP_POS) | set(SHED_TILES)
    for y in range(9, -1, -1):
        for x in range(9, -1, -1):
            if (x, y) not in reserved and (x, y) not in used:
                return (x, y)
    raise AssertionError("no free tile left")


def _endgame_tiles():
    """10x10 board with one job of each type the filter touches."""
    tiles = [[None] * 10 for _ in range(10)]
    used = []
    p = _free_pos(used); used.append(p)   # unwatered wheat -> WATER
    tiles[p[1]][p[0]] = {"kind": "PLANT", "crop": "WHEAT",
                         "planted_day": 24, "watered_today": False,
                         "yield_units": 0, "fertilized_until_day": -1}
    p = _free_pos(used); used.append(p)   # animal -> FEED+CARE+COLLECT_FERT+HARVEST
    tiles[p[1]][p[0]] = {"animal": "COW", "fed_today": False,
                         "cared_today": False, "fertilizer_available": True,
                         "yield_units": 1}
    p = _free_pos(used); used.append(p)   # weed -> DIG (dropped by ON)
    tiles[p[1]][p[0]] = {"kind": "WEED"}
    # second pasture slot pre-built & empty -> PLACE (first slot stays free
    # so BUILD_PASTURE also emits for the ordered animals)
    if len(PASTURE_POS) > 1:
        q = PASTURE_POS[1]
        tiles[q[1]][q[0]] = {"kind": "PASTURE"}
    return tiles


def _jobs_for(flag_val, day=25):
    _set_flag(flag_val)
    try:
        farm_planner.reset()
        return farm_planner.collect_jobs(day, _endgame_tiles(),
                                         {"COW": 1, "WHEAT": 5},
                                         {"WHEAT": 10}, [{"MILK": 3}],
                                         {"COW": 2, "SHEEP": 1, "GOOSE": 0})
    finally:
        _set_flag(None)


def _ops(jobs):
    return sorted(j[1] for j in jobs)


def test_endgame_off_is_full_baseline():
    """Flag OFF: nothing filtered - every job type survives at d25."""
    ops = _ops(_jobs_for("0"))
    for op in ("WATER", "HARVEST", "COLLECT_FERTILIZER", "BUILD_PASTURE",
               "PLACE", "PLANT", "DIG", "FEED", "CARE", "DEPOSIT"):
        assert op in ops, (op, ops)


def test_endgame_on_keeps_care_chain_and_drops_expansion():
    """Flag ON: care chain + housing + water survive; expansion drops."""
    ops = _ops(_jobs_for("1"))
    for op in ("WATER", "HARVEST", "COLLECT_FERTILIZER", "BUILD_PASTURE",
               "PLACE", "FEED", "CARE", "DEPOSIT"):
        assert op in ops, (op, ops)
    for op in ("PLANT", "DIG", "FERTILIZE"):
        assert op not in ops, (op, ops)


def test_endgame_on_is_subset_of_off():
    """Flag ON never invents jobs the baseline would not emit."""
    off_ops = set(_ops(_jobs_for("0")))
    on_ops = set(_ops(_jobs_for("1")))
    assert on_ops <= off_ops, (sorted(on_ops - off_ops),)
