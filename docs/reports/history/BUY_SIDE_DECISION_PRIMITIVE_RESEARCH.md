# BUY-SIDE DECISION PRIMITIVE RESEARCH

**Status:** RESEARCH PHASE A — ARCHITECTURAL / READ-ONLY RESEARCH ONLY. No production
code changes, no Stage 3 reopening, no commits, no pushes, no file moves, no
permanent policy changes.
**Date:** 2026-08-20
**Baseline:** repo `test-kaggriculture`, HEAD `2d6c2143656be86e07200818e803c3b74f59615e`,
tag `stage-3-final` (immutable), CRIT 5.46.
**Inputs:** the accepted architectural review
(`DYNAMIC_DECISION_AND_REPOSITORY_ARCHITECTURE_REVIEW.md`), the accepted sheep
validation (`WP_SHEEP_DYNAMIC_POLICY_VALIDATION_REPORT.md`), the six replays under
`replays/LEADER DATA/` (12 seats), and the audited modules
`src/economy.py`, `src/strategy.py`, `src/planner.py`, `src/main.py`,
`src/coord/{config,state,projection,valuation,allocation}.py`.

**Evidence discipline:** every conclusion is tagged one of
`OBSERVED FACT / DERIVED CONSTRAINT / MODEL OUTPUT / STATE VARIABLE /
POLICY ASSUMPTION / HARD-CODED HEURISTIC`, plus the replay-only triad
`OBSERVED FROM REPLAY / GENERALIZED HYPOTHESIS / PRODUCTION-AVAILABLE`.
Where evidence is insufficient, that is stated explicitly.

---

## 1. Executive Summary

1. **A reusable BUY-side decision primitive is architecturally feasible in this
   codebase.** The raw ingredients already exist: a deterministic production spec
   (`coord/config.py` ENV tables), a measured price forecast (`projection.py`),
   a measured cash-productivity signal (`state.farm_cash_rate`), a measured
   placement/arrival execution record (the registry), and a generic sell-side
   value mechanism (`valuation.py` + `allocation.py`) that proves the
   value-to-opportunity-cost-to-resource-constraint-to-decision pattern works
   here. The buy side has none of these wired today.

