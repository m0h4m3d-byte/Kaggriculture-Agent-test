"""
coord/projection.py - interpretable, state-based flow projection (Stage 1).

The projection answers ONE question: "given the current state and the
documented game spec, what will the SHED contain at h0 of each of the next
HORIZON_DAYS days - if our CURRENT agent keeps behaving as it does now?"

Components (all derived from EconomicState + the env spec, no hidden
knowledge, no forecasting magic):
  - crop_arrivals:  harvest INTENT from the tile schedules (measured units +
                    env production rules + the planner's measured watering
                    behavior), then split by the MEASURED execution fraction
                    (R1): arrivals = intent x measured arrived/intended
                    ratio per item, backlog carried to the next day
                    (labor-limited execution - melon bursts stagger into
                    20+10+10, strawberries execute ~1:1; no per-crop rule).
  - animal_production: production events (measured units + care-bonus rule).
  - fert_collected: herd-size upper bound (labor-limited; the shed sells it
                    down to the engine's reserve, so the occupancy impact is
                    small and bounded).
  - wheat_bought / fert_bought: the engine's OWN buy gates (src/economy),
                    evaluated on live state - this is self-prediction of the
                    current policy, not a new decision.
  - feed_consumption: placed herd x 1 wheat/day (measured: fed_cov ~0.99).
  - committed_sales: the sell orders the CURRENT action issues (recorded
                    by the layer before the read). Market orders execute
                    same-step (env _process_market), so these are the only
                    sells still pending when the projection is built;
                    they are subtracted at t=1 before today's EOD drop.
  - policy_sales: what the CURRENT agent will sell, per its own documented
                    sell gates (src/economy): hold days, milk bull hold,
                    late bail, force-dump at 80, day>=27 cleanout. This is
                    the SEAM that Stage 3 replaces with Coordination
                    directives; it is NOT a decision, it is a prediction of
                    our own future behavior, tagged and documented.
  - in_transit_drop: worker inventories drop into the shed at end-of-day;
                    at h0 they are empty by construction (env resets them).

Timing model (verified against the env source + measured replays):
  a day's market sells execute DURING that day (the env's one-step market
  lag; per-unit partial fill against the shed, _commit_unit) and the day's
  harvests/collections drop at end-of-day - both land at the NEXT h0.
  Shed deposits obey the 100 capacity: overflow is DISCARDED (amount noted;
  the item split is order-dependent and not projected).
  Each DayFlow.days[t] holds the h0(today+t) shed BEFORE that day's own
  sells (the sells are projected in the flow's policy_sales field and land
  at the following h0).
"""

from dataclasses import dataclass, field
import math
from typing import Dict, List, Optional

from src.coord.config import (HORIZON_DAYS, ENV_ANIMALS, ENV_CROPS,
                              DAY_SLOTS, DEPOSIT_SLOT,
                              PRICE_TREND_WINDOW_DAYS,
                              PRICE_MOMENTUM_WINDOW_DAYS,
                              PRICE_SNR_SLOPE_SCALE)
from src.coord.state import EconomicState, CoordRegistry
from src.economy import (
    SHED_CAPACITY, SHED_DUMP_AT, SELLABLE, SELL_HOLD_DAY, FEED_RESERVE,
    MILK_BULL_D12, MILK_BULL_HOLD_DAY, MILK_BAIL_FROM_DAY, MILK_BAIL_FACTOR,
    FERT_BUY_FROM_DAY, FERT_BUY_TO_DAY, FERT_BUY_MAX_PRICE, FERT_BUY_CAP, PLAN,
)


