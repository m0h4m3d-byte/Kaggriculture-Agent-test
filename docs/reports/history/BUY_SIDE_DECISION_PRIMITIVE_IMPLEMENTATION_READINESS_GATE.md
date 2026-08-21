# BUY-SIDE DECISION PRIMITIVE - IMPLEMENTATION READINESS GATE

Status: IMPLEMENTATION READINESS GATE (architectural / verification only - no implementation, no commits, no production change)
Baseline: HEAD 2d6c2143656be86e07200818e803c3b74f59615e, tag stage-3-final
Date: 2026-08-20
Evidence base: BUY_SIDE_DECISION_PRIMITIVE_SHADOW_VALIDATION_REPORT.md + research/ harness + production source read at HEAD

Authorization boundary (Section 19): CONDITIONALLY READY - SPECIFIC BLOCKERS REMAIN

The gate answered the mandated question. The validated BUY/DO_NOTHING/AMBIGUOUS
primitive CAN be implemented as a generic, state-derived, read-only production
capability - with no hidden hard-coded rails, no decision duplication, no
behavioral coupling, no parity regression, and no unsafe assumptions - PROVIDED
the four conditions in Section 19 are honored. Two conditions are
authorization-scope (integration wiring must stay a refinement layer; HIRE and
BUY_LAND benefit models must be completed before those candidates activate) and
two are implementation-phase acceptance checks (regression + shadow harness
re-run, hidden-rail static scan, runtime re-measure). No decision-determining
Class-6 parameter exists, so the hard `NOT READY` rule does not fire; the
conditions are specific and actionable, so unconditional READY is not claimed.

## 1. Purpose and method

This gate verifies, BEFORE any code is written, whether the BUY-side decision
primitive validated in the shadow phase (research/evaluation_probe.py) can move
into production as `src/coord/evaluation.py` without violating the repository's
architecture: parity, read-only semantics, genericity, attribution, and the
submission boundary. The gate is read-only: it audits production source, audits
the harness, builds the complete parameter inventory, and produces a readiness
verdict. It creates no production files, moves nothing, and commits nothing.

Method: (1) read the full production surface (src/economy.py, src/main.py,
src/planner.py, src/strategy.py, src/coord/{config,state,projection,valuation,
allocation}.py), (2) read the shadow harness (research/evaluation_probe.py,
research/run_shadow_validation.py) and its report, (3) verify git state,
(4) classify every evaluator input six ways, (5) audit each shadow-validation
fix against production, (6) assess the baseline-contamination question,
(7) derive the integration contract, (8) emit the checklist and the single
authorization verdict.

## 2. Scope and guardrails

- NO implementation of src/coord/evaluation.py. NO new production file.
- NO modification of any file under src/ or tests/. NO repository re-organization.
- NO commit, NO push, NO tag change. HEAD and stage-3-final stay as they are.
- The only new artifact of this gate is this report (untracked).
- Production behavior must remain byte-identical: git diff empty at the end.

## 3. The question

Can the validated BUY/DO_NOTHING/AMBIGUOUS primitive be implemented as a generic,
state-derived, read-only production capability:

1. without hidden hard-coded rails (no sheep limits, no day-22, no commodity
   magic numbers, no opponent/leaderboard/seed/replay data in the evaluator),
2. without decision duplication (the evaluator must not re-implement gates the
   legacy already owns - it must refine, not shadow-decide twice),
3. without behavioral coupling (the DO_NOTHING counterfactual must not silently
   bake the legacy policy into the verdict),
4. without parity regressions (OFF means byte-identical stage-3 behavior),
5. without unsafe assumptions (every decision input attributable and measured,
   or a labeled policy assumption),

and is the repository ready to receive it as a single additive file behind a
toggle?

## 4. Capability separation (A / B / C)

Every finding in this gate is assigned to exactly one capability class.

### A. Shadow / harness-only capability (research/, untracked)

- research/evaluation_probe.py - the primitive prototype: ActionCandidate,
  evaluate_action, _derive_effects, _simulate_branch, _branch_initial,
  _placement_rate, _labor_saturation, _step_value, _shed_shadow_price,
  _legality, _time_to_value, _downstream_effects, _uncertainty_band.
- research/run_shadow_validation.py - the probe harness: probes A-J, the
  one_recent oracle, mk_registry/mk_state/mk_crop/mk_animal builders,
  PRICE_DRIFT, DEFAULT_PRICES, runtime measurement, hidden-rail static scan,
  classification table.
- Research-model parameters that exist ONLY here: LABOR_STEPS,
  STEPS_PER_WORKER_PER_DAY, SELL_ALL_AFTER, the placement-rate fallback 1.0,
  the risk policy (band; BUY iff net-band>0). These are class-5 policy
  assumptions of the harness (documented in the probe module docstring).

A is NOT B and NOT C. Fixing the harness never fixes production. Section 5
audits exactly this.

### B. Existing production capability (src/coord/*, OFF by default, read-only)

Already in the repository and green at HEAD:

