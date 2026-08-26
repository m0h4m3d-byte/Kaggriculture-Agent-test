"""
test_sentinel_milk_peak.py - Focused unit tests for the BATCH-V18 promotion:
KAGG_SENTINEL_MILK_PEAK shipped ON by default (opt-out env KAGG_SENTINEL_MILK_PEAK=0).

Drives MarketEngine._sell directly with synthetic daily curves:
  1. crash-after-peak bull  -> bail fires at the -15% drawdown day, even > d20;
  2. all-game riser (ep99781149 shape) -> NEVER fires (live no-harm pin);
  3. flag OFF restores legacy bit-exact behaviour (no fire after d20).

Usage: pytest tests/test_sentinel_milk_peak.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.economy as econ
from src.economy import MarketEngine


def _run_curve(prices_by_day):
    """Feed a {day: milk_price} curve through _sell; return (orders_per_day, engine)."""
    eng = MarketEngine()
    eng.reset()
    fired = []
    for day in sorted(prices_by_day):
        p = prices_by_day[day]
        orders = []
        eng._sell(orders, {"MILK": 5}, {"MILK": p}, day, animals_now=0)
        if any(o[0] == "SELL" and o[1] == "MILK" for o in orders):
            fired.append(day)
        # keep shed stocked so every day is an independent sell decision
    return fired, eng


def test_bail_catches_late_peak_inside_window():
    """Late-forming peak (d16 @240) collapsing inside the d16-19 window:
    sentinel bails d18 @200; legacy anchors on frozen d12 (195) so 200 >
    0.85*195 and rides to the d20 hold-expiry dump. (Feed starts at the
    d12 classification day - pre-d12 the gate is open for BOTH paths.)"""
    curve = {12: 195, 13: 210, 14: 210, 15: 210,
             16: 240, 17: 236, 18: 200, 19: 190, 20: 185}
    fired_on, eng = _run_curve(curve)
    assert eng.bail_fires >= 1, "sentinel must bail on the d18 drawdown"
    assert fired_on[0] == 18, f"first sentinel sell expected d18, got {fired_on}"

    old = econ.SENTINEL_MILK_PEAK
    try:
        econ.SENTINEL_MILK_PEAK = False
        legacy_fired, legacy = _run_curve(curve)
        assert legacy.bail_fires == 0, "legacy must not bail (anchor d12)"
        assert legacy_fired[0] == 20, \
            f"legacy holds bulls to d20 expiry, first sell {legacy_fired}"
    finally:
        econ.SENTINEL_MILK_PEAK = old


def test_no_fire_on_all_game_riser():
    # ep99781149 shape: monotone rise 160 -> 297; running peak always >= price/0.85.
    curve = {d: 160 + 5 * d for d in range(0, 30)}
    fired, eng = _run_curve(curve)
    assert eng.bail_fires == 0, "riser must never trip the running-peak bail"
    # legacy hold-day sales still happen (bull holds to d20)
    assert 20 in fired


def test_flag_off_matches_legacy_first_sell():
    """Post-d20 collapse: BOTH paths sell daily once the d20 hold expires -
    the sentinel's edge is confined to the d16-19 window (covered above);
    this pins that OFF restores the exact legacy gate (no early bail)."""
    curve = {12: 195, 13: 200, 14: 205, 15: 230,
             16: 260, 17: 258, 18: 255, 19: 256,
             20: 250, 21: 180, 22: 150, 23: 120}   # collapse only AFTER d20
    old = econ.SENTINEL_MILK_PEAK
    try:
        econ.SENTINEL_MILK_PEAK = False
        fired, eng = _run_curve(curve)
        assert eng.bail_fires == 0, "legacy must never bail"
        assert fired[0] == 20, f"legacy first sell at d20 expiry, got {fired}"
    finally:
        econ.SENTINEL_MILK_PEAK = old


def test_default_is_on():
    assert econ.SENTINEL_MILK_PEAK is True, \
        "V18 promotion: SENTINEL_MILK_PEAK must default ON"