2. **The correct design is a two-branch evaluator, not a bigger threshold.**
   The mandate formula (MV(BUY) = E[V after BUY] - E[V without BUY] - direct cost
   - opportunity costs - downstream costs) is *semantically valid for this
   environment only if* it is computed as two branches of the SAME projection
   machinery (the projection already self-predicts the current agent's gates),
   with identical mechanisms, over the same horizon. An additive score heuristic
   would be just another rail. **Recommendation: implement the evaluator as a
   two-branch simulation over the projection ledger.**

3. **The evaluator must be read-only and OFF by default, exactly like the
   sell-side layer:** a pure function of (state, registry, projection, candidate
   action) returning an ActionValuation with an explicit DO_NOTHING branch. It
   must never become an execution authority. A future `COORD_BUY=False` toggle
   (mirroring `COORD_SELL`) would gate any eventual execution, and the legacy
   MarketEngine gates remain the owner.

4. **No architectural constants.** The design must not contain MAX_SHEEP,
   BUY_UNTIL_DAY, MAX_* , or BUY_AT_PRICE_* numbers. The six-way test in Section
   14 rejects every fixed bound. The sheep rule's day 22 and the leaders' 4-8
   sheep are *evidence about what value functions produce*, never constants the
   evaluator imports. If the design ever needs one, that is a STOP condition
   (Section 15).

5. **Seed 38 is the mandatory acceptance test.** The evaluator must reproduce,
   from general information, the refusal that the sheep rule's d14 REFUSE made by
   bound: the marginal value of the day-14 sheep is negative because the capital
   it ties up re-triggers the feed gate into a labor-displacing wheat buy. This
   requires (a) a cash-path lookahead (gate re-fire), (b) a labor footprint per
   purchased unit, and (c) no special-case rule. Section 12 maps the causal chain
   to the required inputs.

6. **The recommended architectural home is a new read-only module**
   `src/coord/evaluation.py`, kept separate from `valuation.py` (which stays the
   sell-side mechanism). This preserves ownership, deterministic execution,
   replaceability, testability, and the evaluation/execution separation
   (Sections 16-17). Nothing is created in this phase.

7. **Implementation is NOT authorized by this report.** Section 20 lists the
   preconditions (protocol, two-branch projection validation, labor-model
   calibration against Seed 38, capital-term validation, parity/regression
   requirements) that must hold before any code exists.

---

## 2. Research Question

Can the agent (Sentinel) support a reusable BUY-side decision primitive that
follows the general model:

CURRENT STATE -> LEGAL CONSTRAINTS -> FORECAST -> ECONOMIC EVALUATION ->
OPPORTUNITY COST -> DOWNSTREAM CONSEQUENCES -> ACTION VALUE -> BUY / DO NOT BUY

such that arbitrary candidate actions (animal purchases, seeds, feed,
fertilizer, hires, land) can be evaluated dynamically from current state and
predicted consequences, without per-commodity constants, using sheep only as the
first validation case?

Sub-questions answered in this report:

- Q1. What information does a generic BUY candidate require (the action model)?
- Q2. What state inputs exist and which are missing?
- Q3. What forecasts exist and which are missing?
- Q4. Is the BUY-vs-DO_NOTHING marginal-value formula semantically valid here?
- Q5. What general information would let the architecture recognize the Seed 38
  second-order cascade?
- Q6. Do BUY and SELL share a common conceptual abstraction, and where are the
  ownership boundaries?
- Q7. Where should the evaluator live, and how is evaluation kept separate from
  decision and execution?

---

## 3. Current BUY Path

### 3.1 The buy-side flow as built (OBSERVED FACT, from the audit)

```
MarketEngine.build_orders (src/economy.py:438-559), executed every hour:
  1. _sell() first                     (sells fund the buys)
  2. hire up to min(12, 3+day), paced  (economy.py:467-481)
  3. BUY_LAND when day >= LAND_DAYS    (economy.py:485-486)
  4. feed wheat buy gate               (economy.py:488-509)
  5. animal buys (COW/SHEEP)           (economy.py:513-526)
  6. seed buys (STRAWBERRY/MELON/WHEAT)(economy.py:530-540)
  7. fertilizer stock buy              (economy.py:545-557)
```

Every step is a gate of the form `STATE -> FIXED BOUND -> ACTION`:

- Cash check: `money - pending - cost >= RESERVE` (RESERVE=15) or `>= 0`.
- Day bounds: land `>= 6/9/12`; animals `day <= 24`; seeds
  `STRAWBERRY 3..22, MELON <= 13, WHEAT <= 28`; fert `10..24`.
- Count bounds: `PLAN` targets (COW 6, SHEEP 12, STRAWBERRY 45, MELON 12,
  WHEAT 140); per-day caps; the `unplaced >= 10` animal gate.
- Price bounds: feed `wheat_price <= 70`; fert `<= 99`; melon/wheat sell floors.

No purchase computes an expected value, a forecast, or an opportunity cost.
The only state-conditional buy experiment is the validated sheep rule, which
replaced the SHEEP target with the bounds `day <= 22` and `unplaced <= 1/2` —
itself a set of fixed bounds (Section 14 classifies them honestly).

### 3.2 What the buy path does NOT do

- No expected production x expected price computation for the purchased unit.
- No comparison with the next best use of the cash.
- No account of the labor steps the purchase will consume (feed, care, collect,
  harvest, placement) against the planner's measured execution capacity.
- No account of the shed/pasture/field capacity the purchase consumes.
- No lookahead at how the purchase changes the state that the *other* gates will
  read tomorrow (the Seed 38 coupling).

### 3.3 Legal-constraint inventory available to any BUY evaluator

All of the following are PRODUCTION-AVAILABLE (spec or measured):

- Costs: seed costs, animal costs, land costs, the fib hire curve
  (`coord/config.py`, `economy.py`).
- Production schedules: `ENV_CROPS` / `ENV_ANIMALS` (first_yield_day, interval,
  max_yield, max_held, product, ongoing).
- Market curve: `MARKET_PARAMS` (base, I0, T, shape functions) — verbatim env.
- Capacity: shed 100; pasture positions; field plant target; worker budget.
- Deadline: day 29 season end, day 27 liquidation, market stops at 29.

---

## 4. Current SELL Path

### 4.1 The sell-side mechanism (EVIDENCE, from the audit)

The sell side is a two-stage advisory mechanism under `src/coord/`, OFF by
default (`COORD_LAYER=False`, `COORD_SELL=False`):

```
EconomicState (tagged read) -> Projection (5-day shed ledger + price forecast
  + self-prediction of the current agent's gates) -> Valuation (per-pool-unit
  marginal value) -> Allocation (market-clearing vs the shed shadow price)
  -> directives (executed only when COORD_SELL=True, capped by the owner's
  actual orders via execution_cap)
```

Key mechanism (valuation.py:10-26):

- `S_k` = price today (exit value of an in-shed unit).
- `T_k` = projected price at terminal day x (1 - discard_risk_k) - cash_cost_k.
- `value_k = max(S_k, T_k, 0)`; the sell day emerges from the two-point
  comparison; never a constant, never per-item.
- `g_k = value_k - S_k` = forgone gain = the cost of freeing a shed slot.
- Allocation ranks exit candidates by g ascending and clears until the projected
  occupancy is within capacity; the shadow price is the marginal value of the
  freed slot (LP dual). It reads only physical capacity and projected occupancy,
  and replaces no threshold when it executes.

### 4.2 What the sell path demonstrates for the buy path

1. A uniform, mechanism-based value computation over state + forecast is
   implementable and testable in this codebase (8/8 parity suites green).
2. Resource scarcity can be priced by a shadow price derived from the projection,
   not from a fixed bound.
3. Execution can be separated from evaluation and gated by a toggle with
   reconciliation against the owner — the exact pattern a future COORD_BUY needs.
4. The sell mechanism is the reference semantics for the buy evaluator's value
   terms (S/T two-point, risk, cash cost), but it operates on units already in
   the shed. The buy evaluator must operate on units that do not exist yet —
   that is the genuinely new part (production-schedule evaluation and the labor/
   capital/downstream terms).

### 4.3 Buy/sell asymmetry (accepted from the architectural review)

| Dimension | SELL | BUY |
|-----------|------|-----|
| Value computation | `value_k = max(S_k, T_k, 0)` per unit | none |
| Forecast used | price drift + arrivals + self-predicted gates | none |
| Opportunity cost | forgone gain g vs shed shadow price | none |
| Resource constraint | shed capacity (shadow price) | none |
| Downstream effects | occupancy curve | none |
| Execution boundary | COORD_SELL toggle + execution_cap | none |

---

## 5. Generic Action Model

### 5.1 The action space (OBSERVED FACT: the legal market/field actions)

The environment's action set is small and enumerable. Every buy-side candidate
maps to a spec-able production consequence:

| Action | Immediate cost | Production consequence (spec) | Resource footprint |
|--------|----------------|-------------------------------|--------------------|
| BUY_ANIMAL(animal) | cost | shed +1 animal -> PLACE (labor) -> events every interval days, units 1+care capped at max_held -> product | cash, shed slot, pasture/coop tile, feed (1 wheat/day), labor (feed/care/collect/harvest/place) |
| BUY_SEED(crop) | seed cost | seed inventory +q -> PLANT (labor + tile) -> yield events per ENV_CROPS | cash, seeds, field tile, labor (plant/water/harvest/fert) |
| BUY_PRODUCT(WHEAT) | q x price | feed stock +q (consumed by placed herd) | cash, shed slot (transient), feed supply |
| BUY_PRODUCT(FERTILIZER) | q x price | fert stock -> FERTILIZE applications (+2 units per covered event) | cash, shed slot, labor (application, prio 5) |
| HIRE | fib(hired) | worker capacity +1 for the rest of the day (hands reset daily) | cash, labor capacity today |
| BUY_LAND | land cost | +1 quadrant of tiles | cash, tiles |
| SELL(item, qty) | none | cash now, price now (sell side) | shed slot freed |
| DO_NOTHING | 0 | baseline state evolution | none |

### 5.2 The minimal candidate descriptor (derived design requirement)

A generic evaluator needs, per candidate, exactly the following descriptor —
and nothing that is per-commodity. This is the research result for Q1.

```
ActionCandidate:
  kind            (ANIMAL / SEED / FEED / FERT / HIRE / LAND / SELL / NONE)
  direct_cost     immediate cash outlay (from spec prices)
  production      list of (landing_day, product, expected_units) — from the
                  ENV production schedule, placement/planting feasibility
                  (measured rates), and the measured care/watering behavior
  sale_schedule   how the produced units convert to cash — reuse the S/T
                  two-point valuation per landing cohort (sell-side semantics)
  cash_footprint  net cash effect per day over the horizon (cost now,
                  revenue at sale days) — feeds the capital term and the
                  gate-refire lookahead
  labor_footprint per-day worker-steps by operation class (feed 0, care 1,
                  collect 1, harvest 2, water 2, plant 2, place 2, fertilize 5,
                  pickup/travel movement) — from the planner priorities
  capacity_footprint shed slots per day, pasture/coop tiles, field tiles,
                  seed inventory deltas
  risk_signals    price confidence at the sale days, discard risk on the
                  shelf, placement risk (value pushed past the season end),
                  crash exposure (sell-day correlation with gluts)
```

### 5.3 Design requirement derived from the model

The evaluator must be expressed over this descriptor PLUS the measured
forecasts; it must contain no per-commodity numbers. Any constant that survives
in the descriptor (e.g. a placement-rate floor, a fixed labor budget, a fixed
horizon) must be a measured quantity or a derived constraint, classified per
Section 14. The sheep rule is the reference benchmark: the evaluator must
reproduce its refusals (day 14, seed 38) from value, not from its bounds.

---

## 6. Required State Inputs

### 6.1 Available today (all PRODUCTION-AVAILABLE, measured or spec)

| Input | Source | Class |
|-------|--------|-------|
| day / hour / step | obs | OBSERVED FACT (measured) |
| money | obs.farms[player].money | OBSERVED FACT (measured) |
| shed stock (products + unplaced animals) | obs.private.shed | OBSERVED FACT (measured) |
| seed inventory | obs.private.seeds | OBSERVED FACT (measured) |
| worker inventories (in-transit) | obs.private.inventories | OBSERVED FACT (measured) |
| tiles (plants, animals, weeds, pens, field state) | obs.farms[player].tiles | OBSERVED FACT (measured) |
| market prices + inventory | obs.market | OBSERVED FACT (measured) |
| town shops (unlocked) | obs.town | OBSERVED FACT (measured) |
| unlocked quadrants | obs | OBSERVED FACT (measured) |
| price history | registry.price_history | MODEL OUTPUT (measured series) |
| h0 money series | registry.h0_money | MODEL OUTPUT (measured series) |
| arrivals / scheduled arrivals | registry | MODEL OUTPUT (measured execution) |
| planting rate | registry.planting_rate | MODEL OUTPUT (measured rate) |
| placement rate | registry-implied backlog history | MODEL OUTPUT (measured; ~1/day d12-24) |
| farm cash rate | state.farm_cash_rate | MODEL OUTPUT (measured) |
| env tables (costs, schedules, market curve, capacity) | coord/config, economy | OBSERVED FACT (spec/config) |

### 6.2 Missing inputs the evaluator must add (research result for Q2)

1. **A per-day labor availability model.** The planner consumes ~1 step per
   worker-hour; the measured execution ratios (arrivals vs scheduled) are the
   aggregate evidence of shortfall, but no per-operation-class budget exists.
   The evaluator needs the marginal cost of adding N jobs of priority class p:
   derived from the planner's priority structure (feed 0 < care 1 < harvest/
   water/plant/place 2 < dig 3 < fertilize 5) and the measured execution
   fraction per operation. **Derived (from planner priorities + measured
   execution), not a constant.**