- coord/config.py - COORD_LAYER=False, COORD_SELL=False (parity gates);
  SEASON_END_DAY=29, LIQUIDATE_DAY=27, HORIZON_DAYS=5, TREND_WINDOW_DAYS=3,
  PRICE_* windows/scale, SHED_BUDGET, DAY_SLOTS, DEPOSIT_SLOT, SOURCE_*,
  ENV_CROPS, ENV_ANIMALS, ENV_LAND_ORDER, ENV_LAND_COSTS, ENV_FIB.
- coord/state.py - EconomicState (source-tagged), CoordRegistry (measured
  price history, h0 shed snapshots, arrival/execution series, planting rate,
  cash rate), _plant_schedule, _animal_schedule, build_economic_state.
- coord/projection.py - build_projection (5-day ledger with day-slot timing),
  _policy_sales (self-prediction of the legacy sell gates), _feed_buy_qty,
  _fert_buy_qty, _animal_buy_qty, _projected_buys, _milk_classification,
  _trend_estimate, _projected_price, price_confidence.
- coord/valuation.py - value_flows (value_k = max(S_k, T_k, 0); g = V - S),
  market_price + MARKET_PARAMS (env mechanism verbatim).
- coord/allocation.py - allocate (g-ranking vs shed shadow price), execution_cap,
  owner_outflow.

This is the B-layer the evaluator reuses BY CALL. It never influences the
action path (main.py guards it behind COORD_LAYER).

### C. Proposed production capability (src/coord/evaluation.py - NOT AUTHORIZED by this gate)

The evaluator: `evaluate_action(state, registry, projection, candidate) ->
ActionValuation` with MV = branch_diff - direct - capital - labor - capacity -
downstream and recommend in {BUY, DO_NOTHING, AMBIGUOUS}, wired in main.py
behind COORD_LAYER / a new COORD_BUY toggle, run at h0 before the legacy buy
gates as a REFINEMENT layer (Section 12). The recommendation is additive over
the legacy gates; the legacy keeps ownership (the Stage-3 authority pattern,
src/coord/allocation.py OWNERSHIP note + main.py COORD_SELL reconciliation).

## 5. Audit of the shadow-validation fixes (harness-only vs production)

The shadow report corrected six harness defects. The gate's duty is to confirm
each correction is a MEASUREMENT fix (harness fidelity), NOT a production
correction (production was never broken), and that the validation conclusions
still hold.

| # | Fix | What was wrong | Where | Harness-only or production? | Does production already behave correctly? | Blocker? | Validation still valid? |
|---|-----|----------------|-------|------------------------------|---------------------------------------------|----------|--------------------------|
| 1 | Production-event map precomputed per tile + events.get(d, 0) lookup | The branch simulation re-derived event schedules on tiles it was mutating, so events were double-counted or missed across days and the fertilizer mutation leaked between days | research/evaluation_probe.py _branch_initial (tile['events'] maps, lines 407-410) + _simulate_branch step 4 (events.get(d, 0), lines 508-521) | Harness-only | YES. Production builds each CropView/AnimalView schedule ONCE from the frozen dataclass (state.py _plant_schedule / _animal_schedule); projection.py iterates cv.schedule.value without mutation | No | YES. The fix makes the branch sim faithful to the production schedule semantics (events land at EOD; the +2 fert bonus applies to the first event only). Probe A's timing signal (WOOL 102 vs 97) depends on it and is reproduced |
| 2 | mk_registry arrivals use int(3 * execution) | Registry builders produced arrival series that did not match the intended execution fraction, so labor saturation (1 - avg execution_ratio) was wrong | research/run_shadow_validation.py mk_registry (line 98) | Harness-only | YES. CoordRegistry.execution_ratio (state.py lines 343-376) computes from ACTUALLY measured arrival vs scheduled series, including the B4 first-burst fallback 0.85. Production never synthesizes arrival series | No | YES. Probes H and J rely on the measured saturation/band being faithful; they reproduce |
| 3 | Probe A / B / D state reconstruction | Original synthetic states did not produce the intended scenario: Probe A's state did not place the candidate a day earlier; D1's money-400 state made a sheep illegal (cost 500) | research/run_shadow_validation.py probe_a_sheep_positive (day 16, herd 4/4, backlog 0, money 3000), probe_d_wheat_controls (day 12, money 500, herd 4/4, shed wheat 0, qty 12) | Harness-only | YES. Production reads the live observation; it never constructs synthetic states. The probes are synthetic-state scenario tests | No | YES. The rebuilt states are documented and were found by the synthetic grid scan; they reproduce the intended scenarios |
| 4 | Fertilizer mechanic made faithful to _plant_schedule (first-harvest +1 only, must be applied BEFORE the first harvest; step 6.5 bumps first event 1 -> 2) | The branch sim could apply the +2 bonus to already-fired or non-first events | research/evaluation_probe.py _simulate_branch step 6.5 (lines 592-612) | Harness-only | YES. state.py _plant_schedule lines 434-478: `if k == 0 and fertilized_until_day >= e - 1: units = 2 else: units = 1` - +2 on the FIRST event only; planner.py FERTILIZE (lines 148-167) fires at age >= first_yield_day - 1, i.e. before the first harvest. Production is correct | No | YES. Probe E's near-neutral result (coverage ~0 because the first harvest fires before the window closes) depends on the corrected mechanic and reproduces |
| 5 | Probe G money 400 -> 700 | The probe's stated scenario (tight cash 700) did not match the synthetic money (400), which made the SHEEP candidate (cost 500) illegal - the probe would have tested the illegal-candidate path, not the capital-constraint scenario | research/run_shadow_validation.py probe_g_capital (mk_state money=700) | Harness-only | YES. Production legality is the env's: docs/AGENTS.md - invalid actions are silent no-ops. Production reads live money | No | YES. At money 700 the candidate is legal and the capital term is measured (rate 1.67/day x 15 days = 12,500 on the 500 direct) |
| 6 | Probe I ranking assertion replaced with strict-rank + top-candidate checks | The original assertion was tautological (always true), so it validated nothing | research/run_shadow_validation.py probe_i_competing (strict-rank: len(set(round(x,3))) == len(nets); top-candidate check) | Harness-only | YES. Production has no Probe I; the ranking machinery (valuation/allocate) is separate and correct | No | YES. The strict checks prove the machinery produces a deterministic strict ordering of 4 competing candidates |

