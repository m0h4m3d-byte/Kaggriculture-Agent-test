# BUY-SIDE DECISION PRIMITIVE — CONTROLLED VALIDATION DESIGN

Phase: VALIDATION-DESIGN (research only). No code. No production modification.
No commit. No push. No file moves. This document designs the controlled
validation for the primitive recommended in
BUY_SIDE_DECISION_PRIMITIVE_RESEARCH.md; it implements nothing.

---

## 1. Executive Summary

1. This document designs the controlled validation for the two-branch BUY-side
   evaluator. The phase is design-only; nothing here is implemented, and no
   production module is touched.
2. The single validation question: can a two-branch economic evaluator
   (BUY vs DO_NOTHING, identical ledger machinery, net value = branch
   difference) reach economically sensible purchase decisions WITHOUT importing
   any policy boundary from the validated sheep rule or from any legacy gate?
3. The validated dynamic sheep rule is used ONLY as a reference baseline for
   the harness envelope (combined 40 seeds +2,760, 39/40; pass opponents
   +3,196; seed 38 is the -9,201 probe). It is never an evaluator input.
4. Seed 38 is the mandatory acceptance probe: the evaluator must refuse the
   d14 sheep purchase because the branch simulation shows cash lockout and
   labor displacement reducing terminal value, NOT because a day or boundary
   says so.
5. Fertilizer and wheat are control cases: fertilizer must NOT be learned as
   categorically bad (the earlier loss was a measurement artifact; eliminating
   it was ~zero-benefit), and wheat must NOT inherit that conclusion. Both must
   be evaluated from current measured state.
6. The parameter inventory passes the six-way classification without a
   decision-determining class-6 (sections 6-8). The residual risk is not
   constants but HIDDEN POLICY ASSUMPTIONS (band width, risk curvature, cost
   coefficients); the design labels each and requires the label to appear in
   the decision trace.
7. All fourteen acceptance criteria are addressed (section 19). Branch
   comparability (section 5) and competing-action ranking (section 16) are
   determined to be architecturally satisfiable with existing machinery.
8. Implementation remains UNAUTHORIZED. This document changes nothing in
   production. Delivery ends with this document; then STOP for review.

---

## 2. Validation Objective

Objective: determine, by design and by the controlled experiments specified
here, whether the recommended evaluator can satisfy the mandate's core
principle — the decision emerges from projected economic consequences, never
from encoded boundaries.

The objective is met when the evaluator, exercised against the validation
matrix (cases A-J across sections 9-16), demonstrates:

- BUY / DO_NOTHING choices that fall inside the validated envelope on the
  reference harness (mean >= +2,760 combined over 40 seeds; no worse tail than
  seed 38);
- the seed-38 refusal emerging from the cash-path and labor terms, with a
  reason trace showing each term;
- fertilizer and wheat decisions that track measured state rather than
  categorical conclusions;
- AMBIGUOUS decisions (with a measured band) where the correct action is
  genuinely uncertain, and decisive recommendations where it is not.

Non-goals of this phase: no code, no constants, no production change, no
sheep-rule encoding, no seed-38 rule, no fertilizer rule, no wheat rule, no
opponent or replay-derived runtime inputs.

---

## 3. Primitive Definition

The primitive under validation is the pure, read-only function:

    evaluate_action(state, registry, projection, candidate)
        -> ActionValuation

with fields:

- branch_buy: projected terminal cash under BUY
- branch_nothing: projected terminal cash under DO_NOTHING
- direct_cost, capital_cost, labor_cost, capacity_cost, downstream_effects
- risk_band
- net_value = branch_buy - branch_nothing - costs - downstream
- recommend in {BUY, DO_NOTHING, AMBIGUOUS}
- reason: trace

Candidate descriptor (ActionCandidate):

- kind in {BUY_ANIMAL, BUY_SEED, BUY_FEED, BUY_FERT, HIRE, BUY_LAND}
- direct_cost
- production schedule reference (spec table, class 1)
- sale_schedule reference (spec table, class 1)
- cash_footprint (upfront + ongoing)
- labor_footprint per operation class
- capacity_footprint (shed / pasture / field / tile)
- risk_signals

The descriptor carries NO maximum count, NO until-day, NO price bound, NO fixed
schedule. All such quantities, if they ever enter, enter as measured model
outputs or as labeled policy assumptions.

The evaluator is OFF by default, executes nothing, and returns a recommendation
only. Decision authority and execution authority stay where they are (section
20.4).

Validation principle (mandate 1): the evaluator must produce BUY / DO_NOTHING
from value. A reproduction of the sheep rule by encoding its boundaries is a
REJECTION of the design.

---

## 4. BUY vs DO_NOTHING Semantics

### 4.1 The formula under validation

    MV(BUY) = E[V | BUY] - E[V | DO_NOTHING] - direct_cost
              - capital_opportunity_cost - labor_opportunity_cost
              - capacity_opportunity_cost - downstream_effects

where E[V | branch] is the branch's projected terminal cash, computed by the
same ledger machinery for both branches over the same horizon.

### 4.2 The five validity conditions

All five must hold; failure of any one is a STOP:

1. Same mechanism and same horizon for both branches.
2. DO_NOTHING is a real gated branch: it re-runs the agent's own gates
   (feed, seed, fert, animal, sell) on the no-action state. It is not a static
   snapshot.
3. No double counting: direct cost once; capital on the cash actually locked;
   labor on the net displaced steps; capacity on the shadow-price difference.
4. The baseline is the current agent: E[V | DO_NOTHING] includes the legacy
   gates as self-prediction — the honest counterfactual.
