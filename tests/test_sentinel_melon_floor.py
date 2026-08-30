"""
test_sentinel_melon_floor.py - Unit pins for the BATCH-SENTINEL melon
price-floor flag KAGG_SENTINEL_MELON_FLOOR (src/economy.py seed_plan loop):
once day >= 12 and MELON price < floor, NEW melon seed buys stop for that
day (the d12-13 top-up tail of the d0-13 melon window) while the
WHEAT/STRAWBERRY plans continue untouched.

Rationale (KG_LEADER_FORENSICS constant 4): the recorded leader buys zero
melon seeds after the d12 crash in BOTH seats; our backtest showed the
sub-floor SELL leak is harvest-side (MELON_EARLY_EXIT territory, parked),
so this flag's only claim is the BUY-side guard - these tests pin exactly
that guard, nothing more.

Drives MarketEngine.build_orders with a minimal synthetic farm state
(empty shed/seeds/invs, no animals, no unlocked land), money 20000 so
every affordability gate stays open and ONLY the sentinel decides.

Usage: pytest tests/test_sentinel_melon_floor.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.economy as econ
from src.economy import MarketEngine

MONEY = 20000


def _orders_for(day, melon_price, floor):
    """build_orders() on a bare d<=13 farm; returns the orders list with
    SENTINEL_MELON_FLOOR temporarily set to `floor`."""
    eng = MarketEngine()
    eng.reset()
    me = {"tiles": [], "hires_today": 0, "unlocked_quadrants": []}
    shed, seeds, invs = {}, {}, []
    prices = {"WHEAT": 25, "MELON": melon_price, "STRAWBERRY": 180,
              "MILK": 150, "WOOL": 120, "EGG": 40}
    old = econ.SENTINEL_MELON_FLOOR
    try:
        econ.SENTINEL_MELON_FLOOR = floor
        orders = eng.build_orders(day, 0, me, shed, seeds, prices,
                                  MONEY, invs)
    finally:
        econ.SENTINEL_MELON_FLOOR = old
    return orders


def _melon_buys(orders):
    return [o for o in orders if o[0] == "BUY_SEED" and o[1] == "MELON"]


def _wheat_buys(orders):
    return [o for o in orders if o[0] == "BUY_SEED" and o[1] == "WHEAT"]


def test_floor_blocks_crash_day12_buy():
    """d12, melon $91 < floor $100: the melon top-up is suppressed while
    the wheat plan still buys (labor/cash flow to other crops, not a full
    market shutdown)."""
    orders = _orders_for(12, melon_price=91, floor=100.0)
    assert _melon_buys(orders) == [], \
        "sentinel must stop melon seed buys into a sub-floor market"
    assert _wheat_buys(orders), "wheat plan must continue under the sentinel"


def test_floor_blocks_day13_too():
    """d13 is the last protected day of the melon window."""
    orders = _orders_for(13, melon_price=91, floor=100.0)
    assert _melon_buys(orders) == [], "d13 must stay under the sentinel"


def test_healthy_price_keeps_buying():
    """d12, melon $250 >= floor: sentinel never fires on a healthy market."""
    orders = _orders_for(12, melon_price=250, floor=100.0)
    assert _melon_buys(orders), "healthy market must keep the melon top-up"


def test_pre_window_day_immune():
    """The sentinel window opens at d12: d11 buys are untouched even at a
    sub-floor price."""
    orders = _orders_for(11, melon_price=91, floor=100.0)
    assert _melon_buys(orders), "pre-d12 must stay legacy (window opens d12)"


def test_flag_off_buys_into_crash():
    """floor=0 (OFF) restores exact legacy behaviour: the d12 crash buy
    happens - this is the counterfactual the hard gate measures."""
    orders = _orders_for(12, melon_price=91, floor=0.0)
    assert _melon_buys(orders), "OFF path must keep legacy crash-window buys"


def test_sentinel_never_extends_season():
    """Past the melon window (last_day=13) NO path buys melon seeds: the
    sentinel only suppresses inside the existing season, it never extends
    it (d14 healthy + flag OFF is still a no-buy day)."""
    assert _melon_buys(_orders_for(14, melon_price=250, floor=0.0)) == []
    assert _melon_buys(_orders_for(14, melon_price=91, floor=100.0)) == []


def test_default_is_off_until_promotion():
    """Shipped default stays OFF (0.0). Flipping it to 100 is exactly what
    the p30 + hard-reality gate round decides - this pin makes any silent
    default change visible in the suite."""
    assert econ.SENTINEL_MELON_FLOOR == 0.0, \
        "MELON_FLOOR must stay default OFF until its gate round is GREEN " \
        "and the owner approves the flip"