Audit conclusion: all six fixes are harness-internal measurement corrections.
Each corresponds to a place where the PRODUCTION code already behaves correctly
(schedule construction, execution-ratio measurement, live state reading,
fertilizer spec arithmetic, env legality, deterministic ranking). None is a
production defect. None is a blocker. The validation conclusions (Section 5 of
the shadow report, F1-F7) remain valid because they rest on the corrected
harness, and the harness now models the production semantics faithfully.

## 6. Complete parameter inventory (six-way classification)

Every decision-determining input of the primitive, classified exactly once.
Class labels: 1 OBSERVED FACT (env spec verbatim) / 2 DERIVED CONSTRAINT (spec
arithmetic) / 3 MODEL OUTPUT (measured series) / 4 STATE VARIABLE (measured
input) / 5 POLICY ASSUMPTION (shared operating frame, labeled) / 6 HARD-CODED
HEURISTIC (self-prediction or oracle only - never decision bounds).

### Class 1 - OBSERVED FACT (env spec / documented production config, verbatim)

- ENV_ANIMALS (cost, structure, first_yield_day, interval, max_held, product) - coord/config.py, verbatim from kaggriculture.py
- ENV_CROPS (seed cost, first_yield_day, max_yield_day, interval, max_yield, ongoing) - coord/config.py, verbatim
- ENV_LAND_COSTS [1000, 2000, 4000], ENV_LAND_ORDER [NE, SW, SE], ENV_FIB - coord/config.py, verbatim
- MARKET_PARAMS (base, I0, T, shape funcs/targets per product) - coord/valuation.py, verbatim env market mechanism
- SHED_CAPACITY = 100, SEASON_END_DAY = 29, SHED_DUMP_AT = 80 - env/config (economy.py, config.py)
- SEED_COST, BASE, LAND_DAYS - economy.py / config.py (env config; matches constants.CROP_CONFIG)
- DAY_SLOTS, DEPOSIT_SLOT - coord/config.py (documented env timing model, verified on replays)
- ENV sellable set (SELLABLE) - economy.py

### Class 2 - DERIVED CONSTRAINT (spec arithmetic)

- Sheep/cow/goose event feasibility N(p) = placement + first_yield_day + k*interval, capped at max_held; unit growth 1 + care days. Emerges from ENV_ANIMALS arithmetic; never written as day<=k (research/evaluation_probe.py _derive_effects BUY_ANIMAL)
- Crop harvest schedule arithmetic (one-time bonus window ceil(max_yield_day/2)..max_yield_day; ongoing events + interval; fert +2 on the first event) - state.py _plant_schedule
- Event slot ordering (H0_ACTION -> MID_DAY -> EOD) - config DAY_SLOTS applied in projection.py
- Placement-day estimate today + ceil((backlog + qty) / rate) - probe _derive_effects (derived from measured rate)
- Legal affordability bounds (money >= cost) - probe _legality (env availability + affordability only)

### Class 3 - MODEL OUTPUT (measured series)

- Price drift + confidence per item (OLS trend/momentum, confidence = depth x snr) - registry.price_history + _trend_estimate / _projected_price / price_confidence
- Arrival execution ratio per item - registry.execution_ratio (measured vs scheduled; B4 first-burst fallback 0.85)
- Planting rate per crop - registry.planting_rate (3-day avg)
- Placement rate per animal - probe _placement_rate (h0_shed + buys reconciliation; fallback 1.0/day is class-5)
- Farm cash rate - registry.farm_cash_rate (mean daily h0-money growth / level)
- Shed shadow price - allocate(...).shadow_price (from value_flows)
- Measured arrival spread (uncertainty band input) - registry.measured_spread
- Milked bull classification on d12 - registry.price_at('MILK', 12) (self-predicted legacy behavior; see note under Class 5/6)

### Class 4 - STATE VARIABLE (measured inputs from the observation)

- day, hour, step, player, money, unlocked_quadrants, hands, hires_today
- shed, seeds, in_transit, market_prices, market_inventory, town_shops
- crop_tiles / animal_tiles (x, y, crop/animal, planted_day/placed_day, yield_units, watered/fertilized/fed/cared flags, schedules)
- placed_herd, price_direction, feed_demand, feed_gap_today, shed_occupancy/sellable/headroom

