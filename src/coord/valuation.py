"""
coord/valuation.py - Stage 2: EconomicState + Projection -> Marginal Value.

ADVISORY and read-only: the layer ranks the shed/arrival pool by expected
marginal value and reports a hold/sell recommendation per item. Nothing is
wired to the agent's orders (that seam is Stage 3). No per-item rules, no
fixed sell days, no imported policy, no tuning: every number is measured,
derived from measured, or game-spec configuration (table below).

The mechanism (uniform for every item):
    value_k(d) = price_k(d) * (1 - discard_risk_k(d)) - cash_cost(d)
    value_k    = max over sell days d in [available_day .. today+HORIZON_DAYS]
  The sell day EMERGES from the maximization (argmax over the horizon); it
  is never a constant, never per-item, never per-day.

  price_k(d) = the MEASURED-drift price projection at d (Stage 1
  _projected_price: today's observed price + measured drift x days) PLUS
  the env curve's own marginal response to the k-th unit
  (market_price(inv_base + k - 1) - market_price(inv_base)): our own
  selling pressure is priced by the env's mechanism, the market's
  exogenous direction is the measured drift.

Parameter provenance:
  price_k(d)         measured + configuration: drift from the measured
                     price history; market_price + MARKET_PARAMS verbatim
                     from kaggriculture.py (game spec). The k-th unit
                     meets an inventory of: measured market.inventory +
                     our predicted own sells (Projection.policy_sales) up
                     to d + (k-1) pool units sold before it.
  discard_risk_k(d)  derived: the fraction of the k held units the shed
                     overflows (SHED_CAPACITY, env config) on any day before
                     d - EOD overflow is discarded (measured env behavior).
                     Occupancy comes from the Projection ledger.
  cash_cost(d)       derived, ACTIVE ONLY in the budget-constrained regime
                     (measured money < measured next_land_cost): gross x
                     measured farm cash rate x days held beyond availability
                     - the forgone return of the farm's own working capital.
                     0 when the farm's cash is not productive or the budget
                     is free.
  pool               measured shed + Projection deposits - the engine's own
                     predicted sells (policy_sales): the units this layer
                     could still influence; committed sells are not ranked.
"""

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from src.coord.config import HORIZON_DAYS, SEASON_END_DAY
from src.coord.projection import Projection, _price_drift, _projected_price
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
    best_sell_day: int            # argmax day (emerges from the mechanism)
    sell_price: int               # market_price at the best day's inventory
    value: float                  # gross * (1 - risk) - cash
    discard_risk: float           # 0..1 (occupancy overflow before the sale)
    cash_cost: float              # active only in the constrained regime


@dataclass
class ItemValuation:
    """Per-item advisory ranking of the pool (uniform mechanism)."""
    item: str
    pool: int                     # units the layer could still influence
    direction: str                # measured price direction (rising/falling/...)
    baseline_value: float         # pool value selling each unit as it lands
    best_value: float             # pool value at the pool's best sell day
    hold_premium: float           # (best - baseline) per unit
    best_sell_day: Optional[int]  # the pool's argmax day (None -> SELL_NOW)
    recommend: str                # SELL_NOW / HOLD_TO(d) / HOLD (advisory)
    reason: str
    units: List[UnitValuation] = field(default_factory=list)


@dataclass
class Valuation:
    """The full advisory read of one h0 build."""
    built_day: int
    items: Dict[str, ItemValuation] = field(default_factory=dict)
    cash_constrained: bool = False
    notes: List[str] = field(default_factory=list)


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
    projection ledger's h0 occupancy - derived)."""
    if sell_day <= available_day:
        return 0.0
    worst = 0.0
    for f in projection.days:
        if f.day < available_day or f.day >= sell_day:
            continue
        overflow = (f.occupancy + k) - SHED_CAPACITY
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
    """[(qty, available_day)] of the units the layer could still influence:
    the shed (minus today's committed sells) plus the horizon deposits,
    minus the engine's own predicted sells per day. Clamped at 0."""
    shed_qty = state.shed.get(item)
    shed_qty = shed_qty.value if shed_qty is not None else 0
    today_sales = 0
    for f in projection.days:
        if f.day == today:
            today_sales = f.policy_sales.get(item, 0)
    leftover = max(0, shed_qty - today_sales)
    chunks = [(leftover, today)]
    for f in projection.days:
        q = 0
        for _slot, dep_item, qty in f.deposits:
            if dep_item == item:
                q += qty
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

    Uniform mechanism for every item: value_k(d) = price_k(d) *
    (1 - discard_risk_k(d)) - cash_cost(d), maximized over the horizon;
    the sell day emerges from the maximization.
    """
    today = state.day.value
    horizon_end = min(today + HORIZON_DAYS, SEASON_END_DAY)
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

        units = []
        k = 1
        for qty, avail in chunks:
            # deposits may land beyond the season end (the projection's
            # 5-day window can cross day 29): there is no market after the
            # season - the unit can only sell on the last trading day.
            avail = min(avail, horizon_end)
            for _u in range(qty):
                best_v = -1.0
                best_d = avail
                best_price = 0
                best_risk = 0.0
                best_cash = 0.0
                for d in range(avail, horizon_end + 1):
                    price = _expected_price_k(state, registry, projection,
                                              item, d, k, today)
                    risk = _discard_risk(projection, avail, d, k)
                    cash = 0.0
                    if constrained and cash_rate > 0:
                        cash = price * cash_rate * (d - avail)
                    v = price * (1.0 - risk) - cash
                    if v > best_v:
                        best_v, best_d, best_price = v, d, price
                        best_risk, best_cash = risk, cash
                units.append(UnitValuation(
                    k=k, available_day=avail, best_sell_day=best_d,
                    sell_price=best_price, value=best_v,
                    discard_risk=best_risk, cash_cost=best_cash))
                k += 1

        baseline = sum(u.value if u.best_sell_day == u.available_day
                       else _expected_price_k(state, registry, projection,
                                              item, u.available_day, u.k,
                                              today) * (1.0 - _discard_risk(
                                                  projection,
                                                  u.available_day,
                                                  u.available_day, u.k))
                       for u in units)
        best = sum(u.value for u in units)
        premium = (best - baseline) / pool
        best_days = [u.best_sell_day for u in units]
        best_day = max(best_days) if best_days else None
        rising_at_end = best_day == horizon_end
        if premium > 0.0:
            if rising_at_end:
                recommend = "HOLD"
                reason = ("value still rising at horizon end (%s trend); "
                          "waiting premium %.1f/unit" % (direction, premium))
            else:
                recommend = "HOLD_TO_%d" % best_day
                reason = ("price %s; optimal sell day %d emerges from the "
                          "argmax, premium %.1f/unit"
                          % (direction, best_day, premium))
        else:
            recommend = "SELL_NOW"
            reason = ("price %s; holding adds no value (premium %.1f/unit): "
                      "the mechanism sells as the units land"
                      % (direction, premium))
        out.items[item] = ItemValuation(
            item=item, pool=pool, direction=direction,
            baseline_value=baseline, best_value=best,
            hold_premium=premium, best_sell_day=best_day,
            recommend=recommend, reason=reason, units=units)

    return out