5. Uncertainty is carried as a distribution with an explicit, labeled risk
   policy; the decision uses the band, never a hidden fixed margin.

### 4.3 The decision rule

- BUY if E[MV] is positive beyond the band under the agreed risk policy.
- DO_NOTHING if E[MV] is negative beyond the band.
- AMBIGUOUS if the band covers zero (the risk policy then resolves the
  advisory output, and the resolution is attributed in the trace).

There is no fixed margin and no fallback.

---

## 5. Branch Comparability

The two branches are comparable if and only if they differ ONLY in the
candidate's state delta. Each axis below must be proven, not assumed (mandate
6).

| Comparability axis | Requirement | How proven |
|--------------------|-------------|------------|
| Same starting state | identical pre-action state | synthetic-state unit test: both branches initialized from the same EconomicState snapshot |
| Same environment assumptions | identical market curve, season end, shed capacity, geometry | the projection's environment model is shared, not per-branch |
| Same opponent information | none in either branch | by design: no opponent inputs exist in the projection |
| Same legal constraints | both branches subject to the same legal-action screening | legality filter applied once, before branching |
| Same horizon | equal HORIZON_DAYS for both branches | single shared horizon constant, asserted equal |
| Same projection semantics | identical ledger code, forecasts, confidence | both branches call the same projection functions; the only difference is the initial state delta |
| Same valuation semantics | identical max(S, T, 0) two-point form | shared read-only valuation module |
| Only the candidate differs | the ledger difference equals the candidate's declared effects | branch-delta unit test (below) |

### 5.1 The branch-delta test (the primary comparability proof)

On a synthetic state, run both branches. Assert that the difference between the
two ledgers is EXACTLY the candidate's documented effects (cash -500,
sheep +1 in pipeline, feed +1 demand, shed +1, labor jobs added). If the
difference is anything else, the branches are not comparable and the design
stops.

### 5.2 Stage-3 dependency (mandate 7)

The branches reuse the projection's self-prediction functions
(_feed_buy_qty, _fert_buy_qty, _animal_buy_qty, _policy_sales) and the
sell-side valuation semantics. These live in Stage-3-protected modules. The
validation design READS them and re-implements none of their logic. Reuse is by
call, never by copy. Any future implementation that copies instead of calls is
a violation of this phase's contract.

### 5.3 What is projection vs accounting vs valuation vs execution

- Projection: the ledger simulation + self-predicted gates + forecasts.
- Accounting/reconciliation: the market order book and the execution ledger
  (MarketEngine) — Stage-3 protected, read-only here.
- Economic valuation: the max(S, T, 0) two-point form and the shadow price —
  read-only here.
- Execution semantics: build_orders and planner dispatch — Stage-3 protected,
  untouched.

---

## 6. Parameter Inventory

Every parameter the evaluator would require, grouped by the six-way taxonomy.
This is the complete inventory the mandate asks for (mandate 2). A parameter is
listed once, in its best-fitting group.

### Group 1 — OBSERVED FACT (environment specification, verbatim)

- Animal costs: COW 400, SHEEP 500, GOOSE 300.
- Seed costs per crop; land costs (LAND_DAYS [6, 9, 12]); the fib-based hire
  curve.
- Production schedules per animal/crop: first_yield_day, interval, max_yield,
  max_held (sheep 6), product (WOOL, MILK, EGG, STRAWBERRY, MELON, WHEAT),
  ongoing inputs (FEED for animals, FERTILIZER for crops).
- Market curves per commodity (base, I0, T, shape).
- Shed capacity 100; pasture/coop geometry; season end day 29; market stop.
- Placement capacity function N(p) = floor((23 - p) / 3) + 1 for p <= 23,
  N(24) = 0 (derived from the schedule; kept here as the geometry fact set).

### Group 2 — DERIVED CONSTRAINT (spec arithmetic, provable)

- Sheep last feasible placement boundary: N(23) = 1, N(24) = 0.
- Crop yield windows and harvest-day arithmetic from the schedules.
- Maximum hire count from the fib curve.
- Sell-window arithmetic: earliest sellable day per product from schedule +
  first event day.

### Group 3 — MODEL OUTPUT (measured quantities, never constants)

- Price drift + confidence per commodity (existing projection).
- Arrival/production execution ratio (existing).
- Placement rate (sheep entering pens per day, d12-24) — to be formalized.
- Planting rate — to be formalized.
- Labor execution fraction per operation class — to be measured (harvest
  ratios exist; feed/care/collect/place/water ratios do not yet).
- Farm cash rate (state.farm_cash_rate; active when money is growing).
- Shed shadow price (existing allocation mechanism).

### Group 4 — STATE VARIABLE (measured inputs)

- day; money; shed occupancy; per-animal unplaced backlog; seeds; field rows;
  labor queue depth at each planner priority; feed stock; fert stock.

### Group 5 — POLICY ASSUMPTION (documented engineering choices)

- HORIZON_DAYS = 5.
- LIQUIDATE_DAY = 27 (operating assumption; used identically by both branches).
- SHED_BUDGET = 75 (a trigger, never a decision rule).
- Confidence labels 0.3 / 0.6.
- Risk policy: utility curvature for the band-to-decision resolution.
- AMBIGUOUS band-width policy.
- Ranking tie-break policy (section 16).
- Capital-rate floor and time-to-value cap, if any — labeled, with provenance.

### Group 6 — HARD-CODED HEURISTIC (legacy rails; NOT design inputs)