@dataclass
class DayFlow:
    """The projected flows of one day and the resulting h0 occupancy."""
    day: int
    crop_arrivals: Dict[str, int] = field(default_factory=dict)
    animal_production: Dict[str, int] = field(default_factory=dict)
    fert_collected: int = 0
    wheat_bought: int = 0
    fert_bought: int = 0
    animal_bought: int = 0
    feed_consumption: int = 0
    policy_sales: Dict[str, int] = field(default_factory=dict)
    committed_sales: Dict[str, int] = field(default_factory=dict)
    committed_removed: Dict[str, int] = field(default_factory=dict)
    in_transit_drop: Dict[str, int] = field(default_factory=dict)
    discarded: int = 0
    net_delta: int = 0
    occupancy: int = 0
    raw_occupancy: int = 0      # pre-clamp total: the would-be occupancy
                                # before the capacity clamp discards the
                                # overflow. The env discards EOD overflow
                                # silently; the COORDINATED scarcity signal
                                # must read the RAW curve (an overflow is
                                # exactly the pressure the layer manages),
                                # while occupancy stays the realistic
                                # post-discard level.
    sellable: int = 0
    force_dump: bool = False
    # R2: the day's deposits as DATA - [(slot, item, qty)] with slot in
    # coord.config.DAY_SLOTS (per-item slot from DEPOSIT_SLOT).
    deposits: List[tuple] = field(default_factory=list)
    # R3: uncertainty signals - advisory only, no thresholds, no decisions.
    uncertainty_band: int = 0          # plausible arrival swing (units)
    threshold_ambiguous: bool = False  # sellable within band of SHED_DUMP_AT


@dataclass
class Projection:
    """The full horizon projection (one DayFlow per future day)."""
    built_day: int
    built_hour: int
    horizon: int
    days: List[DayFlow]
    peak_occupancy: int
    notes: List[str]


def _milk_classification(registry: Optional[CoordRegistry], today: int,
                         prices: Dict[str, int]):
    """The engine's d12 milk bull check (Phase 10), read from MEASURED price
    history - the same rule the agent runs, projected for self-prediction."""
    if registry is None:
        return None
    p12 = registry.price_at("MILK", 12)
    if p12 is None:
        return None
    return p12 >= MILK_BULL_D12


def _ols(points):
    """(slope, level, vol) of an OLS fit over [(day, price)]: slope per day,
    level = the fitted price at the LAST measured point (the anchor - a
    measurement read through the trend, not the raw price), vol = the
    residual standard deviation (the noise the confidence snr divides
    against)."""
    n = len(points)
    if n < 2:
        return 0.0, (points[0][1] if points else 0.0), 0.0
    xs = [i for i in range(n)]
    ys = [p for _d, p in points]
    xbar = (n - 1) / 2.0
    ybar = sum(ys) / n
    sxx = sum((x - xbar) ** 2 for x in xs)
    if sxx == 0:
        return 0.0, ys[-1], 0.0
    slope = sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys)) / sxx
    level = ybar + slope * (n - 1 - xbar)
    vol = math.sqrt(sum((y - (ybar + slope * (x - xbar))) ** 2
                        for x, y in zip(xs, ys)) / n)
    return slope, level, vol


def _trend_estimate(registry: Optional[CoordRegistry], item: str):
    """(drift, level, conf_today) of an item's MEASURED price series:

      - trend:    OLS over the last PRICE_TREND_WINDOW_DAYS days
      - momentum: OLS over the last PRICE_MOMENTUM_WINDOW_DAYS days
      - on SIGN DISAGREEMENT the momentum wins (a turn is in progress)
      - level = the fitted price at today (the anchor, not the raw price)
      - confidence = depth (history length / trend window, capped at 1)
        x snr (signal / (signal + residual noise)); 0 when history is too
        short or the drift is flat. Continuous, 0..1 - an operating
        assumption, never a decision threshold.
    """
    if registry is None:
        return 0.0, None, 0.0
    hist = registry.price_history.get(item, [])
    n = len(hist)
    if n < 2:
        return 0.0, (hist[-1][1] if hist else None), 0.0
    t_slope, t_level, t_vol = _ols(hist[-PRICE_TREND_WINDOW_DAYS:])
    m_slope, m_level, m_vol = _ols(hist[-PRICE_MOMENTUM_WINDOW_DAYS:])
    if m_slope * t_slope < 0.0:
        slope, level, vol = m_slope, m_level, m_vol
    else:
        slope, level, vol = t_slope, t_level, t_vol
    depth = min(1.0, n / PRICE_TREND_WINDOW_DAYS)
    signal = abs(slope) * PRICE_SNR_SLOPE_SCALE
    snr = signal / (signal + vol) if signal > 0 else 0.0
    return slope, level, depth * snr


