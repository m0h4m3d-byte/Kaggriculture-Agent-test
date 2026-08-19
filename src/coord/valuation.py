"""
coord/valuation.py - Stage 2: EconomicState + Projection -> Marginal Value.

ADVISORY and read-only: the layer ranks the shed/arrival pool by expected
marginal value and reports a hold/sell recommendation per item. Nothing is
wired to the agent's orders (that seam is Stage 3). No per-item rules, no
fixed sell days, no imported policy, no tuning: every number is measured,
derived from measured, or game-spec configuration (table below).

The mechanism (uniform for every item; D3 - EXECUTABLE valuation, Stage
3/B revision):
    value_k = max(S_k, T_k, 0)
    S_k     = price_k(today)             - the EXIT value: an in-shed unit
              can be sold today at the h0 market (gross, no risk: nothing
              stands between the order and the money).
    T_k     = price_k(d*) * (1 - r_k) - c_k(d*)   - the HOLD value to the
              terminal day d* = max(LIQUIDATE_DAY, available_day): the
              legacy's day-27 liquidation gate sells every non-animal shed
              item, and after the season end there is no market at all
              (reward = the final money; leftover inventory is worth
              zero). d* is the LAST EXECUTABLE sale day of the season, so
              the argmax over [today .. d*] reduces to two points (price
              monotone over the window, risk and cash non-decreasing
              toward d*).
    The sell day is EMERGENT from the two-point comparison; it is never a
    constant, never per-item, never per-day.

    forgone gain  g_k = value_k - S_k = max(0, T_k - S_k): the upside a
    unit forgoes if the coordination exits it today. The Stage-3 allocator
    ranks EXIT CANDIDATES (in-shed units) by g ascending - the resource is
    the marginal shed slot and the cost of freeing it is the forgone gain,
    NOT the level value V. The V-level ranking is correct only when every
    candidate shares the same S (uniform sell price) - a 10-shed world; the
    env has ONE mixed shed (capacity 100, src/economy SHED_CAPACITY; env
    private.shed), so S differs across items and the V-ranking is not
    valid (E1, Stage 3/B).

  price_k(d) = the confidence-shrunk price projection at d (Stage 1
  _projected_price: OLS trend over the last 5 measured days, OLS momentum
  over the last 3 (the momentum wins on sign disagreement - a turn), the
  fitted LEVEL at today as the anchor, and the drift multiplied by a 0..1
  confidence = depth x snr x distance decay - the premium shrinks with the
  distance from the measured history; the horizon premium saturates at
  2.5 x confidence x drift for d beyond 6 days) PLUS the env curve's own
  marginal response to the k-th unit (market_price(inv_base + k - 1) -
  market_price(inv_base)): our own selling pressure is priced by the env's
  mechanism, the market's exogenous direction is the measured trend read
  through the confidence.

Parameter provenance:
  price_k(d)         measured + configuration: drift from the measured
                     price history; market_price + MARKET_PARAMS verbatim
                     from kaggriculture.py (game spec). The k-th unit
                     meets an inventory of: measured market.inventory +
                     our predicted own sells (Projection.policy_sales) up
                     to d + (k-1) pool units sold before it.
  discard_risk_k(d)  derived: the fraction of the k held units the shed
                     overflows (SHED_CAPACITY, env config) on any day
                     before the sale - EOD overflow is discarded (measured
                     env behavior). Occupancy comes from the Projection
                     ledger's RAW pre-clamp total (an overflow is exactly
                     the pressure the layer manages).
  cash_cost(d)       derived, ACTIVE ONLY in the budget-constrained regime
                     (measured money < measured next_land_cost): gross x
                     measured farm cash rate x days held beyond availability
                     - the forgone return of the farm's own working capital.
                     0 when the farm's cash is not productive or the budget
                     is free.
  pool               measured shed + Projection deposits - the engine's own
                     predicted sells (policy_sales): the units this layer
                     could still influence; committed sells are not ranked.
  A unit whose deposit lands AFTER the season end (available_day > 29)
  can never be sold: value 0, never an exit candidate (the projection's
  5-day window can cross day 29 - such units are valued honestly at 0).
"""

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from src.coord.config import (LIQUIDATE_DAY, SEASON_END_DAY,
                              CONFIDENCE_HIGH_TAG, CONFIDENCE_LOW_TAG)
from src.coord.projection import Projection, _projected_price, price_confidence
from src.coord.state import EconomicState, CoordRegistry
from src.economy import SHED_CAPACITY

# ============================================================
# Env market mechanism (verbatim from kaggle_environments/envs/
# kaggriculture/kaggriculture.py - GAME SPEC, configuration provenance)
# ============================================================
MARKET_I0 = 10000
PRICE_FLOOR = 1