### Class 5 - POLICY ASSUMPTION (shared operating frame, documented, labeled, appears in the trace)

- HORIZON_DAYS = 5 (projection window; config, documented)
- LIQUIDATE_DAY = 27 - the legacy agent's liquidation gate. NOT an env fact: it is the current agent's own day-27 cleanout (economy.py _sell `if day >= 27`), used as the terminal-sale anchor for BOTH branches (valuation terminal = max(LIQUIDATE_DAY, available_day)). The harness classified it Class 1; this gate RE-CLASSIFIES it as Class 5 (documented legacy policy, shared operating frame, fully tagged). It is not hidden and it applies symmetrically to both branches, so it is not a blocker - but it must not be described as an env fact.
- SELL_ALL_AFTER = LIQUIDATE_DAY (probe constant; same legacy liquidation)
- LABOR_STEPS per operation class + STEPS_PER_WORKER_PER_DAY = 20 (research model, derived from planner priorities)
- Risk policy: band = max(price uncertainty, measured spread, capacity uncertainty); BUY iff net - band > 0; DO_NOTHING iff net + band < 0; else AMBIGUOUS
- Milk bull/bail classification (MILK_BULL_D12, MILK_BULL_HOLD_DAY, MILK_BAIL_FACTOR) as a self-predicted legacy behavior inside the counterfactual and the valuation terminal-day anchor

### Class 6 - HARD-CODED HEURISTIC (self-prediction inside the DO_NOTHING branch ONLY, or the harness oracle - NEVER decision bounds)

- Legacy buy gates self-predicted in the counterfactual: _feed_buy_qty (feed cap, price <= 70/35 rules), _fert_buy_qty (FERT_BUY_FROM/TO_DAY, FERT_BUY_MAX_PRICE, FERT_BUY_CAP), _animal_buy_qty / _projected_buys (PLAN['SHEEP']/['COW'], day <= 24, unplaced >= 10 cap), seed_plan (PLAN['STRAWBERRY']/['MELON']/['WHEAT'], last days, caps) in _simulate_branch step 6
- Legacy sell gates self-predicted: _policy_sales (SELL_HOLD_DAY, milk bull hold/bail, fert reserve, melon gate, wheat >= 30, day-27 cleanout, force-dump at 80)
- The harness oracle one_recent (day <= 22, unplaced 1/2, momentum) - comparison reference ONLY, never an evaluator input

Gate rule on Class 6: no decision-determining parameter may be Class 6. The
Class-6 values above are NOT decision-determining: they shape the counterfactual
baseline (what the current agent would do), and the verdict is a function of
net_value vs the measured band - never a direct read of any gate threshold.
The evaluator itself contains no gate thresholds in its decision path
(verified by the hidden-rail static scan). The single honest re-classification
is LIQUIDATE_DAY (Class 1 -> Class 5, above), which the gate records.

## 7. The current-agent baseline problem (contamination analysis)

The DO_NOTHING branch does not simulate 'the farm without the candidate' under a
policy-neutral counterfactual. It simulates 'the current agent's behavior minus
the candidate's direct effect'. Concretely:

- If the legacy gate would buy the candidate anyway (PLAN unmet, day <= 24),
  the DO_NOTHING branch buys it too via _simulate_branch step 6 - the candidate
  is COUNT-COMPENSATED and the verdict measures only the timing/cash edge
  (Probe A: the extra wool event; Probe B/F: the gate would pace it, so the
  verdict is a refusal).
- If the legacy gate would not buy it (day > 24, unplaced >= 10, cap reached,
  cash-starved), the candidate is NOT compensated and the verdict is the true
  marginal value of the extra unit (Probe G/H: capital/labor refuse it).

Is this contamination cleanly distinguishable? YES, mechanically and
attributably:

- Each branch reports its full gate_events list, produced map, cash_curve,
  shed_curve, feed/fert/animal/seed buys, unfed_days - the baseline behavior is
  on the record in every trace.
- The reason trace states the baseline is the current agent (report F2).
- The verdict formula reads net_value vs band only; no legacy threshold is a
  predicate of the verdict.