def _price_drift(registry: Optional[CoordRegistry], item: str) -> int:
    """Measured linear price drift (units/day): the OLS trend estimate of
    the measured series (momentum wins on sign disagreement). Kept for the
    projection's gate prediction; the valuation uses the confidence-weighted
    projection. 0 when the history is short."""
    if registry is None:
        return 0
    slope, _level, _conf = _trend_estimate(registry, item)
    return round(slope)


def _projected_price(registry: Optional[CoordRegistry], item: str,
                     today_price: int, day: int, today: int) -> float:
    """Future price = the FITTED LEVEL at today + the confidence-SHRUNK
    drift applied per day: each day's increment is conf_today x drift x
    that day's distance decay ((HORIZON_DAYS + 1 - k) / (HORIZON_DAYS + 1),
    k = the day's offset; 0 beyond the horizon). The projection is
    MONOTONE in the direction of the drift (a rising item's best day is
    the horizon end) while its MARGINAL premium fades with distance - the
    far horizon is pulled back toward the anchor level, and one-day noise
    cannot project a confident trend. Flat (today's price, no drift) when
    the history is too short. Never negative."""
    if registry is None:
        return float(max(0, today_price))
    hist = registry.price_history.get(item, [])
    if len(hist) < 2:
        return float(max(0, today_price))
    drift, level, conf_today = _trend_estimate(registry, item)
    base = level if level is not None else float(today_price)
    delta = day - today
    if delta <= 0:
        return float(base)
    premium = 0.0
    for k in range(1, delta + 1):
        decay = max(0.0, (HORIZON_DAYS + 1 - k) / (HORIZON_DAYS + 1))
        premium += conf_today * drift * decay
    return max(0.0, base + premium)


def price_confidence(registry: Optional[CoordRegistry],
                     item: str) -> float:
    """The item's CURRENT price-projection confidence (0..1, today): the
    continuous reliability of the drift - used by the valuation on BOTH
    sides of the shadow comparison; labeled for traces only."""
    if registry is None:
        return 0.0
    _drift, _level, conf = _trend_estimate(registry, item)
    return conf


def _projected_fert(registry: Optional[CoordRegistry], herd: int) -> int:
    """Fert collection is labor-limited and grows ~+1-3/day as the herd and
    worker count grow. Extrapolate the MEASURED series (last value + avg of
    the last two deltas), clamped to [0, herd] (the herd is the bound)."""
    if registry is None:
        return herd
    series = sorted(registry.fert_arrivals_by_day.items())
    if not series:
        return herd
    last_day, last_val = series[-1]
    if len(series) >= 3:
        drift = round(((series[-1][1] - series[-2][1])
                       + (series[-2][1] - series[-3][1])) / 2)
    elif len(series) >= 2:
        drift = series[-1][1] - series[-2][1]
    else:
        drift = 0
    return max(0, min(herd, last_val + drift))


def _feed_buy_qty(day: int, herd: int, shed_wheat: int, price: int) -> int:
    """The engine's daily feed-wheat buy (self-prediction of src/economy).

    Measured behavior (verified on replays): the buy gate fires whenever
    shed wheat < herd (+4 when the price <= 35), buying min(need - shed, 6)
    units; the buy() unit-count quirk (units defaults to 1 while the order
    carries q) lets up to TWO such orders through per day. The second order
    is evaluated on the post-buy shed, so it tops up the shortfall."""
    if price > 70:
        return 0
    need = herd + (4 if price <= 35 else 0)
    if shed_wheat >= need:
        return 0
    q = min(need - shed_wheat, 6)
    if q <= 0:
        return 0
    after = shed_wheat + q
    if after < need:
        q2 = min(need - after, 6)
        q += q2
    return q


def _fert_buy_qty(day: int, berry_plants: int, shed_fert: int, price: int) -> int:
    """The engine's fertilizer stock buy (Phase 13, self-prediction)."""
    if not (FERT_BUY_FROM_DAY <= day <= FERT_BUY_TO_DAY):
        return 0
    if berry_plants <= 0 or price > FERT_BUY_MAX_PRICE:
        return 0
    target = min(40, max(4, berry_plants))
    if shed_fert >= target:
        return 0
    return min(FERT_BUY_CAP, target - shed_fert)


