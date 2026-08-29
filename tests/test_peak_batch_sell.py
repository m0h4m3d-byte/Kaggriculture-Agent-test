"""C2 - PEAK BATCH SELL (KAGG_PEAK_BATCH_SELL) unit tests.

Direct `_sell`-level tests pin the guard semantics requested for C2:
  1. OFF path stays bit-identical to the v18 baseline melon rule (sell on sight).
  2. ON holds melon while the market is still at/above its running peak.
  3. ON batch-dumps the WHOLE shed tranche in ONE order on a >=15% retreat.
  4. ON force-dumps on/after the force day even with no retreat.
  5. The MILK bull-hold (v18 SENTINEL) is NEVER touched by C2 - identical
     MILK orders under both arms.
  6. force_dump (shed-pressure overflow) always wins over the C2 hold.

Flag accessed via module-level constant (environment pattern: tests set
econ.C2_PEAK_BATCH_SELL directly; production reads it once at import).
"""

import pytest

import src.economy as econ


@pytest.fixture(autouse=True)
def _c2_off_default():
    econ.C2_PEAK_BATCH_SELL = False
    yield
    econ.C2_PEAK_BATCH_SELL = False


def _sell_orders(shed, prices, day, animals_now=0, unlocked_shops=None):
    eng = econ.MarketEngine()
    orders = []
    eng._sell(orders, shed, prices, day, animals_now, unlocked_shops=unlocked_shops)
    return orders, eng


def _melons(orders):
    return [o for o in orders if o[0] == "SELL" and o[1] == "MELON"]


def test_off_sells_melon_on_sight_like_v18():
    orders, _ = _sell_orders({"MELON": 40, "MILK": 0},
                             {"MELON": 200, "MILK": 160}, 8)
    assert _melons(orders) == [["SELL", "MELON", 40]]


def test_on_holds_while_climbing():
    econ.C2_PEAK_BATCH_SELL = True
    orders, _ = _sell_orders({"MELON": 40, "MILK": 0},
                             {"MELON": 200, "MILK": 160}, 8)
    assert _melons(orders) == []   # HOLD: price still at the running peak


def test_on_batches_on_retreat():
    econ.C2_PEAK_BATCH_SELL = True
    eng = econ.MarketEngine()
    o1 = []
    eng._sell(o1, {"MELON": 5, "MILK": 0}, {"MELON": 250, "MILK": 160}, 8, 0)
    assert _melons(o1) == []                    # peak 250 -> still climbing
    o2 = []
    eng._sell(o2, {"MELON": 65, "MILK": 0},
              {"MELON": 200, "MILK": 160}, 9, 0)   # 200 <= 0.85*250
    assert _melons(o2) == [["SELL", "MELON", 65]]   # ONE tranche


def test_on_force_day_dumps_even_without_retreat():
    econ.C2_PEAK_BATCH_SELL = True
    eng = econ.MarketEngine()
    o1 = []
    eng._sell(o1, {"MELON": 3, "MILK": 0}, {"MELON": 260, "MILK": 160}, 11, 0)
    assert _melons(o1) == []                     # day 11 < force day -> hold
    o2 = []
    eng._sell(o2, {"MELON": 3, "MILK": 0}, {"MELON": 260, "MILK": 160}, 12, 0)
    assert _melons(o2) == [["SELL", "MELON", 3]]  # force day -> dump


def test_milk_bull_hold_untouched():
    """Identical MILK orders under OFF and ON in a bull world (v18 SENTINEL)."""
    base_shed = {"MELON": 10, "MILK": 30, "WOOL": 0, "EGG": 0,
                 "FERTILIZER": 2, "STRAWBERRY": 0, "WHEAT": 0}
    price = {"MELON": 200, "MILK": 160, "WOOL": 200, "EGG": 50,
             "FERTILIZER": 100, "STRAWBERRY": 120, "WHEAT": 25}

    def _arm(flag_on):
        econ.C2_PEAK_BATCH_SELL = flag_on
        eng = econ.MarketEngine()
        # force a bull state (d12 classification done externally) with a
        # sliding tail at d16 -- the exact v18 SENTINEL bail scenario.
        eng.milk_bull = True
        eng.milk_d12_price = 190
        eng.milk_peak = 190
        orders = []
        eng._sell(orders, dict(base_shed), dict(price), 16, animals_now=4)
        return [o for o in orders if o[0] == "SELL" and o[1] == "MILK"]

    off_milk = _arm(False)
    on_milk = _arm(True)
    assert on_milk == off_milk


def test_force_dump_wins_over_hold():
    econ.C2_PEAK_BATCH_SELL = True
    # shed 81/100 (>= SHED_DUMP_AT=80): force_dump overrides the C2 hold.
    shed = {"MELON": 40, "MILK": 30, "WOOL": 11, "EGG": 0,
            "FERTILIZER": 0, "STRAWBERRY": 0, "WHEAT": 0}
    price = {"MELON": 200, "MILK": 160, "WOOL": 200, "EGG": 50,
             "FERTILIZER": 100, "STRAWBERRY": 120, "WHEAT": 25}
    orders, _ = _sell_orders(shed, price, 8, animals_now=4)
    assert _melons(orders) == [["SELL", "MELON", 40]]