2. **Placement feasibility forecast.** For an animal buy, the probability/expected
   day the animal lands in a pen: derived from the measured placement rate, the
   pen-pipeline geometry (pens = ordered + PASTURE_BUFFER), and the job queue
   depth at priority 2. Without it, the production schedule's first event day is
   wrong.
3. **Cash-path lookahead over the horizon.** The projection self-predicts
   today's gates but not the branch-specific cash available for tomorrow's
   gates. The evaluator must simulate the cash ledger per branch (see Section
   11) so the feed/seed/fert gates can re-fire differently under BUY vs
   DO_NOTHING. This is the Seed 38 requirement.
4. **A per-action risk model.** Price confidence exists per item; the evaluator
   needs it per sale day, plus a crash-exposure term (sell-day correlation),
   which is derivable from the measured price series variance, not a constant.

Everything else on the mandate's candidate list (current state, candidate
action, immediate cost, expected production, expected revenue, expected future
value, resource consumption, capital/labor/capacity opportunity cost, time-to-
value, downstream state transitions, risk) is representable from Section 5.2 +
the tables above. The minimum sufficient model is: descriptor + measured
forecasts + labor/cash lookahead — no more.

---

## 7. Forecast Requirements

### 7.1 Existing forecasts (EVIDENCE, reuse)

- **Price:** OLS trend over 5 measured days, momentum over 3 (momentum wins on
  sign disagreement), confidence = depth x SNR, fitted-level anchor,
  distance-decayed drift, plus the env market-curve marginal response to the
  k-th unit (projection.py:149-215, valuation.py:215-228). Validated and tested.
- **Arrivals/production:** tile schedules x measured execution ratio with
  carry-forward backlog (projection.py:510-534); fert collection extrapolation
  (projection.py:229-246); animal production events incl. buys within the
  horizon (projection.py:544-560).
- **Self-prediction of the current agent's gates:** the feed, fert, animal,
  and sell gates are re-evaluated on the projected ledger (projection.py:249-378)
  — this is the machine the evaluator's two-branch simulation extends.

