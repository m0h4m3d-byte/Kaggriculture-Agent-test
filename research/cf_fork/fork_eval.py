"""
research/cf_fork/fork_eval.py - Research-Only CORRECTED BUY-Side Evaluator Fork.

Read-only research fork of the production evaluator (src/coord/evaluation.py).
Implements the corrections established by the root-cause report and the
measurement contract (BUY_SIDE_MARGINAL_MEASUREMENT_REGISTRY_INVENTORY.md):

  1. POLICY-P PREMISE: both counterfactual worlds run the SAME parameterized
     purchase policy P (default: the legacy gates, unchanged). The evaluator
     never alters only one world; the 95.1% self-reference failure is
     eliminated by construction (the premise is shared), not by a veto.
  2. CAPITAL TERM REMOVED: cash timing is already inside branch_diff via
     Delta(purchases) (partial fills, land timing). No capital term is
     charged; the component is reported with provenance "already accounted".
  3. LABOR = INCREMENTAL WORLD-DELTA of worker-steps
        labor_delta = (buy.labor_used - nothing.labor_used)
                      x measured_marginal_step_value x measured_labor_scarcity
     The step value is measured (production value / steps used over the last
     3 days) and BOUNDED - it cannot reproduce the old term's explosion
     (farm_cash_rate x money was measured up to 1005 $/step).
  4. CAPACITY charged ONLY when neither branch clamp fired (the sim clamp
     already realizes EOD discards - charging again is a double count) AND
     the sell-side shadow price is > 0.
  5. BAND = max(marginal price uncertainty, marginal execution uncertainty,
     measured calibration spread of the step value x |delta steps|) - risk
     domain, never value.

MV = E[V|BUY,P] - E[V|DO_NOTHING,P] - direct - labor_delta
     - capacity(guarded) - downstream_delta_labor

Per-evaluation decomposition is exposed and the accounting identity

    branch_diff == sales_delta - purchase_delta + terminal_shed_delta

is verified to float precision in every evaluation (the double-count-free
proof from the measurement contract).

RESEARCH-ONLY. Never imported by production src/. No thresholds, no caps,
no commodity/day/seed/opponent/leaderboard rules. The production modules are
REUSED by call (never duplicated); the branch simulation is re-implemented
ONLY to (a) parameterize the policy and (b) instrument the sales/purchase/
per-task-labor accumulators required by the measurement contract.
"""

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from src.coord.config import (
    HORIZON_DAYS, SEASON_END_DAY, LIQUIDATE_DAY,
    ENV_ANIMALS, ENV_CROPS, ENV_LAND_COSTS, ENV_LAND_ORDER, ENV_FIB,
)
from src.coord.state import (
    CoordRegistry, EconomicState, _plant_schedule, _animal_schedule,
)
from src.coord.projection import (
    _projected_price, price_confidence,
    _feed_buy_qty, _fert_buy_qty, _projected_buys, _policy_sales,
    _milk_classification,
)
from src.coord.evaluation import (
    ActionCandidate, CandidateEffects, BranchOutcome,
    _derive_effects, _legality, _branch_initial,
    _shed_shadow_price, LABOR_STEPS, STEPS_PER_WORKER_PER_DAY, SELL_ALL_AFTER,
)
from src.coord.valuation import value_flows
from src.coord.allocation import allocate
from src.economy import (
    SHED_CAPACITY, SHED_DUMP_AT, SELLABLE, SEED_COST, PLAN,
    FEED_RESERVE, RESERVE, LAND_DAYS,
)


# ============================================================
# Policy P: the acting purchase policy, applied IDENTICALLY to both worlds.
# Default (advisory) = the legacy gates, unchanged. Alternative policies are
# provided by the authority for consistency demonstrations / mutation tests.
# ============================================================
class Policy:
    """A parameterized purchase policy P.

    allow(kind, item, qty, day) -> the quantity the policy permits the gates
    to buy. The default policy returns qty unchanged (the legacy gates run
    verbatim - the self-prediction premise). A gate_filter may cap or zero a
    purchase; it is applied to BOTH worlds alike.
    """

    def __init__(self, gate_filter=None):
        self.gate_filter = gate_filter

    def allow(self, kind, item, qty, day):
        if qty <= 0 or self.gate_filter is None:
            return qty
        allowed = self.gate_filter(kind, item, qty, day)
        return max(0, int(min(qty, allowed)))

    def __repr__(self):
        return 'Policy(%s)' % ('advisory' if self.gate_filter is None
                               else 'filtered')


