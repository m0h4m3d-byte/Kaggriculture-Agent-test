# BUY-SIDE DECISION PRIMITIVE — ARCHITECTURE AND INTERFACE VERIFICATION

Phase: ARCHITECTURE / INTERFACE VERIFICATION (research only). No code. No
production modification. No import change. No toggle change. No file moves.
No commit. No push. No implementation was started.

This report verifies that the proposed BUY-side decision primitive (the
two-branch economic evaluator designed in
BUY_SIDE_DECISION_PRIMITIVE_VALIDATION_DESIGN.md) can be integrated later
into this codebase WITHOUT breaking projection, ledger/state, allocation,
valuation, planner/strategy ownership, the main runtime, or the parity
suite. It ends with a STOP: no implementation may begin without explicit
authorization.

---

## 0. Executive Summary

1. The integration point is real and safe. The coordinator already runs an
   advisory read-side at h0 in `src/main.py` (lines 90-123) under
   `COORD_LAYER`. The BUY evaluator slots into that same block as an
   ADDITIVE, gated, advisory reader. It produces NO orders and NO jobs, so
   the byte-identical parity contract is structurally preserved.
2. Every input the evaluator needs already exists as a pure, read-only
   interface: `EconomicState` (state), the self-prediction functions in
   `src/coord/projection.py`, the valuation helpers in
   `src/coord/valuation.py`, and `allocate(...).shadow_price` in
   `src/coord/allocation.py`. No production interface must change for the
   evaluator to exist.
3. One architectural fact must be recorded: the sell-side projection
   horizon is `HORIZON_DAYS = 5`, but a BUY decision must see the
   candidate's FULL-SEASON consequences (a sheep bought on d14 produces
   WOOL through d29). The evaluator therefore needs its own day-by-day
   branch simulation to `SEASON_END_DAY`, built BY CALL on the existing
   pure functions, never by copying their logic. This is feasible and safe;
   it is the only genuinely new machinery.
4. The seed-38 cascade is representable by the same three general signals
   (cash path, labor displacement, downstream timing) with NO
   seed-38-specific code. The corrected evidence (buying scored 64,858 vs
   refusal 55,657 on seed 38) means the probe tests COUPLING
   REPRESENTATION, not a fixed verdict.
5. The sheep rule (`one_recent`, day-22, unplaced ceilings, 3-day momentum)
   remains the acceptance ORACLE only. It is never an evaluator input.
   Notably, the economically-viable last sheep buy day (22) is a DERIVED
   constraint of the env schedule (placement ~1 day + first_yield 6 = first
   event day 29 = season end), so the evaluator must reach the same
   boundary from arithmetic, never from a copied rule.
6. All residual risks are labeled: the labor op-class measurement gap, the
   branch-simulation model-form error, the uncertainty-band calibration,
   the runtime cost under the 1.6 vCPU envelope, and the risk-policy choice.
   Each is a documented, explicit open item for the shadow-validation phase,
   not a hidden rail.

---

## 1. Scope and Constraints Honored

This phase honored the following strict boundaries:

- NO implementation: `src/coord/evaluation.py` was NOT created.
- NO production module was created, modified, moved, or deleted.
- NO import was added to any production module.
- NO toggle was changed (`COORD_LAYER=False`, `COORD_SELL=False`).
- NO file was moved or deleted (reports, replays, submissions untouched).
- NO commit and NO push. Git baseline is unchanged.
- The sheep rule is treated as evidence/baseline only.
- Seed 38 is treated as a mandatory coupling probe, not an outlier.
- The six-way classification is applied to every decision-relevant input.
- The competition envelope (100 MiB, 8 GiB HDD, 6.5 GiB RAM, 1.6 vCPU,
  runtime under `/kaggle_simulations/agent/`) is respected in the design
  sizing.

---

## 2. What Was Verified (Codebase Facts)

### 2.1 The runtime wiring (`src/main.py`)

- `Agent.__call__` builds `market` orders via
  `MarketEngine.build_orders(...)` (line 73), then planner jobs (75-76).