### 7.2 Missing forecasts (research result for Q3)

1. **Placement/planting feasibility forecast** — the day a bought animal is
   placed (first production event) and a bought seed is planted (yield events).
   Today the projection assumes herd-completion buys land in the EOD ledger and
   produces from a fixed formula; it does not model the placement backlog. This
   is the single largest forecast gap for BUY_ANIMAL and BUY_SEED.
2. **Labor availability forecast** — whether the additional jobs execute at all
   (execution ratio is measured for harvests; it is not measured for
   feed/care/collect/place, which are assumed to complete). A bounded uncertainty
   band is required (the sell projection already carries an uncertainty band;
   the buy projection needs the same).
3. **Cash-path forecast** — the branch-specific money curve, needed for both the
   capital term and the gate-refire lookahead (Section 11).

### 7.3 Classification of every forecast

| Forecast | Class |
|----------|-------|
| Price drift + confidence | MODEL OUTPUT (measured series + mechanism) |
| Arrival execution ratio | MODEL OUTPUT (measured) |
| Placement rate | MODEL OUTPUT (measured; to be formalized) |
| Labor execution per op class | MODEL OUTPUT (to be measured) |
| Cash curve | MODEL OUTPUT (to be derived from ledger + gates) |
| Season end / liquidation / market stop | DERIVED CONSTRAINT (env) |
| 5-day projection horizon | POLICY ASSUMPTION (documented engineering choice) |

No forecast in the design may be a fixed per-commodity constant.

---

## 8. Economic Evaluation Requirements

### 8.1 The value computation the evaluator must produce (research result for Q4-adjacent)

For each landing cohort produced by the candidate, reuse the sell-side value
semantics (so BUY and SELL speak one language):

- Expected units per event = spec units x measured care/watering/fertilize
  execution (e.g. sheep event units = 1 + care bonus, capped at max_held 6).
- Expected price at each candidate sale day = forecast price (drift + confidence)
  + env-curve marginal response.
- Per-cohort executable value = max(S, T, 0) where S is the price on the day the
  cohort is sellable and T is the hold value to the terminal day
  max(LIQUIDATE_DAY, cohort_available) — exactly the valuation two-point form.
- Sell-day choice emerges per cohort; it is never a constant.

Summing cohorts gives the candidate's gross expected value. The net value is:

```
NetValue(BUY) = sum over cohorts of executable value
              - direct_cost
              - capital_opportunity_cost      (Section 9)
              - labor_opportunity_cost        (Section 9)
              - capacity_opportunity_cost     (Section 9)
              - downstream_gate_effects       (Section 10)
```

### 8.2 What must remain outside the evaluator

- The decision of whether to buy (that is the policy stage, Section 16).
- Execution of the buy (that is the engine/planner, unchanged).
- Any per-commodity constant, day, or price bound.
- The legacy gates are inputs to the DO_NOTHING branch only (self-prediction),
  never decision inputs for the BUY branch.

### 8.3 The one-value requirement

The evaluator must reduce every candidate to a single scalar (expected net
value under the current forecast) plus its uncertainty band. This is what makes
arbitrary actions comparable — the property the sheep rule lacks (it returns
BUY/REFUSE from bounds, not from a value). The comparison BUY vs DO_NOTHING
(Section 11) is then a comparison of two scalars computed by identical
machinery.

---

## 9. Opportunity Cost Model

### 9.1 Capital opportunity cost (design requirement, grounded in evidence)

- Term: `capital_cost = direct_cost x r x time_to_value`
  where `r` = measured farm cash rate (mean daily h0-money growth / money level,
  `state.farm_cash_rate`, active when money is growing) and `time_to_value` =
  days until the cohort's revenue is realized (from the sale_schedule).
- The sell side already uses exactly this term in the budget-constrained regime
  (valuation.py:63-68, 307-312). The buy side must apply it unconditionally for
  the *cash the purchase spends*, because a buy locks cash out of every other
  gate for `time_to_value` days.
- **Seed 38 relevance:** at d14 the sheep's cost is 500 and its first revenue is
  at placement + 6 days (~d20+, likely after season-end risk); meanwhile the
  same 500 kept the feed gate shut. The capital term is the difference between
  the two branches (Section 12).

### 9.2 Labor opportunity cost

- Term: for each operation class the candidate adds (feed 0, care 1, collect 1,
  harvest 2, water 2, plant 2, place 2, fertilize 5), cost the displaced worker-
  steps at the measured marginal execution fraction of the class. A step spent on
  a new animal's feed/place is a step not spent on the field's water/plant/
  harvest — the exact Seed 38 transmission.
- Implementation form: extend the registry's execution-ratio concept from
  harvests to operation classes (measured), so the cost is a measured quantity,
  not a constant. Where the measurement does not exist yet, the model must say
  so and use a bounded uncertainty band, not a guess.
- **Seed 38 relevance:** the d14 wheat buy's harm was realized as PICKUP+6 /
  WATER+10 on d14 — labor displacement. The evaluator must score that cost
  against the DO_NOTHING branch, which keeps the workers on the field.

### 9.3 Capacity opportunity cost

- **Shed slot:** read the sell-side allocation's shadow price when the shed is
  scarce (`allocation.shadow_price`), or the raw-occupancy overflow from the
  projection when it is not. Shared with SELL — one source of truth.
- **Pasture/coop tile:** the pen-pipeline geometry (pens = ordered + buffer 2)
  bounds animal capacity; a purchase beyond the pipeline has a tile cost.
- **Field tile / plant target:** seed purchases consume the plant budget
  (target 75 / 30) and field rows; cost the marginal tile at the measured
  planting rate.
- **Seed 38 relevance:** the wheat buy consumed no shed slot of consequence; its
  cost was labor + cash, not capacity. The model must not assume capacity is
  always the binding constraint.

### 9.4 Classification

