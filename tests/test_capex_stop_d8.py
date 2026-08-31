"""
test_capex_stop_d8.py - unit pins for the leader-rung-3 land capex cap
KAGG_CAPEX_STOP_D8 (src/economy.py build_orders BUY_LAND rule).

Leader constant 1 (KG_LEADER_FORENSICS, reconfirmed on the 2026-08-31 #1
"A Poor Vul" in both fresh episodes): BUY_LAND=2 total - the Q4 $4k
quadrant is NEVER bought. We buy all three ($7k) and leave quadrant 4
unfarmed. ON (KAGG_CAPEX_STOP_D8=1) forbids ONLY the third purchase
(unlocked >= 3); the d6/d9 due-buys stay untouched.

Drives MarketEngine.build_orders with a minimal synthetic farm state.

Usage: pytest tests/test_capex_stop_d8.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.economy as econ
from src.economy import MarketEngine

MONEY = 20000


def _orders_for(day, unlocked, capex):
    """build_orders() with unlocked=|unlocked_quadrants| and the capex
    flag temporarily set."""
    eng = MarketEngine()
    eng.reset()
    me = {"tiles": [], "hires_today": 0,
          "unlocked_quadrants": ["NW"][:1] * unlocked}
    shed = {"WHEAT": 6}          # >= feed reserve: no feed BUY_PRODUCT noise
    seeds, invs = {}, []
    prices = {"WHEAT": 25, "MELON": 250, "STRAWBERRY": 180,
              "MILK": 150, "WOOL": 120, "EGG": 40, "FERTILIZER": 100}
    old = econ.CAPEX_STOP_Q4
    try:
        econ.CAPEX_STOP_Q4 = capex
        orders = eng.build_orders(day, 0, me, shed, seeds, prices,
                                  MONEY, invs)
    finally:
        econ.CAPEX_STOP_Q4 = old
    return orders


def _land_buys(orders):
    return [o for o in orders if o[0] == "BUY_LAND"]


def test_default_is_off_until_promotion():
    """Shipped default stays OFF; the p30 + hard-reality round decides."""
    assert econ.CAPEX_STOP_Q4 is False, \
        "CAPEX cap must stay default OFF until its gate round is GREEN"


def test_off_buys_the_third_quadrant_legacy():
    """OFF (legacy): unlocked=3, day>=12 -> the $4k Q4 buy fires."""
    orders = _orders_for(12, unlocked=3, capex=False)
    assert _land_buys(orders), "legacy must keep the Q4 due-buy"


def test_on_blocks_only_the_third_quadrant():
    """ON: unlocked=3 -> no BUY_LAND (the leader constant)."""
    orders = _orders_for(12, unlocked=3, capex=True)
    assert _land_buys(orders) == [], \
        "capex cap must forbid the third purchase"


def test_on_keeps_the_second_quadrant():
    """ON: unlocked=2, day>=9 -> the Q3 $2k due-buy still fires."""
    orders = _orders_for(12, unlocked=2, capex=True)
    land = _land_buys(orders)
    assert land and land[0] == ["BUY_LAND"], \
        "the cap must touch ONLY the third purchase"


def test_on_keeps_the_first_quadrant():
    """ON: unlocked=1, day>=6 -> the Q2 $1k due-buy still fires."""
    orders = _orders_for(12, unlocked=1, capex=True)
    land = _land_buys(orders)
    assert land and land[0] == ["BUY_LAND"], \
        "the cap must touch ONLY the third purchase"


def test_pre_due_day_stays_quiet_under_both_arms():
    """unlocked=3 needs day>=12; d11 is pre-due under both arms."""
    assert _land_buys(_orders_for(11, unlocked=3, capex=False)) == []
    assert _land_buys(_orders_for(11, unlocked=3, capex=True)) == []