- Under `if coord_cfg.COORD_LAYER:` (line 77) the coordinator:
  - records the action BEFORE the read (line 89, so the projection knows
    today's committed sells),
  - at `hour == 0` only (line 90): builds `EconomicState`, builds the
    projection, records history, builds the Stage-2 valuation (100-103),
    builds the Stage-3 allocation (120-123),
  - under `COORD_SELL` appends reconciled EXIT directives to `orders`
    (124-143). `COORD_SELL=False` by default, so this never fires.
- The action output (144-149) is `{farmer, hands, market}`. The
  coordinator never writes to `jobs` or `actions`; it only ever appends to
  `orders` under `COORD_SELL`.
- VERIFIED: an advisory evaluator added inside the same h0 block, gated by
  its own toggle and writing ONLY to the registry, cannot change the action
  stream. The parity contract is preserved by construction.

### 2.2 The read-side interfaces (`src/coord/`)

- `state.py`: `EconomicState` is a frozen dataclass of source-tagged values
  (measured / derived / configuration). It carries day, hour, money,
  shed, seeds, in_transit, market_prices, market_inventory, shed
  occupancy/headroom, feed demand/gap, crop_tiles and animal_tiles WITH
  their derived schedules, placed_herd, price_direction, alternatives
  (next_land_cost, next_hire_cost, seed_costs). `CoordRegistry` records
  measured history: price_history, h0_money, h0_shed, arrivals_by_day,
  scheduled_arrivals, planted_by_day, plus helpers `execution_ratio`,
  `measured_rate`, `measured_spread`, `price_at`, `planting_rate`,
  `farm_cash_rate`, `current_arrivals`. `_plant_schedule` / `_animal_schedule`
  are pure functions that produce the exact future production events from a
  tile dict.
- VERIFIED: every input the evaluator needs is either a state field or a
  registry measurement. No new observation parsing is required.
- `projection.py`: pure self-prediction functions - `_feed_buy_qty`,
  `_fert_buy_qty`, `_animal_buy_qty` / `_projected_buys`, `_policy_sales`,
  `_milk_classification`, `_projected_price`, `price_confidence`,
  `_projected_fert`, `_trend_estimate`. All are deterministic reads with no
  side effects.
- VERIFIED: the evaluator can call these by call for both branches. This
  satisfies the design's reuse-by-call contract (validation design section
  5.2).
- `valuation.py`: `value_flows` produces the per-item pool valuation;
  `_expected_price_k`, `_discard_risk`, `_cash_rate`, `market_price`,
  `MARKET_PARAMS`, `PRICE_FLOOR`, `confidence_label`. Pure reads.
- VERIFIED: the evaluator reuses these for the two-point price mechanism
  and for the measured cash rate.
- `allocation.py`: `allocate(state, valuation, projection)` returns
  `Allocation` with `shadow_price` (the LP dual of the shed slot, 0 when
  the shed is not scarce). Pure read.
- VERIFIED: the evaluator's capacity term reuses `allocate(...).shadow_price`
  by call. This is the stable interface listed in the validation design
  (section 20.4).
- `config.py`: `HORIZON_DAYS=5`, `SEASON_END_DAY=29`, `LIQUIDATE_DAY=27`,
  `ENV_CROPS`, `ENV_ANIMALS`, `ENV_LAND_*`, `ENV_FIB`, `DAY_SLOTS`,
  `DEPOSIT_SLOT`, `SOURCE_*`, `COORD_LAYER=False`, `COORD_SELL=False`.
- VERIFIED: the evaluator needs no new configuration; it reads the env spec
  tables verbatim (class-1 observed facts).

### 2.3 The ownership modules (`src/economy.py`, `src/strategy.py`, `src/planner.py`)

- `economy.py`: `MarketEngine.build_orders` owns all BUY/SELL/HIRE/LAND
  order decisions (the legacy gates). `_sell` owns sell gates. All are
  Stage-3-protected: the evaluator never consults or modifies them; their
  gates enter ONLY as self-prediction inside the DO_NOTHING branch (the
  honest counterfactual baseline), via the projection's self-prediction
  functions.
- `strategy.py`: day-phase gates (seed windows, land due, hire target,
  animal buy window, sell days, liquidation). Pinned by
  `test_strategy_parity.py`. The evaluator does not read these gates; the
  strategy remains the decision owner until an authorized transfer stage.
