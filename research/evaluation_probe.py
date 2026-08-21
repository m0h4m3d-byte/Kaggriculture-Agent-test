"""
research/evaluation_probe.py - SHADOW-VALIDATION probe of the BUY-side
decision primitive. READ-ONLY RESEARCH HARNESS ONLY.

This module is a PROTOTYPE of the primitive proposed in
BUY_SIDE_DECISION_PRIMITIVE_RESEARCH.md / VALIDATION_DESIGN.md. It lives
OUTSIDE the production path (untracked research/), is never imported by
src/, never alters orders/jobs/actions, and changes NOTHING about baseline
execution. Implementation of src/coord/evaluation.py is NOT authorized.

Contract under validation:

    evaluate_action(state, registry, projection, candidate)
        -> ActionValuation
    MV = E[V|BUY] - E[V|DO_NOTHING] - direct_cost - capital - labor
         - capacity - downstream
    E[V|branch] = gross terminal cash (candidate upfront excluded)
                  + terminal shed value
    recommend in {BUY, DO_NOTHING, AMBIGUOUS} (measured band)

Every number used by the probe is tagged by the six-way classification of
the validation design (section 7). Group-6 (hard-coded heuristic) values
appear ONLY as self-prediction of the current agent inside the DO_NOTHING
branch (the projection gates, reused by call), never as decision bounds.

RESEARCH-MODEL ASSUMPTIONS (documented, class-5 policy assumptions unless
derived/measured):
  LABOR_STEPS                 worker-steps per operation class, derived from
                              the planner priority structure (planner.py:
                              FEED 0, CARE 1, COLLECT 1, HARVEST 2, WATER 2,
                              PLANT 2, PLACE 2, FERTILIZE 5); TRANSPORT is
                              the pickup/carry step of a bought product.
  STEPS_PER_WORKER_PER_DAY    ~20 steps/day/worker (planner v11 port,
                              measured per-day budget).
  step_value                  rate x money / (hands x 20): the value of one
                              worker-step derived from the MEASURED farm
                              cash rate (registry.farm_cash_rate).
  saturation                  max(0, 1 - avg measured execution_ratio) over
                              the measured harvest items: high execution
                              means spare capacity (cheap labor); low
                              execution means displacement is costly.
  placement_rate              measured placements/day from h0_shed + buys
                              reconciliation; research fallback 1.0/day
                              through the ramp (measured d12-24).
  placement_day               today + ceil((backlog + qty) / rate): the
                              expected day the bought animal enters a pen.
  time_to_value               days from today to the first production event
                              (or to the season end when no event).

The probe carries NO per-commodity MAX, UNTIL_DAY, or price bound. All
derived boundaries (e.g. the sheep placement feasibility N(23)=1, N(24)=0)
emerge from the ENV schedule arithmetic inside _derive_effects; they are
never written as day<=k gates.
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
    _feed_buy_qty, _fert_buy_qty, _animal_buy_qty, _projected_buys,
    _policy_sales, _milk_classification,
)
from src.coord.valuation import value_flows
from src.coord.allocation import allocate
from src.economy import (
    SHED_CAPACITY, SHED_DUMP_AT, SELLABLE, SEED_COST, PLAN,
    FEED_RESERVE, RESERVE, LAND_DAYS,
)

# ============================================================
# Research-model parameters (class-5 policy assumptions, labeled)
# ============================================================
LABOR_STEPS = {
    'FEED': 1, 'CARE': 1, 'COLLECT': 1,
    'HARVEST': 2, 'WATER': 2, 'PLANT': 2, 'PLACE': 2,
    'FERTILIZE': 5, 'TRANSPORT': 1,
}
STEPS_PER_WORKER_PER_DAY = 20
SELL_ALL_AFTER = LIQUIDATE_DAY  # policy_sales' sell_all_after (day-27 cleanout)


# ============================================================
# Candidate descriptor (carries NO max/until/price bounds)
# ============================================================
@dataclass
class ActionCandidate:
    kind: str          # BUY_ANIMAL / BUY_SEED / BUY_FEED / BUY_FERT / HIRE / BUY_LAND
    item: str = ''
    qty: int = 1
    note: str = ''


# ============================================================
# Candidate effects (derived from spec + measured rates)
# ============================================================
@dataclass
class CandidateEffects:
    kind: str
    item: str
    direct_cost: float
    shed_units: int                    # shed slots consumed until placed/consumed
    placement_day: Optional[int]       # day the unit lands in a pen/field
    production: List[tuple]            # [(event_day, product, units)]
    feed_per_day: float                # extra feed demand per day once placed
    labor_steps_total: float           # extra worker-steps over the horizon
    labor_steps_per_day: float         # extra per-day steps while active
    cash_delta: Dict[int, float]       # {day: net cash effect} (memo)
    hands_delta: int = 0               # HIRE only: +1 worker for the day


@dataclass
class BranchOutcome:
    terminal_cash: float
    cash_curve: Dict[int, float]
    shed_curve: Dict[int, float]
    gate_events: List[tuple]           # [(day, gate, item, qty, cost)]
    produced: Dict[str, int]
    unfed_days: int
    terminal_shed_value: float
    feed_bought: int = 0
    fert_bought: int = 0
    animals_bought: int = 0
    seeds_bought: int = 0
    labor_used: float = 0.0


@dataclass
class ActionValuation:
    candidate: ActionCandidate
    legal: bool
    branch_buy: float
    branch_nothing: float
    branch_diff: float
    direct_cost: float
    capital_cost: float
    labor_cost: float
    capacity_cost: float
    downstream_effects: float
    risk_band: float
    net_value: float
    recommend: str
    reason: str
    buy_outcome: Optional[BranchOutcome] = None
    nothing_outcome: Optional[BranchOutcome] = None


# ============================================================
# Measured model outputs (group 3) + derived constraints (group 2)
# ============================================================
def _placement_rate(registry: CoordRegistry, animal: Optional[str],
                    today: int) -> float:
    """Measured placements/day for an animal, from h0 shed snapshots and the
    recorded buys: placements(d) = shed(d) + buys(d) - shed(d+1) (the env
    BUY_ANIMAL lands same-step; a placed animal leaves the shed). 1.0/day
    is the documented research fallback (measured ~1/day through d12-24)."""
    days = sorted(registry.h0_shed.keys())
    vals = []
    for i in range(1, len(days)):
        d0, d1 = days[i - 1], days[i]
        if d1 <= today and d1 - d0 == 1:
            s0 = registry.h0_shed.get(d0, {}).get(animal, 0)
            s1 = registry.h0_shed.get(d1, {}).get(animal, 0)
            buys = registry.buy_orders_by_day.get(d0, {}).get(animal, 0)
            vals.append(max(0, s0 + buys - s1))
    vals = vals[-3:]  # measured recent window only
    if vals:
        return max(0.5, sum(vals) / len(vals))
    return 1.0


def _labor_saturation(registry: CoordRegistry) -> float:
    """max(0, 1 - avg measured execution_ratio) over the measured harvest
    items. 0 when nothing is measured (no evidence of displacement - the
    probe then flags the labor term as unmeasured, never guessed)."""
    ratios = []
    for item in ENV_CROPS.keys():
        r = registry.execution_ratio(item)
        if r is not None:
            ratios.append(r)
    if not ratios:
        return 0.0
    return max(0.0, 1.0 - (sum(ratios) / len(ratios)))


def _step_value(state: EconomicState, registry: CoordRegistry) -> float:
    """Value of one worker-step = daily cash growth / (workers x steps/day),
    from the MEASURED farm cash rate. 0 when cash is not growing."""
    rate = registry.farm_cash_rate()
    money = state.money.value
    hands = max(1, state.hands.value)
    return rate * money / (hands * STEPS_PER_WORKER_PER_DAY)


def _shed_shadow_price(state: EconomicState, registry: CoordRegistry,
                       projection) -> float:
    """Capacity term source: the sell-side allocation's shadow price of the
    marginal shed slot (existing mechanism, reuse by call). 0 when the shed
    is not scarce in the horizon."""
    try:
        val = value_flows(state, registry, projection)
        alloc = allocate(state, val, projection)
        return alloc.shadow_price
    except Exception:
        return 0.0


# ============================================================
# Legality (group 1/4: env availability + affordability only)
# ============================================================
def _legality(state: EconomicState, candidate: ActionCandidate) -> bool:
    prices = {k: t.value for k, t in state.market_prices.items()}
    money = state.money.value
    if candidate.kind == 'BUY_ANIMAL':
        a = ENV_ANIMALS.get(candidate.item)
        return a is not None and money >= a['cost'] * candidate.qty
    if candidate.kind == 'BUY_SEED':
        return (candidate.item in ENV_CROPS and candidate.item in SEED_COST
                and money >= SEED_COST[candidate.item] * candidate.qty)
    if candidate.kind == 'BUY_FEED':
        price = prices.get('WHEAT', 25)
        return candidate.item == 'WHEAT' and money >= price * candidate.qty
    if candidate.kind == 'BUY_FERT':
        price = prices.get('FERTILIZER', 100)
        return candidate.item == 'FERTILIZER' and money >= price * candidate.qty
    if candidate.kind == 'HIRE':
        return state.hires_today.value < len(ENV_FIB) \
            and money >= ENV_FIB[state.hires_today.value]
    if candidate.kind == 'BUY_LAND':
        alt = state.alternatives.get('next_land_cost')
        return alt is not None and alt.value is not None \
            and money >= alt.value
    return False


# ============================================================
# Candidate effects (group 1 spec + group 3 measured rates -> group 2
# derived arithmetic; NO group-6 constants)
# ============================================================
def _derive_effects(state: EconomicState, registry: CoordRegistry,
                    candidate: ActionCandidate) -> CandidateEffects:
    today = state.day.value
    prices = {k: t.value for k, t in state.market_prices.items()}
    unplaced = {k: t.value for k, t in state.shed.items() if k in ENV_ANIMALS}

    if candidate.kind == 'BUY_ANIMAL':
        a = ENV_ANIMALS[candidate.item]
        cost = a['cost'] * candidate.qty
        backlog = sum(unplaced.values())
        rate = _placement_rate(registry, candidate.item, today)
        placement = today + max(1, math.ceil((backlog + candidate.qty) / max(0.5, rate)))
        events = []
        for _u in range(candidate.qty):
            e = placement + a['first_yield_day']
            k = 0
            while e <= SEASON_END_DAY:
                units = min(a['max_held'], 1 + (e - placement - 1))
                events.append((e, a['product'], units))
                k += 1
                e = placement + a['first_yield_day'] + k * a['interval']
        daily = (LABOR_STEPS['FEED'] + LABOR_STEPS['CARE']
                 + LABOR_STEPS['COLLECT']) * candidate.qty
        active = max(0, SEASON_END_DAY - placement)
        total_labor = LABOR_STEPS['PLACE'] * candidate.qty + daily * active
        return CandidateEffects(
            kind=candidate.kind, item=candidate.item, direct_cost=cost,
            shed_units=candidate.qty, placement_day=placement,
            production=events, feed_per_day=float(candidate.qty),
            labor_steps_total=total_labor, labor_steps_per_day=float(daily),
            cash_delta={today: -cost})

    if candidate.kind == 'BUY_SEED':
        crop = candidate.item
        cost = SEED_COST[crop] * candidate.qty
        rate = max(0, registry.planting_rate(crop))
        planting_days = []
        if rate > 0:
            d = today + 1
            remaining = candidate.qty
            while remaining > 0 and d <= SEASON_END_DAY:
                n = min(rate, remaining)
                planting_days.append((d, n))
                remaining -= n
                d += 1
        events = []
        for p_day, n in planting_days:
            for _u in range(n):
                tile = {'crop': crop, 'planted_day': p_day,
                        'yield_units': 0, 'fertilized_until_day': -1}
                sched, _ready = _plant_schedule(p_day, tile)
                for e, units in sched:
                    events.append((e, crop, units))
        planted = sum(n for _p, n in planting_days)
        labor = 0.0
        for p_day, n in planting_days:
            labor += LABOR_STEPS['PLANT'] * n
            cd = ENV_CROPS[crop]
            # water steps from planting until the first yield day
            first = p_day + cd['first_yield_day']
            labor += LABOR_STEPS['WATER'] * n * max(0, first - p_day)
        labor += LABOR_STEPS['HARVEST'] * len(events)
        return CandidateEffects(
            kind=candidate.kind, item=candidate.item, direct_cost=cost,
            shed_units=0, placement_day=None, production=events,
            feed_per_day=0.0, labor_steps_total=labor, labor_steps_per_day=0.0,
            cash_delta={today: -cost})

    if candidate.kind == 'BUY_FEED':
        q = candidate.qty
        price = prices.get('WHEAT', 25)
        cost = price * q
        labor = LABOR_STEPS['TRANSPORT'] * q
        return CandidateEffects(
            kind=candidate.kind, item=candidate.item, direct_cost=cost,
            shed_units=q, placement_day=None, production=[],
            feed_per_day=0.0, labor_steps_total=labor, labor_steps_per_day=0.0,
            cash_delta={today: -cost})

    if candidate.kind == 'BUY_FERT':
        q = candidate.qty
        price = prices.get('FERTILIZER', 100)
        cost = price * q
        # effect: +1 unit per covered future berry event (fert applies the
        # spec +2-vs-+1 bonus; counted as the marginal unit, capped at q).
        events = []
        covered = 0
        for cv in state.crop_tiles:
            if cv.crop.value != 'STRAWBERRY':
                continue
            for e, units in cv.schedule.value:
                if e > today and covered < q:
                    events.append((e, 'STRAWBERRY', units))
                    covered += 1
        labor = LABOR_STEPS['TRANSPORT'] * q + LABOR_STEPS['FERTILIZE'] * min(q, covered)
        return CandidateEffects(
            kind=candidate.kind, item=candidate.item, direct_cost=cost,
            shed_units=q, placement_day=None, production=events,
            feed_per_day=0.0, labor_steps_total=labor, labor_steps_per_day=0.0,
            cash_delta={today: -cost})

    if candidate.kind == 'HIRE':
        cost = ENV_FIB[min(state.hires_today.value, len(ENV_FIB) - 1)]
        return CandidateEffects(
            kind=candidate.kind, item=candidate.item, direct_cost=cost,
            shed_units=0, placement_day=None, production=[],
            feed_per_day=0.0, labor_steps_total=0.0, labor_steps_per_day=0.0,
            cash_delta={today: -cost}, hands_delta=1)

    if candidate.kind == 'BUY_LAND':
        alt = state.alternatives.get('next_land_cost')
        cost = alt.value if alt is not None else 0.0
        return CandidateEffects(
            kind=candidate.kind, item=candidate.item, direct_cost=cost,
            shed_units=0, placement_day=None, production=[],
            feed_per_day=0.0, labor_steps_total=0.0, labor_steps_per_day=0.0,
            cash_delta={today: -cost})

    raise ValueError('unknown candidate kind: %s' % candidate.kind)


# ============================================================
# Branch simulation (day-by-day to SEASON_END_DAY, cash-aware gates)
# ============================================================
class _BranchState:
    def __init__(self, cash, shed, seeds, unplaced, placed,
                 animal_tiles, crop_tiles):
        self.cash = cash
        self.shed = shed
        self.seeds = seeds
        self.unplaced = unplaced
        self.placed = placed
        self.animal_tiles = animal_tiles
        self.crop_tiles = crop_tiles


def _branch_initial(state: EconomicState, effects: CandidateEffects,
                    candidate: ActionCandidate, apply_candidate: bool) -> _BranchState:
    shed = {k: t.value for k, t in state.shed.items() if k not in ENV_ANIMALS}
    seeds = {k: t.value for k, t in state.seeds.items()}
    unplaced = {k: t.value for k, t in state.shed.items() if k in ENV_ANIMALS}
    placed = {k: t.value for k, t in state.placed_herd.items()}
    animal_tiles = [{
        'animal': av.animal.value,
        'placed_day': av.placed_day.value,
        'yield_units': av.yield_units.value,
        'pending_care_bonus': av.pending_care_bonus.value,
        'consecutive_unfed': av.consecutive_unfed.value,
    } for av in state.animal_tiles]
    crop_tiles = [{
        'crop': cv.crop.value,
        'planted_day': cv.planted_day.value,
        'yield_units': cv.yield_units.value,
        'fertilized_until_day': cv.fertilized_until_day.value,
        'watered_today': cv.watered_today.value,
        'unwatered_days': cv.unwatered_days.value,
        'fertilized': cv.fertilized_until_day.value >= state.day.value,
    } for cv in state.crop_tiles]
    today = state.day.value
    for tile in animal_tiles:
        tile['events'] = {e: u for e, u in _animal_schedule(today, tile)}
    for tile in crop_tiles:
        tile['events'] = {e: u for e, u in _plant_schedule(today, tile)[0]}
    cash = state.money.value
    if apply_candidate:
        if effects.kind == 'BUY_ANIMAL':
            cash -= effects.direct_cost
            unplaced[candidate.item] = unplaced.get(candidate.item, 0) + candidate.qty
        elif effects.kind == 'BUY_SEED':
            cash -= effects.direct_cost
            seeds[candidate.item] = seeds.get(candidate.item, 0) + candidate.qty
        elif effects.kind == 'BUY_FEED':
            cash -= effects.direct_cost
            shed[candidate.item] = shed.get(candidate.item, 0) + candidate.qty
        elif effects.kind == 'BUY_FERT':
            cash -= effects.direct_cost
            shed[candidate.item] = shed.get(candidate.item, 0) + candidate.qty
        elif effects.kind in ('HIRE', 'BUY_LAND'):
            cash -= effects.direct_cost
    return _BranchState(cash, shed, seeds, unplaced, placed, animal_tiles, crop_tiles)


def _simulate_branch(state: EconomicState, registry: CoordRegistry,
                     effects: CandidateEffects, candidate: ActionCandidate,
                     apply_candidate: bool) -> BranchOutcome:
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
    cash_curve = {today: cash}
    shed_curve = {today: sum(shed.values()) + sum(unplaced.values())}

    for d in range(today + 1, SEASON_END_DAY + 1):
        proj_prices = {item: _projected_price(registry, item, p, d, today)
                       for item, p in prices.items()}

        # 1. placements (measured rate)
        rate = _placement_rate(registry, effects.item, today)
        for animal in sorted(unplaced.keys()):
            n = min(unplaced[animal], max(0, round(rate)))
            if n > 0:
                unplaced[animal] -= n
                placed[animal] = placed.get(animal, 0) + n
                labor_used += LABOR_STEPS['PLACE'] * n
                for _u in range(n):
                    animal_tiles.append({'animal': animal, 'placed_day': d,
                                         'yield_units': 0,
                                         'pending_care_bonus': 0,
                                         'consecutive_unfed': 0})
                for tile in animal_tiles[-n:]:
                    tile['events'] = {e: u for e, u in _animal_schedule(d, tile)}

        # 2. seed planting (measured rate)
        for crop in sorted(seeds.keys()):
            if seeds[crop] <= 0:
                continue
            pr = registry.planting_rate(crop)
            n = min(seeds[crop], max(0, pr))
            if n > 0:
                seeds[crop] -= n
                labor_used += LABOR_STEPS['PLANT'] * n
                for _u in range(n):
                    crop_tiles.append({'crop': crop, 'planted_day': d,
                                       'yield_units': 0,
                                       'fertilized_until_day': -1,
                                       'watered_today': False,
                                       'unwatered_days': 0,
                                       'fertilized': False})
                for tile in crop_tiles[-n:]:
                    tile['events'] = {e: u for e, u in _plant_schedule(d, tile)[0]}

        # 3. feed consumption (placed herd eats 1 wheat/day)
        feed_need = sum(placed.values())
        fed = min(feed_need, shed.get('WHEAT', 0))
        shed['WHEAT'] = shed.get('WHEAT', 0) - fed
        unfed = feed_need - fed
        if unfed > 0:
            unfed_days += 1
        feed_ok = max(0.0, 1.0 - unfed / max(1, feed_need))
        labor_used += LABOR_STEPS['FEED'] * feed_need
        labor_used += (LABOR_STEPS['CARE'] + LABOR_STEPS['COLLECT']) * feed_need

        # 4. production events for this day (land at EOD)
        today_production = {}
        for tile in list(animal_tiles):
            u = tile.get('events', {}).get(d)
            if u:
                product = ENV_ANIMALS[tile['animal']]['product']
                scaled = max(0, round(u * feed_ok))
                today_production[product] = today_production.get(product, 0) + scaled
                labor_used += LABOR_STEPS['HARVEST']
        for tile in list(crop_tiles):
            u = tile.get('events', {}).get(d)
            if u:
                today_production[tile['crop']] = \
                    today_production.get(tile['crop'], 0) + u
                labor_used += LABOR_STEPS['HARVEST']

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
                cash += q * proj_prices.get(item, prices.get(item, 0))
                shed[item] = shed.get(item, 0) - q

        # 6. self-predicted buy gates (cash-aware partial fills)
        wheat_price = proj_prices.get('WHEAT', prices.get('WHEAT', 25))
        gate_q = _feed_buy_qty(d, herd, shed.get('WHEAT', 0), wheat_price)
        q = min(gate_q, max(0, int(cash // wheat_price))) if wheat_price > 0 else 0
        if q > 0:
            cash -= q * wheat_price
            shed['WHEAT'] = shed.get('WHEAT', 0) + q
            feed_bought += q
            labor_used += LABOR_STEPS['TRANSPORT'] * q
            gate_events.append((d, 'FEED', 'WHEAT', q, q * wheat_price))

        fert_price = proj_prices.get('FERTILIZER', prices.get('FERTILIZER', 100))
        gate_q = _fert_buy_qty(d, berry_plants, shed.get('FERTILIZER', 0), fert_price)
        q = min(gate_q, max(0, int(cash // fert_price))) if fert_price > 0 else 0
        if q > 0:
            cash -= q * fert_price
            shed['FERTILIZER'] = shed.get('FERTILIZER', 0) + q
            fert_bought += q
            labor_used += LABOR_STEPS['TRANSPORT'] * q
            gate_events.append((d, 'FERT', 'FERTILIZER', q, q * fert_price))

        for animal, n in _projected_buys(d, placed, unplaced).items():
            cost = ENV_ANIMALS[animal]['cost']
            q = min(n, max(0, int(cash // cost))) if cost > 0 else 0
            if q > 0:
                cash -= q * cost
                unplaced[animal] = unplaced.get(animal, 0) + q
                animals_bought += q
                gate_events.append((d, 'ANIMAL', animal, q, q * cost))

        seed_plan = {'STRAWBERRY': (PLAN['STRAWBERRY'], 22, 10),
                     'MELON': (PLAN['MELON'], 13, 6),
                     'WHEAT': (PLAN['WHEAT'], 28, 8)}
        for crop, (target, last_day, cap) in seed_plan.items():
            if d > last_day:
                continue
            have = seeds.get(crop, 0)
            if have < target and crop in SEED_COST:
                gq = min(target - have, cap)
                price = SEED_COST[crop]
                q = min(gq, max(0, int(cash // price))) if price > 0 else 0
                if q > 0:
                    cash -= q * price
                    seeds[crop] = seeds.get(crop, 0) + q
                    seeds_bought += q
                    gate_events.append((d, 'SEED', crop, q, q * price))

        if unlocked and len(unlocked) < len(ENV_LAND_COSTS) \
                and d >= LAND_DAYS[len(unlocked) - 1]:
            cost = ENV_LAND_COSTS[len(unlocked) - 1]
            if cash - cost >= RESERVE:
                cash -= cost
                unlocked = unlocked + [ENV_LAND_ORDER[len(unlocked)]]
                gate_events.append((d, 'LAND', 'LAND', 1, cost))

        # 6.5 fertilize application: consume shed fertilizer once per eligible
        # tile. Faithful to env rule (state.py _plant_schedule): the first
        # harvest of a fertilized crop yields 2 units instead of 1, and the
        # fertilizer must be applied BEFORE that first harvest.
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
            labor_used += LABOR_STEPS['FERTILIZE']

        # 7. production lands at EOD (visible at next h0)
        for item, qty in today_production.items():
            shed[item] = shed.get(item, 0) + qty
            produced[item] = produced.get(item, 0) + qty

        # 8. capacity clamp (products discarding; animals cannot be discarded)
        occupancy = sum(shed.values()) + sum(unplaced.values())
        if occupancy > SHED_CAPACITY:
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
    return BranchOutcome(
        terminal_cash=cash, cash_curve=cash_curve, shed_curve=shed_curve,
        gate_events=gate_events, produced=produced, unfed_days=unfed_days,
        terminal_shed_value=terminal_shed_value,
        feed_bought=feed_bought, fert_bought=fert_bought,
        animals_bought=animals_bought, seeds_bought=seeds_bought,
        labor_used=labor_used)


# ============================================================
# Value terms
# ============================================================
def _time_to_value(state: EconomicState, effects: CandidateEffects) -> int:
    if not effects.production:
        return max(1, SEASON_END_DAY - state.day.value)
    first = min(e for e, _p, _u in effects.production)
    return max(1, first - state.day.value)


def _downstream_effects(buy: BranchOutcome, nothing: BranchOutcome,
                        step_value: float, saturation: float) -> float:
    """The labor cost of the EXTRA downstream purchases the BUY branch
    triggers (the gate-refire coupling: feed/fert/animal bought deltas)."""
    extra = (max(0, buy.feed_bought - nothing.feed_bought)
             + max(0, buy.fert_bought - nothing.fert_bought)
             + max(0, buy.animals_bought - nothing.animals_bought))
    return extra * LABOR_STEPS['TRANSPORT'] * step_value * saturation


def _uncertainty_band(state: EconomicState, registry: CoordRegistry,
                      effects: CandidateEffects,
                      shadow: float, gross_revenue: float) -> float:
    """Measured band = max(price uncertainty on the candidate's revenue,
    measured arrival spread of its product, capacity uncertainty). The band
    is measured/derived - never a fixed fraction of value."""
    product = effects.production[0][1] if effects.production else \
        (effects.item if effects.kind in ('BUY_FEED', 'BUY_FERT') else None)
    price_unc = 0.0
    if product:
        conf = price_confidence(registry, product)
        price_unc = gross_revenue * (1.0 - conf) if conf is not None else gross_revenue
    spread_unc = 0.0
    if product:
        spread = registry.measured_spread(product)
        if spread > 0 and effects.production:
            avg_price = state.market_prices.get(product)
            p = avg_price.value if avg_price is not None else 0
            spread_unc = spread * p
    cap_unc = shadow * effects.shed_units
    return max(price_unc, spread_unc, cap_unc)


# ============================================================
# Entry point (the primitive under validation)
# ============================================================
def evaluate_action(state: EconomicState, registry: CoordRegistry,
                    projection, candidate: ActionCandidate) -> ActionValuation:
    legal = _legality(state, candidate)
    if not legal:
        return ActionValuation(
            candidate=candidate, legal=False,
            branch_buy=0.0, branch_nothing=0.0, branch_diff=0.0,
            direct_cost=0.0, capital_cost=0.0, labor_cost=0.0,
            capacity_cost=0.0, downstream_effects=0.0, risk_band=0.0,
            net_value=0.0, recommend='DO_NOTHING',
            reason='illegal: not affordable or not available')

    effects = _derive_effects(state, registry, candidate)
    buy = _simulate_branch(state, registry, effects, candidate, True)
    nothing = _simulate_branch(state, registry, effects, candidate, False)

    # E[V|branch] = gross terminal cash (candidate upfront excluded) +
    # terminal shed value. branch_diff already embeds the candidate's cost
    # (the BUY branch ran with the cost paid), so subtracting direct_cost
    # once yields the pure terminal-cash difference.
    branch_buy = buy.terminal_cash + effects.direct_cost + buy.terminal_shed_value
    branch_nothing = nothing.terminal_cash + nothing.terminal_shed_value
    branch_diff = branch_buy - branch_nothing

    cash_rate = registry.farm_cash_rate()
    ttv = _time_to_value(state, effects)
    capital = effects.direct_cost * cash_rate * ttv

    step_value = _step_value(state, registry)
    saturation = _labor_saturation(registry)
    remaining = max(0, SEASON_END_DAY - state.day.value)
    labor = (effects.labor_steps_total
             + effects.labor_steps_per_day * remaining) * step_value * saturation

    shadow = _shed_shadow_price(state, registry, projection)
    capacity = effects.shed_units * shadow

    downstream = _downstream_effects(buy, nothing, step_value, saturation)

    gross_revenue = sum(u for _e, _p, u in effects.production)
    band = _uncertainty_band(state, registry, effects, shadow, gross_revenue)

    net = (branch_diff - effects.direct_cost - capital - labor
           - capacity - downstream)

    if net - band > 0:
        recommend = 'BUY'
    elif net + band < 0:
        recommend = 'DO_NOTHING'
    else:
        recommend = 'AMBIGUOUS'

    reason = (
        'branch_buy %.1f (gross of upfront) vs branch_nothing %.1f '
        '(diff %.1f) | direct %.1f | capital %.2f (rate %.4f x %.1f days) '
        '| labor %.2f (%.1f steps x stepval %.3f x sat %.2f) '
        '| capacity %.2f (%d shed x shadow %.2f) '
        '| downstream %.2f (extra feed/fert/animal buys) '
        '| band %.1f | net %.1f -> %s'
        % (branch_buy, branch_nothing, branch_diff,
           effects.direct_cost, capital, cash_rate, ttv,
           labor, (effects.labor_steps_total + effects.labor_steps_per_day * remaining),
           step_value, saturation,
           capacity, effects.shed_units, shadow,
           downstream, band, net, recommend))

    return ActionValuation(
        candidate=candidate, legal=legal,
        branch_buy=branch_buy, branch_nothing=branch_nothing,
        branch_diff=branch_diff, direct_cost=effects.direct_cost,
        capital_cost=capital, labor_cost=labor, capacity_cost=capacity,
        downstream_effects=downstream, risk_band=band, net_value=net,
        recommend=recommend, reason=reason,
        buy_outcome=buy, nothing_outcome=nothing)