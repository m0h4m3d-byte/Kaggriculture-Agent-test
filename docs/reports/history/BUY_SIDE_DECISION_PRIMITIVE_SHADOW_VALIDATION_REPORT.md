# BUY-SIDE DECISION PRIMITIVE - SHADOW VALIDATION REPORT

Status: SHADOW VALIDATION ONLY (no production change, no commits, no implementation)
Baseline: HEAD 2d6c2143656be86e07200818e803c3b74f59615e, tag stage-3-final
Date: 2026-08-20
Harness: research/run_shadow_validation.py + research/evaluation_probe.py (both untracked)

## 1. Scope and guardrails

This phase validated, in an untracked research harness, the BUY-side decision
primitive proposed in BUY_SIDE_DECISION_PRIMITIVE_ARCHITECTURE_VERIFICATION.md
and specified in BUY_SIDE_DECISION_PRIMITIVE_VALIDATION_DESIGN.md. The mandate
was SHADOW VALIDATION ONLY: no creation of src/coord/evaluation.py, no change
to any production module, no toggle, no commit, no use of replay/opponent data
inside the evaluator. Experimental code lives only under research/. The full
regression suite (8 files) was run and stayed green.

The primitive produces every decision from STATE -> CONSTRAINTS -> FORECAST ->
ECONOMIC EVALUATION. The acceptance oracle (one_recent sheep rule) is a harness
comparison reference only; matching the oracle is NOT the success criterion.
The success criterion is that the machinery is generic, attributable, and
produces decisions from measured inputs with no hidden rails.

## 2. The evaluator (research/evaluation_probe.py)

Given a candidate action (BUY_ANIMAL / BUY_SEED / BUY_FEED / BUY_FERT / HIRE /
BUY_LAND), the evaluator simulates two branches of the farm economy from today
to season end (day 29) with identical mechanics:

  E[V|BUY]      = terminal cash (candidate upfront excluded) + terminal shed value
  E[V|DO_NOTHING] = same formula for the identical farm without the candidate
  MV = (E[V|BUY] - E[V|DO_NOTHING]) - direct_cost - capital - labor - capacity - downstream

The BUY branch runs with the candidate cost paid (realistic gate-coupling), and
E[V|BUY]_gross adds the direct cost back so the direct term is counted exactly
once. The DO_NOTHING branch self-predicts the current agent (legacy gates, PLAN
targets) so the counterfactual is the honest current-agent baseline.

Measured inputs reused by call (never copied): coord/config, coord/state,
coord/projection (build_projection), coord/valuation (value_flows),
coord/allocation (allocate, shadow_price), and the env constants in economy.py
(SHED_CAPACITY, SELL_HOLD_DAY, MILK_BULL_D12, FERT_BUY_*, RESERVE, LAND_COSTS,
SEED_COST, PLAN, sellable set).

Research parameters that do not exist in the codebase and are therefore defined
in the probe and documented here: LABOR_STEPS per operation class and
STEPS_PER_WORKER_PER_DAY = 20 (derived from planner priorities; class-5 policy
assumption shared by both branches).

## 3. Six-way classification of every evaluator input

Every input to the evaluator is classified exactly once:

  1. OBSERVED FACT (env spec, verbatim): animal/seed/land costs, fib hire curve,
     production schedules (first_yield_day, interval, max_yield, max_held),
     market base prices, shed capacity, season end 29, liquidation 27.
  2. DERIVED CONSTRAINT (spec arithmetic): sheep event feasibility N(p)
     arithmetic (placement + first_yield, capped at max_held). Never written as
     day<=k.
  3. MODEL OUTPUT (measured series): price drift and confidence, arrival
     execution ratio, planting rate, placement rate, farm cash rate, shed
     shadow price.
  4. STATE VARIABLE (measured inputs): day, money, shed, seeds, placed herd,
     field rows, hands, hires.
  5. POLICY ASSUMPTION (shared operating frame): HORIZON_DAYS 5, LIQUIDATE_DAY
     27, SELL_ALL_AFTER 27, labor model, risk policy (band = measured spread;
     BUY iff net - band > 0). Appears in the reason trace.
  6. HARD-CODED HEURISTIC (self-prediction inside the DO_NOTHING branch only;
     never decision bounds): legacy buy/sell gates and PLAN targets. The
     harness oracle one_recent is the only other use of the sheep rule bounds
     and is never an evaluator input.