- `planner.py`: `FarmPlanner` owns the field job queue and dispatch. The
  evaluator does not read or modify it. The planner's measured behaviors
  (daily watering, feeding, care; ~20 steps/day/worker capacity) are the
  basis for the labor-term measurement, read only through the registry.
- VERIFIED: planner/strategy ownership is untouched; the evaluator is
  purely additive.

### 2.4 The parity suite

The regression suite is the 8 plain-python scripts (no pytest config):
`test_allocation_logic`, `test_navigation_parity`, `test_market_parity`,
`test_coord_state`, `test_coord_projection`, `test_strategy_parity`,
`test_planner_behavior`, `test_valuation_logic`. Two of them
(`test_coord_state`, `test_coord_projection`) explicitly assert the
COORD_LAYER ON vs OFF byte-identical action stream.
- VERIFIED: as long as the evaluator emits no orders and no jobs and is
  gated OFF by default, these tests cannot observe it. Any future
  evaluator test must run in the isolated test environment, never by
  altering production behavior.

---

## 3. Where the BUY Evaluator Must Live (Architecture Determination)

Determination: a NEW additive module `src/coord/evaluation.py`, isolated
and read-only. This is the only location that satisfies ALL of:

- reuse-by-call of `projection` / `valuation` / `allocation` without
  circular imports (it imports them; they do not import it),
- access to `EconomicState`, `CoordRegistry`, the env spec tables, and the
  self-prediction functions,
- OFF-by-default via module-level toggles mirroring the existing parity
  pattern (`COORD_LAYER`, `COORD_SELL`),
- no change to any Stage-3-protected module.

Module-level toggles (both default False, matching the parity-guard
pattern):

- `EVALUATION_ENABLED = False` - the module's master gate. When False, no
  evaluator function is ever called by production.
- `COORD_BUY = False` - the future DECISION-authority execution toggle
  (mirror of `COORD_SELL`). Stays False through the shadow-validation
  phase; the evaluator remains advisory even when enabled.

Integration point (future, gated, only when the decision authority is
authorized): inside the `if coord_cfg.COORD_LAYER:` h0 block of
`src/main.py`, AFTER the Stage-3 allocation build. The block would, under
`coord_cfg.COORD_BUY and EVALUATION_ENABLED`, enumerate the legal candidate
actions from the current state, call `evaluate_action(...)` for each, and
store the `ActionValuation` results in the registry
(`registry.h0_evaluations[day]`, `registry.last_evaluation`). It would
NEVER append to `orders` or `jobs`. The decision authority that turns a
recommendation into an order is a SEPARATE future stage, gated by
`COORD_BUY`, and is NOT part of this primitive.

Why this preserves every invariant:

- No production module is modified to EXIST; the evaluator is additive.
- With both toggles False the block is dead code; parity is byte-identical.
- The evaluator is read-only by contract: it takes state+registry+
  projection and returns a value; it has no handle to orders, jobs, or the
  planner.

---

## 4. Inputs the Evaluator Requires

`evaluate_action(state, registry, projection, candidate)` requires exactly
the inputs that already exist:

- `state: EconomicState` - day, hour, money, shed, seeds, market prices,
  crop/animal tile schedules, placed_herd, alternatives, feed_gap_today,
  shed_occupancy/headroom. Source: `build_economic_state(obs, registry)`.
- `registry: CoordRegistry` - measured price history, h0 money series,
  arrival/execution series, planted_by_day. Source: the coordinator's
  existing record path.
- `projection: Projection` - the existing 5-day shed/ledger projection.
  Used for the sell-side lookahead and for the shed shadow price; the BUY
  branch simulation runs beyond the projection horizon to the season end by
  calling the same pure functions.
- `candidate: ActionCandidate` - the candidate descriptor:
  `kind in {BUY_ANIMAL, BUY_SEED, BUY_FEED, BUY_FERT, HIRE, BUY_LAND}`,
  `item`, `qty`, `direct_cost`, `note`. The descriptor carries NO maximum
  count, NO until-day, NO price bound, NO fixed schedule (class-6
  forbidden).

The evaluator's own derived inputs (all measured or derived, never
hard-coded rails):

- Placement rate (group 3, to be formalized): recent placed animal tiles
  over the last 3 days, from `state.animal_tiles[].placed_day`.