MARKET_PARAMS = {
    "WHEAT":      {"base":  25, "I0": MARKET_I0, "T": 400, "below_func": "sqrt",   "below_target": 0.80, "above_func": "log",    "above_target": 0.20},
    "CARROT":     {"base":  35, "I0": MARKET_I0, "T": 450, "below_func": "log",    "below_target": 0.20, "above_func": "sqrt",   "above_target": 0.70},
    "TOMATO":     {"base":  60, "I0": MARKET_I0, "T": 200, "below_func": "linear", "below_target": 0.40, "above_func": "sqrt",   "above_target": 0.60},
    "STRAWBERRY": {"base": 120, "I0": MARKET_I0, "T": 100, "below_func": "sqrt",   "below_target": 0.70, "above_func": "linear", "above_target": 1.60},
    "MELON":      {"base": 250, "I0": MARKET_I0, "T": 300, "below_func": "log",    "below_target": 0.20, "above_func": "sq",     "above_target": 3.60},
    "EGG":        {"base":  50, "I0": MARKET_I0, "T": 332, "below_func": "linear", "below_target": 0.40, "above_func": "log",    "above_target": 0.20},
    "MILK":       {"base": 160, "I0": MARKET_I0, "T": 122, "below_func": "sqrt",   "below_target": 0.60, "above_func": "linear", "above_target": 1.60},
    "WOOL":       {"base": 200, "I0": MARKET_I0, "T": 105, "below_func": "log",    "below_target": 0.20, "above_func": "sq",     "above_target": 3.20},
    "FERTILIZER": {"base": 100, "I0": MARKET_I0, "T": 200, "below_func": "linear", "below_target": 0.40, "above_func": "linear", "above_target": 0.40},
}


def _shape(func, x):
    x = max(0.0, x)
    if func == "linear":
        return x
    if func == "sq":
        return x * x
    if func == "sqrt":
        return math.sqrt(x)
    if func == "log":
        return math.log(1.0 + x)
    if func == "log10":
        return math.log10(1.0 + x)
    return x


def market_price(item, inventory, params=None):
    """The env's price curve: base + shaped deviation around I0 (scarcity
    below, glut above), floored at PRICE_FLOOR (verbatim env)."""
    p = (params or MARKET_PARAMS)[item]
    base = p["base"]
    I0 = p["I0"]
    T = p["T"]
    if inventory < I0:
        f = p["below_func"]
        amp = p["below_target"] * base / _shape(f, T)
        price = base + amp * _shape(f, I0 - inventory)
    else:
        f = p["above_func"]
        amp = p["above_target"] * base / _shape(f, T)
        price = base - amp * _shape(f, inventory - I0)
    return max(PRICE_FLOOR, int(round(price)))


# ============================================================
# Valuation structures
# ============================================================
@dataclass
class UnitValuation:
    """The value of the k-th marginal pool unit of an item."""
    k: int
    available_day: int            # the day the unit lands in the shed
    best_sell_day: int            # the executable argmax day (today for an
                                  # in-shed exit, d* for a hold)
    sell_price: int               # S = price today for an in-shed unit (the
                                  # EXIT price the coordination realizes);
                                  # p̂(d*) for a future arrival
    value: float                  # max(S, T, 0) - the executable value
    discard_risk: float           # 0..1 (raw occupancy overflow before d*)
    cash_cost: float              # active only in the constrained regime
    item: str = ""                # the item the unit belongs to
    terminal_day: int = 0         # d* = max(LIQUIDATE_DAY, available_day)
    g: Optional[float] = None     # forgone gain = value - sell_price for an
                                  # in-shed unit (the allocator's exit cost);
                                  # None for future arrivals (never exit
                                  # candidates)


@dataclass
class ItemValuation:
    """Per-item advisory ranking of the pool (uniform mechanism)."""
    item: str
    pool: int                     # units the layer could still influence
    direction: str                # measured price direction (rising/falling/...)
    price_confidence: float       # 0..1 continuous reliability of the drift
    baseline_value: float         # pool value selling each unit as it lands
    best_value: float             # pool value at the pool's best sell day
    hold_premium: float           # (best - baseline) per unit
    best_sell_day: Optional[int]  # the pool's argmax day (None -> SELL_NOW)
    recommend: str                # SELL_NOW / HOLD (advisory)
    reason: str
    units: List[UnitValuation] = field(default_factory=list)


@dataclass
class Valuation:
    """The full advisory read of one h0 build."""
    built_day: int
    items: Dict[str, ItemValuation] = field(default_factory=dict)
    cash_constrained: bool = False
    notes: List[str] = field(default_factory=list)