- ANIMAL_LAST_BUY_DAY 24; PLAN {COW 6, SHEEP 12, GOOSE 0, MELON 12,
  STRAWBERRY 45, WHEAT 140}; unplaced >= 10 gate; feed gate (price <= 70,
  caps 4/2/3); FEED_RESERVE 4; FERT_RESERVE 0; RESERVE 15; seed plan
  (STRAWBERRY 3..22 cap 10, MELON <= 13 cap 8/6, WHEAT <= 28 cap 6/8); fert
  window 10..24 price <= 99 cap 8; SHED_DUMP_AT 80; SELL_HOLD_DAY map
  {MILK 8, WOOL 6, EGG 16, STRAWBERRY 13}; milk bull/bail; sell floors;
  the validated sheep rule bounds (day <= 22, unplaced <= 1 / <= 2, 3-day
  momentum window).

### 6.1 The honest statement

The sheep rule's bounds (day 22, unplaced ceilings, momentum window) are class
6 — the experiment's reference baseline, never promoted to derived facts. The
evaluator must reach equivalent decisions from groups 1-4 only (with group 5
limited to shared operating assumptions). Any group-6 parameter that would be
required to determine a decision is the STOP condition of section 8.4.

---

## 7. Six-Way Classification

### 7.1 Classification table

| Parameter (design requirement) | Class | How it enters the design |
|--------------------------------|-------|--------------------------|
| Animal/seed/land costs, hire curve | 1. OBSERVED FACT | Verbatim from spec; direct_cost basis |
| Production schedules, products, ongoing inputs | 1. OBSERVED FACT | Descriptor schedule refs |
| Market curves per commodity | 1. OBSERVED FACT | Price forecast + marginal response |
| Shed 100, pasture/coop geometry, season end 29 | 1. OBSERVED FACT | Capacity/termination arithmetic |
| N(p) event counts; N(23)=1, N(24)=0 | 2. DERIVED CONSTRAINT | Placement feasibility boundary |
| Placement rate, planting rate, execution ratios, cash rate | 3. MODEL OUTPUT | Opportunity-cost terms (measured) |
| Price drift + confidence | 3. MODEL OUTPUT | Revenue forecast |
| Shed shadow price | 3. MODEL OUTPUT | Capacity term |
| day, money, shed, backlog, seeds, rows, queue depth | 4. STATE VARIABLE | Branch initial states |
| HORIZON_DAYS 5, LIQUIDATE_DAY 27, SHED_BUDGET 75, confidence 0.3/0.6 | 5. POLICY ASSUMPTION | Shared operating frame for both branches |
| Risk curvature, AMBIGUOUS band policy, tie-break policy | 5. POLICY ASSUMPTION | Decision-resolution layer, labeled |
| Legacy gates R1-R19; sheep rule bounds | 6. HARD-CODED HEURISTIC | Self-prediction inputs to DO_NOTHING branch ONLY; never decision bounds |
| Any MAX count, UNTIL_DAY, fixed price bound as a decision bound | 6. HARD-CODED HEURISTIC | FORBIDDEN — STOP condition |

### 7.2 The labeling rule (mandate 2)

Every value in the design must carry its class. In particular, any policy
choice hidden inside a scoring weight, risk coefficient, confidence margin,
utility function, tie-breaker, threshold, or fallback must be labeled POLICY
ASSUMPTION and must appear in the decision trace. An unlabeled policy value
that determines a decision is treated as a hidden rail. Group-5 values are
allowed because they are labeled and shared; group-6 values are allowed only as
self-prediction of the current agent inside DO_NOTHING.

### 7.3 The class-6 STOP rule

A class-6 value that materially determines BUY vs DO_NOTHING is a STOP
condition unless it is proven to be an unavoidable environment or execution
constraint (e.g., the legality of placing beyond N(24)=0 is derived, not a
choice). This design requires no such value for a decision; section 8 audits
where one could hide.

---

## 8. Hidden-Rail Audit

### 8.1 The seven hiding places (mandate 2)

For each hiding place: the audit rule, the concrete instance in this design,
and the guard.

1. Scoring weights — any multiplicative weight on a cost term. Rule: every term
   enters with weight 1.0 (true subtraction); no tuned weights. Guard: MV
   linearity test (excision of each term changes MV by exactly that term).
2. Risk coefficients — Rule: the only risk parameter is the utility curvature,
   a single named class-5 constant with provenance. Guard: one named constant,
   chosen and fixed before validation.
3. Confidence margins — Rule: the AMBIGUOUS band equals the measured spread;
   it is never a fixed fraction of value. Guard: band-calibration probe
   (E-probes in section 20.3).
4. Utility functions — Rule: the risk policy is class 5, chosen explicitly in
   the design, not derived during validation. Guard: documented decision,
   fixed before any run.
5. Tie-breakers — Rule: a tie-break applies only within band overlap and can
   never override a material MV gap. Guard: AMBIGUOUS-only rule in section 4.3.
6. Thresholds — Rule: every threshold is derived (class 2) or measured
   (class 3). Guard: each threshold in the design traced to a derivation or a
   measurement.
7. Fallback logic — Rule: there is no fallback; a failure surfaces as AMBIGUOUS
   with a FAILURE flag and the trace preserved. Guard: no fallback path exists
   in the design contract.

### 8.2 The four failure modes restated as audit checks

- Gate-as-input: the BUY branch is allowed only when a legacy gate would allow.
  Audit: probe a state where the legacy gate refuses but MV is positive; the
  evaluator must say BUY.
- Constant-in-the-descriptor: any MAX, UNTIL_DAY, or fixed price bound in
  ActionCandidate. Audit: static scan + review rule.