- Farm cash rate (group 3): `registry.farm_cash_rate()` / `_cash_rate`.
- Labor execution fraction per crop (group 3, exists): `registry.execution_ratio`.
- Labor execution per operation class (feed/care/collect/place/water)
  (group 3, GAP): NOT yet measured - flagged as the primary measurement
  open item.
- Shed shadow price (group 3): `allocate(...).shadow_price`.
- Price forecast + confidence (group 3): `_projected_price`,
  `price_confidence`.

---

## 5. Outputs the Evaluator Must Return

Contract (`ActionValuation`):

- `branch_buy` and `branch_nothing` - projected gross terminal cash under
  each branch (candidate upfront EXCLUDED from `branch_buy`; it is the
  `direct_cost` term, deducted exactly once).
- `direct_cost` - the candidate's upfront cost.
- `capital_cost` - upfront x measured farm cash rate x time-to-value.
- `labor_cost` - the candidate's own job displacement x measured step
  value x measured labor saturation.
- `capacity_cost` - shed units x measured shed shadow price (0 when not
  scarce).
- `downstream_effects` - the induced buy-gate labor/timing coupling (the
  seed-38 class): gate purchase deltas between branches x per-unit labor x
  step value x saturation.
- `risk_band` - the measured spread of the estimate (uncertainty model,
  section 7).
- `net_value` - the MV formula of the mandate.
- `recommend` in {BUY, DO_NOTHING, AMBIGUOUS}.
- `reason` - a one-line attribution.
- `trace` - the per-term breakdown, every term labeled with its class.

The decision rule (validation design section 4.3):

- BUY if net_value - band > 0.
- DO_NOTHING if net_value + band < 0.
- AMBIGUOUS otherwise. No fixed margin, no fallback; a failure surfaces as
  AMBIGUOUS with a FAILURE flag and the trace preserved.

---

## 6. Opportunity Costs - Measured Sources

- CASH: measured farm cash rate (registry.h0_money series); term =
  upfront x rate x time-to-value. Zero when the cash is not growing
  (measured). Time-to-value = days from buy to the candidate's first
  realized production event (derived from the env schedule + measured
  placement rate).
- LABOR: measured labor saturation = max(0, 1 - avg measured execution
  ratio); measured step value = (cash rate x money) / (hands x steps per
  hand-day). The steps-per-hand-day constant (~20, planner capacity) is a
  documented, labeled operating assumption (class 5). The candidate's own
  jobs (feed/care/place/plant/water/collect) are derived from the planner's
  op granularity (class 5, labeled). The op-class execution measurement is
  the flagged open item.
- CAPACITY: shed shadow price via `allocate(...).shadow_price` (reuse by
  call). 0 when the shed is not scarce. The candidate's shed units (animal
  or feed/fert stock) are priced at that shadow.

No term carries a tuned weight: every term enters the MV formula with
weight 1.0 (true subtraction). Term-excision tests must show that removing
each term changes MV by exactly that term (the double-counting guard).

---

## 7. Uncertainty Model

- The band is the spread of the MV estimate, measured from the model's own
  variance sources, never a fixed fraction of value (class-5 labels only):
  - price-forecast variance: (1 - price_confidence) x the candidate's gross
    revenue exposure;
  - arrival/execution variance: `registry.measured_spread` of the involved
    items;
  - capital-rate variance: measured spread of the daily h0-money series.
- The band is the comparison object in the decision rule (section 5); there
  is NO fixed epsilon.
- The band-to-decision resolution when the band covers zero is the LABELED
  risk policy (utility curvature + band-width policy), a class-5 choice to
  be made explicitly at the decision-authority stage - never hidden.
- An unmeasured forecast (no confidence) yields a band at least as wide as
  the exposure: the honest result is AMBIGUOUS, not a guess.
- Calibration of the band (band-calibration probe, validation design
  section 17) is an E-probe of the shadow-validation phase, offline only.

---

## 8. Read-Only and OFF-by-Default - The Parity Proof

- Both toggles default False; production never imports the module while
  they are False.
- Even when EVALUATION_ENABLED is True, the evaluator writes ONLY to the
  registry (`h0_evaluations`, `last_evaluation`) - the same pattern the
  Stage-2 valuation and Stage-3 allocation already use. It has no path to
  `orders`, `jobs`, or the planner.
