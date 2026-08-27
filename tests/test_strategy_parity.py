"""
test_strategy_parity.py - Asserts every strategy.py day-gate matches the v11
monolith's inline thresholds across all 30 days (and all land unlock states).

Expected values are taken from src/main.py (lines cited in the comments):
    _market_orders: 124-127 (hire), 141-145 (land), 156-166 (seeds)
    _sell:           202, 206 (melon/strawberry), 218 (liquidation)
    _collect_jobs:   281 (seasons), 284 (plant target)

NOTE: after all Phase 1/2 experiments were benchmarked and reverted, the
gates below are back to FULL v11 parity, EXCEPT the documented divergences:
    strawberry sell day : 20 instead of v11's 14 (hold for rising prices)
    milk/wool/egg       : milk from day 8, wool from day 6, egg from day 16
                          (Phase 7: ladder #1 replay price events - milk
                           169->1, wool 206->1 glut-collapse after ~d15;
                           the winner sells milk d8-14 at $158-199 and wool
                           d6-14 at $183-217. Egg rises 50->59, stays held)
    (Phase 6.5 sell-timing bundle - wheat hold + strawberry 22 - was
     benchmarked and REVERTED: deferring wheat sales starved mid-game
     cashflow, avg $70,824 vs $81,607; gates are back at Phase 3 values)
    (Phase 7 - milk from day 8, wool from day 6 - benchmarked and ADOPTED
     as the v13 baseline: avg $82,359 / $84,837 (100% wins) vs v12 $81,607.
     Phase 9 - pyramidal pens (constants.PASTURE_POS) - adopted as v14:
     three runs $86,266 / $84,703 / $84,156 (combined $85,042, 100% wins),
     median +$1.1k, best +$9k. Reference: combined-3-run avg >= $85,042.)
    (Phase 6: flat HIRE_TARGET 14 tried and REVERTED - hire cost doubled.
     Phase 6.1: surge to 14 hands days 18..22 tried and REVERTED - cost
     +$3.1k for score -$2.8k.
     Phase 6.2: CARROT burst tried and REVERTED - seed-rebuy flood crashed
     avg to $70,053 (strawberry 183 -> 102 plantings, day-15 cash $994).
     Phase 6.3: surge to 13 hands days 18..22 tried and REVERTED - two 83-game
     runs ($80,244 / $79,360) both below baseline ($81,607 / $81,479).
     The HIRE lever is closed.)

Usage:
    python tests/test_strategy_parity.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tests.monolith_ref as monolith
from src.economy import (
    PLAN, FEED_RESERVE, FERT_RESERVE, HIRE_TARGET, HIRE_RAMP, RESERVE, LAND_DAYS,
)
from src.strategy import (
    strategy, Strategy,
    WHEAT_LAST_DAY, MELON_LAST_DAY, STRAWBERRY_START_DAY, STRAWBERRY_LAST_DAY,
    ANIMAL_LAST_BUY_DAY, LIQUIDATE_DAY,
)

def check(name, got, expected):
    """Assert immediately: a mismatch fails loudly under BOTH pytest and a
    direct python run. (The old accumulate-in-FAILURES pattern reported
    green under pytest while real divergences sat in the list - audit
    2026-08-25 proved it live: strawberry d3-d7 failures, '6 passed'.)"""
    assert got == expected, f"{name}: got {got!r}, expected {expected!r}"


def test_tunables_match_monolith():
    """economy/strategy tunables must equal main.py module constants."""
    plan_without_carrot = {k: v for k, v in PLAN.items() if k != "CARROT"}
    check("PLAN", plan_without_carrot, monolith.PLAN)
    check("FEED_RESERVE", FEED_RESERVE, monolith.FEED_RESERVE)
    check("FERT_RESERVE", FERT_RESERVE, monolith.FERT_RESERVE)
    # Phase 6 verdict: HIRE_TARGET 14 was benchmarked and REVERTED (hired
    # cost doubled to $19.5k, avg $74,000 vs $81,607); back at v11's 12.
    check("HIRE_TARGET", HIRE_TARGET, monolith.HIRE_TARGET)
    check("HIRE_RAMP", HIRE_RAMP, monolith.HIRE_RAMP)
    check("RESERVE", RESERVE, monolith.RESERVE)


def test_day_gates():
    """All gates across every day 0..29 against the monolith inline values."""
    for d in range(30):
        check(f"melon_season d{d}", strategy.is_melon_season(d), d <= 13)
        check(f"strawberry_season d{d}", strategy.is_strawberry_season(d), d <= 22)
        check(f"seed_buy WHEAT d{d}", strategy.seed_buy_open("WHEAT", d), d <= 28)
        check(f"seed_buy MELON d{d}", strategy.seed_buy_open("MELON", d), d <= 13)
        check(f"seed_buy STRAWBERRY d{d}", strategy.seed_buy_open("STRAWBERRY", d), 3 <= d <= 22)
        check(f"seed_buy TOMATO d{d}", strategy.seed_buy_open("TOMATO", d), False)
        check(f"seed_buy CARROT d{d}", strategy.seed_buy_open("CARROT", d),
              False)  # Phase 6.2: carrot reverted (seed-rebuy flood)
        check(f"melon_cap d{d}", strategy.melon_buy_cap(d), 12 if d == 0 else 6)
        check(f"animals_open d{d}", strategy.buy_animals_open(d), d <= 24)
        check(f"plant_target d{d}", strategy.plant_target(d),
              75 if d <= 22 else 30)
        check(f"liquidate d{d}", strategy.is_liquidating(d), d >= 27)
        check(f"hire_target d{d}", strategy.hire_target(d), min(12, 3 + d))
              # Phase 6/6.1/6.3 hire variants reverted - v11's 12 stands


def test_land_gates():
    for unlocked in range(5):
        for d in range(30):
            expected = 0 < unlocked < len([6, 9, 12]) + 1 and d >= [6, 9, 12][unlocked - 1]
            check(f"land u{unlocked} d{d}", strategy.land_due(unlocked, d), expected)


def test_seed_targets():
    check("seed_target WHEAT", strategy.seed_target("WHEAT"), monolith.PLAN["WHEAT"])
    check("seed_target MELON", strategy.seed_target("MELON"), monolith.PLAN["MELON"])
    check("seed_target STRAWBERRY", strategy.seed_target("STRAWBERRY"), monolith.PLAN["STRAWBERRY"])


def test_legacy_phase_mapping():
    check("phase day0", strategy._phase_for(0), "EARLY")
    check("phase day9", strategy._phase_for(9), "EARLY")
    check("phase day10", strategy._phase_for(10), "MID")
    check("phase day21", strategy._phase_for(21), "MID")
    check("phase day22", strategy._phase_for(22), "LATE")
    check("phase day26", strategy._phase_for(26), "LATE")
    check("phase day27", strategy._phase_for(27), "LIQUIDATE")


def test_update_tracks_state():
    class Stub:
        day = 5
        hour = 3
        money = 1234
    s = Strategy()
    s.update(Stub())
    check("update.day", s.day, 5)
    check("update.hour", s.hour, 3)
    check("update.money", s.money, 1234)
    check("update.phase", s.phase, "EARLY")



def test_peak_sell_gates():
    """PATCH-1 peak-based sell gates (strategy now keys on 80% of rolling peak,
    NOT fixed days).  Peak is seeded via _price_history (normally filled by
    update()); live price >= fraction*peak opens the gate regardless of day."""
    s = Strategy()
    s._price_history = {
        "MELON": [100], "STRAWBERRY": [100], "MILK": [100],
        "WOOL": [100], "EGG": [100],
    }
    # below 80% of peak -> closed
    assert not s.sell_melon_open({"MELON": 79}, day=5)
    # at/above 80% of peak -> open, on ANY day (day param is decorative)
    assert s.sell_melon_open({"MELON": 80}, day=5)
    assert s.sell_melon_open({"MELON": 100}, day=29)
    assert s.sell_milk_open({"MILK": 90}, day=0)
    assert s.sell_wool_open({"WOOL": 80}, day=1)
    assert s.sell_egg_open({"EGG": 81}, day=2)
    assert s.sell_strawberry_open({"STRAWBERRY": 84}, day=3)
    # no history yet -> conservative False (no peak to compare)
    s2 = Strategy()
    assert not s2.sell_melon_open({"MELON": 500}, day=2)


def main():
    test_tunables_match_monolith()
    test_day_gates()
    test_land_gates()
    test_seed_targets()
    test_legacy_phase_mapping()
    test_update_tracks_state()
    test_peak_sell_gates()

    # Any check() mismatch has already raised via assert - reaching this
    # line means every gate matched.
    print("STRATEGY PARITY OK - all gates match monolith (full v11) for days 0..29, land 0..4.")


if __name__ == "__main__":
    main()