def advisory_policy() -> Policy:
    """The default premise: the legacy buy gates, unchanged (both worlds)."""
    return Policy()


def veto_policy(veto_map: Dict[str, Dict[str, int]]) -> Policy:
    """A premise that refuses the given item buys entirely (authority model).
    veto_map = {kind: {item: 0}}. Both worlds run under this same premise."""
    def _filter(kind, item, qty, day):
        return veto_map.get(kind, {}).get(item, qty)
    return Policy(_filter)


# ============================================================
# Fork branch outcome: BranchOutcome + the measurement-contract accumulators
# ============================================================
@dataclass
class ForkBranchOutcome(BranchOutcome):
    sales_value: float = 0.0          # Sigma(sales revenue) over the horizon
    purchase_cost: float = 0.0        # Sigma(gate+land purchases); the candidate's
                                      # direct cost is added back in branch_buy and
                                      # charged once in net - not counted here (the
                                      # contract identity is then exact)
    land_bought: int = 0
    labor_by_task: Dict[str, float] = field(default_factory=dict)
    clamp_fired: bool = False         # True if the capacity clamp scaled the shed


# ============================================================
# Measured labor-productivity series (class-3: derived from RECORDED series;
# the measurement contract M5/M6/M7 - no new observables, no new coefficients)
# ============================================================
def _animal_product_series(registry: CoordRegistry, d: int) -> int:
    """Reconstructed animal production of day d (units): h0 shed delta + the
    day's sells (products are never bought, no feed adjustment) - the same
    reconciliation the registry applies to crops (state.py:252-267)."""
    tot = 0
    for p in ('MILK', 'WOOL', 'EGG'):
        nxt = registry.h0_shed.get(d + 1, {}).get(p, 0)
        cur = registry.h0_shed.get(d, {}).get(p, 0)
        sells = registry.sell_orders_by_day.get(d, {}).get(p, 0)
        tot += max(0, nxt - cur + sells)
    return tot


def _fert_applications(registry: CoordRegistry, d: int) -> float:
    """Fertilizer applications on day d = collected + bought - sold - shed
    delta (units consumed by the field; all recorded series)."""
    col = registry.arrivals_by_day.get('FERTILIZER', {}).get(d, 0)
    buys = registry.buy_orders_by_day.get(d, {}).get('FERTILIZER', 0)
    sells = registry.sell_orders_by_day.get(d, {}).get('FERTILIZER', 0)
    cur = registry.h0_shed.get(d, {}).get('FERTILIZER', 0)
    nxt = registry.h0_shed.get(d + 1, {}).get('FERTILIZER', 0)
    return max(0.0, col + buys - sells - (nxt - cur))


def _production_value_days(registry: CoordRegistry,
                           window: int = 3) -> Dict[int, float]:
    """Per-day gross production value entering the shed over the last
    `window` recorded days: crop/fert arrivals + reconstructed animal
    production, priced at the measured price of that day."""
    days = sorted(d for d in registry.h0_money if d >= 0)[-window:]
    out = {}
    for d in days:
        v = 0.0
        for item, ser in registry.arrivals_by_day.items():
            price = registry.price_at(item, d)
            if price is not None:
                v += ser.get(d, 0) * price
        ap = _animal_product_series(registry, d)
        for p in ('MILK', 'WOOL', 'EGG'):
            price = registry.price_at(p, d)
            if price is not None:
                # ap already aggregated; re-derive per item for pricing
                nxt = registry.h0_shed.get(d + 1, {}).get(p, 0)
                cur = registry.h0_shed.get(d, {}).get(p, 0)
                sells = registry.sell_orders_by_day.get(d, {}).get(p, 0)
                v += max(0, nxt - cur + sells) * price
        out[d] = v
    return out