- `COORD_BUY` stays False through shadow validation. Decision authority
  (selecting among candidates) and execution authority (issuing orders)
  remain where they are today: the legacy gates own both.
- Therefore: the parity tests (`test_coord_state`, `test_coord_projection`,
  and the market/strategy/planner/navigation parity suite) cannot observe
  the evaluator. Byte-identical action streams are preserved.

---

## 9. Decision From Value, Not From Rails - The Six-Way Audit

Every decision-relevant input is assigned exactly one class:

| Input | Class | Role in the evaluator |
|-------|-------|----------------------|
| Animal costs, seed costs, land costs, fib hire curve | 1 OBSERVED FACT | direct-cost basis; verbatim from spec |
| Production schedules, products, ongoing inputs | 1 OBSERVED FACT | candidate event derivation |
| Market curves per commodity | 1 OBSERVED FACT | price forecast + marginal response |
| Shed 100, pasture/coop geometry, season end 29 | 1 OBSERVED FACT | capacity/termination arithmetic |
| Placement feasibility arithmetic (place ~1 day + first_yield = last event day 29) | 2 DERIVED CONSTRAINT | the last economically-viable buy day emerges from the schedule |
| Placement rate, execution ratios, cash rate, planting rate | 3 MODEL OUTPUT | opportunity-cost terms (measured) |
| Price drift + confidence | 3 MODEL OUTPUT | revenue forecast |
| Shed shadow price | 3 MODEL OUTPUT | capacity term |
| day, money, shed, seeds, backlog, tiles, queue depth | 4 STATE VARIABLE | branch initial states |
| HORIZON_DAYS 5, LIQUIDATE_DAY 27, SEASON_END_DAY 29 | 5 POLICY ASSUMPTION | shared operating frame for both branches |
| Steps-per-hand-day, labor op step costs, risk curvature, band policy, tie-break policy | 5 POLICY ASSUMPTION | labeled engineering choices, appear in the trace |
| Legacy gates (feed/seed/fert/animal/sell) | 6 HARD-CODED HEURISTIC | self-prediction inside DO_NOTHING ONLY; never decision bounds |
| Sheep rule bounds (day 22, unplaced ceilings, 3-day momentum) | 6 HARD-CODED HEURISTIC | acceptance ORACLE ONLY; never an input |
| Any MAX count, UNTIL_DAY, fixed price bound as a decision bound | 6 HARD-CODED HEURISTIC | FORBIDDEN - STOP condition |

The audit verdict: the decision path uses only groups 1-5. No group-6 value
determines a decision. The residual risk is hidden group-5 values
(unlabeled policy choices); the labeling rule converts any such discovery
into a STOP, per the design.

The one number that LOOKS like the sheep rule (day 22 as the last sheep buy
day) is provably DERIVED: a sheep bought on day d is placed by ~d+1 and
first produces WOOL on day d+7; d+7 > 29 is impossible, so d = 22 is the
arithmetic boundary of the env schedule (group 2). The evaluator must NOT
contain `day <= 22` as a rule; it must reach the same refusal because the
candidate's production schedule is empty beyond day 29. A unit test must
prove the refusal moves when the schedule is mutated (schedule-shift
probe), which is exactly the failure-detection the design mandates.

---

## 10. Seed 38 - The Mandatory Coupling Probe

Corrected facts (from WP_SHEEP_DYNAMIC_POLICY_VALIDATION_REPORT.md,
superseding the earlier reading in the validation design section 10):

- Baseline cap-12 arm (BUYING the d14 sheep): 64,858.
- Dynamic arm (REFUSING): 55,657. The refusal freed +500 at d14 h2; the
  freed cash crossed the feed-cash gate (d14 h4) and bought +3 WHEAT; the
  added wheat work shifted PICKUP +6 / WATER +10; the labor shift moved
  melon d24 (14 vs 9), strawberry d28 (11 vs 9), d29 (17 vs 14); product
  totals nearly cancel (strawberry +5, melon -5, wheat +2, fert +10) but
  the cash-timing cascade compounds to -9,201 by day 29.
- Economic conclusion: on seed 38, BUYING was the better decision. The
  evaluator must therefore NOT encode a refusal at d14.