Architectural verdict: the contamination becomes a genuine hazard ONLY if the
evaluator is ever wired to REPLACE the legacy buy gates. In that wiring the
PLAN-dependent counterfactual is circular (the evaluator would be validating
purchases against a baseline that already enforces PLAN). The recommended and
authorized-safe wiring is the REFINEMENT LAYER: the legacy gates keep ownership
and the evaluator only adjusts timing/quantity within the legacy's own rails
(the Stage-3 authority pattern + COORD_SELL-style execution_cap reconciliation).
Under that wiring the contamination is harmless and is, in fact, the F2 scope
boundary (the primitive measures marginal timing/cash value, NOT fleet-size
policy; it will not and must not reproduce the validated sheep rule's fleet
reduction to 6-8 - that is a policy decision outside the primitive's scope).

Readiness impact: NOT a blocker under the refinement-layer integration;
BLOCKED for a gate-replacement integration. Condition 1 in Section 19.

## 8. The true BUY decision contract

The evaluator must answer BUY / DO_NOTHING / AMBIGUOUS from projected economic
consequences only. Verified against the prototype and the static scan:

- Sheep limits: absent. FORBIDDEN_PATTERNS scan (research/run_shadow_validation.py
  hidden_rail_scan) checks MAX_SHEEP, max_sheep, day <= 22, day < 23, UNPLACED_,
  unplaced <= 1/2 - no hits. PASS.
- Day-22 rules: absent from the evaluator. Day 22 appears only as probe B's
  scenario day and in the harness oracle one_recent (never an evaluator input). PASS.
- Commodity magic numbers: absent from the decision path. MARKET_PARAMS / ENV_*
  are env spec (Class 1); SELL_HOLD_DAY / MILK_* / FERT_BUY_* appear only as
  legacy-gate self-prediction inside the DO_NOTHING counterfactual (Class 6,
  never decision bounds). PASS.
- Opponent / leaderboard / seed / replay behavior: absent. The scan checks
  'tests/', 'replays', 'opponent' - no hits. PASS.
- one_recent (the validated sheep rule): harness oracle only, never an input. PASS.
- cap-6 (feed buy cap): exists only inside _feed_buy_qty (self-prediction). PASS.
- sell-hour rules: none. The evaluator works at day granularity on the h0
  snapshot. PASS.
- Hidden fallback rails: none. An illegal candidate returns legal=False,
  recommend='DO_NOTHING' EXPLICITLY (not a silent rail). AMBIGUOUS is a real
  third state (Section 17). PASS.

The verdict formula (prototype): net = branch_diff - direct_cost - capital -
labor - capacity - downstream; BUY iff net - band > 0; DO_NOTHING iff net + band
< 0; else AMBIGUOUS. Every term is attributable to a measured/derived/labeled
input (Section 6).

Scope statement the contract must carry: the primitive is a GATE-REFINEMENT
layer measuring marginal timing/cash value against the current agent. It is NOT
a policy-redefinition layer and must never be presented as reproducing the
validated sheep rule (F2).

## 9. Opportunity-cost coverage (incl. the Seed-38 cash chain)

The full chain cash -> feed gate -> wheat purchase -> labor allocation -> crop
timing -> downstream cash is represented as ECONOMIC COUPLING through the branch
simulation, never as a special rule:

- cash: state.money (Class 4) + measured cash rate (Class 3); capital term =
  direct_cost x cash_rate x time_to_value (Probe G: 12,500 on a 500 direct cost
  when cash is scarce).
- feed gate: _feed_buy_qty self-prediction (Class 6, counterfactual only),
  cash-aware partial fill in _simulate_branch step 6 (q = min(gate_q, cash //
  price)).
- wheat purchase: BUY_FEED applies the candidate to the shed; the legacy feed
  gate compensates (or not) on subsequent days - count-compensation is explicit
  in the gate_events of both branches (Probe D1: at money 500 the gate cannot
  fund its 12/day ceiling, so the candidate feed converts directly into
  production, net +5,808.7).
- labor allocation: labor term = (total_steps + per_day x remaining) x
  step_value x saturation (Probe H); downstream term = extra feed/fert/animal
  buys x TRANSPORT x step_value x saturation (gate-refire coupling).
- crop timing: seed candidates derive planting_days from the measured
  planting_rate, then _plant_schedule events; the first-yield timing flows into
  time_to_value and the terminal valuation (BUY_SEED path).
- downstream cash: branch_diff embeds the full terminal cash of both branches
  including every gate refire; the downstream term adds the labor cost of the
  extra downstream purchases.

Seed-38: Probe C verifies the coupling is REPRESENTED, never a fixed verdict:
the branches diverge in gate events (cash-path lockout at money 778), the
capital term is positive, labor saturation is measured, the downstream term is
computed, the reason trace attributes the drivers, mutation variants weaken the
refusal, and the static scan finds no seed-38 rule. The corrected facts (buying
64,858 > refusal 55,657 on the 40-seed harness) are honored by the probe
asserting COUPLING IS REPRESENTED. There is no 'Seed 38 = REFUSE' special
handling anywhere. PASS.

Documented approximation: the labor model prices labor as a cost (steps x
step_value x saturation) rather than as a full capacity constraint that changes
job selection; planting/watering/harvest ordering is approximated by measured
rates (planting_rate, execution_ratio). This is a labeled Class-5 approximation
shared by both branches - adequate for the gate-refinement scope.

## 10. Projection horizon (SEASON_END_DAY availability; reuse vs duplication)

- SEASON_END_DAY = 29 is available as a production constant (coord/config.py,
  Class 1). The legacy agent runs 720 steps = 30 days; day 29 is the last market
  day. No new constant is required.
- The primitive uses TWO horizons: (a) the 5-day projection (HORIZON_DAYS,
  build_projection) as the shed-occupancy / shadow-price input (allocation also
  caps at today + HORIZON_DAYS min SEASON_END_DAY), and (b) a day-by-day branch
  simulation to SEASON_END_DAY for the terminal cash + shed valuation.
- This is REUSE, not duplication: build_projection is passed IN (the evaluator
  signature is evaluate_action(state, registry, projection, candidate)); the
  branch simulation shares the same schedule arithmetic (_plant_schedule /
  _animal_schedule) and gate self-prediction (_policy_sales, _feed_buy_qty,
  _fert_buy_qty, _animal_buy_qty, _projected_buys, _milk_classification) by
  import. A production evaluation.py would do the same - no schedule or gate
  logic would be copied.
- LIQUIDATE_DAY (Class 5) anchors the terminal day for a held unit
  (max(LIQUIDATE_DAY, available_day)) in valuation.py, which feeds both
  branches. PASS with the re-classification recorded in Section 6.

## 11. Runtime budget

Envelope: 1.6 vCPU / 6.5 GiB RAM / 100 MiB. Measured (shadow report, Section on
runtime): 13.47 ms/call over 20 calls; worst-case day (one candidate x 24 hours)
= 323 ms/day. A full 4-candidate h0 pass (Probe I) is ~54 ms; a full-day run at
24 h0 evaluations ~1.3 s/day.

Budget conclusion: the marginal cost of the evaluator per step is in the
single-digit milliseconds (per candidate) or ~54 ms (per h0 candidate set) - far
inside the envelope. The projection/valuation/allocation already run at h0 when
COORD_LAYER is ON (test_coord_projection alone covers the projection build;
test_valuation_logic covers value_flows). The dominant cost is the branch
simulation, which is bounded by the candidate set; the implementation may cap
the candidate set per h0 if needed (e.g. 4 candidates). PASS (measured, not
assumed); the integrated-path re-measure is an implementation-phase acceptance
check (Condition 3).

## 12. Read-only / parity contract; integration point; mutation paths

Read-only contract:

- OFF (COORD_LAYER=False, COORD_BUY=False): main.py must not import or call the
  evaluator. The existing pattern already defers all coord imports inside the
  `if coord_cfg.COORD_LAYER:` block (src/main.py lines 77-143). With defaults
  the evaluator module is never imported - behavior stays byte-identical to
  stage-3-final. PASS.
- ON advisory (COORD_BUY=False): build and trace only, never alter orders /
  jobs / actions - the exact pattern COORD_SELL=False already establishes for
  the allocation (built and traced, never executed). PASS.
- ON active (COORD_BUY=True): the authorized implementation phase decides the
  exact wiring; the gate mandates the refinement-layer semantics (Condition 1):
  run before the legacy buy gates, additive, reconciled against the owner's
  ACTUAL orders of the step using the existing execution_cap pattern
  (src/coord/allocation.py execution_cap; main.py COORD_SELL block) so
  coord_executed + owner_executed <= shed and no unit is double-sold.

Safe integration point: main.py lines 77-143 (the COORD_LAYER block), at the h0
branch (obs.get('hour', 0) == 0), after build_projection (line 92) and before
the legacy buy gates' decision point - the report's recommendation. No other
integration point is needed; market.build_orders (line 73) already ran at the
start of the step and the evaluator's directives would be reconciled against
the recorded orders (registry.record_action, line 89) exactly like the
COORD_SELL path.

Mutation paths audit (read-only guarantee): EconomicState is frozen; the
evaluator and its dependencies mutate nothing in the observation. The only
writes are to the layer's OWN registry (record_prices, record, record_action -
observation of the actual orders, not alteration) and to local copies inside the
branch simulation (cash/shed/seeds/unplaced/placed/tile dicts). value_flows and
allocate read only. PASS.