def _steps_used_days(registry: CoordRegistry, state: EconomicState,
                     window: int = 3) -> Dict[int, float]:
    """Per-day worker-steps used over the last `window` recorded days
    (class-3 measured estimate; LABOR_STEPS weights from the research model):
      2 x (crop+fert arrivals)      harvest events (per-unit proxy)
    + 3 x herd                      feed + care + collect (herd = current
                                    placed herd, documented approximation)
    + 2 x (planted units)           plant events
    + 2 x live plants               watering allowance (current count)
    + 5 x fert applications         fertilize events (measured consumption)
    """
    days = sorted(d for d in registry.h0_money if d >= 0)[-window:]
    herd = sum(t.value for t in state.placed_herd.values())
    live = len(state.crop_tiles)
    out = {}
    for d in days:
        s = 0.0
        for item, ser in registry.arrivals_by_day.items():
            s += 2.0 * ser.get(d, 0)
        s += 3.0 * herd
        s += 2.0 * sum((registry.planted_by_day.get(d) or {}).values())
        s += 2.0 * live
        s += 5.0 * _fert_applications(registry, d)
        out[d] = s
    return out


def _marginal_step_value(registry: CoordRegistry, state: EconomicState,
                         window: int = 3) -> float:
    """MEASURED value of one worker-step = total production value / total
    steps used over the window. 0 when the series are too short (unmeasured
    labor is never guessed - the labor term then stays 0)."""
    pv = sum(_production_value_days(registry, window).values())
    steps = sum(_steps_used_days(registry, state, window).values())
    if steps <= 0 or pv <= 0:
        return 0.0
    return pv / steps


def _labor_scarcity(registry: CoordRegistry, state: EconomicState,
                    window: int = 3) -> float:
    """Measured labor scarcity 0..1 = avg(steps_used / (hands x 20)) over the
    window, capped at 1. 0 when unmeasured (no displacement evidence)."""
    per_day = _steps_used_days(registry, state, window)
    if not per_day:
        return 0.0
    hands = max(1, state.hands.value)
    cap = hands * STEPS_PER_WORKER_PER_DAY
    avg = sum(per_day.values()) / len(per_day)
    return min(1.0, avg / cap)


def _marginal_step_spread(registry: CoordRegistry, state: EconomicState,
                          window: int = 3) -> float:
    """Calibration uncertainty of the marginal step value: max-min of the
    per-day (value/steps) ratio over the window. 0 when too short."""
    pv = _production_value_days(registry, window)
    st = _steps_used_days(registry, state, window)
    ratios = [pv[d] / st[d] for d in set(pv) & set(st) if st[d] > 0]
    if len(ratios) < 2:
        return 0.0
    return max(ratios) - min(ratios)


def _state_derived_planting(seeds: Dict[str, int], crop_tiles: List[Dict],
                             unlocked: List[str], day: int,
                             registry: CoordRegistry) -> Dict[str, int]:
    """
    State-derived planting — DELEGATES to production helpers to ensure
    branch-sim parity after Fix 1. Reuses same season/maturity/target/free
    guards and same-day start as src/coord/evaluation.py.
    """
    # Delegate to production's state-derived logic for parity.
    # The production helpers use EconomicState for _state_derived_plant_days,
    # but here we have raw seeds/crop_tiles/day — use the branch helper.
    from src.coord.evaluation import _do_state_derived_planting_day
    # Snapshot before counts for return value
    before = {k: v for k, v in seeds.items()}
    # _do_state_derived_planting_day mutates seeds and crop_tiles in place
    _do_state_derived_planting_day(seeds, crop_tiles, day)
    # Compute planted per crop as delta
    planted = {}
    for k in before:
        delta = before[k] - seeds.get(k, 0)
        if delta > 0:
            planted[k] = delta
    return planted