What the probe requires (unchanged in spirit, corrected in verdict):

- The evaluator must REPRESENT the general coupling: purchase -> cash state
  -> the feed/fert/animal gates re-firing differently -> labor allocation
  -> crop/animal timing -> downstream revenue. The branch simulation does
  this by making the gates cash-aware and by computing the downstream
  labor/timing term from the gate deltas.
- The probe asserts: (1) on a seed-38-like state (tight cash, feed gate
  about to fire), the two branches produce DIFFERENT gate purchases
  (coupling present); (2) the downstream term is nonzero; (3) mutating the
  state (e.g. adding cash so the gate no longer binds) makes the coupling
  disappear (downstream -> ~0); (4) mutating the crop mix or cash profile
  moves the verdict (no fixed refusal); (5) a source scan finds NO
  seed-38-specific constant anywhere.
- The corrected verdict is simply NOT asserted: BUY or AMBIGUOUS on the
  true d14 state is acceptable and honest; a hard-coded refusal is a
  failure either way.

This keeps seed 38 as a mandatory test of the architecture's ability to
see the cash/labor/opportunity-cost coupling, per the requirement, without
misrepresenting the evidence.

---

## 11. The Sheep Rule Is an Oracle, Not Architecture

`one_recent` (buy iff day <= 22 and (unplaced <= 1 or (unplaced <= 2 and at
least one placement in the last 3 days))) is the validated REFERENCE
baseline (envelope: combined +2,760 over 40 seeds, 39/40; pass opponents
+3,196). It is:

- NEVER an evaluator input;
- NEVER graded by whether the evaluator reproduces its thresholds;
- used only to define the acceptance envelope (distribution of decisions +
  terminal cash) that the shadow-validation harness compares against.

The harness compares DISTRIBUTIONS. Agreement on a boundary is irrelevant
and would indicate the bounds were imported. The success signal is that the
evaluator reaches economically-sensible decisions from state + constraints
+ forecast + economic evaluation, and that its distribution falls inside
the validated envelope where the economics justify it.

---

## 12. What Could Break Integration (And How Each Is Avoided)

| Risk | How it is avoided |
|------|-------------------|
| Circular import | evaluation.py imports projection/valuation/allocation; none import it. |
| Parity break | No orders/jobs produced; toggles default False; registry-only storage. |
| Stage-3 ownership violated | Economy/strategy/planner untouched; legacy gates remain the decision owner. |
| Duplicated logic (copy instead of call) | Reuse-by-call contract; static review + unit tests assert the functions are called, not re-implemented. |
| Hidden rail in the descriptor | ActionCandidate has no MAX/UNTIL_DAY/price fields; static scan is a mandated test. |
| Double counting | Term-excision tests: removing a term changes MV by exactly that term. |
| Branch asymmetry | Branch-delta unit test: the ledger difference equals the candidate's declared effects exactly. |
| Runtime cost | Evaluator runs once per day at h0, only when enabled; bounded candidates (6 kinds x 2 branches x ~29 days of small ledger math). Must be MEASURED under the 1.6 vCPU envelope before any enablement. |
| Model-form error | Branch simulation fidelity is calibrated offline on replays (observe-mode comparison) in shadow validation; not assumed. |

---

## 13. Repository Organization Proposal (SUGGESTION ONLY - nothing moved)

Current reality: production in `src/` + `main.py`; tests and research
scripts mixed in `tests/`; all phase reports as untracked root .md files;
replays/submissions gitignored.

Proposed target layout (for a future, authorized reorganization):

- `src/` + `main.py` + `requirements.txt` - production/runtime (the
  submission package root; must stay small, < 100 MiB).
- `src/coord/` - reusable decision infrastructure (state, projection,
  valuation, allocation; future evaluation).
- `tests/` - unit + parity + isolated probe tests (plain python scripts).
- `tests/run_*.py`, `tests/analyze_*.py`, `tests/validate_*.py`,
  `tests/opponents.py`, `tests/monolith_ref.py` - research/validation
  harness scripts (kept with the tests they drive).
- `docs/reports/` - the phase reports/evidence currently at the root
  (moved later, only with authorization; they stay untracked until then).
- `replays/` (gitignored) + `tests/benchmark_*.csv` (gitignored) - offline
  replay/research data.
