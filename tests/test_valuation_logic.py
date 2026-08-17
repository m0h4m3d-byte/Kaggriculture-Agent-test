"""
test_valuation_logic.py - PHASE 6 Stage 2 (Valuation): logical validation
on KNOWN cases, driven by synthetic measured history.

The tests assert the LOGICAL properties the mechanism must satisfy - not
specific numbers, not KAWASHIGI-like behavior, and no tuning:

  1. rising resource:  future value rises as the measured trend continues
  2. falling resource: holding value declines -> SELL_NOW (the mechanism
                       picks today; no fixed sell day anywhere)
  3. wave peak:        after the inflection the optimal day pulls back and
                       the waiting premium falls (SELL_NOW on a hard turn)
  4. sensitivity:      the SAME item's value changes when the expected
                       price, the sell day, the quantity (marginal units),
                       the scarce-capacity cost, or the alternatives
                       (cash-constrained regime) change
  5. uniformity:       one mechanism for every item - no per-item branches,
                       no fixed days (the argmax day is data-driven)

Usage:
    python tests/test_valuation_logic.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.coord.state import (EconomicState, CoordRegistry, M, D, C)
from src.coord.projection import Projection, DayFlow
from src.coord.valuation import value_flows

FAILURES = []


def check(name, cond, detail=""):
    if not cond:
        FAILURES.append(f"{name}: {detail}")


def mk_state(day=10, money=2000, shed=None, inv=None, prices=None,
             direction=None, next_land=1000):
    shed = shed or {}
    inv = inv or {}
    prices = prices or {}
    direction = direction or {}
    return EconomicState(
        day=M(day), hour=M(0), step=M(0), player=M(0), money=M(money),
        unlocked_quadrants=M(["NW", "NE"]), hands=M(1), hires_today=M(0),
        shed={k: M(v) for k, v in shed.items()},
        seeds={}, in_transit={},
        market_prices={k: M(v) for k, v in prices.items()},
        market_inventory={k: M(v) for k, v in inv.items()},
        town_shops=M([]), shed_occupancy=D(sum(shed.values())),
        shed_sellable=D(sum(shed.values())), shed_headroom=D(100),
        feed_demand=D(0), feed_gap_today=D(0), crop_tiles=[],
        animal_tiles=[], placed_herd={},
        price_direction={k: D(v, "synthetic") for k, v in direction.items()},
        alternatives={
            "next_land_cost": D(next_land, "synthetic"),
            "next_land": D("SW", "synthetic"),
            "next_hire_cost": D(2, "synthetic"),
            "seed_costs": C({}),
        },
    )


def mk_registry(history, h0_money=None):
    reg = CoordRegistry()
    reg.price_history = {item: list(pairs) for item, pairs in history.items()}
    if history:
        reg._last_price_day = max(
            d for pairs in history.values() for d, _p in pairs)
    reg.h0_money = dict(h0_money or {})
    return reg


def mk_projection(occupancies, deposits=None, sales=None, horizon=5,
                  built_day=10):
    deposits = deposits or {}
    sales = sales or {}
    days = []
    for t in range(1, horizon + 1):
        d = built_day + t
        days.append(DayFlow(
            day=d,
            deposits=[("EOD", item, q) for item, q in deposits.get(d, {}).items()],
            policy_sales=dict(sales.get(d, {})),
            occupancy=occupancies.get(d, 30),
        ))
    return Projection(built_day=built_day, built_hour=0, horizon=horizon,
                      days=days, peak_occupancy=0, notes=[])


# ============================================================
# 1. Rising resource: future value rises with the continuing trend
# ============================================================
def test_rising_trend():
    base = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}      # drift +1
    steeper = {"WHEAT": [(7, 22), (8, 23), (9, 25), (10, 27)]}   # drift +2
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    proj = mk_projection({})
    v1 = value_flows(state, mk_registry(base), proj).items["WHEAT"]
    v2 = value_flows(state, mk_registry(steeper), proj).items["WHEAT"]
    check("rising: optimal day in the future",
          v1.best_sell_day is not None and v1.best_sell_day > 10,
          f"best={v1.best_sell_day}")
    check("rising: positive holding premium", v1.hold_premium > 0,
          f"premium={v1.hold_premium}")
    check("rising: premium grows with the trend", v2.hold_premium > v1.hold_premium,
          f"{v2.hold_premium} vs {v1.hold_premium}")
    check("rising: not SELL_NOW", v1.recommend != "SELL_NOW", v1.recommend)


# ============================================================
# 2. Falling resource: holding value declines -> SELL_NOW emerges
# ============================================================
def test_falling_trend():
    history = {"WHEAT": [(7, 30), (8, 29), (9, 28), (10, 26)]}   # drift -2
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "falling"})
    proj = mk_projection({})
    v = value_flows(state, mk_registry(history), proj).items["WHEAT"]
    check("falling: mechanism sells today (no fixed day)",
          v.recommend == "SELL_NOW", v.recommend)
    check("falling: no positive premium", v.hold_premium <= 0,
          f"premium={v.hold_premium}")
    check("falling: optimal day is today",
          v.best_sell_day == 10 or v.best_sell_day is None,
          f"best={v.best_sell_day}")


# ============================================================
# 3. Wave peak: waiting value falls after the inflection
# ============================================================
def test_inflection():
    rising = {"WHEAT": [(6, 20), (7, 24), (8, 28), (9, 31)]}        # drift +4
    soft_turn = {"WHEAT": [(6, 20), (7, 24), (8, 28), (9, 31), (10, 29)]}
    hard_turn = {"WHEAT": [(6, 20), (7, 24), (8, 28), (9, 31), (10, 24)]}
    state = mk_state(day=10, shed={"WHEAT": 10}, prices={"WHEAT": 29},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "flat"})
    proj = mk_projection({})
    v_before = value_flows(state, mk_registry(rising), proj).items["WHEAT"]
    v_soft = value_flows(state, mk_registry(soft_turn), proj).items["WHEAT"]
    v_hard = value_flows(state, mk_registry(hard_turn), proj).items["WHEAT"]
    check("inflection: optimal day pulls back after the turn",
          v_soft.best_sell_day <= v_before.best_sell_day,
          f"{v_soft.best_sell_day} vs {v_before.best_sell_day}")
    check("inflection: waiting premium falls after the turn",
          v_soft.hold_premium < v_before.hold_premium,
          f"{v_soft.hold_premium} vs {v_before.hold_premium}")
    check("inflection: hard turn -> SELL_NOW",
          v_hard.recommend == "SELL_NOW", v_hard.recommend)


# ============================================================
# 4. Sensitivity of the SAME item
# ============================================================
def test_price_level_sensitivity():
    flat = {"WHEAT": [(7, 22), (8, 22), (9, 22), (10, 22)]}     # drift 0
    rising = {"WHEAT": [(7, 30), (8, 30), (9, 31), (10, 32)]}   # drift +1
    st_low = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 22},
                      inv={"WHEAT": 10000}, direction={"WHEAT": "flat"})
    st_high = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 32},
                       inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    proj = mk_projection({})
    v_low = value_flows(st_low, mk_registry(flat), proj).items["WHEAT"]
    v_high = value_flows(st_high, mk_registry(rising), proj).items["WHEAT"]
    check("price: higher expected price -> higher value",
          v_high.best_value > v_low.best_value,
          f"{v_high.best_value} vs {v_low.best_value}")


def test_sell_day_sensitivity():
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}     # drift +1
    proj = mk_projection({})
    free = mk_state(money=2000, shed={"WHEAT": 10},
                    prices={"WHEAT": 26}, inv={"WHEAT": 10000},
                    direction={"WHEAT": "rising"}, next_land=1000)
    tight = mk_state(money=800, shed={"WHEAT": 10},
                     prices={"WHEAT": 26}, inv={"WHEAT": 10000},
                     direction={"WHEAT": "rising"}, next_land=1000)
    reg_free = mk_registry(hist)
    reg_tight = mk_registry(hist, h0_money={8: 1000, 9: 1035, 10: 1070})
    v_free = value_flows(free, reg_free, proj).items["WHEAT"]
    v_tight = value_flows(tight, reg_tight, proj).items["WHEAT"]
    check("day: rising trend saturates at the horizon end when holding is "
          "free", v_free.best_sell_day == 15, f"best={v_free.best_sell_day}")
    check("day: the cash alternative pulls the optimal day INSIDE the "
          "horizon (the day is data-driven, not fixed)",
          v_tight.best_sell_day < v_free.best_sell_day,
          f"{v_tight.best_sell_day} vs {v_free.best_sell_day}")
    check("day: inside the horizon", 10 < v_tight.best_sell_day <= 15,
          f"best={v_tight.best_sell_day}")


def test_quantity_sensitivity():
    state = mk_state(shed={"WHEAT": 25}, prices={"WHEAT": 25},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "flat"})
    proj = mk_projection({})
    v = value_flows(state, mk_registry(
        {"WHEAT": [(7, 25), (8, 25), (9, 25), (10, 25)]}), proj).items["WHEAT"]
    values = [u.value for u in v.units]
    check("quantity: marginal value non-increasing in k",
          all(values[i] >= values[i + 1] for i in range(len(values) - 1)),
          str(values[:6]))
    check("quantity: the k-th unit is worth <= the first",
          values[0] >= values[-1], f"{values[0]} vs {values[-1]}")


def test_opportunity_cost_sensitivity():
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    empty = mk_projection({11: 30, 12: 30})
    full = mk_projection({11: 98, 12: 98})
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}
    v_empty = value_flows(state, mk_registry(hist), empty).items["WHEAT"]
    v_full = value_flows(state, mk_registry(hist), full).items["WHEAT"]
    check("capacity: scarce shed lowers the hold value",
          v_full.best_value < v_empty.best_value,
          f"{v_full.best_value} vs {v_empty.best_value}")
    check("capacity: congestion pushes the MARGINAL units to exit before "
          "the congested day (the first units still ride the trend)",
          min(u.best_sell_day for u in v_full.units) < 15
          and all(u.best_sell_day == 15 for u in v_empty.units),
          f"full={min(u.best_sell_day for u in v_full.units)} "
          f"empty={min(u.best_sell_day for u in v_empty.units)}")


def test_cash_alternative_sensitivity():
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}
    proj = mk_projection({})
    constrained = mk_state(money=800, shed={"WHEAT": 10},
                           prices={"WHEAT": 26}, inv={"WHEAT": 10000},
                           direction={"WHEAT": "rising"}, next_land=1000)
    free = mk_state(money=2000, shed={"WHEAT": 10},
                    prices={"WHEAT": 26}, inv={"WHEAT": 10000},
                    direction={"WHEAT": "rising"}, next_land=1000)
    reg = mk_registry(hist, h0_money={8: 1000, 9: 1035, 10: 1070})
    v_c = value_flows(constrained, reg, proj)
    v_f = value_flows(free, reg, proj)
    check("alternatives: constrained flag is reported",
          v_c.cash_constrained and not v_f.cash_constrained,
          f"{v_c.cash_constrained}/{v_f.cash_constrained}")
    check("alternatives: cash opportunity lowers the value",
          v_c.items["WHEAT"].best_value < v_f.items["WHEAT"].best_value,
          f"{v_c.items['WHEAT'].best_value} vs {v_f.items['WHEAT'].best_value}")
    check("alternatives: the cash regime moves the optimal day (earlier "
          "when the budget is tight)",
          v_c.items["WHEAT"].best_sell_day < v_f.items["WHEAT"].best_sell_day,
          f"{v_c.items['WHEAT'].best_sell_day} vs "
          f"{v_f.items['WHEAT'].best_sell_day}")


# ============================================================
# 5. Uniformity: one mechanism, no per-item rules, no fixed days
# ============================================================
def test_uniformity():
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)],
            "CARROT": [(7, 34), (8, 34), (9, 35), (10, 36)]}
    state = mk_state(shed={"WHEAT": 10, "CARROT": 10},
                     prices={"WHEAT": 26, "CARROT": 36},
                     inv={"WHEAT": 10000, "CARROT": 10000},
                     direction={"WHEAT": "rising", "CARROT": "rising"})
    proj = mk_projection({})
    v = value_flows(state, mk_registry(hist), proj)
    check("uniformity: both items ranked", set(v.items) == {"WHEAT", "CARROT"},
          str(set(v.items)))
    check("uniformity: same mechanism response to the same drift",
          v.items["WHEAT"].best_sell_day == v.items["CARROT"].best_sell_day,
          f"{v.items['WHEAT'].best_sell_day} vs {v.items['CARROT'].best_sell_day}")
    flat_hist = {"WHEAT": [(7, 25), (8, 25), (9, 25), (10, 25)],
                 "CARROT": [(7, 35), (8, 35), (9, 35), (10, 35)]}
    vf = value_flows(state, mk_registry(flat_hist), proj)
    check("uniformity: flat market -> both sell as they land",
          vf.items["WHEAT"].recommend == "SELL_NOW"
          and vf.items["CARROT"].recommend == "SELL_NOW",
          f"{vf.items['WHEAT'].recommend}/{vf.items['CARROT'].recommend}")


def test_animals_in_shed_ignored():
    """The env's private.shed counts ANIMALS too (products + animals):
    they are placement inventory, not sellable - the valuation must ignore
    them (regression: market_price('COW') used to raise KeyError)."""
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}
    state = mk_state(shed={"WHEAT": 10, "COW": 3, "SHEEP": 2},
                     prices={"WHEAT": 26}, inv={"WHEAT": 10000},
                     direction={"WHEAT": "rising"})
    proj = mk_projection({})
    v = value_flows(state, mk_registry(hist), proj)
    check("animals: no crash, only the product is valued",
          set(v.items) == {"WHEAT"}, str(set(v.items)))


def test_season_end_cap():
    """The market stops at the season end (day 29): no day beyond it is
    valued - near the end, even a rising item must sell on the last day."""
    from src.coord.config import SEASON_END_DAY
    hist = {"WHEAT": [(25, 26), (26, 27), (27, 28), (28, 29)]}   # drift +1
    state = mk_state(day=28, shed={"WHEAT": 10}, prices={"WHEAT": 29},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    proj = mk_projection({})
    v = value_flows(state, mk_registry(hist), proj).items["WHEAT"]
    check("season: no value beyond the last trading day",
          v.best_sell_day <= SEASON_END_DAY, f"best={v.best_sell_day}")
    check("season: rising item still sells on the last day",
          v.best_sell_day == SEASON_END_DAY, f"best={v.best_sell_day}")
    check("season: sell-day never exceeds the horizon",
          all(u.best_sell_day <= SEASON_END_DAY for u in v.units),
          "unit day beyond season end")


if __name__ == "__main__":
    test_rising_trend()
    test_falling_trend()
    test_inflection()
    test_price_level_sensitivity()
    test_sell_day_sensitivity()
    test_quantity_sensitivity()
    test_opportunity_cost_sensitivity()
    test_cash_alternative_sensitivity()
    test_uniformity()
    test_animals_in_shed_ignored()
    test_season_end_cap()
    if FAILURES:
        print("VALUATION LOGIC FAILED:")
        for f in FAILURES:
            print("  -", f)
        sys.exit(1)
    print("VALUATION LOGIC OK - 11 logical cases hold (no tuning, no fixed days).")