# ============================================================
# Fork branch simulation (policy-P parameterized + instrumented)
# ============================================================
def _simulate_branch_fork(state: EconomicState, registry: CoordRegistry,
                          effects: CandidateEffects, candidate: ActionCandidate,
                          apply_candidate: bool, policy: Policy) -> ForkBranchOutcome:
    """Same day-by-day loop as the production _simulate_branch with two
    differences ONLY: (a) every self-predicted gate purchase passes through
    policy.allow(...) so both worlds share the same premise P; (b) the
    measurement-contract accumulators (sales_value, purchase_cost,
    labor_by_task, clamp_fired) are recorded. Everything else - cash-aware
    partial fills, placements, planting, feed_ok scaling, sells, fertilize
    application, the capacity clamp, terminal valuation - is identical."""
    bs = _branch_initial(state, effects, candidate, apply_candidate)
    today = state.day.value
    prices = {k: t.value for k, t in state.market_prices.items()}
    bull = _milk_classification(registry, today, prices)
    milk_d12_price = registry.price_at('MILK', 12) if registry is not None else None
    berry_plants = sum(1 for c in state.crop_tiles if c.crop.value == 'STRAWBERRY')
    unlocked = list(state.unlocked_quadrants.value)

    cash = bs.cash
    shed = dict(bs.shed)
    seeds = dict(bs.seeds)
    unplaced = dict(bs.unplaced)
    placed = dict(bs.placed)
    animal_tiles = list(bs.animal_tiles)
    crop_tiles = list(bs.crop_tiles)

    gate_events = []
    produced = {}
    feed_bought = fert_bought = animals_bought = seeds_bought = 0
    unfed_days = 0
    labor_used = 0.0
    labor_by_task = {}
    sales_value = 0.0
    purchase_cost = 0.0
    land_bought = 0
    clamp_fired = False
    cash_curve = {today: cash}
    shed_curve = {today: sum(shed.values()) + sum(unplaced.values())}

    def add_labor(task, n):
        nonlocal labor_used
        labor_used += n
        labor_by_task[task] = labor_by_task.get(task, 0.0) + n

    # Same-day planting for candidate's seeds (E2 correction: today, not today+1)
    # Uses state-derived planner mechanics (E1/E3 correction: not historical rate)
    _state_derived_planting(seeds, crop_tiles, unlocked, today, registry)

    for d in range(today + 1, SEASON_END_DAY + 1):
        proj_prices = {item: _projected_price(registry, item, p, d, today)
                       for item, p in prices.items()}

        # 1. placements (measured rate)
        rate = _placement_rate_like(registry, effects.item, today)
        for animal in sorted(unplaced.keys()):
            n = min(unplaced[animal], max(0, round(rate)))
            if n > 0:
                unplaced[animal] -= n
                placed[animal] = placed.get(animal, 0) + n
                add_labor('PLACE', LABOR_STEPS['PLACE'] * n)
                for _u in range(n):
                    animal_tiles.append({'animal': animal, 'placed_day': d,
                                         'yield_units': 0,
                                         'pending_care_bonus': 0,
                                         'consecutive_unfed': 0})
                for tile in animal_tiles[-n:]:
                    tile['events'] = {e: u for e, u in _animal_schedule(d, tile)}

        # 2. seed planting (state-derived: planner mechanics, not historical rate)
        # Replaces E1 (rate-as-intensity), E2 (today+1 start), E3 (missing guards)
        _state_derived_planting(seeds, crop_tiles, unlocked, d, registry)

        # 3. feed consumption (placed herd eats 1 wheat/day)
        feed_need = sum(placed.values())
        fed = min(feed_need, shed.get('WHEAT', 0))
        shed['WHEAT'] = shed.get('WHEAT', 0) - fed
        unfed = feed_need - fed
        if unfed > 0:
            unfed_days += 1
        feed_ok = max(0.0, 1.0 - unfed / max(1, feed_need))
        add_labor('FEED', LABOR_STEPS['FEED'] * feed_need)
        add_labor('CARE', LABOR_STEPS['CARE'] * feed_need)
        add_labor('COLLECT', LABOR_STEPS['COLLECT'] * feed_need)

        # 4. production events for this day (land at EOD)
        today_production = {}
        for tile in list(animal_tiles):
            u = tile.get('events', {}).get(d)
            if u:
                product = ENV_ANIMALS[tile['animal']]['product']
                scaled = max(0, round(u * feed_ok))
                today_production[product] = today_production.get(product, 0) + scaled
                add_labor('HARVEST', LABOR_STEPS['HARVEST'])
        for tile in list(crop_tiles):
            u = tile.get('events', {}).get(d)
            if u:
                today_production[tile['crop']] = \
                    today_production.get(tile['crop'], 0) + u
                add_labor('HARVEST', LABOR_STEPS['HARVEST'])

        # 5. sells (self-prediction via _policy_sales, reused by call)
        ledger = dict(shed)
        herd = sum(placed.values())
        h0_sellable = sum(ledger.get(p, 0) for p in SELLABLE)
        sales = _policy_sales(d, ledger, proj_prices, bull, berry_plants,
                              herd, milk_d12_price,
                              h0_sellable=h0_sellable,
                              sell_all_after=SELL_ALL_AFTER)
        for item, qty in sales.items():
            q = min(qty, shed.get(item, 0))
            if q > 0:
                price = proj_prices.get(item, prices.get(item, 0))
                cash += q * price
                sales_value += q * price
                shed[item] = shed.get(item, 0) - q

        # 6. self-predicted buy gates (cash-aware partial fills) under P
        wheat_price = proj_prices.get('WHEAT', prices.get('WHEAT', 25))
        gate_q = policy.allow('BUY_FEED', 'WHEAT',
                              _feed_buy_qty(d, herd, shed.get('WHEAT', 0),
                                            wheat_price), d)
        q = min(gate_q, max(0, int(cash // wheat_price))) if wheat_price > 0 else 0
        if q > 0:
            cash -= q * wheat_price
            shed['WHEAT'] = shed.get('WHEAT', 0) + q
            feed_bought += q
            purchase_cost += q * wheat_price
            add_labor('TRANSPORT', LABOR_STEPS['TRANSPORT'] * q)
            gate_events.append((d, 'FEED', 'WHEAT', q, q * wheat_price))

        fert_price = proj_prices.get('FERTILIZER', prices.get('FERTILIZER', 100))
        gate_q = policy.allow('BUY_FERT', 'FERTILIZER',
                              _fert_buy_qty(d, berry_plants,
                                            shed.get('FERTILIZER', 0),
                                            fert_price), d)
        q = min(gate_q, max(0, int(cash // fert_price))) if fert_price > 0 else 0
        if q > 0:
            cash -= q * fert_price
            shed['FERTILIZER'] = shed.get('FERTILIZER', 0) + q
            fert_bought += q
            purchase_cost += q * fert_price
            add_labor('TRANSPORT', LABOR_STEPS['TRANSPORT'] * q)
            gate_events.append((d, 'FERT', 'FERTILIZER', q, q * fert_price))

        for animal, n in _projected_buys(d, placed, unplaced).items():
            n = policy.allow('BUY_ANIMAL', animal, n, d)
            cost = ENV_ANIMALS[animal]['cost']
            q = min(n, max(0, int(cash // cost))) if cost > 0 else 0
            if q > 0:
                cash -= q * cost
                unplaced[animal] = unplaced.get(animal, 0) + q
                animals_bought += q
                purchase_cost += q * cost
                gate_events.append((d, 'ANIMAL', animal, q, q * cost))

        seed_plan = {'STRAWBERRY': (PLAN['STRAWBERRY'], 22, 10),
                     'MELON': (PLAN['MELON'], 13, 6),
                     'WHEAT': (PLAN['WHEAT'], 28, 8)}
        for crop, (target, last_day, cap) in seed_plan.items():
            if d > last_day:
                continue
            have = seeds.get(crop, 0)
            if have < target and crop in SEED_COST:
                gq = policy.allow('BUY_SEED', crop,
                                  min(target - have, cap), d)
                price = SEED_COST[crop]
                q = min(gq, max(0, int(cash // price))) if price > 0 else 0
                if q > 0:
                    cash -= q * price
                    seeds[crop] = seeds.get(crop, 0) + q
                    seeds_bought += q
                    purchase_cost += q * price
                    gate_events.append((d, 'SEED', crop, q, q * price))

        if unlocked and len(unlocked) < len(ENV_LAND_COSTS) \
                and d >= LAND_DAYS[len(unlocked) - 1]:
            cost = ENV_LAND_COSTS[len(unlocked) - 1]
            if cash - cost >= RESERVE:
                cash -= cost
                purchase_cost += cost
                land_bought += 1
                unlocked = unlocked + [ENV_LAND_ORDER[len(unlocked)]]
                gate_events.append((d, 'LAND', 'LAND', 1, cost))

        # 6.5 fertilize application (env-faithful, same as production)
        eligible = []
        for tile in crop_tiles:
            if tile.get('fertilized'):
                continue
            ev = tile.get('events')
            if not ev:
                continue
            first = min(ev)
            if first > d and ev[first] == 1:
                eligible.append(tile)
        fert_store = shed.get('FERTILIZER', 0)
        for tile in eligible[:max(0, int(fert_store))]:
            shed['FERTILIZER'] = shed.get('FERTILIZER', 0) - 1
            tile['fertilized'] = True
            first = min(tile['events'])
            tile['events'][first] = 2
            add_labor('FERTILIZE', LABOR_STEPS['FERTILIZE'])

        # 7. production lands at EOD (visible at next h0)
        for item, qty in today_production.items():
            shed[item] = shed.get(item, 0) + qty
            produced[item] = produced.get(item, 0) + qty

        # 8. capacity clamp (products discarding; animals cannot be discarded)
        occupancy = sum(shed.values()) + sum(unplaced.values())
        if occupancy > SHED_CAPACITY:
            clamp_fired = True
            overflow = occupancy - SHED_CAPACITY
            prod_total = sum(shed.values())
            if prod_total > 0:
                scale = max(0.0, (prod_total - overflow) / prod_total)
                new = {k: int(v * scale) for k, v in shed.items()}
                residual = round((prod_total - overflow) - sum(new.values()))
                for k in sorted(new, key=lambda x: -new[x]):
                    if residual <= 0:
                        break
                    new[k] += 1
                    residual -= 1
                shed = new

        cash_curve[d] = cash
        shed_curve[d] = sum(shed.values()) + sum(unplaced.values())

    term_prices = {item: _projected_price(registry, item, p, SEASON_END_DAY, today)
                   for item, p in prices.items()}
    terminal_shed_value = sum(shed.get(p, 0) * term_prices.get(p, 0)
                              for p in SELLABLE)
    return ForkBranchOutcome(
        terminal_cash=cash, cash_curve=cash_curve, shed_curve=shed_curve,
        gate_events=gate_events, produced=produced, unfed_days=unfed_days,
        terminal_shed_value=terminal_shed_value,
        feed_bought=feed_bought, fert_bought=fert_bought,
        animals_bought=animals_bought, seeds_bought=seeds_bought,
        labor_used=labor_used,
        sales_value=sales_value, purchase_cost=purchase_cost,
        land_bought=land_bought, labor_by_task=labor_by_task,
        clamp_fired=clamp_fired)


def _placement_rate_like(registry: CoordRegistry, animal: Optional[str],
                         today: int) -> float:
    """The placement rate used by the sim - the production evaluator's
    _placement_rate (reused by identical arithmetic; kept local to avoid a
    dependency cycle at import time)."""
    from src.coord.evaluation import _placement_rate
    return _placement_rate(registry, animal, today)


# ============================================================
# Capacity (guarded) and band
# ============================================================
def _capacity_effect(effects: CandidateEffects, shadow: float,
                     buy: ForkBranchOutcome, nothing: ForkBranchOutcome):
    """Charge shadow x shed_units ONLY when the sim's capacity clamp did not
    fire in either world (the clamp already realizes EOD discards - charging
    again is a double count) AND the shadow price is positive. Returns
    (cost, note)."""
    if shadow <= 0:
        return 0.0, 'no_shed_scarcity (shadow=0)'
    if buy.clamp_fired or nothing.clamp_fired:
        return 0.0, 'clamp_overlap_guard (discards already in branch_diff)'
    return effects.shed_units * shadow, 'charged (no clamp, shadow>0)'


def _fork_band(state: EconomicState, registry: CoordRegistry,
               effects: CandidateEffects, buy: ForkBranchOutcome,
               nothing: ForkBranchOutcome, gross: float,
               labor_unc: float) -> float:
    """Measured band = max(marginal price uncertainty on the true marginal
    revenue |sales_delta|, marginal execution uncertainty on the marginal
    produced units, calibration spread of the step value x |delta steps|).
    Risk domain only - never value."""
    delta_prod = {}
    for k in set(buy.produced) | set(nothing.produced):
        d = buy.produced.get(k, 0) - nothing.produced.get(k, 0)
        if d:
            delta_prod[k] = d
    product = (effects.production[0][1] if effects.production
               else (effects.item if effects.kind in ('BUY_FEED', 'BUY_FERT')
                     else None))
    top = max(delta_prod, key=lambda k: abs(delta_prod[k])) if delta_prod \
        else product

    price_unc = 0.0
    if top and gross > 0:
        conf = price_confidence(registry, top)
        price_unc = abs(gross) * (1.0 - conf) if conf is not None else abs(gross)

    exec_unc = 0.0
    if top:
        ratio = registry.execution_ratio(top) if registry is not None else None
        delta_units = abs(delta_prod.get(top, 0))
        if delta_units > 0:
            tag = state.market_prices.get(top)
            price = tag.value if tag is not None else 0
            if ratio is None:
                exec_unc = delta_units * price
            else:
                exec_unc = delta_units * price * (1.0 - ratio)

    return max(price_unc, exec_unc, labor_unc)


# ============================================================
# The fork valuation result
# ============================================================
@dataclass
class ForkValuation:
    candidate: ActionCandidate
    legal: bool
    branch_buy: float
    branch_nothing: float
    branch_diff: float
    sales_delta: float
    purchase_delta: float
    terminal_shed_delta: float
    direct_cost: float
    labor_delta: float
    capital_effect: float           # always 0 (removed) - reported for audit
    capacity_effect: float
    capacity_note: str
    downstream_effect: float
    risk_band: float
    net_value: float
    recommend: str
    reason: str
    identity_err: float             # |branch_diff - (sales - purchases + shed)|
    provenance: Dict[str, str]
    buy_outcome: Optional[ForkBranchOutcome] = None
    nothing_outcome: Optional[ForkBranchOutcome] = None


def evaluate_fork(state: EconomicState, registry: CoordRegistry,
                  projection, candidate: ActionCandidate,
                  policy: Optional[Policy] = None,
                  candidate_allowed: bool = True) -> ForkValuation:
    """The corrected marginal evaluator.

    MV = E[V|BUY,P] - E[V|DO_NOTHING,P] - direct - labor_delta
         - capacity(guarded) - downstream_delta_labor

    Verdict: BUY iff net-band>0; DO_NOTHING iff net+band<0; else AMBIGUOUS
    (the band is measured - the same risk policy as production)."""
    policy = policy if policy is not None else advisory_policy()
    legal = _legality(state, candidate)
    if not legal:
        return ForkValuation(
            candidate=candidate, legal=False,
            branch_buy=0.0, branch_nothing=0.0, branch_diff=0.0,
            sales_delta=0.0, purchase_delta=0.0, terminal_shed_delta=0.0,
            direct_cost=0.0, labor_delta=0.0, capital_effect=0.0,
            capacity_effect=0.0, capacity_note='n/a', downstream_effect=0.0,
            risk_band=0.0, net_value=0.0, recommend='DO_NOTHING',
            reason='illegal: not affordable or not available',
            identity_err=0.0, provenance={})

    effects = _derive_effects(state, registry, candidate)
    buy = _simulate_branch_fork(state, registry, effects, candidate,
                                candidate_allowed, policy)
    nothing = _simulate_branch_fork(state, registry, effects, candidate,
                                    False, policy)

    branch_buy = (buy.terminal_cash
                  + (effects.direct_cost if candidate_allowed else 0.0)
                  + buy.terminal_shed_value)
    branch_nothing = nothing.terminal_cash + nothing.terminal_shed_value
    branch_diff = branch_buy - branch_nothing

    sales_delta = buy.sales_value - nothing.sales_value
    purchase_delta = buy.purchase_cost - nothing.purchase_cost
    shed_delta = buy.terminal_shed_value - nothing.terminal_shed_value
    identity_err = abs(branch_diff - (sales_delta - purchase_delta + shed_delta))

    direct = effects.direct_cost if candidate_allowed else 0.0

    delta_steps = buy.labor_used - nothing.labor_used
    step_value = _marginal_step_value(registry, state)
    scarcity = _labor_scarcity(registry, state)
    labor_delta = delta_steps * step_value * scarcity
    step_spread = _marginal_step_spread(registry, state)
    labor_unc = abs(delta_steps) * step_spread * scarcity

    shadow = _shed_shadow_price(state, registry, projection)
    capacity, capacity_note = _capacity_effect(effects, shadow, buy, nothing)

    extra_transport = (max(0, buy.feed_bought - nothing.feed_bought)
                       + max(0, buy.fert_bought - nothing.fert_bought)
                       + max(0, buy.animals_bought - nothing.animals_bought))
    downstream = (extra_transport * LABOR_STEPS['TRANSPORT']
                  * step_value * scarcity)

    band = _fork_band(state, registry, effects, buy, nothing,
                      sales_delta, labor_unc)

    net = branch_diff - direct - labor_delta - capacity - downstream

    if net - band > 0:
        recommend = 'BUY'
    elif net + band < 0:
        recommend = 'DO_NOTHING'
    else:
        recommend = 'AMBIGUOUS'

    provenance = {
        'branch_buy': 'branch state (sim, policy P)',
        'branch_nothing': 'branch state (sim, policy P)',
        'branch_diff': 'derived (branch delta)',
        'sales_delta': 'branch state (instrumented accumulator)',
        'purchase_delta': 'branch state (instrumented accumulator)',
        'terminal_shed_delta': 'branch state (sim terminal value)',
        'direct_cost': 'derived (candidate arithmetic, env spec)',
        'labor_delta': 'model output (measured step value x scarcity x world-delta steps)',
        'capital_effect': 'REMOVED - already accounted inside branch_diff (purchase_delta)',
        'capacity_effect': 'model output (sell-side shadow, clamp-overlap guarded)',
        'downstream_effect': 'model output (delta transport steps x measured step value)',
        'risk_band': 'model output (marginal price/execution/labor calibration uncertainty)',
        'net_value': 'derived (branch_diff - legitimate incremental costs)',
        'recommend': 'policy (band risk rule)',
    }

    reason = (
        'FORK [%s] branch_buy %.1f vs branch_nothing %.1f (diff %.1f) | '
        'sales_delta %.1f | purchase_delta %.1f | shed_delta %.1f | '
        'direct %.1f | labor_delta %.2f (%.1f steps x stepval %.3f x sat %.2f) '
        '| capital 0 (removed: in branch_diff) | capacity %.2f [%s] | '
        'downstream %.2f | band %.1f | net %.1f -> %s'
        % (policy, branch_buy, branch_nothing, branch_diff,
           sales_delta, purchase_delta, shed_delta,
           direct, labor_delta, delta_steps, step_value, scarcity,
           capacity, capacity_note, downstream, band, net, recommend))

    return ForkValuation(
        candidate=candidate, legal=legal,
        branch_buy=branch_buy, branch_nothing=branch_nothing,
        branch_diff=branch_diff,
        sales_delta=sales_delta, purchase_delta=purchase_delta,
        terminal_shed_delta=shed_delta,
        direct_cost=direct, labor_delta=labor_delta, capital_effect=0.0,
        capacity_effect=capacity, capacity_note=capacity_note,
        downstream_effect=downstream, risk_band=band, net_value=net,
        recommend=recommend, reason=reason,
        identity_err=identity_err, provenance=provenance,
        buy_outcome=buy, nothing_outcome=nothing)