"""
coord/state.py - EconomicState: an organized, source-tagged READ of the
current environment (no decisions).

Every value carries a source tag: measured | derived | configuration
(coord.config.SOURCE_*). The state holds only what can be extracted from the
current observation plus the documented game spec - no hidden knowledge, no
KAWASHIGI-specific rules, no thresholds.

The CoordRegistry is the minimal cross-step memory that feeds the
Outcome -> Update loop of the PHASE 6 architecture:
    Observation -> EconomicState -> Projection -> Valuation -> Allocation
    -> Directive -> Action -> Outcome -> Update
Stage 1 keeps ONLY the Observation/State/Projection read side plus the
registry (price history, h0 shed snapshots, last action's sell orders).
It never influences the agent's actions (parity: COORD_LAYER=False).
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from src.coord.config import (
    TREND_WINDOW_DAYS,
    SOURCE_MEASURED, SOURCE_DERIVED, SOURCE_CONFIG,
    ENV_CROPS, ENV_ANIMALS, ENV_LAND_COSTS, ENV_LAND_ORDER, ENV_FIB,
)
from src.economy import SELLABLE, SHED_CAPACITY, SEED_COST


# ============================================================
# Tagged value: value + provenance (source) + optional note.
# ============================================================
@dataclass(frozen=True)
class Tagged:
    value: Any
    source: str
    note: str = ""

    @property
    def v(self):
        return self.value


def M(value, note=""):
    """measured - read directly from the observation."""
    return Tagged(value, SOURCE_MEASURED, note)


def D(value, note=""):
    """derived - computed from measured inputs + configuration."""
    return Tagged(value, SOURCE_DERIVED, note)


def C(value, note=""):
    """configuration - game spec / documented engineering choice."""
    return Tagged(value, SOURCE_CONFIG, note)


VALID_SOURCES = {SOURCE_MEASURED, SOURCE_DERIVED, SOURCE_CONFIG}


# ============================================================
# Tile views (measured fields + derived arrival facts)
# ============================================================
@dataclass(frozen=True)
class CropView:
    """A PLANT tile. schedule = the remaining shed-bound harvest events as
    [(day, units), ...]: today's ready units (measured) plus every future
    production event within the season (derived from the env spec)."""
    x: int
    y: int
    crop: Tagged
    planted_day: Tagged
    yield_units: Tagged
    watered_today: Tagged
    fertilized_until_day: Tagged
    unwatered_days: Tagged
    decay_step: Tagged
    first_yield_day: Tagged
    max_yield_day: Tagged
    interval: Tagged
    max_yield: Tagged
    ongoing: Tagged
    ready_today: Tagged
    schedule: Tagged


@dataclass(frozen=True)
class AnimalView:
    """An occupied animal structure. schedule = the remaining production
    events as [(day, units), ...] (measured yield_units + derived events)."""
    x: int
    y: int
    kind: Tagged
    animal: Tagged
    placed_day: Tagged
    yield_units: Tagged
    fed_today: Tagged
    cared_today: Tagged
    pending_care_bonus: Tagged
    consecutive_unfed: Tagged
    fertilizer_available: Tagged
    first_yield_day: Tagged
    interval: Tagged
    max_held: Tagged
    product: Tagged
    schedule: Tagged
    at_escape_risk: Tagged


# ============================================================
# EconomicState
# ============================================================
@dataclass(frozen=True)
class EconomicState:
    day: Tagged
    hour: Tagged
    step: Tagged
    player: Tagged
    money: Tagged
    unlocked_quadrants: Tagged
    hands: Tagged
    hires_today: Tagged
    shed: Dict[str, Tagged]
    seeds: Dict[str, Tagged]
    in_transit: Dict[str, Tagged]
    market_prices: Dict[str, Tagged]
    market_inventory: Dict[str, Tagged]
    town_shops: Tagged
    shed_occupancy: Tagged
    shed_sellable: Tagged
    shed_headroom: Tagged
    feed_demand: Tagged
    feed_gap_today: Tagged
    crop_tiles: List[CropView]
    animal_tiles: List[AnimalView]
    placed_herd: Dict[str, Tagged]
    price_direction: Dict[str, Tagged]
    alternatives: Dict[str, Tagged]
    free_tiles_exact: Tagged = field(default=None)
    plant_count: Tagged = field(default=None)
    plant_target_value: Tagged = field(default=None)
    legal_planting_capacity: Tagged = field(default=None)
    # Phase 5B.5: per-tile execution/task state preservation (research instrumentation)
    # Stores planner unit_task affinity at h0 for deterministic branch reconstruction.
    # None when not captured (research-only, read-only, not decision rail).
    planner_tasks: Tagged = field(default=None)


# ============================================================
# CoordRegistry: the Outcome -> Update memory (Stage 1 read side)
# ============================================================
class CoordRegistry:
    """Cross-step memory of MEASURED history only (prices per day, h0 shed
    snapshots, the previous action's sell orders). This is the data the
    future Update stage calibrates against; Stage 1 only records it."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.last_state: Optional[EconomicState] = None
        self.last_projection = None
        self.price_history: Dict[str, List[tuple]] = {}
        self.last_sell_orders: Dict[str, int] = {}
        self.h0_shed: Dict[int, Dict[str, int]] = {}
        self.h0_projections: Dict[int, object] = {}
        self.planted_by_day: Dict[int, Dict[str, int]] = {}
        self._last_price_day = -1
        self.buy_orders_by_day: Dict[int, Dict[str, int]] = {}
        self.sell_orders_by_day: Dict[int, Dict[str, int]] = {}
        # R1: measured EXECUTION vs theoretical INTENT, per item:
        #   arrivals_by_day[item][d] = implied arrivals that landed at
        #       h0(d+1) (delta + feed + sells - buys over the h0 snapshots)
        #   scheduled_arrivals[item][d] = the harvest INTENT of day d (the
        #       ready tile units visible at h0(d), from the tile schedules)
        # The ratio measured/scheduled over the last days is the measured
        # execution fraction of labor-limited harvests (melons stagger, so
        # does wheat when the workers are busy; strawberries execute ~1:1).
        self.arrivals_by_day: Dict[str, Dict[int, int]] = {}
        self.scheduled_arrivals: Dict[str, Dict[int, int]] = {}
        self._last_action_day = -1
        # Stage 2: measured h0 money series (cash-opportunity input; the
        # farm's own capital productivity is measured, never assumed).
        self.h0_money: Dict[int, int] = {}
        # Stage 2: the advisory valuation built at each h0 (measured state +
        # derived mechanism; never read by the action path).
        self.h0_valuations: Dict[int, object] = {}
        self.last_valuation = None
        # Stage 3: the advisory allocation built at each h0 (marginal value
        # vs shed shadow price; never read by the action path unless
        # COORD_SELL is ON - then the exit directives execute at h0).
        self.h0_allocations: Dict[int, object] = {}
        self.last_allocation = None
        # Stage 3: executed directive quantities per day per item (only
        # populated when COORD_SELL is ON; the trace of what the layer
        # actually sold on top of the legacy gates).
        self.executed_directives: Dict[int, Dict[str, int]] = {}
        # Stage 4 (BUY-side refinement): the advisory buy evaluations built
        # at each h0 (only populated when COORD_BUY is ON). Each entry is a
        # list of ActionValuation objects (src/coord/evaluation.py). They
        # are diagnostic information ONLY - never read by the action path.
        self.h0_buy_evaluations: Dict[int, object] = {}
        self.last_buy_evaluation = None
        # Stage 3/B (Q6 evidence): the measured h0 shed totals and the
        # projected daily discard totals. The realized PER-ITEM discard
        # composition is NOT observable (the env discards EOD overflow
        # silently and order-dependently - verified against the env
        # source); the h0 totals + the projection's discard totals are the
        # observable evidence base for the overflow assumption.
        self.h0_shed_totals: Dict[int, int] = {}
        self.projected_discards: Dict[int, int] = {}

    @property
    def fert_arrivals_by_day(self) -> Dict[int, int]:
        """Back-compat view: the measured FERTILIZER arrival series."""
        return self.arrivals_by_day.get("FERTILIZER", {})

    @property
    def wheat_arrivals_by_day(self) -> Dict[int, int]:
        """Back-compat view: the measured WHEAT arrival series."""
        return self.arrivals_by_day.get("WHEAT", {})

    def record_prices(self, day: int, prices: Dict[str, int]):
        """Append once per day per product (prices are constant within a day)."""
        if day == self._last_price_day:
            return
        self._last_price_day = day
        for item, p in prices.items():
            self.price_history.setdefault(item, []).append((day, p))

    def record(self, obs, state: EconomicState, projection):
        """Store the current read (h0 snapshots + last state/projection)."""
        self.last_state = state
        self.last_projection = projection
        if state.hour.value == 0:
            self.h0_money[state.day.value] = state.money.value
            self.h0_shed[state.day.value] = {
                k: t.value for k, t in state.shed.items()
            }
            self.h0_projections[state.day.value] = projection
            # Q6 evidence: the measured h0 shed total + the projection's
            # predicted discard totals per day (the overflow pressure the
            # coordination manages; the per-item discard split is not
            # observable in the env observation).
            self.h0_shed_totals[state.day.value] = sum(
                t.value for t in state.shed.values())
            if projection is not None:
                self.projected_discards[state.day.value] = sum(
                    getattr(f, "discarded", 0) for f in projection.days)
            # R1: implied arrivals of the PREVIOUS day, for EVERY harvested
            # item (labor-limited execution is measured, not assumed): the
            # h0 delta plus the day's sells (added back) minus the product
            # buys; feed is adjusted for WHEAT only. The feed herd is the
            # PLACED herd only: the env's FEED op consumes from the worker
            # inventory, and only PLACED animals are fed (animals sitting in
            # the shed eat nothing - verified against the env source).
            # Zero-arrival days are recorded too - a real measurement
            # (workers fully busy).
            if state.day.value - 1 in self.h0_shed:
                d = state.day.value - 1
                sells = self.sell_orders_by_day.get(d, {})
                buys = self.buy_orders_by_day.get(d, {})
                prev = self.h0_shed[d]
                placed = sum(1 for av in state.animal_tiles)
                for item in set(ENV_CROPS.keys()) | {"FERTILIZER"}:
                    delta = (self.h0_shed[state.day.value].get(item, 0)
                             - prev.get(item, 0))
                    if item == "WHEAT":
                        feed = min(placed, prev.get("WHEAT", 0))
                    else:
                        feed = 0
                    arrivals = (delta + feed + sells.get(item, 0)
                                - buys.get(item, 0))
                    self.arrivals_by_day.setdefault(item, {})[d] = arrivals
            # R1: the harvest INTENT of today (the ready tile units visible
            # at h0, from the tile schedules) - the theoretical schedule the
            # measured arrivals are compared against.
            for cv in state.crop_tiles:
                for e_day, units in cv.schedule.value:
                    if e_day == state.day.value:
                        s = self.scheduled_arrivals.setdefault(cv.crop.value, {})
                        s[state.day.value] = s.get(state.day.value, 0) + units
        # plantings of the previous day (plants with planted_day == day-1
        # are visible at h0(day) - measured evidence of the planting rate).
        pday = state.day.value - 1
        if pday >= 0:
            counts = {}
            for cv in state.crop_tiles:
                if cv.planted_day.value == pday:
                    counts[cv.crop.value] = counts.get(cv.crop.value, 0) + 1
            self.planted_by_day[pday] = counts

    def planting_rate(self, crop: str, window: int = 3) -> int:
        """Measured recent planting rate (plants/day, 3-day avg)."""
        days = sorted(d for d in self.planted_by_day if d >= 0)[-window:]
        if not days:
            return 0
        total = sum(self.planted_by_day[d].get(crop, 0) for d in days)
        return round(total / len(days))

    def record_action(self, market_orders, day: int):
        """Remember the SELL orders issued in the last action (committed
        sales for the next projection - the Outcome hook) and the product
        buys (BUY_PRODUCT, for the measured arrival series). Per-day sells
        ACCUMULATE across the day's steps (sell orders fire at multiple
        hours; the last action is not the whole day)."""
        for o in market_orders or []:
            if len(o) >= 3:
                if o[0] == "SELL":
                    day_sells = self.sell_orders_by_day.setdefault(day, {})
                    day_sells[o[1]] = day_sells.get(o[1], 0) + o[2]
                    self.last_sell_orders[o[1]] = \
                        self.last_sell_orders.get(o[1], 0) + o[2]
                elif o[0] == "BUY_PRODUCT":
                    day_buys = self.buy_orders_by_day.setdefault(day, {})
                    day_buys[o[1]] = day_buys.get(o[1], 0) + o[2]
        if day != self._last_action_day:
            self.last_sell_orders = {}
            self._last_action_day = day

    def measured_rate(self, item: str, window: int = 3) -> Optional[int]:
        """Measured recent daily arrival rate of an item (3-day avg of the
        implied arrivals; None when the series is too short)."""
        series = self.arrivals_by_day.get(item, {})
        days = sorted(d for d in series if d >= 0)[-window:]
        if not days:
            return None
        total = sum(series[d] for d in days)
        return round(total / len(days))

    def current_arrivals(self, day: int, shed: Dict[str, int],
                         placed_herd: int) -> Dict[str, int]:
        """R1: the implied arrivals of day-1, measured from the LIVE shed
        (the same reconciliation record() stores at h0, but available at
        build time - the projection's 'measurement within the horizon when
        available'). Empty when there is no h0 snapshot of the prior day."""
        out = {}
        prev_day = day - 1
        if prev_day not in self.h0_shed:
            return out
        prev = self.h0_shed[prev_day]
        sells = self.sell_orders_by_day.get(prev_day, {})
        buys = self.buy_orders_by_day.get(prev_day, {})
        for item in set(ENV_CROPS.keys()) | {"FERTILIZER"}:
            delta = shed.get(item, 0) - prev.get(item, 0)
            if item == "WHEAT":
                # the feed herd = the PLACED animals only (the env feeds
                # placed tiles; unplaced shed animals eat nothing) - the
                # same term record() stores, kept identical by design.
                feed = min(placed_herd, prev.get("WHEAT", 0))
            else:
                feed = 0
            out[item] = delta + feed + sells.get(item, 0) - buys.get(item, 0)
        return out

    def execution_ratio(self, item: str, window: int = 3,
                        measured_extra: Optional[Dict[int, int]] = None) -> Optional[float]:
        """R1: measured execution fraction of an item's harvests.

        avg measured(d) / scheduled(d) over the last `window` days that had
        a recorded harvest intent (scheduled_arrivals > 0 and a
        measurement). measured_extra merges the CURRENT day's measurement
        (the day-1 implied arrivals, available from the live shed before
        record() runs - 'measurement within the horizon when available').
        None when there is no execution history yet - the projection then
        keeps the theoretical schedule (honest fallback, flagged as
        uncertain by the projection's uncertainty band).
        B4 fix: an item with NO positive measured arrivals at all is an
        unmeasured FIRST burst (the melon harvests on day 11 have no
        history at the day-10/11 builds). The measured first-burst
        execution is labor-limited (~30-34/40 on replays, the rest spilling
        to the next day): fall back to the calibrated 0.85 instead of the
        theoretical 100%, so the projected sellable no longer crosses the
        force-dump line the real shed stays under."""
        measured = dict(self.arrivals_by_day.get(item, {}))
        if measured_extra:
            measured.update(measured_extra)
        scheduled = self.scheduled_arrivals.get(item, {})
        days = sorted(d for d in scheduled
                      if scheduled[d] > 0 and d in measured)[-window:]
        if not days:
            if not any(v > 0 for v in self.arrivals_by_day.get(item, {}).values()):
                return 0.85
            return None
        total_m = sum(measured[d] for d in days)
        total_s = sum(scheduled[d] for d in days)
        if total_s <= 0:
            return None
        return total_m / total_s

    def measured_spread(self, item: str, window: int = 3) -> int:
        """R3: max-min of the last `window` measured arrival values of an
        item (the observed swing; 0 when the series is too short)."""
        series = sorted((self.arrivals_by_day.get(item) or {}).items())
        vals = [v for _, v in series[-window:]]
        if len(vals) < 2:
            return 0
        return max(vals) - min(vals)

    def price_at(self, item: str, day: int) -> Optional[int]:
        for d, p in self.price_history.get(item, []):
            if d == day:
                return p
        return None

    def price_delta(self, item: str, today_price: int) -> Optional[int]:
        """today's price minus the price ~TREND_WINDOW_DAYS ago (or the
        earliest recorded day). None when history is too short."""
        hist = self.price_history.get(item, [])
        if not hist:
            return None
        anchor_day = max(0, self._last_price_day - TREND_WINDOW_DAYS)
        anchor = None
        for d, p in hist:
            if d <= anchor_day:
                anchor = p
        if anchor is None:
            anchor = hist[0][1]
        return today_price - anchor

    def farm_cash_rate(self, window: int = 3) -> float:
        """Stage 2: measured farm cash productivity - mean daily h0-money
        growth over the last recorded days, as a fraction of the money
        level (the return of the farm's own working capital). 0 when the
        series is too short or the money is not growing (cash is then not
        an earning asset). Derived from measured h0_money."""
        days = sorted(d for d in self.h0_money if d >= 0)[-window:]
        if len(days) < 2:
            return 0.0
        money = [self.h0_money[d] for d in days]
        deltas = [money[i] - money[i - 1] for i in range(1, len(money))]
        level = sum(money) / len(money)
        rate = sum(deltas) / len(deltas) / level if level > 0 else 0.0
        return max(0.0, rate)


_registry = CoordRegistry()

# Research-only instrumentation for per-tile task preservation (Phase 5B.5)
# Holds last planner unit_task map captured by research wrapper, read-only.
RESEARCH_PLANNER_SNAPSHOT = {}

def set_research_planner_snapshot(snapshot: dict):
    RESEARCH_PLANNER_SNAPSHOT.clear()
    RESEARCH_PLANNER_SNAPSHOT.update(snapshot)

def get_research_planner_snapshot() -> dict:
    return dict(RESEARCH_PLANNER_SNAPSHOT)


def get_registry() -> CoordRegistry:
    return _registry


# ============================================================
# Builders
# ============================================================
def _plant_schedule(day: int, tile: dict):
    """Remaining harvest events [(day, units)] for a plant tile.

    One-time crops: a single harvest on the ready day (maturity + locked
    watering bonus). Ongoing crops: today's ready units (measured) plus every
    future production event (planted + first_yield_day + k*interval, capped
    at max_yield events). The +2 fertilized bonus applies to the FIRST event
    only: the planner waters a plant daily until it starts yielding, then
    queues no WATER job for it (measured planner behavior)."""
    crop = tile["crop"]
    cd = ENV_CROPS[crop]
    planted = tile.get("planted_day", 0)
    age = day - planted
    yield_units = tile.get("yield_units", 0)
    ongoing = cd["ongoing"]
    ready = yield_units > 0 and (ongoing or age >= cd["first_yield_day"])
    if not ongoing:
        if ready:
            return [(day, yield_units)], True
        ready_day = planted + cd["first_yield_day"]
        # +1 per watered day in [ceil(max_yield_day/2) .. max_yield_day]
        # before the ready day (+2 while fertilized). Measured behavior: the
        # planner waters every non-ready plant daily, so the bonus is locked.
        window_start = (cd["max_yield_day"] + 1) // 2
        bonus = 0
        for d in range(max(day, window_start + planted), ready_day):
            if window_start <= d - planted <= cd["max_yield_day"]:
                fertilized = tile.get("fertilized_until_day", -1) >= d
                bonus += 2 if fertilized else 1
        units = min(cd["max_yield"], yield_units + bonus)
        return [(ready_day, units)], False
    events = []
    if ready:
        events.append((day, yield_units))
    interval = cd["interval"]
    for k in range(cd["max_yield"]):
        e = planted + cd["first_yield_day"] + k * interval
        if e <= day:
            continue
        if k == 0 and tile.get("fertilized_until_day", -1) >= e - 1:
            units = 2
        else:
            units = 1
        events.append((e, units))
    return events, ready


def _animal_schedule(day: int, tile: dict):
    """Remaining production events [(day, units)] for an animal tile.

    Today's ready units are measured; future events follow
    placed + first_yield_day + k*interval with units
    1 + pending_care_bonus + (event_day - day - 1) capped at max_held
    (care accrues one per fed-and-cared day; the event-eve care starts the
    next cycle). Assumes feeding/caring continue - measured locally
    (fed_cov avg 0.99)."""
    animal = tile["animal"]
    a = ENV_ANIMALS[animal]
    placed = tile.get("placed_day", 0)
    yield_units = tile.get("yield_units", 0)
    first = placed + a["first_yield_day"]
    interval = a["interval"]
    pending = tile.get("pending_care_bonus", 0)
    events = []
    if yield_units > 0:
        events.append((day, yield_units))
    k = 0
    while True:
        e = first + k * interval
        if e <= day:
            k += 1
            continue
        bonus = pending + (e - day - 1)
        units = min(a["max_held"], 1 + bonus)
        events.append((e, units))
        if e - day > 24:
            break
        k += 1
    return events


def build_economic_state(obs, registry: Optional[CoordRegistry] = None) -> EconomicState:
    """Read the observation into a source-tagged EconomicState."""
    player = obs["player"]
    me = obs["farms"][player]
    private = obs["private"]
    market = obs["market"]
    day = obs.get("day", 0)
    hour = obs.get("hour", 0)
    step = obs.get("step", 0)

    prices = market.get("prices", {}) or {}
    if registry is not None:
        registry.record_prices(day, prices)

    shed = private.get("shed", {}) or {}
    seeds = private.get("seeds", {}) or {}
    tiles = me.get("tiles", [])
    invs = private.get("inventories", []) or []

    shed_tagged = {k: M(v, "private.shed") for k, v in shed.items()}
    seeds_tagged = {k: M(v, "private.seeds") for k, v in seeds.items()}
    in_transit = {}
    for inv in invs:
        for k, v in (inv or {}).items():
            if v > 0:
                in_transit[k] = in_transit.get(k, 0) + v
    in_transit_tagged = {k: M(v, "private.inventories (empty at h0)") for k, v in in_transit.items()}

    prices_tagged = {k: M(v, "market.prices") for k, v in prices.items()}
    inv_tagged = {k: M(v, "market.inventory") for k, v in (market.get("inventory", {}) or {}).items()}

    occupancy = sum(shed.values())
    sellable = sum(shed.get(p, 0) for p in SELLABLE)

    crop_tiles = []
    animal_tiles = []
    for y, row in enumerate(tiles):
        for x, t in enumerate(row):
            if not isinstance(t, dict):
                continue
            if t.get("kind") == "PLANT":
                schedule, ready = _plant_schedule(day, t)
                cd = ENV_CROPS[t["crop"]]
                crop_tiles.append(CropView(
                    x=x, y=y,
                    crop=M(t["crop"], "tile.crop"),
                    planted_day=M(t.get("planted_day", 0), "tile.planted_day"),
                    yield_units=M(t.get("yield_units", 0), "tile.yield_units"),
                    watered_today=M(t.get("watered_today", False), "tile.watered_today"),
                    fertilized_until_day=M(t.get("fertilized_until_day", -1), "tile.fertilized_until_day"),
                    unwatered_days=M(t.get("consecutive_unwatered", 0), "tile.consecutive_unwatered"),
                    decay_step=M(t.get("max_lifespan_step", -1), "tile.max_lifespan_step"),
                    first_yield_day=C(cd["first_yield_day"], "env CROPS"),
                    max_yield_day=C(cd["max_yield_day"], "env CROPS"),
                    interval=C(cd["interval"], "env CROPS"),
                    max_yield=C(cd["max_yield"], "env CROPS"),
                    ongoing=C(cd["ongoing"], "env CROPS"),
                    ready_today=D(ready, "yield_units>0 and maturity"),
                    schedule=D(schedule, "harvest events (measured units + env schedule)"),
                ))
            elif "animal" in t:
                a = ENV_ANIMALS[t["animal"]]
                schedule = _animal_schedule(day, t)
                animal_tiles.append(AnimalView(
                    x=x, y=y,
                    kind=M(t.get("kind", ""), "tile.kind"),
                    animal=M(t["animal"], "tile.animal"),
                    placed_day=M(t.get("placed_day", 0), "tile.placed_day"),
                    yield_units=M(t.get("yield_units", 0), "tile.yield_units"),
                    fed_today=M(t.get("fed_today", False), "tile.fed_today"),
                    cared_today=M(t.get("cared_today", False), "tile.cared_today"),
                    pending_care_bonus=M(t.get("pending_care_bonus", 0), "tile.pending_care_bonus"),
                    consecutive_unfed=M(t.get("consecutive_unfed", 0), "tile.consecutive_unfed"),
                    fertilizer_available=M(t.get("fertilizer_available", False), "tile.fertilizer_available"),
                    first_yield_day=C(a["first_yield_day"], "env ANIMALS"),
                    interval=C(a["interval"], "env ANIMALS"),
                    max_held=C(a["max_held"], "env ANIMALS"),
                    product=C(a["product"], "env ANIMALS"),
                    schedule=D(schedule, "production events (measured units + env schedule)"),
                    at_escape_risk=D(t.get("consecutive_unfed", 0) >= 1, "1 unfed day -> escape risk"),
                ))

    herd = {}
    for av in animal_tiles:
        a = av.animal.value
        herd[a] = herd.get(a, 0) + 1
    herd_tagged = {k: D(v, "placed tiles") for k, v in herd.items()}
    feed_need = sum(herd.values())

    price_direction = {}
    for item, p in prices.items():
        delta = registry.price_delta(item, p) if registry is not None else None
        if delta is None:
            price_direction[item] = D("flat", "history too short")
        elif delta > 0:
            price_direction[item] = D("rising", "delta %+d over %dd" % (delta, TREND_WINDOW_DAYS))
        elif delta < 0:
            price_direction[item] = D("falling", "delta %+d over %dd" % (delta, TREND_WINDOW_DAYS))
        else:
            price_direction[item] = D("flat", "delta 0 over %dd" % TREND_WINDOW_DAYS)

    unlocked = me.get("unlocked_quadrants", [])
    next_land_idx = len(unlocked) - 1
    alternatives = {
        "wheat_buy_price": M(prices.get("WHEAT", 25), "market.prices (only wheat/fert are buyable)"),
        "fert_buy_price": M(prices.get("FERTILIZER", 100), "market.prices"),
        "next_land_cost": D(ENV_LAND_COSTS[next_land_idx] if 0 <= next_land_idx < len(ENV_LAND_COSTS) else None,
                            "unlocked_quadrants + env LAND_COSTS"),
        "next_land": D(ENV_LAND_ORDER[next_land_idx] if 0 <= next_land_idx < len(ENV_LAND_ORDER) else None,
                       "unlocked_quadrants + env LAND_ORDER"),
        "next_hire_cost": D(ENV_FIB[min(me.get("hires_today", 0), len(ENV_FIB) - 1)],
                            "hires_today + env fib curve"),
        "seed_costs": C(dict(SEED_COST), "constants.SEED_COST"),
    }

    feed_wheat = shed.get("WHEAT", 0)
    # Exact free-tile audit (Phase 2): derive actual legal planting capacity from board primitives
    # Reuses planner's mechanics: count None tiles not on shed center and not LOCKED.
    # This is the exact `actual_legal_planting_capacity` vs estimated `target - live` (see report §7).
    from src.constants import SHED_TILES
    from src.strategy import PLANT_TARGET_FULL, PLANT_TARGET_LATE, STRAWBERRY_LAST_DAY
    free_tiles_exact = 0
    for y, row in enumerate(tiles):
        for x, t in enumerate(row):
            if t is None and (x, y) not in SHED_TILES:
                free_tiles_exact += 1
    plant_count_val = len(crop_tiles)
    plant_target_val = PLANT_TARGET_FULL if day <= STRAWBERRY_LAST_DAY else PLANT_TARGET_LATE
    legal_capacity_val = min(free_tiles_exact, max(0, plant_target_val - plant_count_val))
    planner_tasks_val = dict(RESEARCH_PLANNER_SNAPSHOT) if RESEARCH_PLANNER_SNAPSHOT else {}
    return EconomicState(
        day=M(day, "obs.day"),
        hour=M(hour, "obs.hour"),
        step=M(step, "obs.step"),
        player=M(player, "obs.player"),
        money=M(me.get("money", 0), "farms[player].money"),
        unlocked_quadrants=M(list(unlocked), "farms[player].unlocked_quadrants"),
        hands=M(len(me.get("hands", [])), "farms[player].hands"),
        hires_today=M(me.get("hires_today", 0), "farms[player].hires_today"),
        shed=shed_tagged,
        seeds=seeds_tagged,
        in_transit=in_transit_tagged,
        market_prices=prices_tagged,
        market_inventory=inv_tagged,
        town_shops=M(list((obs.get("town", {}) or {}).get("unlocked_shops", [])), "town.unlocked_shops"),
        shed_occupancy=D(occupancy, "sum(shed)"),
        shed_sellable=D(sellable, "sum over SELLABLE"),
        shed_headroom=D(SHED_CAPACITY - occupancy, "SHED_CAPACITY - occupancy"),
        feed_demand=D(feed_need, "placed animals (1 wheat/day each)"),
        feed_gap_today=D(max(0, feed_need - feed_wheat), "feed_demand - shed wheat"),
        crop_tiles=crop_tiles,
        animal_tiles=animal_tiles,
        placed_herd=herd_tagged,
        price_direction=price_direction,
        alternatives=alternatives,
        free_tiles_exact=D(free_tiles_exact, "count None tiles not shed/locked (planner mechanics)"),
        plant_count=D(plant_count_val, "len(crop_tiles)"),
        plant_target_value=C(plant_target_val, "strategy PLANT_TARGET_FULL/LATE via day<=22"),
        legal_planting_capacity=D(legal_capacity_val, "min(free_tiles_exact, target - plant_count)"),
        planner_tasks=D(planner_tasks_val, "research planner_tasks snapshot (unit_task affinity)"),
    )