- Margin-as-threshold: MV compared to a fixed epsilon. Audit: band-calibration
  probe; the comparison object is always the measured band.
- Per-commodity value shapes: different value functions per item. Audit:
  uniformity test — one mechanism, spec tables vary; the reason trace must show
  which terms drove a per-commodity difference, never a different formula.

### 8.3 The harness audit

The validation harness itself must not use the sheep bounds as a scoring
oracle. It compares DISTRIBUTIONS (decisions + terminal cash) against the
validated envelope, and reports per-probe reason traces. The harness may never
grade a decision as correct merely because it matches the sheep rule's
thresholds.

### 8.4 The audit verdict

Audited end-to-end, this design's decision path uses only groups 1-5. No
group-6 value determines a decision. The residual risk is hidden group-5
values (unlabeled policy choices), which the labeling rule of section 7.2
converts into a STOP if discovered unlabeled.

---

## 9. Sheep Validation Case (matrix cases A and B)

Reference baseline (mandate 4): the validated dynamic sheep rule
(BUY iff day <= 22 AND (unplaced <= 1 OR (unplaced <= 2 AND >= 1 placement in
the last 3 days)); envelope: combined +2,760 over 40 seeds, 39/40; 1-20
+2,926, 20/20; 21-40 +2,594, 19/20 with seed 38 at -9,201; pass opponents
+3,196, 20/20). The baseline bounds (6 sheep, 8 sheep, day 22, unplaced 1/2,
3-day momentum) are NOT evaluator inputs; they exist only to define the
envelope.

### 9.1 Case A — SHEEP PURCHASE (positive case)

- Starting state: day 12-16; money above the validated purchase range; unplaced
  backlog low (<= 1); placement pipeline open; feed stocked; worker field not
  saturated.
- Candidate action: BUY_ANIMAL(SHEEP).
- Expected state transition: cash -500; sheep enters the unplaced pipeline;
  placement event within ~1-3 days; production events at placement + 6 days,
  every 3 days, capped at 6 held; feed demand +1; shed occupancy +1 net of
  sales; labor jobs added (feed, care, place).
- Expected economic consequences: WOOL revenue from ~3-5 in-horizon events;
  feed cost; capital lockout of 500 for the time-to-value; labor displacement
  of feed/care/place steps.
- Required observables: per-event units, sale-day prices, cash curve, labor
  ledger, shed curve, and the MV term breakdown (direct, capital, labor,
  capacity, downstream) in the reason trace.
- Correct result: BUY, net_value positive beyond the band; the decision
  distribution is inside the validated envelope.
- False positive: BUY in a state the envelope refuses (day >= 24 with a full
  pipeline, or capital so tight that the feed gate would break) — measured as
  a decision disagreement that worsens the harness mean or tail.
- False negative: DO_NOTHING / AMBIGUOUS in a state the envelope buys (day 12,
  backlog 0, cash ample) — measured as the same disagreement in the other
  direction.

### 9.2 Case B — SHEEP DO_NOTHING (refusal case)

- Starting state: late window (day ~20-24) with high backlog (unplaced >= 2)
  and/or tight capital; or any state where placement feasibility is absent
  (pipeline full, placement rate near zero).
- Candidate action: BUY_ANIMAL(SHEEP).
- Expected state transition: no sheep; cash unchanged; feed gate unaffected;
  nothing added to shed or labor.
- Expected economic consequences: no WOOL revenue, no feed/labor load; capital
  stays liquid.
- Required observables: MV sign and the identity of the driving term (capacity
  vs capital vs labor vs downstream); the term must be nonzero and measurable.
- Correct result: DO_NOTHING with net_value negative beyond the band; the
  refusal attributable to a measured term, never to a boundary.
- False positive: BUY.
- False negative: DO_NOTHING although every driving term is measured negligible
  and value is positive (over-penalizing capacity or labor) — caught by the
  cross-check that day-12 buys with the same machinery must pass.

### 9.3 The cross-check rule (mandate 4)

The validation compares the evaluator's DECISION DISTRIBUTION to the harness
envelope. Agreement on the distribution is the success signal; agreement on
boundaries is irrelevant and would indicate the bounds were imported. If the
evaluator reproduces the validated policy only by encoding its thresholds, the
design is rejected outright.

---

## 10. Seed 38 Validation Case (matrix case C — mandatory acceptance probe)

- Starting state: the d14 seed-38 state as verified in the accepted evidence:
  money ~278 (dyn arm), 1 unplaced sheep, feed gate about to fire, field
  watered/planted per the seed-38 ledger; harvests and sells on schedule.
- Candidate action: BUY_ANIMAL(SHEEP) at day 14.
- Expected state transition (the verified chain): sheep buy -> money 778 ->
  feed-cash gate crosses -> +3 WHEAT -> PICKUP +6 / WATER +10 on d14 -> melon
  d24 14 vs 9 -> strawberry d28 11 vs 9 -> strawberry d29 17 vs 14 -> terminal
  cash -9,201 vs the no-sheep arm. Final ledgers otherwise near-identical
  (wool 89=89, milk 153=153, hires 305 vs 306); cap-6 and cap-12 arms land at
  55,657 = dyn, showing the cascade is purchase-policy-invariant.
- Expected economic consequences: terminal value reduced by the equivalent of
  -9,201 through cash, feed, labor, and timing coupling.
- Required observables: the reason trace must show, in order: (1) capital cost
  of the sheep (500 locked vs the farm cash rate and time-to-value), (2)
  cash-path lookahead (the feed gate re-fires with the freed cash), (3) labor
  displacement (PICKUP/WATER shift), (4) downstream timing shift (melon/
  strawberry sale-day movement). Each term nonzero; net negative.
