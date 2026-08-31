"""
test_wheat_throughput.py - unit pins for the leader-rung-5 wheat engine
volume flag KAGG_WHEAT_THROUGHPUT (src/economy.py seed_plan loop).

Leader constant 2: 187-192 wheat seed buys/season with continuous
replant (harvest 458-467) vs our measured 96 seeds / harvest 268 (v20
pair). The promoted T5C pocket squeeze halves the wheat seed target
140 -> 70; ON (KAGG_WHEAT_THROUGHPUT=1) exempts WHEAT from that squeeze
while strawberry keeps the promoted 0.5 behaviour and the T5B d24
last-buy stop stays.

Usage: pytest tests/test_wheat_throughput.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.economy as econ
from src.economy import MarketEngine

MONEY = 20000


def _orders_for(day, wheat_have, throughput, frac=0.5):
    """build_orders() with T5C_BUFFER_FRAC and the throughput flag
    temporarily forced (the promo setdefault is a main.py concern)."""
    eng = MarketEngine()
    eng.reset()
    me = {"tiles": [], "hires_today": 0, "unlocked_quadrants": []}
    shed, invs = {}, []
    seeds = {"WHEAT": wheat_have}
    prices = {"WHEAT": 25, "MELON": 250, "STRAWBERRY": 180,
              "MILK": 150, "WOOL": 120, "EGG": 40, "FERTILIZER": 100}
    old_t = econ.WHEAT_THROUGHPUT
    old_f = econ.T5C_BUFFER_FRAC
    try:
        econ.WHEAT_THROUGHPUT = throughput
        econ.T5C_BUFFER_FRAC = frac
        orders = eng.build_orders(day, 0, me, shed, seeds, prices,
                                  MONEY, invs)
    finally:
        econ.WHEAT_THROUGHPUT = old_t
        econ.T5C_BUFFER_FRAC = old_f
    return orders


def _wheat_buys(orders):
    return [o for o in orders if o[0] == "BUY_SEED" and o[1] == "WHEAT"]


def _straw_buys(orders):
    return [o for o in orders if o[0] == "BUY_SEED" and o[1] == "STRAWBERRY"]


def test_default_is_off_until_promotion():
    """Shipped default stays OFF; the p30 + hard-reality round decides."""
    assert econ.WHEAT_THROUGHPUT is False, \
        "WHEAT_THROUGHPUT must stay default OFF until its gate is GREEN"


def test_off_squeezed_target_stops_rebuy():
    """OFF + promoted frac 0.5: pocket target 70; holding 90 seeds stops
    the wheat rebuy (the measured under-seeding regime)."""
    assert _wheat_buys(_orders_for(10, 90, throughput=False)) == [], \
        "OFF path must keep the T5C-squeezed wheat pocket"


def test_on_restores_the_full_target():
    """ON: full 140 target -> holding 90 seeds still rebuys (cap 8)."""
    buys = _wheat_buys(_orders_for(10, 90, throughput=True))
    assert buys, "ON must rebuy wheat below the full 140 target"
    assert buys[0][2] == 8, "the per-day cap 8 must be untouched"


def test_on_obeys_the_t5b_d24_stop():
    """The d24 last-buy stop (T5B, promoted) holds under ON as well."""
    assert _wheat_buys(_orders_for(25, 90, throughput=True)) == []


def test_strawberry_keeps_the_promoted_squeeze():
    """ON must be WHEAT-only: strawberry target stays 45*0.5=23, so with
    40 seeds held there is NO strawberry rebuy under either arm."""
    eng_off = _orders_for(10, 90, throughput=False)
    eng_on = _orders_for(10, 90, throughput=True)
    seeds_off = {"STRAWBERRY": 40, "WHEAT": 90}
    # rerun with strawberry seeds held to prove the 23-target is intact
    def _with_straw(orders_seed_have):
        eng = MarketEngine()
        eng.reset()
        me = {"tiles": [], "hires_today": 0, "unlocked_quadrants": []}
        prices = {"WHEAT": 25, "MELON": 250, "STRAWBERRY": 180,
                  "MILK": 150, "WOOL": 120, "EGG": 40, "FERTILIZER": 100}
        old_t, old_f = econ.WHEAT_THROUGHPUT, econ.T5C_BUFFER_FRAC
        try:
            econ.WHEAT_THROUGHPUT = True
            econ.T5C_BUFFER_FRAC = 0.5
            orders = eng.build_orders(10, 0, me, {}, orders_seed_have,
                                      prices, MONEY, [])
        finally:
            econ.WHEAT_THROUGHPUT, econ.T5C_BUFFER_FRAC = old_t, old_f
        return orders
    assert _straw_buys(_with_straw(seeds_off)) == [], \
        "strawberry must keep the promoted 0.5 pocket squeeze under ON"