## 13. Genericity (per-resource test)

The primitive is uniform in mechanism; every resource is parameterized by the
ENV_* tables and the measured series. Resource-by-resource:

- SHEEP: BUY_ANIMAL SHEEP -> placement pipeline + wool events from
  ENV_ANIMALS['SHEEP'] + measured placement rate. No sheep-specific rules
  (Probes A, B, F, G, H). PASS.
- COW: BUY_ANIMAL COW -> identical machinery; first_yield_day 8, interval 2,
  max_held 6. The milk bull/bail classification is a SELF-PREDICTED legacy
  behavior inside the counterfactual (Class 5/6), not a cow-specific decision
  rule in the verdict. PASS.
- WHEAT: BUY_FEED WHEAT (feed gate compensation, Probe D) and BUY_SEED WHEAT
  (planting rate + schedule). PASS.
- FERTILIZER: BUY_FERT -> coverage via strawberry schedules + _plant_schedule
  bonus; no categorical fert rule (Probe E: uniform mechanism, state-driven).
  PASS.
- GOOSE: ENV_ANIMALS['GOOSE'] is present; the same machinery evaluates it.
  Production never buys geese (PLAN['GOOSE'] = 0), so it is structurally
  supported but currently dormant. PASS structurally.
- HIRE: evaluated through the machinery, but its BENEFIT model is incomplete in
  the prototype: CandidateEffects.hands_delta is set to 1 yet _simulate_branch
  never reads it (no added labor capacity is modeled), so the HIRE verdict is
  dominated by direct_cost and there is no production to compensate. CONDITIONAL.
- BUY_LAND: evaluated through the machinery, but the benefit model is incomplete:
  production=[] and the unlocked-quadrant growth is not simulated, so the land
  verdict is dominated by cost. CONDITIONAL.

Why would a resource need a DIFFERENT primitive? None structurally. The only
specialization is the self-predicted legacy gates, which are item-agnostic in
structure. The two conditional items (HIRE, BUY_LAND) are benefit-model gaps in
the PROTOTYPE, not architectural mismatches - they must be completed before
those candidates can be active decisions (Condition 2).