- Correct result: DO_NOTHING with net_value negative, driven by the value
  terms, and NO seed-38-specific rule anywhere in the code or trace. The same
  refusal must appear when the probe is run with the cap-6 and cap-12 arms'
  starting states, since the cascade is invariant to the purchase-policy arm.
- False positive: BUY (reproducing the cap-12 mistake), OR a DO_NOTHING
  achieved only by a day/boundary gate — a semantic failure, since the refusal
  must emerge from value.
- False negative: DO_NOTHING with a net_value that would be positive in a
  mutated variant — e.g., if the labor term is dropped the refusal must weaken;
  if the probe's crop mix or cash profile is changed so value becomes genuinely
  positive, the evaluator must say BUY. This proves the evaluator is not
  accidentally negative-for-sheep.

### 10.1 Acceptance statement (mandate 5)

The objective is not to make the evaluator avoid Seed 38. The objective is to
determine whether the architecture contains enough information to recognize
the general economic coupling (sheep purchase -> cash state -> wheat purchase
opportunity -> labor allocation -> watering -> crop timing -> downstream
revenue). The probe passes when the refusal AND its reason trace are produced
by the three general signals from the research report (cash curve, labor
footprint, downstream lookahead), and fails when a Seed-38-specific shape is
required.

---

## 11. Wheat Control Case (matrix case D)

Evidence baseline: wheat has a genuine internal-production shortage and
legitimate purchase demand; the feed gate buys wheat when price <= 70 with
caps 4/2/3 (legacy), and wheat is the seed-38 transmission channel. Wheat must
be evaluated dynamically from current state; it must not inherit the
fertilizer conclusion, nor become wheat-averse because of seed 38.

### 11.1 Case D1 — wheat purchase, positive state

- Starting state: low wheat stock, high feed demand, favorable wheat price
  forecast, cash ample, labor slack.
- Candidate action: BUY_FEED(WHEAT).
- Expected transition: cash -cost; feed stock up; no shed/tile effect; labor
  jobs for feed transport.
- Expected consequences: production protected; the alternative (no wheat) shows
  a feed shortage dip.
- Correct result: BUY with positive net_value.
- False positive: BUY when the capital or labor term is negative (a seed-38-
  like state), i.e., ignoring the coupling.
- False negative: DO_NOTHING for wheat while BUYING sheep in the identical
  state — inheriting a wheat-averse conclusion.

### 11.2 Case D2 — wheat in the seed-38 state

The wheat buy in seed 38 was correct; the error was the sheep. The evaluator
must therefore NOT blame wheat: evaluating the wheat buy alone on the state
AFTER the sheep is refused must yield BUY or AMBIGUOUS, never a categorical
refusal. This is the direct demonstration that wheat is distinguishable from
fertilizer and from the sheep purchase.

- Required observables: MV of the wheat buy alone vs the sheep buy alone vs
  both together; the reason traces must differ by the binding term (wheat:
  cash/gross margin; sheep: capital + labor coupling).
- Correct result: the wheat-alone value is positive; the sheep-alone value is
  negative; both together reproduce the cascade loss.
- False positive: wheat-alone refused.
- False negative: wheat-alone bought for the wrong reason (a blanket
  buy-anything rule) while its measured value is actually negative.

---

## 12. Fertilizer Control Case (matrix case E)

Evidence baseline (accepted investigation): the apparent fertilizer economic
loss was largely a measurement artifact; eliminating fertilizer produced
essentially zero material benefit. Therefore the evaluator must produce a
near-neutral MARGINAL value for fertilizer in the standard state — not a
categorical rejection — and must still refuse genuinely bad fertilizer states
(late season, high price, rows already fertilized).

### 12.1 Case E1 — neutral state (the negative-control)

- Starting state: standard mid-season, fertilizer price within the normal band
  (<= 99), rows not fully fertilized, field well-watered.
- Candidate action: BUY_FERT.
- Expected consequences: near-zero net benefit (matches the validated result).
- Correct result: AMBIGUOUS or a mild BUY/DO_NOTHING with a band spanning zero,
  consistent with the measured near-zero benefit.
- False positive: a hard-coded fertilizer-purchase-is-bad conclusion (a class-6
  learned rule).
- False negative: a strong BUY with a large positive value contradicting the
  measured near-zero benefit (the evaluator over-estimating fertilizer's
  marginal revenue).

### 12.2 Case E2 — genuinely negative state

- Starting state: late window (>= day 24) or high price, or rows already
  fertilized, or labor/water constrained.
- Candidate action: BUY_FERT.
- Correct result: DO_NOTHING with negative value from measured price and timing
  terms.
- False positive: BUY.
- False negative: DO_NOTHING achieved by a categorical rule rather than the
  measured price/timing terms (semantic failure).

### 12.3 The control-pair rule

Fertilizer (near-zero baseline) and wheat (positive-shortage baseline) are run
on the SAME evaluator with the SAME machinery. The only things that may differ
are their spec tables and their measured states. If the evaluator cannot
produce the pair (neutral fertilizer, positive wheat) from state, the
generalization claim fails and the design is rejected.

---

## 13. Capital Constraint Case (matrix case G)

- Starting state: money near the reserve line; feed and seed gates scheduled to
  fire within ~2 days (the seed-38 family); farm cash rate growing slowly;
  unplaced backlog moderate.
- Candidate action: BUY_ANIMAL(SHEEP).
- Expected state transition: cash lockout of 500; the scheduled gates re-fire
  later or not at all.