| Term | Class |
|------|-------|
| Capital term r, time_to_value | MODEL OUTPUT (measured cash rate) + DERIVED (schedule) |
| Labor displacement | MODEL OUTPUT (to be measured per op class) |
| Shed shadow price | MODEL OUTPUT (existing mechanism) |
| Pasture/field capacity | DERIVED CONSTRAINT (env geometry) + MODEL OUTPUT (measured rates) |
| Any fixed discount rate / fixed labor budget | HARD-CODED HEURISTIC — forbidden if it becomes a decision bound |

---

## 10. Downstream Effect Model

### 10.1 The required lookahead (research result for Q5)

A purchase changes the state that every other gate reads. The minimal sufficient
model is a one-horizon lookahead over the self-prediction machinery:

```
For each branch B in {BUY, DO_NOTHING}:
  run the projection ledger over HORIZON_DAYS with the branch's initial state
    (cash, shed, seeds, backlog, labor queue)
  re-evaluate the agent's own gates on each projected day (feed, seed, fert,
    animal, sell) - the projection already does this for one branch
  record the branch-specific: cash curve, shed curve, labor-job deltas,
    gate decisions (which purchases/sells fire and when)
Downstream effect of BUY = (BUY branch outcomes) - (DO_NOTHING branch outcomes)
```

This is a *state-transition simulation*, not a heuristic. The projection's
self-prediction functions (`_feed_buy_qty`, `_fert_buy_qty`, `_animal_buy_qty`,
`_policy_sales`) are the reusable core; the evaluator parameterizes them by the
branch's state.

### 10.2 What the lookahead must capture (Seed 38 chain)

1. Cash availability after the action -> tomorrow's feed/seed/fert gates.
2. Feed demand after the action -> feed purchases -> shed/cash.
3. Labor job additions (feed/place/collect/harvest for a new animal; plant/
   water for a new seed) -> measured execution pressure on the field.