## 14. Repository architecture readiness

- Submission boundary: docs/AGENTS.md - the submission is main.py + bundled
  src/ (single-file or tar.gz with main.py at the root). research/ is NOT part
  of the submission and is untracked. src/coord/evaluation.py would live INSIDE
  the submission boundary, consistent with the existing coord/ package. PASS.
- No moves required: this gate makes none, and the implementation needs none -
  the change is additive (one new file + a config toggle + main.py wiring).
- Boundaries: coord/ modules import src.economy and src.coord.*; planner imports
  economy/strategy/constants/wheat_engine. The proposed file slots into the
  existing structure with no reorganization. PASS.

## 15. Dependency / import safety for src/coord/evaluation.py

Proposed import set: coord.config, coord.state (EconomicState, CoordRegistry,
_plant_schedule, _animal_schedule), coord.projection (build_projection,
_policy_sales, _feed_buy_qty, _fert_buy_qty, _animal_buy_qty, _projected_buys,
_milk_classification, _projected_price, price_confidence), coord.valuation
(value_flows), coord.allocation (allocate, execution_cap), and economy
constants (SHED_CAPACITY, SHED_DUMP_AT, SELLABLE, SEED_COST, PLAN, FEED_RESERVE,
RESERVE, LAND_DAYS).

- The import graph is acyclic: economy and coord.config are leaves; state
  imports config + economy; projection imports config + state + economy;
  valuation imports config + projection + state + economy; allocation imports
  config + projection + state + valuation + economy. Adding evaluation.py on
  top preserves the DAG. No cycle. PASS.
- economy.py must NOT import evaluation.py (it currently imports nothing from
  coord and must stay a leaf). Guard: add an import-graph check to the
  implementation acceptance. PASS with check.
- OFF-by-default safe loading: with COORD_LAYER=False the coord imports are
  deferred inside the guarded block in main.py, so the evaluator module is never
  imported at runtime on the default path. Zero import-time risk on the parity
  path. PASS.

## 16. Failure modes

| Mode | Description | Class |
|------|-------------|-------|
| Evaluator raises at h0 | Exception in the evaluation call | MITIGABLE: wrap in try/except; log the failure and emit recommend=DO_NOTHING with no decision change (the layer is advisory) |
| Insufficient registry data (short price history) | Low confidence -> wide measured band -> AMBIGUOUS; measured fallbacks (execution 0.85, placement 1.0/day, cash rate 0) | ACCEPTABLE: documented class-3/5 fallbacks; the band widens instead of fabricating a confident verdict |
| Branch simulation diverges from the real env (labor model approximation) | Wrong verdicts in states where labor/capacity bind | MITIGABLE: probes E/H/F cover these regimes; the authorized phase recalibrates against the measured series before COORD_BUY is ever enabled |
| Baseline contamination (PLAN-dependent DO_NOTHING) | Verdict is marginal, not policy | ACCEPTABLE within the refinement-layer scope; BLOCKER if wired to replace the gates (Section 7) |
| Runtime blowup with many candidates | Per-candidate 13.47 ms; unbounded candidate sets | MITIGABLE: cap the candidate set per h0 (4 candidates ~54 ms) |
| Hidden-rail regression (future edit reintroduces day<=22 / MAX_SHEEP) | A later edit violates the contract | MITIGABLE: re-run the static scan (research/run_shadow_validation.py hidden_rail_scan) as an integration-acceptance gate (Condition 3) |
| Circular import (someone imports evaluation from economy) | Import-time failure on the parity path | MITIGABLE: keep economy a leaf; import-graph check in acceptance (Section 15) |
| AMBIGUOUS silently treated as DO_NOTHING by the wiring | Contract violation (Section 17) | BLOCKER if the wiring folds AMBIGUOUS into DO_NOTHING without a labeled policy decision |

## 17. AMBIGUOUS semantics and risk policy

AMBIGUOUS is a real state: |net| <= band, where band is MEASURED
(max of price uncertainty from the confidence, measured arrival spread, and
capacity uncertainty) - never a fixed fraction of value (Probe J: band 12.0 on a
short history vs 0-2 elsewhere). The harness asserts AMBIGUOUS iff |net| <= band
and decisive otherwise; the verdicts are not secretly DO_NOTHING.

Risk policy classification: 'band = measured spread; BUY iff net - band > 0;
DO_NOTHING iff net + band < 0; else AMBIGUOUS' is a Class-5 POLICY ASSUMPTION
(labeled, appears in the reason trace). If the production wiring must collapse
AMBIGUOUS to a binary, the fold to DO_NOTHING is a risk-averse policy choice
that must be documented as a labeled Class-5 decision - never silently. PASS
with the wiring caveat (failure-mode row 8).

## 18. Acceptance criteria checklist