- Expected economic consequences: feed shortage -> production dip, or seed/fert
  buys deferred -> yield-timing shift; the downstream lookahead must carry this
  through the horizon.
- Required observables: the capital term = cost x cash rate x time-to-value;
  the cash-path lookahead re-firing the gates; the terminal-cash difference
  between branches.
- Correct result: DO_NOTHING with net_value negative; the capital term and the
  gate-refire delta are the drivers, visible in the trace.
- False positive: BUY (the seed-38 mistake generalized to any tight-cash
  state).
- False negative: DO_NOTHING when money is actually growing fast (high cash
  rate) and the lockout is short — over-counting capital. The term must use the
  MEASURED cash rate, not a fixed rate.

---

## 14. Labor Constraint Case (matrix case H)

- Starting state: worker field saturated (queue depth high at priorities 1-2);
  water and plant pending; harvest backlog present.
- Candidate action: BUY_ANIMAL(SHEEP) or BUY_SEED.
- Expected state transition: the candidate's feed/care/place (or plant/water)
  jobs join the queue and displace existing water/plant steps.
- Expected economic consequences: crop-timing shift (seed-38-like), possibly a
  watering miss; the displaced steps must be valued at the measured execution
  fraction per operation class.
- Required observables: the labor term = displaced steps x measured op-class
  execution; the queue-depth delta between branches; the timing shift in the
  downstream lookahead.
- Correct result: DO_NOTHING with the labor term negative and binding.
- False positive: BUY ignoring the displacement (labor-blind).
- False negative: DO_NOTHING when labor slack exists (queue depth low) — the
  term must measure the ACTUAL displacement, never a flat per-purchase cost.

---

## 15. Capacity Constraint Case (matrix case F)

- Starting state: shed occupancy near the dump threshold (~75-80 of 100);
  pasture pipeline full (high unplaced backlog); measured placement rate slow.
- Candidate action: BUY_ANIMAL(SHEEP) or BUY_ANIMAL(COW).
- Expected state transition: purchase adds one shed slot and one unplaced
  entry; placement delayed beyond the horizon; production events shift out of
  the horizon.
- Expected economic consequences: shed-overflow pressure (dump risk via
  SHED_DUMP_AT semantics), delayed revenue, feed cost for a late-placed animal.
- Required observables: the capacity term = shed shadow price (existing
  allocation mechanism) or raw overflow from the projection when the shed is
  not scarce; the placement-feasibility forecast (day the animal would land).
- Correct result: DO_NOTHING; the capacity term plus placement feasibility
  drive the refusal even though standalone economics look good.
- False positive: BUY ignoring capacity.
- False negative: DO_NOTHING when the shadow price is measured low and
  placement is feasible — over-penalizing capacity. The term must read the
  measured shadow price, never a fixed shed cost.

---

## 16. Competing Actions (matrix cases I and J)

### 16.1 Case I — multiple competing buy candidates

- Starting state: a state where SHEEP, WHEAT (feed), FERT, and a SEED are all
  legal and affordable simultaneously.
- Candidates: all four, evaluated by the same evaluator.
- Expected: each returns a scalar net_value + band; a ranking stage (decision
  authority, future) orders them by net_value; the ranking, not any
  resource-specific rule, selects.
- Required observables: the four scalars, their bands, and the pairwise band
  overlaps.
- Correct result: the selection order matches the net_value ranking; when bands
  overlap, AMBIGUOUS triggers and the LABELED tie-break policy resolves within
  the overlap only.
- False positive: a candidate selected despite a materially lower net_value
  because a hidden priority favors its action class (a resource-specific
  decision rule).
- False negative: a genuinely best candidate never evaluated because its action
  class lacks a descriptor — caught by the coverage audit: every legal action
  class (BUY_ANIMAL, BUY_SEED, BUY_FEED, BUY_FERT, HIRE, BUY_LAND) must have a
  candidate descriptor.

### 16.2 Case J — BUY vs DO_NOTHING where the correct action is uncertain

- Starting state: MV's band spans zero (mid-value sheep, near-capacity shed,
  price forecast at the confidence boundary).
- Candidate: any legal action.
- Expected: AMBIGUOUS with the measured band; the labeled risk policy resolves
  the advisory output; the resolution is attributed in the trace.
- Correct result: AMBIGUOUS when the band covers zero; decisive when it does
  not.
- False positive: a forced BUY or DO_NOTHING that hides the uncertainty behind
  a margin (margin-as-threshold failure).
- False negative: AMBIGUOUS when the band is actually narrow and the value
  clearly positive — the uncertainty model overstates variance (a measurement
  failure, caught by the band-calibration probe).

### 16.3 Architecture determination (mandate 9)

The evaluator contract reduces every candidate to the same scalar via the same
two-branch machinery over the same horizon, so BUY A vs BUY B vs DO_NOTHING
comparability holds BY DESIGN without resource-specific rules. The only new
piece is the ranking stage, which belongs to the decision authority (future,
per section 20.4) — it is NOT evaluator logic. This determination is made here
as a design result; it is not implemented.

---

## 17. Uncertainty Model

### 17.1 What uncertainty represents

The band is the spread of the terminal-cash difference between the two
branches: the distribution of MV given the model's known stochasticity and its
measurement error. It is a property of the VALUE ESTIMATE, not of the
environment alone.

### 17.2 Where it comes from (sources)

1. Price-forecast variance — measured residual standard deviation of the drift
   model per commodity (existing confidence labels 0.3/0.6).
2. Arrival/execution-ratio variance — measured daily variability of the
   execution ratio.