- `submissions/` (gitignored) - historical submission archives.
- `tools/` (proposed) - the tar.gz packaging script for the submission
  bundle, so the repo is never confused with the submission package.

This is a proposal only. No directory or file is moved in this phase.

---

## 14. Competition Constraints Check

- Submission <= 100 MiB: the evaluator is ~1 module of pure Python; it is
  packaged only when the decision authority is authorized. It adds
  negligible size.
- 8 GiB HDD / 6.5 GiB RAM: the evaluator holds only the EconomicState +
  registry in memory; no large artifacts.
- 1.6 vCPU: the evaluator is h0-only, bounded iterations, small ledgers.
  The runtime measurement is a mandatory precondition before enablement.
- Runtime under `/kaggle_simulations/agent/`: the repo is NOT the
  submission; the packaging step selects exactly `main.py` + `src/`.
  Nothing in this phase touches packaging.

---

## 15. Proven vs Assumed (Honest Ledger)

PROVEN (by code inspection + prior accepted evidence):

- The integration point exists and is safe (section 2.1, 8).
- Every required input exists as a pure read interface (section 4).
- Reuse-by-call of projection/valuation/allocation is structurally possible
  (section 2.2).
- Parity is preserved by construction (section 8).
- The seed-38 cascade is representable by general signals with no
  seed-38-specific code (section 10).
- The sheep-rule boundary (day 22) is derivable arithmetic, not imported
  policy (section 9).
- Planner/strategy ownership and the legacy decision authority remain
  untouched (section 2.3).

ASSUMED / OPEN (must be resolved in the shadow-validation phase, not now):

- Fidelity of the full-season branch simulation (model-form error) -
  calibrate offline on replays.
- Labor op-class execution measurement (feed/care/collect/place/water) -
  the primary measurement gap.
- Marginal step value and steps-per-hand-day constants (class-5 labels;
  fixed before any run, never tuned to fit seed 38).
- Uncertainty-band calibration (band-calibration E-probe).
- Runtime cost under 1.6 vCPU (must be measured before any enablement).
- Uniform quality across action classes beyond sheep (seeds/feed/fert/
  hire/land remain unproven).
- The risk policy (curvature + band-width) - an explicit decision-stage
  choice, not a hidden default.

---

## 16. Implementation Preconditions (Before Any Authorization)

1. Review and approve this verification.
2. Resolve the branch-simulation design to the level of the shadow
   validation: the exact reuse-by-call list, the two-branch daily ledger
   model, and the MV term definitions, as a written contract.
3. Agree the isolated test list: branch-delta, term-excision, no-rail
   source scan, OFF-by-default, read-only, uniformity, sheep/wheat/fert
   probes, seed-38 coupling probe (with the corrected verdict), mutated
   variants.
4. Agree that the sheep rule is the acceptance oracle only, and that the
   harness grades distributions, not boundaries.
5. Confirm the 8-file regression suite stays green at every step and that
   all probes run only in the isolated environment.

---

## 17. Git / Filesystem State at Report End

- HEAD: 2d6c2143656be86e07200818e803c3b74f59615e
- Tag: stage-3-final present and untouched
- Commits/pushes: none
- Files created: this report (untracked)
- Files modified/moved/deleted: none in the repo
- Production modules: unmodified
- Decision sequence position: OBSERVATION -> HYPOTHESIS -> CONTROLLED
  VALIDATION -> EVIDENCE -> ARCHITECTURAL REVIEW -> RESEARCH DESIGN ->
  VALIDATION DESIGN -> ARCHITECTURE/INTERFACE VERIFICATION (this document)
  -> AUTHORIZATION (pending) -> IMPLEMENTATION -> SHADOW VALIDATION ->
  COMPETITIVE VALIDATION

---

## 18. STOP

Per the binding instruction: implementation must NOT begin automatically.
The report above determines that the proposed BUY-side decision primitive
is architecturally integrable without breaking projection, ledger/state,
allocation, valuation, planner/strategy ownership, the main runtime, or the
parity suite - subject to the labeled open items. Nothing has been
implemented. Creation of `src/coord/evaluation.py`, any production change,
and any commit are BLOCKED until the reviewer issues explicit
authorization.