def confidence_label(conf: float) -> str:
    """Trace LABEL for the continuous confidence value (an operating
    assumption for interpretability - NEVER a decision threshold)."""
    if conf >= CONFIDENCE_HIGH_TAG:
        return "high"
    if conf < CONFIDENCE_LOW_TAG:
        return "low"
    return "mid"


# ============================================================
# Mechanism internals
# ============================================================
def _inventory_base(state: EconomicState, projection: Projection,
                    item: str, day: int) -> int:
    """Measured market inventory + our predicted own sells up to `day`
    (the engine's own sales shift the market inventory - derived)."""
    tag = state.market_inventory.get(item)
    base = tag.value if tag is not None else 0
    for f in projection.days:
        if f.day > day:
            break
        base += f.policy_sales.get(item, 0)
    return base


def _expected_price_k(state: EconomicState, registry: CoordRegistry,
                      projection: Projection, item: str, day: int,
                      k: int, today: int) -> int:
    """price_k(d): the measured-drift projection at d (today's observed
    price + measured drift x days) plus the env curve's own marginal
    response to the k-th unit (our selling pressure, priced by the env's
    mechanism). Floored at PRICE_FLOOR."""
    tag = state.market_prices.get(item)
    p_today = tag.value if tag is not None else 0
    level = _projected_price(registry, item, p_today, day, today)
    base_inv = _inventory_base(state, projection, item, day)
    marginal = (market_price(item, base_inv + k - 1)
                - market_price(item, base_inv))
    return max(PRICE_FLOOR, level + marginal)


def _discard_risk(projection: Projection, available_day: int,
                  sell_day: int, k: int) -> float:
    """The fraction of the k held units the shed overflows on any day before
    the sale (EOD discard is a measured env behavior; occupancy is the
    projection ledger's RAW pre-clamp total - the overflow pressure the
    coordination manages - derived)."""
    if sell_day <= available_day:
        return 0.0
    worst = 0.0
    for f in projection.days:
        if f.day < available_day or f.day >= sell_day:
            continue
        occ = getattr(f, "raw_occupancy", f.occupancy)
        overflow = (occ + k) - SHED_CAPACITY
        risk = overflow / max(1, k)
        if risk > worst:
            worst = risk
    return min(1.0, max(0.0, worst))


def _cash_rate(registry: CoordRegistry) -> float:
    """Measured farm cash productivity: mean daily h0-money growth over the
    last recorded days, as a fraction of the money level. Negative growth
    means the cash is not productive (no penalty). 0 when too short."""
    days = sorted(registry.h0_money.keys())
    if len(days) < 2:
        return 0.0
    money = [registry.h0_money[d] for d in days]
    deltas = [money[i] - money[i - 1] for i in range(1, len(money))]
    level = sum(money) / len(money)
    rate = sum(deltas) / len(deltas) / level if level > 0 else 0.0
    return max(0.0, rate)


def _pool_chunks(state: EconomicState, projection: Projection,
                 item: str, today: int) -> List[Tuple[int, int]]:
    """[(qty, available_day)] of the units the layer could still influence
    - the pool EXCLUDES the owner's units (including today's): the shed
    minus the owner's sell intent for TODAY (the first flow models today,
    f.day - 1 == today) plus the horizon deposits minus the owner's
    predicted sells per landing day. Clamped at 0."""
    shed_qty = state.shed.get(item)
    shed_qty = shed_qty.value if shed_qty is not None else 0
    today_sales = 0
    for f in projection.days:
        if f.day - 1 == today:
            today_sales = f.policy_sales.get(item, 0)
    leftover = max(0, shed_qty - today_sales)
    chunks = [(leftover, today)]
    for f in projection.days:
        q = 0
        for _slot, dep_item, qty in f.deposits:
            if dep_item == item:
                q += qty
        if f.day - 1 != today:
            q -= f.policy_sales.get(item, 0)
        if q > 0:
            chunks.append((q, f.day))
    return chunks