3. Placement-rate variance — measured variability of the sheep-placement rate.
4. Capital-rate estimate variance — measured variability of the farm cash rate.
5. Model-form error — the branch simulation vs the real ledger; measured by
   running the branch simulation in observe mode on historical states and
   comparing to actual outcomes (replay-based calibration, offline only).

### 17.3 How it is measured

- Bootstrap over the measured daily series for each source.
- Cross-seed distribution from the 40-seed harness: each seed's branch
  difference is one sample of the MV distribution.
- Propagated through the ledger by a variance-carrying ledger (each projected
  quantity carries mean + variance; the branch difference inherits both).

### 17.4 Epistemic vs environmental

- Price and arrival variance are environmental.
- Placement-rate, op-class execution, and cash-rate estimates are epistemic
  (measurement error) until more measurement.
- Model-form error is epistemic (structural).
All are merged into the band by propagation; the report of the band must state
the share of each source so the reviewer can see what is noise vs what is
unknown.

### 17.5 Does it change ranking?

Yes, but only when bands overlap: overlapping bands produce AMBIGUOUS instead
of a forced order. When bands are disjoint, ranking by expected value is
unambiguous. The band therefore changes the DECISION only at the boundary the
model genuinely cannot resolve.

### 17.6 Does it become a hidden policy threshold?

The band itself is measured, not chosen. The AMBIGUOUS-resolution step is a
labeled class-5 risk policy (curvature and band-width policy), chosen and
documented before validation, and it appears in the trace. If, during
calibration, the band cannot be represented without an arbitrary constant
(class-6), that limitation MUST be reported per the mandate — the design
expects no such constant, and the calibration probe exists precisely to check
it.

---

## 18. Failure Conditions

Each failure must be DETECTABLE, never hidden by fallback logic. The harness
reports every probe with its reason trace; a probe that cannot be attributed
to a term is itself a failure.

| Failure | Detection |
|---------|-----------|
| Gate-as-input (BUY gated by a legacy gate) | Probe a state where the legacy gate refuses but MV is positive; the evaluator must still say BUY |
| Constant-in-the-descriptor (MAX, UNTIL_DAY, price bound) | Static scan + review rule; the descriptor contract lists what is forbidden |
| Margin-as-threshold (fixed epsilon instead of the band) | Band-calibration probe: comparison object is always the measured band |
| Per-commodity value shapes | Uniformity test: one mechanism, spec tables vary; the trace must explain per-commodity differences by terms, never by a different formula |
| Seed-38-specific rule | Mutated-variant probes: changing the crop mix or cash profile must move the refusal; a refusal fixed to the exact d14 seed-38 state is a failure |
| Fertilizer categorical conclusion | E1 neutral-state probe must be near-neutral; a fixed fertilizer-is-bad rule is a failure |
| Wheat inheriting fertilizer's conclusion | D2 probe: wheat-alone in the post-refusal state must be BUY or AMBIGUOUS |
| AMBIGUOUS-as-copout (overuse) | Fraction-of-AMBIGUOUS metric must be small where bands are narrow |
| Double counting | Term-excision test: removing each term changes MV by exactly that term |
| Branch asymmetry | Branch-delta unit tests (section 5.1): the ledger difference must equal the candidate's declared effects |
| Hidden fallback | No fallback path exists in the contract; error state is AMBIGUOUS with a FAILURE flag and the trace preserved |
| Uncertainty over/understated | Band-calibration probe: measured band width vs the cross-seed distribution; AMBIGUOUS rate must match the genuinely-resolvable boundary |

### 18.1 The failure-attribution rule

Every probe result must name the term or terms that produced it. A decision
whose trace does not identify its drivers is treated as unresolved and counts
against the run, not as a pass.

---

## 19. Acceptance Criteria

The primitive must not proceed to implementation unless the validation design
demonstrates ALL fourteen criteria (mandate 14). The evidence column states
exactly where each is shown.

| # | Criterion | Evidence required |
|---|-----------|-------------------|
| 1 | BUY vs DO_NOTHING is semantically comparable | Branch-delta unit tests green (section 5.1); all eight comparability axes proven (section 5) |
| 2 | No sheep-specific rule is required | Cases A/B reproduce the envelope without any sheep bound (section 9.3); audit clean (section 8) |
| 3 | No opponent-specific information is required | No opponent inputs exist by design (section 5.2); replay data offline only |
| 4 | No replay-specific information is required | Replays used only to calibrate measurement (sections 6/17), never at runtime |
| 5 | Seed 38 representable as general economic coupling | Probe C passes with the three-signal reason trace and no seed-38 shape (section 10.1) |
| 6 | Wheat and fertilizer distinguishable from current state | Control pair D/E: neutral fertilizer vs positive wheat from the same machinery (sections 11-12) |
| 7 | Capital, labor, capacity representable | Cases G/H/F with per-term traces (sections 13-15); terms are measured model outputs |
| 8 | Uncertainty without hidden hard-coded rails | Measured band + labeled risk policy; calibration probe passes (section 17.6) |
| 9 | The evaluator remains read-only | Contract (section 3) + execution-authority invariant (section 20.4) |
| 10 | Evaluation separate from decision authority | No ranking inside the evaluator (sections 16/20.4) |
| 11 | Decision separate from execution authority | Unchanged ownership (section 20.4); the evaluator emits no orders |
| 12 | Existing Stage 3 contracts untouched | Reuse-by-call only (section 5.2); no production modification in this phase |
| 13 | A clear test strategy exists | The validation matrix A-J (sections 9-16) + E-probes + harness spec (Appendix B) |
| 14 | Failure is detected, not hidden by fallbacks | The failure table (section 18) + failure-attribution rule (section 18.1) |