def _animal_buy_qty(day: int, placed: Dict[str, int], unplaced: Dict[str, int]) -> int:
    """The engine's herd-completion buys (self-prediction; cash path
    approximate - the agent funds the ramp, measured). The env BUY_ANIMAL
    lands the animal in the shed the same step, but placements LAG (the
    shed holds the unplaced animals ~1/day through d12-24, measured), so
    the bought units enter the EOD ledger (the projection's animal-buys
    deposit, B4 fix); the count is reported alongside the ledger entry."""
    total = 0
    if day > 24:
        return 0
    for animal in ("SHEEP", "COW"):
        have = placed.get(animal, 0) + unplaced.get(animal, 0)
        missing = PLAN[animal] - have
        if missing > 0:
            total += 1
    return total


def _projected_buys(day: int, placed: Dict[str, int], unplaced: Dict[str, int]) -> Dict[str, int]:
    """Same gate as _animal_buy_qty but per-animal (for the projected
    production schedule of animals bought within the horizon)."""
    if day > 24:
        return {}
    out = {}
    for animal in ("SHEEP", "COW"):
        have = placed.get(animal, 0) + unplaced.get(animal, 0)
        if PLAN[animal] - have > 0:
            out[animal] = 1
    return out


def _policy_sales(day: int, ledger: Dict[str, int], prices: Dict[str, int],
                  bull: Optional[bool], berry_plants: int, herd: int,
                  milk_d12_price: Optional[int],
                  h0_sellable: Optional[int] = None,
                  sell_all_after: int = 27) -> Dict[str, int]:
    """What the CURRENT agent sells on day `day`, per its own documented
    gates (src/economy._sell). Self-prediction, not a decision.

    The force-dump check fires on the h0 shed (the agent's first check of
    the day); the mid-day deposits then sell through the item gates only
    (verified on replays: the h0 sells drop the shed below the dump line
    before the collections land)."""
    out: Dict[str, int] = {}

    def s(item: str, q: int, cap: int = 80):
        q = min(q, ledger.get(item, 0), cap)
        if q > 0:
            out[item] = q

    dump_floor = h0_sellable if h0_sellable is not None else \
        sum(ledger.get(p, 0) for p in SELLABLE)
    force = dump_floor >= SHED_DUMP_AT
    if force:
        for p in SELLABLE:
            s(p, ledger.get(p, 0))
        return out
    if day >= sell_all_after:
        for p in SELLABLE:
            s(p, ledger.get(p, 0), cap=999)
        return out

    milk_gate = MILK_BULL_HOLD_DAY if bull else SELL_HOLD_DAY["MILK"]
    if (bull and milk_d12_price
            and MILK_BAIL_FROM_DAY <= day < MILK_BULL_HOLD_DAY
            and prices.get("MILK", 160) < MILK_BAIL_FACTOR * milk_d12_price):
        milk_gate = day
    if day >= milk_gate:
        s("MILK", ledger.get("MILK", 0))
    if day >= SELL_HOLD_DAY["WOOL"]:
        s("WOOL", ledger.get("WOOL", 0))
    if day >= SELL_HOLD_DAY["EGG"]:
        s("EGG", ledger.get("EGG", 0))

    fert_reserve = min(20, 2 + berry_plants // 4)
    fert = ledger.get("FERTILIZER", 0)
    if fert > fert_reserve:
        s("FERTILIZER", fert - fert_reserve)

    if ledger.get("MELON", 0) > 0 and (prices.get("MELON", 250) >= 30 or day >= 12):
        s("MELON", ledger.get("MELON", 0))

    strawberry = ledger.get("STRAWBERRY", 0)
    if strawberry > 0 and (day >= SELL_HOLD_DAY["STRAWBERRY"]
                           or prices.get("STRAWBERRY", 120) < 110):
        s("STRAWBERRY", strawberry)

    wheat = ledger.get("WHEAT", 0)
    sell_wheat_min = herd + FEED_RESERVE
    if wheat > sell_wheat_min and prices.get("WHEAT", 25) >= 30:
        s("WHEAT", wheat - sell_wheat_min, cap=150)

    for p in ("CARROT", "TOMATO"):
        s(p, ledger.get(p, 0), cap=40)
    return out


def _wheat_planting_stopped(state: EconomicState) -> bool:
    """Live-field berry dominance: the env/agent-execution semantics behind
    the R1/X2b wheat-arrival gate.

    WHY this condition: wheat arrivals are EXECUTED harvests of tiles the
    agent plants. The planner (src/planner.py) plants each tile in priority
    order strawberry > melon > wheat, and the single worker's capacity
    (~20 steps/day) is consumed by the strawberry ramp once it takes the
    field. Measured consequence (20 seeds): wheat plantings = 0 on d12-d19,
    the whole interval in which the LIVE strawberry tiles outnumber the
    live wheat tiles, and a 2-3/day wheat-zone residual only after the
    field rebalances (d20-d22). The live-field flip is therefore the exact
    transition point of the agent's wheat planting behavior - a semantic
    consequence of the execution state, not a tuned threshold.

    WHAT it measures: the LIVE crop mix at the build (state.crop_tiles) -
    tiles currently planted, regardless of readiness or stage.

    WHY observable BEFORE the registry at B13+: the registry records the
    PREVIOUS day's plantings AFTER each h0 build (state.py record()), so
    the d12 wheat stop (planted_by_day[12] = 0) only reaches the registry
    at the B14 build, and the 3-day rate window dilutes it further; the
    live field shows the flip at the B13 build itself. Gating the registry
    rate on the live field keeps the extrapolation faithful to the
    execution behavior instead of continuing a stale pre-transition rate
    (R1: the B9-B13 builds' h2-h5 wheat over-prediction)."""
    strawberries = sum(1 for c in state.crop_tiles if c.crop.value == "STRAWBERRY")
    wheat = sum(1 for c in state.crop_tiles if c.crop.value == "WHEAT")
    return strawberries >= wheat


def build_projection(state: EconomicState, registry: Optional[CoordRegistry] = None,
                     horizon: int = HORIZON_DAYS) -> Projection:
    """Simulate the shed's per-day ledger over the horizon (h0 snapshots)."""
    today = state.day.value
    prices = {k: t.value for k, t in state.market_prices.items()}
    herd = {k: t.value for k, t in state.placed_herd.items()}
    herd_size = sum(herd.values())
    berry_plants = sum(1 for c in state.crop_tiles if c.crop.value == "STRAWBERRY")

    bull = _milk_classification(registry, today, prices)
    milk_d12_price = registry.price_at("MILK", 12) if registry is not None else None

    unplaced = {}
    for k, t in state.shed.items():
        if k in ("COW", "SHEEP", "GOOSE"):
            unplaced[k] = t.value

    ledger = {k: t.value for k, t in state.shed.items()}
    flow_notes = [
        "flows land at h0 boundaries (harvest -> EOD drop -> next h0); "
        "market sells act on the h0 shed",
        "future-day prices are unknown: price gates are evaluated with the "
        "current day's prices (within-day prices are constant; the wheat "
        ">=30 / melon >=30 gates are day-independent in practice)",
        "policy_sales predicts the CURRENT agent's own sell gates "
        "(src/economy) - the seam Stage 3 replaces with directives",
        "watering/feeding/caring continue (measured planner behavior; "
        "fed_cov ~0.99); animals with consecutive_unfed >= 1 are at "
        "escape risk and their units may be optimistic",
        "fert_collected uses the herd-size upper bound (labor-limited); "
        "the engine sells fert down to its reserve, bounding the error; "
        "the fert buy is cash-guarded (B4 fix) like the engine's buy()",
        "animal buys land in the shed the same step (env BUY_ANIMAL) while "
        "placements lag (measured ~1/day through d12-24): the bought "
        "animals enter the EOD ledger (B4 fix)",
        "R1 execution-aware arrivals: harvest intent (tile schedules + "
        "projected plantings) is split by the MEASURED execution fraction "
        "(arrived vs intended over the last 3 scheduled days); the backlog "
        "carries to the next day - no per-crop rules",
        "R2 event slots as data: each deposit is (slot, item, qty) with "
        "slot from coord.config.DEPOSIT_SLOT and DAY_SLOTS ordering "
        "(H0_ACTION force check, MID_DAY deposits the same day's sells "
        "react to, EOD deposits landing at the next h0)",
        "R3 uncertainty (advisory, no thresholds or decisions): per-day "
        "uncertainty_band = measured arrival swing + full-swing for any "
        "unmeasured scheduled burst; threshold_ambiguous when the sellable "
        "sits within the band of SHED_DUMP_AT",
    ]

    days = []
    # Future plantings are NOT in today's observation (the agent keeps
    # planting through the season per its documented seed plan). We project
    # them from the MEASURED recent planting rate (registry, 3-day avg) -
    # a measurement, not a forecast. Only wheat plants mature within a
    # 5-day horizon (first_yield_day 2); their harvest units are the
    # measured constant 1.
    wheat_rate = registry.planting_rate("WHEAT") if registry is not None else 0
    # R1/X2b: the extrapolation below predicts the AGENT's future wheat
    # plantings from the measured 3-day rate. Once the live field turns
    # berry-dominant the agent has stopped planting wheat (planner priority
    # strawberry > melon > wheat + the single worker's capacity) - the
    # measured rate is a stale pre-transition rate and extrapolating it
    # over-predicts arrivals (R1). Gate it on the live field mix - the
    # env/agent-execution semantics (see _wheat_planting_stopped). The gate
    # only zeroes FUTURE plantings: the already-planted wheat tiles still
    # flow through their tile schedules below.
    if _wheat_planting_stopped(state):
        wheat_rate = 0
    # Animals bought WITHIN the horizon (1 sheep + 1 cow per day while the
    # documented PLAN is unmet, day <= 24) will start producing mid-horizon
    # (sheep first event at B+3, cow at B+8). Their events are derived from
    # the env spec + the documented buy gate - self-prediction, tagged.
    projected_herd = dict(herd)
    carry = {}
    # R1: the day-1 implied arrivals measured from the LIVE shed (available
    # before the registry records them at h0) - the execution fraction is
    # known one day earlier than the recorded series alone would allow.
    # current_meas is day-keyed per item ({day-1: qty}) - the shape
    # execution_ratio merges as a measurement.
    current_meas = {}
    if registry is not None:
        prev_day = today - 1
        ca = registry.current_arrivals(
            today, {k: t.value for k, t in state.shed.items()}, herd_size)
        current_meas = {crop: {prev_day: qty} for crop, qty in ca.items()}
    for t in range(1, horizon + 1):
        day = today + t
        flow = DayFlow(day=day)
        d_prev = day - 1

        # R1: theoretical harvest INTENT of the day (tile schedules +
        # projected future plantings), then measured-execution splitting:
        # the carry x ratio model. scheduled(d) is the intent; the MEASURED
        # execution fraction (registry.execution_ratio) splits it day by
        # day, carrying the backlog forward - melon bursts stagger
        # (40 -> 20+10+10) while strawberries execute ~1:1. No per-crop
        # rule: the ratio is measured per item from the implied arrival
        # series vs the recorded intent (scheduled_today).
        scheduled = {}
        for cv in state.crop_tiles:
            for e_day, units in cv.schedule.value:
                if e_day == d_prev:
                    scheduled[cv.crop.value] = \
                        scheduled.get(cv.crop.value, 0) + units
        # wheat planted on day X matures at h0(X+2), is harvested during
        # X+2 and lands at h0(X+3): the planted day for arrivals at `day`
        # is day - 3, and only plantings that HAPPEN within the horizon
        # count (the rate is the measured continuing behavior).
        p_day = day - 3
        if wheat_rate > 0 and today < p_day <= 27:
            scheduled["WHEAT"] = scheduled.get("WHEAT", 0) + wheat_rate
        for crop, due_qty in scheduled.items():
            due = carry.get(crop, 0) + due_qty
            ratio = (registry.execution_ratio(crop, measured_extra=current_meas.get(crop))
                     if registry is not None else None)
            if ratio is not None:
                executed = min(due, round(due * ratio))
            else:
                executed = due
            carry[crop] = due - executed
            if executed > 0:
                flow.crop_arrivals[crop] = \
                    flow.crop_arrivals.get(crop, 0) + executed
        for av in state.animal_tiles:
            for e_day, units in av.schedule.value:
                if e_day == d_prev:
                    flow.animal_production[av.product.value] = \
                        flow.animal_production.get(av.product.value, 0) + units
        # production of animals bought inside the horizon: bought on day B,
        # first event at B + first_yield_day, then every interval days;
        # units = 1 + care days since placement (fed/cared daily, measured),
        # capped at max_held. The herd is rebuilt per day (no mutation
        # across iterations - each B is processed once per projection).
        projected_herd = dict(herd)
        for B in range(today + 1, day + 1):
            if B > 24:
                continue
            for animal, buys in _projected_buys(B, projected_herd, unplaced).items():
                if buys <= 0:
                    continue
                a = ENV_ANIMALS[animal]
                e = B + a["first_yield_day"]
                while e <= day:
                    if e == d_prev:
                        units = min(a["max_held"], 1 + (e - B - 1))
                        flow.animal_production[a["product"]] = \
                            flow.animal_production.get(a["product"], 0) + units
                    e += a["interval"]
                projected_herd[animal] = projected_herd.get(animal, 0) + buys
        feed_herd = sum(projected_herd.values())
        # the sell gates and the feed react to the herd AT d_prev (the day
        # being modeled), not at the projection's landing day.
        policy_herd = sum(projected_herd.values()) - (
            sum(_projected_buys(day, projected_herd, unplaced).values())
            if day <= 24 else 0)
        # Fert collection is labor-limited (workers harvest/water/plant
        # first); the herd size is only an upper bound. Extrapolate the
        # MEASURED collection series (fallback: herd bound).
        flow.fert_collected = _projected_fert(registry, feed_herd)
        # future prices: today's observed + the MEASURED drift (the sell
        # gates react to price levels - wheat 25->50, strawberry ~110, etc.)
        proj_prices = {item: _projected_price(registry, item, price, d_prev, today)
                       for item, price in prices.items()}
        if t == 1:
            flow.in_transit_drop = {k: t.value for k, t in state.in_transit.items()}

        # R2: the day's deposits as DATA - (slot, item, qty), the slot from
        # coord.config.DEPOSIT_SLOT; the ledger applies them in DAY_SLOTS
        # order below (the documented env timing model).
        flow.deposits = []
        for k, v in flow.crop_arrivals.items():
            flow.deposits.append((DEPOSIT_SLOT.get(k, "EOD"), k, v))
        for k, v in flow.animal_production.items():
            flow.deposits.append((DEPOSIT_SLOT.get(k, "EOD"), k, v))
        if flow.fert_collected:
            flow.deposits.append((DEPOSIT_SLOT.get("FERTILIZER", "EOD"),
                                  "FERTILIZER", flow.fert_collected))
        for k, v in flow.in_transit_drop.items():
            flow.deposits.append((DEPOSIT_SLOT.get(k, "EOD"), k, v))
        # B4 fix: the env BUY_ANIMAL lands the bought animal in the shed
        # the same step, and the placements lag (the shed holds the
        # unplaced animals ~1/day during d12-24, measured on replays), so
        # the herd-completion buys enter the EOD ledger like the crops.
        for animal, n in _projected_buys(d_prev, herd, unplaced).items():
            if n > 0:
                flow.deposits.append(("EOD", animal, n))

        # ENV TIMING (verified on replays at the hour level), expressed as
        # R2 slot data: the day's events run in coord.config.DAY_SLOTS
        # order - H0_ACTION (force-dump gate on the pre-collection h0 shed,
        # the real first check of the day), MID_DAY deposits (fert
        # collection; the same day's sells react to them), then during the
        # day the feed and the reacting buys, and finally the EOD deposits
        # (animal products + crops + worker inventories, visible at the
        # next h0). Iteration t models the day d_prev flows landing at
        # h0(day): the force-dump check fires on the h0 shed, the sells are
        # evaluated on the post-collection shed (the agent's own documented
        # gates, self-prediction).
        for slot in DAY_SLOTS:
            if slot == "H0_ACTION":
                h0_sellable = sum(ledger.get(p, 0) for p in SELLABLE)
            elif slot == "MID_DAY":
                for s, item, qty in flow.deposits:
                    if s == "MID_DAY":
                        ledger[item] = ledger.get(item, 0) + qty
                flow.policy_sales = _policy_sales(d_prev, ledger, proj_prices,
                                                  bull, berry_plants,
                                                  policy_herd, milk_d12_price,
                                                  h0_sellable=h0_sellable)
                for k, v in flow.policy_sales.items():
                    ledger[k] = max(0, ledger.get(k, 0) - v)
            else:  # EOD
                # the real feed happens DURING the day against the
                # post-sell shed; the wheat buy then reacts to the
                # POST-feed shortage (measured behavior: the engine
                # restocks at the end of the day, not at h0).
                feed = min(feed_herd, ledger.get("WHEAT", 0))
                flow.feed_consumption = feed
                ledger["WHEAT"] = max(0, ledger.get("WHEAT", 0) - feed)

                flow.wheat_bought = _feed_buy_qty(
                    d_prev, feed_herd, ledger.get("WHEAT", 0),
                    proj_prices.get("WHEAT", 25))
                if flow.wheat_bought:
                    ledger["WHEAT"] = ledger.get("WHEAT", 0) + flow.wheat_bought
                flow.fert_bought = _fert_buy_qty(
                    d_prev, berry_plants, ledger.get("FERTILIZER", 0),
                    proj_prices.get("FERTILIZER", 100))
                # B4 fix: cash guard mirroring the engine's buy() check
                # (economy.build_orders: money - pending - cost >= floor,
                # floor=0 for the fert buy). The projection's known cash
                # is the h0 money at the build, funded intra-day by this
                # day's own sell revenue (the engine sells first, then
                # buys); the day's wheat/animal spends are the pending.
                if flow.fert_bought > 0:
                    revenue = sum(
                        flow.policy_sales.get(it, 0) * proj_prices.get(it, 0)
                        for it in flow.policy_sales)
                    animal_cost = sum(
                        ENV_ANIMALS[a]["cost"]
                        for a in _projected_buys(d_prev, herd, unplaced))
                    available = max(
                        0, state.money.value + revenue
                        - flow.wheat_bought * proj_prices.get("WHEAT", 25)
                        - animal_cost)
                    flow.fert_bought = min(
                        flow.fert_bought,
                        available // max(1, proj_prices.get("FERTILIZER", 100)))
                if flow.fert_bought:
                    ledger["FERTILIZER"] = ledger.get("FERTILIZER", 0) + flow.fert_bought
                flow.animal_bought = _animal_buy_qty(d_prev, herd, unplaced)

                # EOD deposits land at h0(day); in_transit is empty at h0
                # by construction (the env resets the inventories), so its
                # slot never carries units in practice.
                for s, item, qty in flow.deposits:
                    if s == "EOD":
                        ledger[item] = ledger.get(item, 0) + qty

        total = sum(ledger.values())
        flow.raw_occupancy = total
        if total > SHED_CAPACITY:
            flow.discarded = total - SHED_CAPACITY
            # capacity clamp: the item split of discards is order-dependent
            # and not projected; scale the ledger to an EXACT total of 100
            # (residual rounding is absorbed by the largest items).
            scale = SHED_CAPACITY / total
            new = {k: int(v * scale) for k, v in ledger.items()}
            residual = SHED_CAPACITY - sum(new.values())
            for k in sorted(new, key=lambda x: -new[x]):
                if residual <= 0:
                    break
                new[k] += 1
                residual -= 1
            ledger = new
        sellable = sum(ledger.get(p, 0) for p in SELLABLE)
        flow.occupancy = sum(ledger.values())
        flow.sellable = sellable
        flow.force_dump = sellable >= SHED_DUMP_AT
        # R3: uncertainty band - the observed arrival swing of the measured
        # items, plus full-swing for any item whose execution is NOT yet
        # measured (a scheduled burst with no execution history - e.g. the
        # first melon crop - is an uncertainty, not a certainty). The
        # force-dump gate within the band of SHED_DUMP_AT is ambiguous.
        band = 0
        if registry is not None:
            for item in set(ENV_CROPS.keys()) | {"FERTILIZER"}:
                band = max(band, registry.measured_spread(item))
        for crop, qty in scheduled.items():
            if (registry is None
                    or registry.execution_ratio(crop,
                                                measured_extra=current_meas.get(crop))
                    is None):
                band = max(band, qty)
        flow.uncertainty_band = band
        flow.threshold_ambiguous = abs(sellable - SHED_DUMP_AT) <= band
        flow.net_delta = flow.occupancy - (days[-1].occupancy if days else
                                           sum(t.value for t in state.shed.values()))
        days.append(flow)

    return Projection(
        built_day=today,
        built_hour=state.hour.value,
        horizon=horizon,
        days=days,
        peak_occupancy=max(f.raw_occupancy for f in days),
        notes=flow_notes,
    )