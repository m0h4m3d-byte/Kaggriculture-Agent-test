"""
coord/evaluation.py - Stage 4: BUY-side decision primitive (ADVISORY refinement).

Authorized scope (BUY_SIDE_DECISION_PRIMITIVE_REFINEMENT_IMPLEMENTATION):
the evaluator is a READ-ONLY REFINEMENT LAYER. It evaluates a purchase
candidate and returns structured advisory information. It emits NO orders,
mutates no production state, and never alters the orders/jobs/actions of the
agent. The legacy buy gates (src/economy.py) keep full ownership of every
purchase decision. COORD_BUY (src/coord/config.py) is the off-by-default
parity gate: False = this module is never imported or called.

Contract (the validated prototype, research/evaluation_probe.py, ported):

    evaluate_action(state, registry, projection, candidate) -> ActionValuation
    MV = E[V|BUY] - E[V|DO_NOTHING] - direct_cost - capital - labor
         - capacity - downstream
    E[V|branch] = gross terminal cash (candidate upfront excluded)
                  + terminal shed value
    recommend in {BUY, DO_NOTHING, AMBIGUOUS} (measured band)

The semantic contract from the authorization is also exposed directly:

    evaluate(candidate, state, context) -> ActionValuation
    (context carries the prebuilt 'registry' and 'projection')

Every number used is tagged by the six-way classification (below). Group-6
(hard-coded heuristic) values appear ONLY as self-prediction of the current
agent inside the DO_NOTHING branch (the projection gates, reused by call)
and as candidate-SELECTION gates (candidate_set) - never as decision bounds.
The verdict is a function of net_value vs the measured band only.

SIX-WAY CLASSIFICATION (every decision input, classified exactly once):

  1. OBSERVED FACT (env spec, verbatim): ENV_ANIMALS / ENV_CROPS costs and
     production schedules, ENV_LAND_COSTS / ENV_LAND_ORDER / ENV_FIB,
     MARKET_PARAMS market curves, SHED_CAPACITY 100, SEASON_END_DAY 29,
     SHED_DUMP_AT 80, SEED_COST, LAND_DAYS, DAY_SLOTS / DEPOSIT_SLOT.
  2. DERIVED CONSTRAINT (spec arithmetic): sheep/cow/goose event feasibility
     N(p) (placement + first_yield + k*interval, capped at max_held),
     crop schedule arithmetic, placement-day estimate, affordability bounds.
  3. MODEL OUTPUT (measured series): price drift + confidence, arrival
     execution ratio, planting rate, placement rate, farm cash rate, shed
     shadow price, measured arrival spread.
  4. STATE VARIABLE (measured inputs): day, money, shed, seeds, placed herd,
     field rows, hands, hires, market prices/inventory, tile views.
  5. POLICY ASSUMPTION (shared operating frame, labeled, appears in the
     trace): HORIZON_DAYS 5, LIQUIDATE_DAY 27 (the legacy liquidation day -
     the current agent's own gate, self-predicted, NOT an env fact),
     SELL_ALL_AFTER 27, LABOR_STEPS + STEPS_PER_WORKER_PER_DAY 20, the risk
     policy (band = measured spread; BUY iff net-band>0, DO_NOTHING iff
     net+band<0, else AMBIGUOUS), the milk bull/bail self-prediction.
  6. HARD-CODED HEURISTIC (self-prediction inside the DO_NOTHING branch and
     inside candidate_set ONLY - never decision bounds): the legacy buy/sell
     gates (feed/fert/animal/seed/land), PLAN targets, sell hold days.

The primitive contains NO sheep limits, NO day thresholds, NO cap rules, NO
commodity-specific decision logic, NO rival/leaderboard/replay/seed data,
NO special-case logic of any kind. The validated sheep policy is an
acceptance oracle only and is never production decision logic.

BASELINE SEPARATION (authorization section 8): the branch simulation marks
its own parts explicitly:
  - production policy   : the self-predicted legacy gates (group 6) that the
                          DO_NOTHING branch simulates so the counterfactual
                          is the current agent's own behavior
  - forecast/model      : price drift/confidence, execution ratios, rates
                          (group 3) - measured series, never assumed
  - state-derived       : legality, availability, schedule arithmetic
                          (groups 1/2/4) - from the observation + env spec
  - economic consequence: the MV formula (branch_diff minus the six terms) -
                          the only decision input; net vs band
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
# Research-model parameters (class-5 policy assumptions, labeled; shared by
# both branches of every evaluation - never decision bounds)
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
    kind: str          # BUY_ANIMAL / BUY_SEED / BUY_FEED / BUY_FERT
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
    hands_delta: int = 0               # HIRE only (reserved; see HIRE note)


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
# Fix 1 — state-derived planting (research-only, COORD_BUY=False parity)
# Replaces historical planting_rate as intensity with:
#   CURRENT STATE -> LEGAL PLANTING OPTIONS -> PLANNER MECHANICS -> RESULT
# Applied identically in both branches (premise P). No fixed rate floor.
# Classification: season/maturity = 1/2 (env spec), plant_target/melons
# cap/priority = 5 (planner policy, documented, traceable), free/target
# guards = 2 derived. Bounded, generic, no seed/crop/day rail.
# ============================================================
def _state_derived_plant_days(state: EconomicState, crop: str, qty: int) -> list:
    """State-derived planting opportunity for `qty` seeds of `crop`.
    Returns [(plant_day, n), ...] using the acting planner's mechanics:
      - season gate (strategy.is_melon/is_strawberry + wheat always)
      - maturity gate (day + first_yield <= LAST_PLAYABLE_DAY 29)
      - exact free-tile audit (actual None tiles, planner mechanics) + plant_target
      - same-day start (E2: today, not today+1)
      - priority handled by caller for multi-crop days; for single-crop
        candidate this is the plantable schedule of that crop's marginal seeds.
    No historical rate, no fixed floor, no invented cap.
    Classification: season/maturity = 1/2, free_tiles_exact = 1/2 (board
    primitives via state.free_tiles_exact), plant_target = 5 (planner policy,
    strategy.py:37-38 via main.py:284, documented "never binding" — premise-P).
    Phase 2: exact `legal = min(free_remaining, target - live)` replaces
    `target - live` approximation.
    """
    from src.strategy import strategy as _strategy
    from src.coord.config import ENV_CROPS
    from src.strategy import PLANT_TARGET_FULL, PLANT_TARGET_LATE, STRAWBERRY_LAST_DAY
    from src.planner import LAST_PLAYABLE_DAY
    today = state.day.value
    planting = []
    remaining = qty
    # Exact audit: initial free and count from state (Phase 2)
    initial_free = state.free_tiles_exact.value if hasattr(state, 'free_tiles_exact') else max(0, (PLANT_TARGET_FULL if today <= STRAWBERRY_LAST_DAY else PLANT_TARGET_LATE) - len(state.crop_tiles))
    initial_live = state.plant_count.value if hasattr(state, 'plant_count') else len(state.crop_tiles)
    planted_so_far = 0
    live = initial_live
    for d in range(today, SEASON_END_DAY + 1):
        if remaining <= 0:
            break
        if crop == "MELON" and not _strategy.is_melon_season(d):
            continue
        if crop == "STRAWBERRY" and not _strategy.is_strawberry_season(d):
            continue
        cd = ENV_CROPS[crop]
        if d + cd["first_yield_day"] > LAST_PLAYABLE_DAY:
            continue
        target = PLANT_TARGET_FULL if d <= STRAWBERRY_LAST_DAY else PLANT_TARGET_LATE
        free_remaining = max(0, initial_free - planted_so_far)
        target_remaining = max(0, target - live)
        legal = min(free_remaining, target_remaining)
        if legal <= 0:
            continue
        n = min(remaining, legal)
        if n > 0:
            planting.append((d, n))
            remaining -= n
            planted_so_far += n
            live += n
    return planting


def _do_state_derived_planting_day(seeds: Dict[str, int], crop_tiles: List[Dict],
                                   day: int, state: EconomicState = None,
                                   initial_free: int = None, initial_live: int = None) -> int:
    """One-day state-derived planting for the branch sim's seed pool.
    Plants seeds[.] in priority order STRAWBERRY>MELON>WHEAT (premise-P,
    planner.py:259) with season/maturity/exact-free/target guards identical to
    _state_derived_plant_days. Returns labor steps (PLANT) for the day.
    Applied identically in both branches; same-day plantable.
    Phase 2: uses exact `legal = min(free_remaining, target - live)` where
    free_remaining is from state.free_tiles_exact (actual None tiles) minus
    planted_so_far, not target - live alone.
    """
    from src.strategy import strategy as _strategy
    from src.coord.config import ENV_CROPS
    from src.strategy import PLANT_TARGET_FULL, PLANT_TARGET_LATE, STRAWBERRY_LAST_DAY
    from src.planner import LAST_PLAYABLE_DAY
    priority = ("STRAWBERRY", "MELON", "WHEAT")
    # For exact audit we need initial free/live from h0 state if available
    if state is not None and hasattr(state, 'free_tiles_exact'):
        # planted_so_far in branch = current crop_tiles len - initial live
        planted_so_far = max(0, len(crop_tiles) - state.plant_count.value)
        free_remaining = max(0, state.free_tiles_exact.value - planted_so_far)
    else:
        free_remaining = None  # fallback to target-only approximation
    target = PLANT_TARGET_FULL if day <= STRAWBERRY_LAST_DAY else PLANT_TARGET_LATE
    labor = 0
    for crop in priority:
        if seeds.get(crop, 0) <= 0:
            continue
        if crop == "MELON" and not _strategy.is_melon_season(day):
            continue
        if crop == "STRAWBERRY" and not _strategy.is_strawberry_season(day):
            continue
        cd = ENV_CROPS.get(crop)
        if cd is None or day + cd["first_yield_day"] > LAST_PLAYABLE_DAY:
            continue
        target_remaining = max(0, target - len(crop_tiles))
        if free_remaining is not None:
            legal = min(free_remaining, target_remaining)
        else:
            legal = target_remaining
        if legal <= 0:
            break
        n = min(seeds[crop], legal)
        if n <= 0:
            continue
        seeds[crop] -= n
        labor += LABOR_STEPS['PLANT'] * n
        for _ in range(n):
            crop_tiles.append({
                'crop': crop, 'planted_day': day,
                'yield_units': 0, 'fertilized_until_day': -1,
                'watered_today': False, 'unwatered_days': 0, 'fertilized': False
            })
            crop_tiles[-1]['events'] = {e: u for e, u in _plant_schedule(day, crop_tiles[-1])[0]}
        if free_remaining is not None:
            free_remaining -= n
    return labor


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
        planting_days = _state_derived_plant_days(state, crop, candidate.qty)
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

    # Same-day planting (E2: today, not today+1) — candidate seeds arrive same-step
    labor_used += _do_state_derived_planting_day(seeds, crop_tiles, today, state)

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

        # 2. seed planting (Fix 1: state-derived, not historical rate)
        # E1: intensity = state-derived opportunity (season/maturity/exact free/target)
        # E2: same-day plantable (today handled before loop; here d>=today+1)
        # E3: season/maturity/target/exact-free guards via priority STR>MEL>WHE
        labor_used += _do_state_derived_planting_day(seeds, crop_tiles, d, state)

        # 3. feed consumption (placed herd eats 1 wheat/day)
        feed_need = sum(placed.values())
        fed = min(feed_need, shed.get('WHEAT', 0))
        shed['WHEAT'] = shed.get('WHEAT', 0) - fed
        unfed = feed_need - fed
        if unfed > 0:
            unfed_days += 1
        # Phase 5B: per-animal feed allocation (generic, preserves causal chain:
        # animal state -> feed requirement -> availability -> consumption -> production)
        # Previously global feed_ok scalar lost per-animal differences (decision-relevant
        # for milk/wool when partially fed). Now first `fed` animals in deterministic
        # order are fed (full production), remainder unfed (base 1 only, per spec:
        # unfed still produces 1 but bonus not applied and bank resets). No double-count:
        # production value stays in branch_diff via sales, not separately.
        feed_ok = max(0.0, 1.0 - unfed / max(1, feed_need))  # kept for band/labor reference
        labor_used += LABOR_STEPS['FEED'] * feed_need
        labor_used += (LABOR_STEPS['CARE'] + LABOR_STEPS['COLLECT']) * feed_need

        # 4. production events for this day (land at EOD) — per-animal
        today_production = {}
        # deterministic order: animal_tiles list order = placement order
        for idx, tile in enumerate(list(animal_tiles)):
            u = tile.get('events', {}).get(d)
            if u:
                product = ENV_ANIMALS[tile['animal']]['product']
                # per-animal: idx < fed → fed (full u), else unfed → base 1
                if idx < fed:
                    scaled = u
                else:
                    scaled = 1 if u > 0 else 0  # base 1 per spec, bonus lost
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
# Entry point (the primitive; the ONLY decision-producing function)
# ============================================================
def evaluate_action(state: EconomicState, registry: CoordRegistry,
                    projection, candidate: ActionCandidate) -> ActionValuation:
    """Evaluate one purchase candidate: BUY / DO_NOTHING / AMBIGUOUS from the
    projected economic consequences (net marginal value vs measured band)."""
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


def evaluate(candidate: ActionCandidate, state: EconomicState,
             context: Dict[str, object]) -> ActionValuation:
    """The authorization contract: evaluate(candidate, state, context).
    context carries the prebuilt 'registry' and 'projection' (the h0 build
    in main.py produces both before the advisory pass). Delegates to
    evaluate_action, the single decision-producing entry point."""
    registry = context.get('registry')
    projection = context.get('projection')
    return evaluate_action(state, registry, projection, candidate)


# ============================================================
# Candidate selection (advisory read only - NEVER a decision)
# ============================================================
def candidate_set(state: EconomicState, registry: Optional[CoordRegistry] = None,
                  projection=None) -> List[ActionCandidate]:
    """The candidates the CURRENT agent would consider buying today, derived
    by self-prediction of the documented production buy gates (src/economy.py
    build_orders). This is a SELECTION heuristic (which candidates get
    published in the advisory trace) - group-6 self-prediction, NEVER a
    decision bound. The verdict for every candidate comes exclusively from
    evaluate_action's economic model. Candidates are never filtered by
    affordability here: legality is reported per candidate by _legality."""
    today = state.day.value
    prices = {k: t.value for k, t in state.market_prices.items()}
    shed = {k: t.value for k, t in state.shed.items()}
    seeds = {k: t.value for k, t in state.seeds.items()}
    placed = {k: t.value for k, t in state.placed_herd.items()}
    unplaced = {k: v for k, v in shed.items() if k in ENV_ANIMALS}
    out = []

    # animals the current agent still completes (self-predicted gate:
    # day <= 24, plan unmet, shed backlog below the production cap)
    for animal in ENV_ANIMALS:
        target = PLAN.get(animal, 0)
        if target <= 0:
            continue
        have = placed.get(animal, 0) + unplaced.get(animal, 0)
        if have < target and today <= 24 and unplaced.get(animal, 0) < 10:
            out.append(ActionCandidate('BUY_ANIMAL', animal, 1))

    # feed wheat the current agent's feed gate would buy (self-predicted:
    # shed wheat below herd + reserve while wheat is cheap enough)
    herd = sum(placed.values())
    wheat_price = prices.get('WHEAT', 25)
    need_reserve = 4 if wheat_price <= 35 else 0
    feed_need = herd + need_reserve
    if shed.get('WHEAT', 0) < feed_need and wheat_price <= 70:
        q = min(feed_need - shed.get('WHEAT', 0), 6)
        if q > 0:
            out.append(ActionCandidate('BUY_FEED', 'WHEAT', q))

    # fertilizer the current agent's fert gate would stock (self-predicted:
    # the exact _fert_buy_qty gate, reused by call - window, price, target)
    berry_plants = sum(1 for c in state.crop_tiles if c.crop.value == 'STRAWBERRY')
    fert_price = prices.get('FERTILIZER', 100)
    q = _fert_buy_qty(today, berry_plants, shed.get('FERTILIZER', 0), fert_price)
    if q > 0:
        out.append(ActionCandidate('BUY_FERT', 'FERTILIZER', q))

    # seeds the current agent's seed plan would buy (self-predicted gates,
    # mirrors src/economy.py build_orders seed_plan verbatim)
    seed_plan = {'STRAWBERRY': (PLAN['STRAWBERRY'], 22, 10, 0),
                 'MELON': (PLAN['MELON'], 13, 8 if today == 0 else 6, 0),
                 'WHEAT': (PLAN['WHEAT'], 28, 6 if today == 0 else 8, 0)}
    for crop, (target, last_day, cap, start_day) in seed_plan.items():
        if today > last_day or today < start_day:
            continue
        have = seeds.get(crop, 0)
        if have < target:
            q = min(target - have, cap)
            if q > 0:
                out.append(ActionCandidate('BUY_SEED', crop, q))

    return out