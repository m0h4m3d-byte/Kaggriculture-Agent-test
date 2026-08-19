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
   5. uniformity:       one mechanism for every item - no per-item branches
                        (the executable sell day emerges from the two-point
                        comparison: exit today vs hold to the terminal day)
   6. price projection: the OLS-5 trend anchored at the FITTED level, the
                        OLS-3 momentum winning on sign disagreement (a
                        turn), and the confidence (depth x snr x distance
                        decay) shrinking the premium with the distance from
                        the measured history - one-day noise cannot create
                        a confident trend; flat history projects flat
   7. executable valuation (D3): value_k = max(S_k, T_k, 0) with the
                        terminal day d* = max(LIQUIDATE_DAY, available_day)
                        - the last executable sale day of the season (the
                        day-27 liquidation gate, no market after day 29);
                        g_k = value_k - S_k is the allocator's exit cost
                        (the forgone gain); a deposit landing after the
                        season end is worth 0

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
    """A synthetic projection: the DayFlow occupancy IS the raw pre-clamp
    signal (real projections always set raw_occupancy; the fixtures model
    the raw curve the coordination reads - occupancies > 100 are legal
    here, they represent the overflow pressure)."""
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
            raw_occupancy=occupancies.get(d, 30),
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
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}     # drift +0.7
    proj = mk_projection({})
    free = mk_state(money=2000, shed={"WHEAT": 10},
                    prices={"WHEAT": 26}, inv={"WHEAT": 10000},
                    direction={"WHEAT": "rising"}, next_land=1000)
    tight = mk_state(money=800, shed={"WHEAT": 10},
                     prices={"WHEAT": 26}, inv={"WHEAT": 10000},
                     direction={"WHEAT": "rising"}, next_land=1000)
    reg_free = mk_registry(hist)
    # a MILD cash rate (~1%/day): high enough to pull the optimal day
    # inside the horizon, low enough that the confidence-shrunk holding
    # premium (~1.7%/day) stays visible for the first days.
    reg_tight = mk_registry(hist, h0_money={8: 1000, 9: 1010, 10: 1020})
    v_free = value_flows(free, reg_free, proj).items["WHEAT"]
    v_tight = value_flows(tight, reg_tight, proj).items["WHEAT"]
    check("day: rising trend saturates at the TERMINAL day (the day-27 "
          "liquidation gate) when holding is free",
          v_free.best_sell_day == 27, f"best={v_free.best_sell_day}")
    check("day: the cash alternative pulls the optimal day INSIDE the "
          "horizon (the day is data-driven, not fixed)",
          v_tight.best_sell_day < v_free.best_sell_day,
          f"{v_tight.best_sell_day} vs {v_free.best_sell_day}")
    check("day: cash-constrained holding adds no value -> SELL_NOW (today)",
          v_tight.best_sell_day == 10, f"best={v_tight.best_sell_day}")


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
    check("capacity: congestion prices the MARGINAL units at today (V = S: "
          "exit now) while the first units still ride the trend to the "
          "terminal day",
          min(u.best_sell_day for u in v_full.units) < 27
          and all(u.best_sell_day == 27 for u in v_empty.units),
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
    reg = mk_registry(hist, h0_money={8: 1000, 9: 1010, 10: 1020})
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
    valued. The terminal day of an in-shed unit is
    max(LIQUIDATE_DAY, available_day) - at day 28 the day-27 liquidation
    gate has already fired and the market ends at 29, so the ONLY
    executable sell day is today: even a rising item sells now."""
    from src.coord.config import SEASON_END_DAY, LIQUIDATE_DAY
    hist = {"WHEAT": [(25, 26), (26, 27), (27, 28), (28, 29)]}   # drift +1
    state = mk_state(day=28, shed={"WHEAT": 10}, prices={"WHEAT": 29},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    proj = mk_projection({})
    v = value_flows(state, mk_registry(hist), proj).items["WHEAT"]
    check("season: no value beyond the last trading day",
          v.best_sell_day <= SEASON_END_DAY, f"best={v.best_sell_day}")
    check("season: terminal day = max(LIQUIDATE_DAY, available_day)",
          all(u.terminal_day == max(LIQUIDATE_DAY, u.available_day)
              for u in v.units),
          str([(u.available_day, u.terminal_day) for u in v.units]))
    check("season: at day 28 the only executable day is today",
          v.best_sell_day == 28, f"best={v.best_sell_day}")
    check("season: sell-day never exceeds the season end",
          all(u.best_sell_day <= SEASON_END_DAY for u in v.units),
          "unit day beyond season end")


# ============================================================
# 7. Executable valuation (D3): the two-point value, the forgone
#    gain g, and the terminal day
# ============================================================
def test_g_is_the_forgone_gain():
    rising = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}
    falling = {"WHEAT": [(7, 30), (8, 29), (9, 28), (10, 26)]}
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    proj = mk_projection({})
    v_up = value_flows(state, mk_registry(rising), proj).items["WHEAT"]
    st_fall = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                       inv={"WHEAT": 10000}, direction={"WHEAT": "falling"})
    v_down = value_flows(st_fall, mk_registry(falling), proj).items["WHEAT"]
    check("g: rising in-shed unit -> g = value - S > 0",
          all(u.g == u.value - u.sell_price and u.g > 0
              for u in v_up.units),
          str([(u.g, u.value, u.sell_price) for u in v_up.units[:3]]))
    check("g: falling in-shed unit -> g = 0 (value == S, nothing forgoen)",
          all(u.g == 0.0 for u in v_down.units),
          str([u.g for u in v_down.units[:3]]))
    check("g: the terminal day is the liquidation gate for in-shed units",
          all(u.terminal_day == 27 for u in v_up.units),
          str([u.terminal_day for u in v_up.units[:3]]))


def test_arrival_units_are_not_exit_candidates():
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}
    state = mk_state(day=10, shed={"WHEAT": 5}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    proj = mk_projection({12: 30}, deposits={12: {"WHEAT": 4}})
    v = value_flows(state, mk_registry(hist), proj).items["WHEAT"]
    arrivals = [u for u in v.units if u.available_day == 12]
    check("arrival: valued at the terminal day, not today",
          len(arrivals) == 4 and all(u.best_sell_day == 27
                                     for u in arrivals),
          str([(u.available_day, u.best_sell_day) for u in arrivals]))
    check("arrival: never an exit candidate (g is None)",
          all(u.g is None for u in arrivals),
          str([u.g for u in arrivals]))
    check("arrival: positive executable value on a rising trend",
          all(u.value > 0 for u in arrivals),
          str([u.value for u in arrivals]))


def test_deposit_after_season_end_is_zero():
    hist = {"WHEAT": [(25, 26), (26, 27), (27, 28), (28, 29)]}
    state = mk_state(day=28, shed={}, prices={"WHEAT": 29},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    proj = mk_projection({}, deposits={31: {"WHEAT": 5}}, built_day=28)
    v = value_flows(state, mk_registry(hist), proj).items["WHEAT"]
    check("late deposit: valued at 0 (no market after the season end)",
          all(u.value == 0.0 and u.sell_price == 0 for u in v.units),
          str([(u.value, u.sell_price) for u in v.units]))


# ============================================================
# 6. Price projection refinement: OLS trend, momentum reversal,
#    fitted-level anchor, confidence shrinkage
# ============================================================
def test_confidence_shrinks_with_distance():
    from src.coord.projection import _projected_price
    hist = {"WHEAT": [(6, 23), (7, 24), (8, 24), (9, 25), (10, 26)]}
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    v = value_flows(state, mk_registry(hist), mk_projection({})).items["WHEAT"]
    check("confidence: continuous 0..1", 0.0 < v.price_confidence <= 1.0,
          str(v.price_confidence))
    reg = mk_registry(hist)
    inc1 = (_projected_price(reg, "WHEAT", 26, 12, 10)
            - _projected_price(reg, "WHEAT", 26, 11, 10))
    inc2 = (_projected_price(reg, "WHEAT", 26, 13, 10)
            - _projected_price(reg, "WHEAT", 26, 12, 10))
    check("confidence: the marginal premium SHRINKS with distance",
          inc2 < inc1, f"{inc2} vs {inc1}")


def test_anchor_smooths_noise():
    from src.coord.projection import _projected_price, _trend_estimate
    # a one-day spike on the last measured day: the anchor is the FITTED
    # level (the spike is smoothed at today) and the drift stays the OLS
    # slope - the spike's own delta does not become the trend; the far
    # premium is confidence-shrunk, far below the naive extrapolation.
    hist = {"WHEAT": [(6, 23), (7, 24), (8, 24), (9, 25), (10, 30)]}
    reg = mk_registry(hist)
    p_today = _projected_price(reg, "WHEAT", 30, 10, 10)
    check("anchor: the fitted level smooths the spike at today",
          p_today < 30, f"{p_today} vs raw 30")
    drift, _level, _conf = _trend_estimate(reg, "WHEAT")
    check("anchor: the drift is the OLS slope, not the spike delta",
          abs(drift - 1.5) < 0.01, f"drift {drift:.2f} (spike delta 5)")
    p_far = _projected_price(reg, "WHEAT", 30, 15, 10)
    check("anchor: the far premium is confidence-shrunk",
          p_far < 35.0, f"{p_far} (naive spike extrapolation 55)")


def test_reversal_momentum_wins():
    """5-day rising trend + a 3-day turn: the momentum overrides the trend
    on sign disagreement (a turn in progress) - the mechanism sells."""
    hist = {"WHEAT": [(6, 20), (7, 24), (8, 28), (9, 31), (10, 24)]}
    state = mk_state(day=10, shed={"WHEAT": 10}, prices={"WHEAT": 24},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "flat"})
    v = value_flows(state, mk_registry(hist), mk_projection({})).items["WHEAT"]
    check("reversal: the 3-day turn wins over the 5-day trend",
          v.recommend == "SELL_NOW", v.recommend)


def test_flat_history_projects_flat():
    hist = {"WHEAT": [(7, 25), (8, 25), (9, 25), (10, 25)]}
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 25},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "flat"})
    v = value_flows(state, mk_registry(hist), mk_projection({})).items["WHEAT"]
    check("flat: confidence 0 (no drift, no projection)",
          v.price_confidence == 0.0, str(v.price_confidence))
    check("flat: sells as the units land", v.recommend == "SELL_NOW",
          v.recommend)


def test_confidence_labels():
    from src.coord.valuation import confidence_label
    check("label: high at 0.6", confidence_label(0.6) == "high",
          confidence_label(0.6))
    check("label: low below 0.3", confidence_label(0.29) == "low",
          confidence_label(0.29))
    check("label: mid between", confidence_label(0.45) == "mid",
          confidence_label(0.45))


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
    test_confidence_shrinks_with_distance()
    test_anchor_smooths_noise()
    test_reversal_momentum_wins()
    test_flat_history_projects_flat()
    test_confidence_labels()
    test_g_is_the_forgone_gain()
    test_arrival_units_are_not_exit_candidates()
    test_deposit_after_season_end_is_zero()
    if FAILURES:
        print("VALUATION LOGIC FAILED:")
        for f in FAILURES:
            print("  -", f)
        sys.exit(1)
    print("VALUATION LOGIC OK - 19 logical cases hold (no tuning, no fixed days).")