## 4. Probe results (all assertion-based, no fallback)

  A   BUY_ANIMAL SHEEP, day 16, herd 4/4, backlog 0, money 3000
      -> BUY  net +227.3  band 1.2
      Placement pipeline open: the candidate is placed next day and gains one
      extra wool event vs the gate-compensated alternative (WOOL 102 vs 97).
  B   BUY_ANIMAL SHEEP, day 22, herd 8/6, backlog 4, money 700
      -> DO_NOTHING  net -615.1
      Backlog never clears before season end; placement 32 > season -> zero
      production; branch_diff = 0.0; direct + capital + labor bind.
  C   Seed-38 coupling, day 14, herd 6/6, backlog 1, money 778
      -> DO_NOTHING  net -3418.8  band 0.4  (no fixed verdict; coupling shown)
      Gate events differ between branches (cash-path lockout), capital term
      positive, labor saturation measured, downstream >= 0, reason trace
      attributes drivers, mutation variants weaken the refusal, and the static
      scan finds no seed-38 rule. The corrected facts (buying arm scored 64,858
      vs refusal 55,657 on seed 38) are honored: the probe asserts COUPLING IS
      REPRESENTED, never a fixed verdict.
  D1  BUY_FEED WHEAT, day 12, money 500, herd 4/4, shed wheat 0, qty 12
      -> BUY  net +5808.7
      Money-constrained feed gate cannot fund its 12/day ceiling, so the
      candidate feed is NOT compensated and converts directly into animal
      production (WOOL 144 vs 120).
  D2  BUY_FEED WHEAT on the post-refusal seed-38 state (money 778)
      -> BUY  net +1115.5
      Wheat-alone is not categorically refused; value is state-driven.
  E1  BUY_FERT, day 12, young berry rows, fert price 90, qty 4
      -> DO_NOTHING  net -195.9  band 1.8
      Near-neutral: |net| is well below the 360 direct spend. The first harvest
      fires before the fertilize window closes, so coverage is ~0; uniform
      mechanism, no categorical fert rule.
  E2  BUY_FERT, day 24, high price 130, rows already fertilized
      -> DO_NOTHING  net -673.3
      Genuinely negative from measured price and timing terms.
  F   BUY_ANIMAL SHEEP, capacity-constrained (shed near dump, slow placement)
      -> DO_NOTHING  net -283.3
      Capacity term present; placement backlog 5 at 0.5/day never clears.
  G   BUY_ANIMAL SHEEP, tight cash 700, gates about to fire
      -> DO_NOTHING  net -13815.8
      Capital term measured (rate 1.67/day x 15 days = 12,500 on the 500
      direct); buying crowds out the feed/fert gates (feed_bought 171 vs 180).
  H   BUY_ANIMAL SHEEP, labor-saturated (low execution 0.55)
      -> DO_NOTHING  net -304.3
      Labor term binding with measured saturation (sat 0.67).
  I   4 competing candidates (sheep/wheat/fert/berry-seed)
      -> ranked strictly by net_value; every candidate through the same machinery.
  J   BUY_ANIMAL SHEEP, short price history (2 days)
      -> DO_NOTHING  net -220.3  band 12.0
      Band is measured (12.0 vs 0-2 elsewhere), not a fixed margin; AMBIGUOUS
      whenever the band spans zero, decisive otherwise.

Runtime: 13.47 ms/call over 20 calls on the 1.6 vCPU / 6.5 GiB envelope;
worst-case day (one candidate x 24 hours) = 323 ms/day. Well inside budget.

## 5. Findings

F1  Placement-pipeline timing is the sheep signal. When the unplaced backlog is
    empty, buying today places the animal a day earlier and adds one harvest
    event before season end (Probe A). When a backlog exists, the candidate
    gains nothing and the legacy gate paces the purchase, so the primitive
    correctly says DO_NOTHING (Probes B, F).

F2  The DO_NOTHING baseline is the current agent, so the primitive measures
    MARGINAL timing/cash value, not fleet-size policy. When the legacy animal
    gate would buy the same animal anyway, the purchase is count-compensated and
    the evaluator approves only the timing edge (or refuses it). The validated
    sheep rule won on seed 38 by reducing fleet size (6-8 vs 12) - a POLICY
    change that is out of scope for a two-branch marginal evaluator. The report
    flags this as a scope boundary, not a defect.

