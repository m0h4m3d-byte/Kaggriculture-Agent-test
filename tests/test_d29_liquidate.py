"""
test_d29_liquidate.py - unit pins for ladder rung 2: KAGG_D29_LIQUIDATE.

KG_LEADER_FORENSICS.md section 7 constant 6: the leader liquidates EVERYTHING
on d29 in both observed seats; we historically held to the whistle. The flag
(default OFF = bit-identical production path) changes ONLY day>=29 behaviour:
  economy.build_orders: no feed-wheat BUY_PRODUCT, no BUY_LAND (d29 capex
  can never pay back); hiring stays (d29 harvest labor pays back same-day);
  planner.collect_jobs: only HARVEST / DEPOSIT / COLLECT_FERTILIZER jobs
  (FEED/CARE bank d30+ value that can never exist; WATER/PLANT grow d30+
  yield). Selling is already covered every turn by the pre-existing day>=27
  shed-dump loop - pinned here including the ANIMALS-NEVER-SOLD rule
  (owner-verified 2026-08-30: animals are unsellable; herd is kept).

Usage: pytest tests/test_d29_liquidate.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.economy as econ
import src.planner as pl
from src.economy import MarketEngine
from src.planner import FarmPlanner


def _empty_tiles():
    return [[None] * 10 for _ in range(10)]


def _me(unlocked=("NW", "NE", "SW"), tiles=None):
    return {"money": 6000, "hires_today": 0,
            "unlocked_quadrants": list(unlocked),
            "tiles": tiles if tiles is not None else _empty_tiles()}


def _orders(day, flag_on, shed=None, me=None):
    old_e = econ.D29_LIQUIDATE
    old_p = pl.D29_LIQUIDATE
    try:
        econ.D29_LIQUIDATE = flag_on
        pl.D29_LIQUIDATE = flag_on
        eng = MarketEngine()
        eng.reset()
        orders = eng.build_orders(
            day, 0, me or _me(), shed or {}, {}, 
            {"WHEAT": 25, "MELON": 250, "STRAWBERRY": 120}, 6000, [{}],
            unlocked_shops=[])
        return orders
    finally:
        econ.D29_LIQUIDATE = old_e
        pl.D29_LIQUIDATE = old_p


def _jobs(day, flag_on, tiles):
    old_e = econ.D29_LIQUIDATE
    old_p = pl.D29_LIQUIDATE
    try:
        econ.D29_LIQUIDATE = flag_on
        pl.D29_LIQUIDATE = flag_on
        planner = FarmPlanner()
        planner.reset()
        return planner.collect_jobs(
            day, tiles, {"WHEAT": 10}, {"WHEAT": 0}, [{}],
            {"COW": 0, "SHEEP": 2, "GOOSE": 0})
    finally:
        econ.D29_LIQUIDATE = old_e
        pl.D29_LIQUIDATE = old_p


def test_default_is_on():
    """Shipped default after the 2026-08-31 promotion: BOTH canonical
    gates GREEN (p30 mean +$1,945 / worst -$671; hard vs KAWASHIGI
    +$2,381 / Ryo +$1,601). Opt-out KAGG_D29_LIQUIDATE=0 stays legal."""
    assert econ.D29_LIQUIDATE is True
    assert pl.D29_LIQUIDATE is True


def test_feed_buy_stops_only_on_d29_when_on():
    shed = {"WHEAT": 2}   # below feed_need (0 animals + 4 reserve @ $25 wheat)
    off29 = _orders(29, False, shed=dict(shed))
    on29 = _orders(29, True, shed=dict(shed))
    on28 = _orders(28, True, shed=dict(shed))
    assert any(o[0] == "BUY_PRODUCT" and o[1] == "WHEAT" for o in off29), \
        "OFF path must keep the legacy d29 feed purchase"
    assert not any(o[0] == "BUY_PRODUCT" and o[1] == "WHEAT" for o in on29), \
        "ON must stop last-day feed purchases"
    assert any(o[0] == "BUY_PRODUCT" and o[1] == "WHEAT" for o in on28), \
        "ON must NOT touch day<29 behaviour"


def test_land_buy_stops_only_on_d29_when_on():
    me = _me(unlocked=("NW", "NE", "SW"))   # 3 unlocked -> Q4 due since d12
    off29 = _orders(29, False, me=me)
    on29 = _orders(29, True, me=me)
    on28 = _orders(28, True, me=dict(me, tiles=_empty_tiles()))
    assert any(o == ["BUY_LAND"] for o in off29), \
        "OFF path must keep the legacy d29 land purchase"
    assert not any(o == ["BUY_LAND"] for o in on29), \
        "ON must stop last-day land purchases"
    assert any(o == ["BUY_LAND"] for o in on28), \
        "ON must NOT touch day<29 behaviour"


def _mixed_tiles():
    tiles = _empty_tiles()
    # ready one-time crop (harvestable now)
    tiles[7][0] = {"kind": "PLANT", "crop": "WHEAT", "planted_day": 25,
                   "watered_today": True, "consecutive_unwatered": 0,
                   "yield_units": 4, "max_lifespan_step": -1,
                   "fertilized_until_day": -1}
    # unwatered plant (water job on the legacy path)
    tiles[7][1] = {"kind": "PLANT", "crop": "WHEAT", "planted_day": 27,
                   "watered_today": False, "consecutive_unwatered": 0,
                   "yield_units": 0, "max_lifespan_step": -1,
                   "fertilized_until_day": -1}
    # fed-less sheep on a pasture (feed/care/collect/harvest jobs)
    tiles[3][3] = {"kind": "PASTURE", "animal": "SHEEP", "placed_day": 5,
                   "yield_units": 1, "fed_today": False,
                   "consecutive_unfed": 0, "cared_today": False,
                   "fertilizer_available": True, "pending_care_bonus": 0}
    return tiles


def test_planner_d29_harvest_only_when_on():
    tiles = _mixed_tiles()
    off_ops = {j[1] for j in _jobs(29, False, tiles)}
    on29_ops = {j[1] for j in _jobs(29, True, tiles)}
    on28_ops = {j[1] for j in _jobs(28, True, tiles)}
    assert {"FEED", "CARE", "WATER", "HARVEST",
            "COLLECT_FERTILIZER"} <= off_ops, off_ops
    assert on29_ops <= {"HARVEST", "DEPOSIT", "COLLECT_FERTILIZER"}, on29_ops
    assert {"HARVEST", "COLLECT_FERTILIZER"} <= on29_ops, on29_ops
    assert "FEED" in on28_ops and "WATER" in on28_ops, \
        "ON must NOT touch day<29 job mix"


def test_sell_d29_dumps_shed_but_never_animals():
    orders = _orders(29, True, shed={"SHEEP": 2, "WHEAT": 10, "MELON": 3})
    sold = {o[1]: o[2] for o in orders if o[0] == "SELL"}
    assert sold.get("WHEAT") == 10, "d27+ dump must liquidate the wheat reserve"
    assert sold.get("MELON") == 3
    assert "SHEEP" not in sold and "COW" not in sold and "GOOSE" not in sold, \
        "animals are unsellable (rules docs) - herd must never be sold"