4. Sell-day shifts (the animal's product cohorts) -> market inventory ->
   price effects via the env curve.
5. Second-order loops: a gate that fires in the BUY branch can itself displace
   labor or cash, which changes the next day's gates. The lookahead must run at
   least the full horizon so the loop is visible (Section 12).

### 10.3 Explicitly NOT required

- A full search over all future action sequences (too expensive, not needed to
  catch the coupling class of Seed 38).
- Modeling the opponent (replays are offline; the lookahead is about our own
  state transitions).
- Per-commodity downstream rules.

---

## 11. BUY vs DO_NOTHING

### 11.1 The formula under test

```
MV(BUY) = E[V | BUY] - E[V | DO_NOTHING] - direct_cost
          - capital_opportunity_cost - labor_opportunity_cost
          - downstream_effects
```

where E[V | branch] = the branch's projected terminal cash (the reward proxy),
computed by the same projection machinery for both branches over the same
horizon.

### 11.2 Semantic-validity analysis (the central design question, Q4)

The formula is valid here **if and only if**:

1. **Same mechanism, same horizon.** Both branches are simulated by the same
   ledger code with the same forecasts; the only input difference is the
   candidate's state delta. This is what makes the difference meaningful.
2. **DO_NOTHING is a real branch, not a snapshot.** It must run the agent's own
   gates on the no-action state, so it can re-fire the feed gate, buy seeds, etc.
   A static snapshot would miss the gate-refire coupling (Seed 38).
3. **No double counting.** The direct cost appears once; the capital term uses
   the *cash actually locked*; the labor term uses *steps actually displaced*
   (net of the DO_NOTHING branch's own labor use); the shed term uses the
   *shadow price difference*, not a flat rate.
4. **The baseline is the current agent, not an ideal.** E[V|DO_NOTHING] includes
   the legacy gates' future actions as self-prediction. The evaluator compares
   against what the agent would actually do, which is the honest counterfactual.
5. **Uncertainty is carried.** MV is a distribution; the decision uses the
   expected value plus the band, with an explicit risk policy (Section 16),
   never a hidden fixed margin.

Under these five conditions the formula is semantically valid and is the exact
generalization of the sheep experiment: the sheep rule's refusals are the
MV-negative cases the evaluator must reproduce. Without condition 2 and 3 it
degrades into an additive heuristic — the failure mode the mandate forbids.

### 11.3 When BUY is chosen

- BUY if E[MV] is positive beyond the uncertainty band under the agreed risk
  policy; else DO_NOTHING. There is no fixed margin; the band is measured.

---

## 12. Seed 38 Analysis

### 12.1 The verified causal chain (accepted evidence, WP report)

```
d14 h2  dyn refuses the sheep buy (unplaced=1 -> REFUSE); cap-12 buys
        -> dyn money 778 vs 278 (freed $500)
d14 h4  dyn's freed cash crosses the feed-cash gate -> +3 WHEAT bought
        -> PICKUP +6 / WATER +10 on d14 (labor ledger shift)
then    melon/berry cash timing shifts day by day:
        melon d24 14 vs 9 ; strawberry d28 11 vs 9 ; strawberry d29 17 vs 14
end     final ledger nearly identical (wool 89=89, milk 153=153; revenue +400;
        spend -2,209, mostly the sheep line; hires 305 vs 306)
        -> -9,201 final money
cap6 seed 38 = dyn seed 38 = 55,657 exactly (the cascade is a property of the
purchase-policy change, shared by both arms)
```

### 12.2 Mapping the chain to the required general information (research result)

| Chain step | General information the evaluator must have | Exists today? |
|------------|---------------------------------------------|---------------|
| Refused sheep -> freed cash | The capital term: cost 500 locked for ~6+ days vs the farm's cash rate; the same 500 left in the account is the DO_NOTHING cash | Capital term (design, Section 9.1); cash curve (missing) |
| Freed cash -> feed gate fires | Cash-path lookahead: the feed gate re-runs on the no-sheep cash and buys wheat | Missing (Section 7.2/10.1) |
| Wheat buy -> labor shift (PICKUP+6, WATER+10) | Labor footprint of the wheat's feed/transport + the displaced water/plant steps at the measured op-class execution | Missing (Section 9.2) |
| Labor shift -> crop timing -> -9,201 | The downstream lookahead carrying the labor delta through the horizon into the melon/berry cash timing | Missing (Section 10.1) |

The evaluator does not need to solve Seed 38 with a rule; it needs the three
missing signals (cash curve, labor footprint, downstream lookahead) so the
MV comparison *produces* the refusal. The sheep rule produced the same refusal
with a bound; the evaluator must produce it with value. That is the acceptance
test.

### 12.3 What this teaches the architecture (architectural conclusion)

1. Purchases are coupled through cash, labor, and shed — three shared resources.
   A decision engine that prices only one of them will mis-order actions.
2. The coupling is visible inside the *self-prediction* machinery; extending it
   to two branches is the cheapest correct way to see it.
3. The second-order loop (gate -> purchase -> labor -> next gate) requires a
   horizon-long simulation, not a one-step check.
4. A per-commodity fix (e.g. cap wheat buys on d14) would be a rail; the general
   fix is the value comparison over the coupled resources.

---

## 13. Replay Evidence

### 13.1 The evidence set (OBSERVED FROM REPLAY; profiles in the accepted review)

Six replays, twelve seats. Uniform structure: wheat sell from d0, fertilizer from
d1-2, wool from d6, milk from d8 (Arman: d13, both games), melon from d10
(tetsuya: d14), strawberry from d13-16; hires 255-307; land 2 (NE+SW) for every
seat.

Animal purchases (sheep totals 2-8, mean ~4.9; cows 6-12, mean ~8.9): Kawashigi
4-8 sheep across his four games, Kostiantyn 4, Thomas 4, Arman 4 (twice),
Crop Dusta 6, Ryo 8 (twice), tetsuya 2-3. Wool sold 65-208, milk 149-303,
strawberry 165-300, wheat 272-1,225, fertilizer 136-2,523 (Kawashigi's
signature line; every other seat 136-249). 2KAWASHIGI is a crash game (both
seats 41-43k) even for a top player — strawberry/milk collapse, consistent with
our own crash analysis. Crop Dusta won the animal-heavy game (9 cows, 6 sheep,
1 goose, 248 feed). Arman's d13-milk profile lost both his games.

### 13.2 Generalized hypotheses (GENERALIZED HYPOTHESIS — not production facts)

- H1 — The competitive sheep norm is ~4-8 bought (not the cap-12 plan); our
  validated 6-8 range sits inside it. Two independent streams (controlled
  validation + observation) converge.
- H2 — Placement capacity, not purchase appetite, is the binding animal
  constraint: purchases spread to d18-20 (Ryo, Crop Dusta) while totals stay
  low.
- H3 — The fertilizer engine is a large revenue channel for Kawashigi-class play
  but is map-luck sensitive (collection-rate gap unexplained; economy.py Phase
  12 note: not replicated blind).
- H4 — Early milk selling (d8) is the norm; late milk selling (Arman d13) is a
  losing deviation (n=2).
- H5 — Late sheep purchases (momentum) appear in winning games.

### 13.3 Design relevance (how the evidence informs the primitive)

- H1/H2 support the evaluator's *inputs*: a sheep's marginal value should fall
  as placement backlog grows and cash tightens — the shape that produces 4-8
  buys without any MAX_SHEEP constant. The evaluator must reproduce the observed
  band as an output, never as an input.
- H3/H4 are about sell-side timing and map luck; they argue for the crash/risk
  term in the evaluator (Section 8.1) and for keeping sell timing mechanism-
  driven (the two-point valuation already does this).
- The crash game (2KAWASHIGI) is the risk term's calibration evidence: the value
  of any purchase whose revenue lands near a glut window must carry the measured
  price variance.

### 13.4 Prohibited use (mandate Section 7)

None of the twelve seats' schedules, counts, sell-hours, or choices may be
encoded as rules or used at runtime. All of the above are offline research
inputs to the design only.

---

## 14. Six-Way Classification

Every number the evaluator might need, classified per the mandate. The rule:
**if a required parameter cannot be classified as 1-5, it is a forbidden
hard-coded heuristic (6) and the design must be reworked.**

| Parameter (design requirement) | Class | Notes |
|--------------------------------|-------|-------|
| Animal costs (COW 400, SHEEP 500, GOOSE 300), seed costs, land costs, fib hire curve | 1. OBSERVED FACT | Env spec, verbatim. |
| Production schedules (first_yield_day, interval, max_yield, max_held, product, ongoing) | 1. OBSERVED FACT | Env spec. |
| Market curve (base, I0, T, shape) | 1. OBSERVED FACT | Env spec. |
| Shed capacity 100; pasture/coop positions; season end 29; market stop | 1. OBSERVED FACT | Env spec/geometry. |
| Sheep event-count N(p) = floor((23-p)/3)+1; N(23)=1, N(24)=0; the last feasible placement boundary | 2. DERIVED CONSTRAINT | From the spec schedule. |
| Placement rate (~1/day d12-24), planting rate, execution ratios, farm cash rate | 3. MODEL OUTPUT | Measured quantities; state-dependent, never constants. |
| Price drift + confidence per item | 3. MODEL OUTPUT | Existing mechanism. |
| Shadow price of the shed slot | 3. MODEL OUTPUT | Existing allocation mechanism. |
| unplaced/sheep backlog; money; shed; seeds; day | 4. STATE VARIABLE | Measured inputs. |
| 5-day projection horizon; LIQUIDATE_DAY 27; SHED_BUDGET 75; confidence labels 0.3/0.6; risk policy (utility curvature) | 5. POLICY ASSUMPTION | Documented engineering choices / operating assumptions; SHED_BUDGET is a trigger, never a decision rule. |
| MAX_SHEEP; BUY_UNTIL_DAY; per-day caps; feed price 70; fert price 99; RESERVE 15; sell floors; the sheep rule's bounds (day 22, unplaced 1/2, 3-day window) | 6. HARD-CODED HEURISTIC | Legacy rails (Section 15) or forbidden in the new design. The sheep rule's bounds are classified 6 (legacy experiment), NOT promoted to derived facts. |

### 14.1 The honest statement the mandate requires

- The sheep rule's `day <= 22` boundary value is a POLICY ASSUMPTION chosen one
  day inside the DERIVED CONSTRAINT boundary (N(23)=1). It is not itself a
  derived fact.
- The `unplaced <= 1 / <= 2` ceilings and the 3-day momentum window are POLICY
  ASSUMPTIONS validated by the 40-seed harness, not derived constraints.
- The evaluator must therefore be able to produce these behaviors from
  classified inputs 1-4 only; if it cannot, the design is incomplete.

---

## 15. Hard-Coded Rail Risks

### 15.1 The rail-import risk

The evaluator reads the legacy gates ONLY as self-prediction of the DO_NOTHING
branch (what the current agent would do). The BUY decision itself must come from
MV. The concrete failure modes to guard against:

1. **Gate-as-input:** if the BUY branch is allowed only when the legacy gate
   would also allow (e.g. only when day <= 24), the evaluator is a rail in
   disguise.
2. **Constant-in-the-descriptor:** if any MAX, UNTIL_DAY, PRICE_AT, or fixed
   cap survives in the ActionCandidate descriptor, the design fails the six-way
   test.
3. **Margin-as-threshold:** if MV is compared against a fixed epsilon instead of
   the measured uncertainty band, the epsilon is a hidden rail.
4. **Per-commodity value shapes:** if the value function differs per item (sheep
   needs a placement term, wheat does not) without a *measured* reason, it is a
   rail. The mechanism must be uniform; only the spec tables vary.

### 15.2 The STOP condition

Per the mandate: if the design requires a hard-coded heuristic (class 6) as a
decision input, STOP and rework — do not ship the primitive. This report finds
the design in Sections 5-12 does not require one; every input is classified 1-5.
The sheep rule and the production rails (economy.py R1-R19 in the review) are
evidence and baseline, not design inputs.

---

## 16. Ownership Boundaries

### 16.1 The three responsibilities (mandate Section 9)

| Responsibility | Question | Where it lives (proposed) |
|----------------|----------|---------------------------|
| **Evaluator** | What is the estimated value of this action? | New read-only module `src/coord/evaluation.py` (Section 17), OFF by default. |
| **Decision/Policy** | Which legal action should be selected? | A future policy stage (advisory first), gated by a `COORD_BUY=False` toggle; the legacy MarketEngine gates remain the owner in Stage 3. |
| **Execution** | Execute the selected action. | Unchanged: `main.py` wiring + `MarketEngine` + `FarmPlanner`. |

### 16.2 Buy/sell shared vs specific concepts

**Shared concepts (one source of truth, reused by both):**
- The value semantics: `max(S, T, 0)` two-point valuation.
- The price forecast (drift + confidence + env-curve marginal response).
- The projection ledger (self-predicted gates, occupancy, cash).
- The measured cash rate (capital term).
- The shed shadow price (capacity term).

**Buy-specific concepts:**
- Production-schedule evaluation for units that do not exist yet.
- Placement/planting feasibility forecast (the backlog).
- Labor-footprint costing per operation class.
- Cash-path lookahead and gate-refire simulation.
- The DO_NOTHING counterfactual branch.

**Sell-specific concepts:**
- In-shed pool ranking by forgone gain g.
- Exit reconciliation (`execution_cap`) and the conflict ledger.
- The discount/overflow risk on held units.

**Concepts that must remain OUTSIDE valuation.py:**
- Buy evaluation (it is a different value problem: pre-existence vs in-shed).
- Execution of any directive (that is main.py + the engine).
- Opponent/replay information (offline only).
- The legacy gates as decision inputs (self-prediction only).

### 16.3 The invariant

The evaluator may observe everything; it may recommend anything; it executes
nothing. Execution authority stays with the current owner until a future
authorized stage transfers it deliberately (the ADD -> PROVE -> SUPPRESS ->
REMOVE path documented in allocation.py).

---

## 17. Proposed Architectural Location

### 17.1 Recommendation

A new read-only module `src/coord/evaluation.py` (a sibling of `valuation.py`),
plus the shared inputs it already reads (state, registry, projection,
allocation.shadow_price). No new package, no new toggle in this phase — the
module is not created until authorized.

### 17.2 Why this location (mandate Section 8 criteria)

- **Responsibility ownership:** evaluation is a distinct concern from the
  sell-side valuation and from the policy/execution stages; a dedicated module
  keeps the audit surface clean and keeps `valuation.py` semantics frozen.
- **Deterministic execution:** a pure function of (state, registry, projection,
  candidate) — no side effects, no hidden state, trivially replayable.
- **Replaceability:** the module boundary lets the design evolve (e.g. swap the
  labor model) without touching the sell side or the engine.
- **Testability:** synthetic-state unit tests mirror `tests/test_valuation_logic.py`
  and `tests/test_coord_projection.py`.
- **Explainability:** every input carries the state.py source tag
  (measured/derived/config) and every output carries a reason trace, like the
  valuation/allocation trace fields.
- **Separation of evaluation and execution:** the module never emits orders; a
  future `COORD_BUY` toggle in `main.py` (mirroring `COORD_SELL`) would be the
  only execution seam, and it is not proposed now.

### 17.3 Module contract (design only)

```
evaluation.py (not created in this phase):
  evaluate_action(state, registry, projection, candidate: ActionCandidate)
      -> ActionValuation {
           branch_buy:     projected terminal cash under BUY
           branch_nothing: projected terminal cash under DO_NOTHING
           direct_cost, capital_cost, labor_cost, capacity_cost,
           downstream_effects, risk_band
           net_value = branch_buy - branch_nothing - costs - downstream
           recommend: BUY / DO_NOTHING / AMBIGUOUS   (AMBIGUOUS when the
                        uncertainty band covers zero)
           reason: trace
         }
  Compare candidates only by net_value (rank the legal action set).
```

---

## 18. Design Alternatives

| Alternative | Verdict | Rationale |
|-------------|---------|-----------|
| A. Extend `valuation.py` with buy methods | Rejected | Blurs the sell mechanism's contract; larger blast radius on the valuation parity tests; mixes pre-existence and in-shed value semantics. |
| B. New read-only `coord/evaluation.py` (two-branch projection) | **Recommended** | Clean boundary; reuses all existing machinery; satisfies all six location criteria (Section 17.2). |
| C. New decision layer (`coord/decision.py`) that selects actions | Deferred | That is the policy authority, a later stage; it must consume the evaluator's outputs, not replace it. |
| D. Inline evaluation in `economy.py` | Rejected | Merges evaluation into the owner; destroys the advisory/authority separation and the parity guard. |
| E. Use the shed shadow price alone as the buy gate | Rejected | Shed scarcity is one of several constraints (capital, labor, tiles); a one-resource gate reproduces the Seed 38 blind spot. |
| F. A learned/RL value function | Rejected for this phase | 1.6 vCPU / 6.5 GiB envelope; no training infrastructure; determinism and explainability required. |

---

## 19. Recommended Primitive

The primitive this phase recommends (design only, not built):

```
A pure evaluator over (state, registry, projection, candidate) that:
  1. builds the candidate's production/sale/labor/cash descriptor from spec +
     measured rates (Sections 5-6),
  2. projects two branches with the SAME ledger machinery: with and without
     the candidate (Section 11),
  3. computes net value = E[V|BUY] - E[V|DO_NOTHING] - direct - capital -
     labor - capacity - downstream, with a measured uncertainty band,
  4. returns a scalar net value + band + trace; BUY if the band is strictly
     positive under the agreed risk policy, else DO_NOTHING or AMBIGUOUS,
  5. contains NO per-commodity constant (six-way test passes, Section 14),
  6. is OFF by default and never an execution authority (Section 16).

First validation case: BUY_ANIMAL(SHEEP), benchmarked against the validated
one_recent rule on the existing 40-seed + pass-opponent harness, plus the
Seed 38 probe (Section 12). Success criterion: the evaluator reproduces the
rule's refusals from value (including d14 / seed 38) without importing its
bounds, and the resulting distribution is within the rule's validated envelope
(mean >= +2,760 combined, no worse tail than seed 38).
```

---

## 20. Implementation Preconditions

Implementation of the primitive is NOT authorized by this report. It must wait
for review of this report and explicit authorization. Before any code exists,
the following must be true (mandate Section 11):

### 20.1 What must be true before implementation

1. This research report has been reviewed and the design (Sections 5-12, 17-19)
   approved as the direction.
2. A controlled validation protocol is agreed: the existing 40-seed + pass-
   opponent harness is the benchmark, plus the Seed 38 probe; acceptance is the
   Section 19 success criterion (within the validated envelope).
3. The two-branch projection is proven correct in isolation: synthetic-state
   unit tests for both branches (mirroring the projection/valuation test
   suites), showing the branch delta is exactly the candidate's state delta.
4. The labor-footprint model is calibrated against measured execution and
   demonstrated to reproduce the Seed 38 PICKUP+6 / WATER+10 shift qualitatively
   on the d14 case before it is trusted for any other action class.
5. The capital term's application to buys is validated against the d14 wheat
   case (it must change the MV sign in the direction the sheep rule's bound
   already encodes).

### 20.2 What remains uncertain (stated honestly)

- Whether a uniform descriptor/evaluator achieves comparable quality for every
  action class (sheep is the only test case; seeds/feed/fert/hire/land are
  unproven).
- The fidelity of the per-operation-class labor execution measurement (harvest
  ratios exist; feed/care/collect/place ratios do not yet).
- The runtime cost of the two-branch simulation under the 1.6 vCPU / 6.5 GiB
  envelope (must be measured before any enablement).
- The risk-policy choice (how the uncertainty band maps to BUY/DO_NOTHING/
  AMBIGUOUS) is a POLICY ASSUMPTION that needs an explicit decision, not a
  hidden margin.

### 20.3 What experiments are required

- E1: two-branch projection unit tests (correctness of the branch delta).
- E2: sheep-first evaluator vs the validated one_recent rule (40 seeds + pass
  opponents + seed 38 probe).
- E3: feed/wheat evaluator against the Seed 38 d14 case (must reproduce the
  refusal from value).
- E4: seed/fert/animal sequential probes (one action class per experiment,
  each gated by the same protocol).
- E5: real-ladder competitive validation only after a production change is
  authorized (per the decision sequence).

### 20.4 What interfaces must be stable

- `EconomicState`, `Projection`, and the registry's measured series (price,
  h0 money, arrivals, planting/placement rates).
- `MarketEngine.build_orders` and the self-prediction functions it drives
  (`_feed_buy_qty`, `_fert_buy_qty`, `_animal_buy_qty`, `_policy_sales`).
- The sell-side semantics: `valuation.UnitValuation` (S/T/g meanings) and
  `allocation.shadow_price` (readable by the evaluator, never modified).

### 20.5 What invariants must remain untouched

- HEAD `2d6c2143656be86e07200818e803c3b74f59615e` and tag `stage-3-final`.
- The parity suite (8/8) and the parity guard toggles (`COORD_LAYER=False`,
  `COORD_SELL=False`; a future `COORD_BUY` must default False).
- The legacy MarketEngine gates remain the owner until a later authorized
  transfer stage.
- No production file is modified by this phase or by the initial evaluator
  (the evaluator is additive and OFF by default).

### 20.6 What regression tests are required

- The full existing suite (allocation, navigation, market, coord_state,
  coord_projection, strategy, planner, valuation) stays green at every step.
- New: two-branch projection tests (E1), evaluator unit tests on synthetic
  states, and the harness comparisons (E2-E4) run in the temp research
  environment only — never as a production behavior change.

---

## Appendix A — Git / filesystem state at report end

- HEAD: `2d6c2143656be86e07200818e803c3b74f59615e`
- Tag: `stage-3-final` present and untouched
- Commits/pushes: none
- Files created: this report (untracked); the temp replay-profile script
  `profile_all.py` under the pre-approved temp dir (outside the repo)
- Files modified/moved/deleted: none in the repo
- Untracked: 12 prior reports + this report (all evidence; preserved)
- Production modules: unmodified; parity suite green (last run: 8/8)