F3  Legacy refusal regions coincide with genuinely negative marginal value.
    At herd PLAN (12 sheep + 6 cows = 18 animals) the feed gate ceiling
    (12 wheat/day) starves the herd, so an extra animal is feed-negative; after
    day 24 the season is too short. A grid scan over day/money/herd/backlog
    found no synthetic state where the legacy gate refuses a sheep but marginal
    value is positive. The evaluator therefore never re-introduces sheep beyond
    the current agent's own buying - it is safe by construction.

F4  Feed is the largest lever. Probe D shows that under a money-constrained feed
    gate, an upfront wheat purchase converts directly into production (net
    +5,808). This is the one category where the primitive is strongly positive
    and is consistent with the landed wheat-gate work in the baseline.

F5  Fertilizer is uniformly state-driven and marginal-negative at realistic
    prices under the env mechanic (state.py _plant_schedule: the fertilized
    bonus is +1 unit on the FIRST harvest only, and it must be applied before
    that harvest). No categorical fert-is-bad rule exists; the evaluator simply
    measures price, coverage, capital and labor (Probe E).

F6  The capital and labor terms are non-trivial and state-measured. Probe G
    shows capital can dominate (12,500 on a 500 direct cost when cash is scarce);
    Probe H shows labor saturation scaling from measured execution ratios. Both
    are required for the refusal to be correct in tight states.

F7  Uncertainty is measured, not assumed. Probe J widens the band (12.0) under a
    short price history and yields AMBIGUOUS, while stable states carry bands of
    0-2 and produce decisive verdicts.

## 6. Static hidden-rail audit

A text scan of evaluation_probe.py forbids day<=k sheep bounds, MAX_/BUY_UNTIL
style thresholds, unplaced-fraction thresholds, momentum terms, and any
tests/replays/opponent import. The scan passed: the evaluator module contains no
hard-coded decision heuristics and imports no replay/opponent data.

## 7. Oracle comparison (reference only)

The harness oracle one_recent reproduces the validated sheep rule bounds
(day<=22, unplaced fraction, momentum) and is used only to label the comparison.
It is never an evaluator input. Matching it is not a success criterion and was
not required to be matched; the probes validate the machinery instead.

## 8. Seed-38 coupling analysis (corrected facts)

The corrected facts from WP_SHEEP_DYNAMIC_POLICY_VALIDATION_REPORT.md
(buying 64,858 > refusal 55,657; no fixed verdict) are honored. Probe C verifies
that the evaluator represents the cash-path coupling that made seed 38
distinctive: the two branches diverge in gate events, capital, labor, downstream
and the reason trace, with no seed-38 rule present.

## 9. Regression suite

All 8 files in tests/ pass on the unchanged baseline:
  test_allocation_logic, test_navigation_parity, test_market_parity,
  test_coord_state, test_coord_projection, test_strategy_parity,
  test_planner_behavior, test_valuation_logic.
Production modules (src/...) are byte-identical to HEAD 2d6c214 (git diff empty).

## 10. Architectural verdict

The BUY-side decision primitive is sound, attributable, generic and SAFE as a
gate-refinement layer: it can say BUY (Probes A, D), DO_NOTHING with per-term
traces (Probes B, E-H, J), and AMBIGUOUS under uncertainty (Probe J). Every
decision is a function of state, constraints, measured forecasts and the
explicit mandate formula. It cannot re-introduce over-buying because its
baseline is the current agent, and it would not reproduce the sheep rule's
fleet-size reduction - that is a POLICY decision outside the primitive's scope.

Integration recommendation for the authorized implementation phase: place the
evaluator inside src/coord/evaluation.py behind the COORD_LAYER / COORD_BUY
toggle in main.py, run it before the legacy buy gates as a refinement layer,
keep fleet-size targets PLAN/legacy-driven, and re-run this harness plus the
regression suite after integration. No production change was made in this phase.

## Artifacts

  research/evaluation_probe.py              read-only evaluator prototype
  research/run_shadow_validation.py         probe harness (A-J, runtime, scan)
  research/harness_output.txt               full run transcript
  BUY_SIDE_DECISION_PRIMITIVE_ARCHITECTURE_VERIFICATION.md  (prior phase)
  BUY_SIDE_DECISION_PRIMITIVE_VALIDATION_DESIGN.md          (prior phase)
  BUY_SIDE_DECISION_PRIMITIVE_RESEARCH.md                   (prior phase)

All probes passed (assertion-based, no fallback). Awaiting implementation
authorization.