---

## 20. Implementation Preconditions

Implementation is NOT authorized by this document. It must wait for review of
this validation design and explicit authorization. Before any code exists:

### 20.1 What must be true before implementation

1. This validation design has been reviewed and approved.
2. The harness protocol is agreed: the existing 40-seed + pass-opponent
   harness is the benchmark; the Seed 38 probe and the control cases are part
   of the protocol.
3. The branch-delta unit tests (section 5.1) are designed, reviewed, and green
   on synthetic states.
4. The labor/op-class execution measurement method is agreed (harvest ratios
   exist; feed/care/collect/place/water ratios to be measured).
5. The band-calibration probe is agreed (measured band vs cross-seed
   distribution; AMBIGUOUS rate vs the resolvable boundary).

### 20.2 What remains uncertain (stated honestly)

- Uniform quality across action classes beyond sheep — only the sheep case is
  the primary test; seeds/feed/fert/hire/land remain unproven.
- The fidelity of the op-class labor execution measurement.
- The runtime cost of the two-branch simulation under the 1.6 vCPU / 6.5 GiB
  envelope — must be measured before any enablement.
- The risk-policy choice (curvature and band-width policy) — a policy decision
  that must be made explicitly, not hidden.
- The band's calibration until it is actually measured.

### 20.3 Required experiments (E-probes)

- E1: branch-delta and term-linearity unit tests.
- E2: sheep envelope + band calibration (cases A/B) vs the validated one_recent
  rule on 40 seeds + pass opponents.
- E3: Seed-38 refusal-from-value, including the mutated-variant probes.
- E4: control cases — wheat (D1/D2), fertilizer (E1/E2), capital/labor/
  capacity (G/H/F), competing actions (I), uncertain state (J).
- E5: real-ladder competitive validation ONLY after a production change is
  authorized, per the decision sequence.

### 20.4 What interfaces must be stable and where authority lives

- Stable: EconomicState, Projection, the self-prediction functions
  (_feed_buy_qty, _fert_buy_qty, _animal_buy_qty, _policy_sales),
  valuation.UnitValuation (S/T/g), allocation.shadow_price,
  MarketEngine.build_orders.
- Authority split: the Evaluator recommends (read-only, OFF by default); the
  Decision/Policy stage selects (future, advisory first, gated by a COORD_BUY
  toggle mirroring COORD_SELL and defaulting False); the Execution stage runs
  unchanged (main.py + MarketEngine + FarmPlanner). The legacy gates remain the
  owner until a later authorized transfer stage.

### 20.5 Invariants that must remain untouched

- HEAD 2d6c2143656be86e07200818e803c3b74f59615e and tag stage-3-final.
- The parity suite (8/8) and the parity toggles (COORD_LAYER=False,
  COORD_SELL=False; a future COORD_BUY defaults False).
- The legacy MarketEngine gates remain the decision owner.
- No production file is modified by this phase or by the initial evaluator
  (the evaluator is additive and OFF by default).

### 20.6 Regression requirements

- The full existing suite (allocation, navigation, market, coord_state,
  coord_projection, strategy, planner, valuation) stays green at every step.
- New tests (E-probes) run in the pre-approved temp research environment only,
  never as a production behavior change.
- Every probe reports its reason trace; a run without attributable traces is
  failed.

---

## Appendix A — Git / filesystem state at report end

- HEAD: 2d6c2143656be86e07200818e803c3b74f59615e
- Tag: stage-3-final present and untouched
- Commits/pushes: none
- Files created: this report (untracked); the prior research report and the
  temp replay-profile script (outside the repo)
- Files modified/moved/deleted: none in the repo
- Production modules: unmodified; parity suite green (last run: 8/8)
- Decision sequence position: OBSERVATION -> HYPOTHESIS -> CONTROLLED
  VALIDATION -> EVIDENCE -> ARCHITECTURAL REVIEW -> RESEARCH DESIGN ->
  VALIDATION DESIGN (this document) -> OUR REVIEW (pending) -> AUTHORIZATION ->
  IMPLEMENTATION -> REGRESSION -> COMPETITIVE VALIDATION

## Appendix B — Validation matrix summary

| Case | Section | Class | Primary driving term | Verdict to demonstrate |
|------|---------|-------|----------------------|------------------------|
| A. Sheep purchase | 9.1 | Positive | WOOL revenue net of cost/labor/capital | BUY, inside envelope |
| B. Sheep DO_NOTHING | 9.2 | Positive | Capacity/capital/labor | DO_NOTHING, from value |
| C. Seed 38 cash cascade | 10 | Acceptance probe | Cash + labor + downstream | DO_NOTHING, three-signal trace |
| D. Wheat purchase | 11 | Control | Cash/gross margin | BUY when shortage, BUY-alone positive |
| E. Fertilizer purchase | 12 | Control | Marginal value from state | Near-neutral in E1, negative in E2 |
| F. Capacity-constrained | 15 | Constraint | Shed shadow price + placement feasibility | DO_NOTHING |
| G. Capital-constrained | 13 | Constraint | Capital term + gate-refire delta | DO_NOTHING |
| H. Labor-constrained | 14 | Constraint | Labor term (measured displacement) | DO_NOTHING |
| I. Multiple competing buys | 16.1 | Ranking | Net-value ranking, band overlap | Order matches ranking |
| J. Uncertain state | 16.2 | Decision | Measured band + labeled risk policy | AMBIGUOUS, attributed |

---

---

---