# ============================================================
# The valuation entry point (advisory read)
# ============================================================
def value_flows(state: EconomicState, registry: CoordRegistry,
                projection: Projection) -> Valuation:
    """Rank every item present in the pool by expected marginal value.

    Uniform mechanism for every item (D3, executable valuation):
        value_k = max(S_k, T_k, 0) with S_k = price_k(today) and
        T_k = price_k(d*) * (1 - risk) - cash at the terminal day
        d* = max(LIQUIDATE_DAY, available_day); the sell day emerges from
        the two-point comparison. g_k = value_k - S_k is the allocator's
        exit cost (forgone gain).
    """
    today = state.day.value
    cash_rate = _cash_rate(registry)
    next_land = state.alternatives.get("next_land_cost")
    next_land_cost = next_land.value if next_land is not None else None
    constrained = (next_land_cost is not None
                   and state.money.value < next_land_cost)
    out = Valuation(built_day=today, cash_constrained=constrained)

    # The env's private.shed counts ANIMALS as well (products + animals);
    # only the marketable products are valued - animals are placement
    # inventory, not sellable units (MARKET_PARAMS keys == env PRODUCTS).
    items = sorted({i for i in state.shed
                    if state.shed.get(i) is not None
                    and state.shed.get(i).value > 0}
                   | {i for f in projection.days
                      for _s, i, _q in f.deposits})
    items = [i for i in items if i in MARKET_PARAMS]
    if constrained:
        out.notes.append(
            "cash-constrained: money %d < next land %d -> cash penalty active"
            % (state.money.value, next_land_cost))

    for item in items:
        chunks = _pool_chunks(state, projection, item, today)
        pool = sum(q for q, _a in chunks)
        if pool <= 0:
            continue
        direction = state.price_direction.get(item)
        direction = direction.value if direction is not None else "flat"
        conf = price_confidence(registry, item)

        units = []
        k = 1
        for qty, avail in chunks:
            if avail > SEASON_END_DAY:
                # a deposit landing beyond the season end can never be sold
                # (the market stops at day 29; leftover inventory is worth
                # zero) - value 0, never an exit candidate.
                for _u in range(qty):
                    units.append(UnitValuation(
                        k=k, available_day=avail,
                        best_sell_day=SEASON_END_DAY,
                        sell_price=0, value=0.0, discard_risk=0.0,
                        cash_cost=0.0, item=item,
                        terminal_day=SEASON_END_DAY))
                    k += 1
                continue
            # EXECUTABLE evaluation days (D3): today - the exit day of an
            # in-shed unit - and d* = max(LIQUIDATE_DAY, avail) - the last
            # executable sale day of the season (the legacy's day-27
            # liquidation gate, then no market at all). Days in between are
            # dominated: the price projection is monotone between the
            # endpoints, the discard risk and cash cost are non-decreasing
            # toward d*.
            terminal = max(LIQUIDATE_DAY, avail)
            for _u in range(qty):
                if avail == today:
                    sell_price = _expected_price_k(state, registry,
                                                   projection, item,
                                                   today, k, today)
                    hold_price = _expected_price_k(state, registry,
                                                   projection, item,
                                                   terminal, k, today)
                    risk = _discard_risk(projection, avail, terminal, k)
                    cash = 0.0
                    if constrained and cash_rate > 0:
                        cash = hold_price * cash_rate * (terminal - avail)
                    hold_v = hold_price * (1.0 - risk) - cash
                    if hold_v > sell_price:
                        value, best_d = hold_v, terminal
                    else:
                        value, best_d = float(sell_price), avail
                    g = value - sell_price
                else:
                    # a future arrival cannot be sold today: its executable
                    # value is the hold value to the terminal day (0 when
                    # the hold is worthless); never an exit candidate.
                    hold_price = _expected_price_k(state, registry,
                                                   projection, item,
                                                   terminal, k, today)
                    risk = _discard_risk(projection, avail, terminal, k)
                    cash = 0.0
                    if constrained and cash_rate > 0:
                        cash = hold_price * cash_rate * (terminal - avail)
                    value = max(0.0, hold_price * (1.0 - risk) - cash)
                    best_d = terminal
                    sell_price = hold_price
                    g = None
                units.append(UnitValuation(
                    k=k, available_day=avail, best_sell_day=best_d,
                    sell_price=sell_price, value=value,
                    discard_risk=risk, cash_cost=cash, item=item,
                    terminal_day=terminal, g=g))
                k += 1

        baseline = sum(u.sell_price if u.available_day == today
                       else u.value for u in units)
        best = sum(u.value for u in units)
        premium = (best - baseline) / pool
        best_days = [u.best_sell_day for u in units]
        best_day = max(best_days) if best_days else None
        if premium > 0.0:
            recommend = "HOLD"
            reason = ("value still rising at the terminal day %d (%s trend); "
                      "waiting premium %.1f/unit"
                      % (max(LIQUIDATE_DAY, today), direction, premium))
        else:
            recommend = "SELL_NOW"
            reason = ("price %s; holding adds no value (premium %.1f/unit): "
                      "sell as the units land"
                      % (direction, premium))
        out.items[item] = ItemValuation(
            item=item, pool=pool, direction=direction,
            price_confidence=conf,
            baseline_value=baseline, best_value=best,
            hold_premium=premium, best_sell_day=best_day,
            recommend=recommend, reason=reason, units=units)

    return out