| # | Criterion | Verdict | Evidence |
|---|-----------|---------|----------|
| 1 | No production changes during the gate | PASS | git status: only untracked research/ + reports; git diff empty; HEAD 2d6c214 unchanged; tag stage-3-final intact |
| 2 | Six-way classification complete; no hidden Class-6 decision parameter | PASS | Section 6 full inventory; LIQUIDATE_DAY re-classified 1 -> 5 (honest); Class-6 values are counterfactual self-prediction / oracle only |
| 3 | No decision-determining Class-6 parameter | PASS | verdict reads net vs band only; static scan clean |
| 4 | Baseline independence (no contamination driving verdicts) | PASS as refinement layer; CONDITIONAL (BLOCKED for gate-replacement wiring) | Section 7; branch gate_events + reason trace on the record |
| 5 | Seed-38 chain coupling represented as economics, no 'Seed 38 = REFUSE' | PASS | Probe C; Section 9; static scan |
| 6 | Genericity across resources | PASS for SHEEP/COW/WHEAT/FERT/GOOSE; CONDITIONAL for HIRE/BUY_LAND (benefit models incomplete in prototype) | Section 13 |
| 7 | Projection horizon correct (SEASON_END_DAY available; reuse, not duplication) | PASS | Section 10 |
| 8 | Runtime feasibility on the envelope | PASS (measured 13.47 ms/call; worst-case 323 ms/day); re-measure on the integrated path is Condition 3 | Section 11 |
| 9 | Read-only / parity contract (OFF => byte-identical; ON advisory => trace only) | PASS | Section 12; existing COORD_LAYER/COORD_SELL pattern |
| 10 | Safe integration point identified; mutation paths audited | PASS | main.py COORD_LAYER h0 block; no observation mutation |
| 11 | Import/mutation safety for evaluation.py | PASS with import-graph check | Section 15; acyclic DAG; economy stays a leaf |
| 12 | Uncertainty measured, not assumed | PASS | Probe J; measured band |
| 13 | AMBIGUOUS is a real state, never silently DO_NOTHING | PASS with wiring caveat | Section 17 |
| 14 | Repository / submission boundary respected | PASS | Section 14; additive single file inside src/coord/ |
| 15 | Regression + competitive validation plans for the implementation phase | CONDITIONAL | re-run the 8-test suite + the shadow harness + static scan after integration (Condition 3); real-ladder validation is out of scope of this code gate |

## 19. Authorization boundary

The gate must choose exactly one:

NOT chosen: NOT READY - IMPLEMENTATION MUST NOT BEGIN. Rationale: the hard rule
(any decision-determining Class-6 parameter) does not fire - there is none. No
blocker was found that would make implementation structurally unsafe.

NOT chosen: READY FOR IMPLEMENTATION. Rationale: three specific, actionable
conditions remain that the implementation phase must honor; the gate does not
grant unconditional clearance.

CHOSEN: CONDITIONALLY READY - SPECIFIC BLOCKERS REMAIN.

Conditions (must be honored by the authorized implementation phase):

1. Authorization-scope: the evaluator must be integrated as a REFINEMENT layer
   over the legacy buy gates (run at h0 before the legacy buy gates, additive,
   reconciled via the execution_cap pattern, COORD_BUY default OFF, legacy gates
   keep ownership). Any wiring that REPLACES the legacy gates is BLOCKED
   (circular PLAN-dependent baseline).
2. Authorization-scope: HIRE and BUY_LAND candidate benefit models must be
   completed (hands_delta is currently unused; land-tile effect is unmodeled)
   before those candidates can be active decisions. The primitive is ready for
   SHEEP / COW / WHEAT / FERTILIZER / GOOSE as validated.
3. Implementation-phase acceptance: after integration, re-run (a) the 8-file
   regression suite, (b) the shadow-validation harness (probes A-J, runtime,
   hidden-rail static scan), (c) an import-graph check (economy stays a leaf),
   and (d) a runtime re-measure on the integrated path.
4. Wiring contract: AMBIGUOUS must remain an explicit third state in the trace;
   any fold of AMBIGUOUS to DO_NOTHING must be a labeled Class-5 policy
   decision, never silent.

The primitive is structurally sound, attributable, generic and SAFE as a
gate-refinement layer (the shadow report's verdict, re-confirmed by this gate's
source audit and fix audit). The scope boundary stands: it measures MARGINAL
timing/cash value against the current agent; it does not and must not be
presented as reproducing the validated sheep rule's fleet-size reduction (that
is a policy decision outside the primitive's scope).

## 20. Final verification and stop

Final state verified at the close of this gate:

- HEAD: 2d6c2143656be86e07200818e803c3b74f59615e (unchanged).
- Tag: stage-3-final points at HEAD (intact).
- Production diffs: NONE (git diff empty; git status shows only untracked
  research/ and report .md files).
- Files created/moved/deleted by this gate: NONE in production. The only new
  artifact is this report (untracked).
- This report: untracked (consistent with the report-doc convention).
- Regression status: the 8-file suite was verified green at the baseline in the
  shadow-validation phase; since git diff is empty and no production change has
  occurred, that status is unchanged. The suite is re-run in the implementation
  phase (Condition 3).

Summary of blockers / conditions: two authorization-scope conditions
(refinement-layer wiring only; HIRE/BUY_LAND benefit models before activation)
and two implementation-phase acceptance checks (regression + harness + static
scan + import-graph + runtime re-measure; AMBIGUOUS wiring contract). None of
these makes implementation structurally unsafe; each is specific and actionable.

STOP. No implementation, no commit, no further production action in this gate.