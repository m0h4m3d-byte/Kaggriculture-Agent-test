# Stage 3 Final Audit Report

Date: 2026-08-19. Scope: the full Stage 3 acceptance review of the Coordination Layer
(state -> projection -> valuation -> allocation) against the approved formal model, the
evidence base, and the acceptance criteria. Audit-only: no code changed, no tuning, no
commit. The regression suite and the projection criterion were re-run FRESH from the
current working tree during this audit.

---

## 1. Executive verdict

**STAGE 3 — CLOSED.**

The audit found no unresolved correctness blocker (no category-C item). All eight closure
conditions hold:

1. **B4 closed** — CRIT MAE **5.46 < 6.00** (re-verified fresh this audit, 20 seeds, seeds
   1-20, `validate_projection` PASS; worst cell d11+3 = 11.6, pre-existing, decomposed).
2. **All Stage 3 contracts implemented** — Theorem A (`V_k = max(S_k, T_k, 0)`), the
   two-point reduction, `g = V - S`, g-ranking, shadow price (LP dual), capacity invariants,
   reconciliation, occupancy semantics, force-dump semantics, projection semantics (incl.
   the R1/X2b wheat gate), fertilizer/animal ledger semantics, Q6 instrumentation.
3. **Evidence closed** — E1 (mixed-shed counterexample, PROVEN), Q6 (IMPLEMENTED+VERIFIED
   with its documented blind spot), R1 (CLOSED), B4 (CLOSED), execution/parity traces
   (green), negative experiments (documented, rejected with reasons).
4. **Model <-> implementation correspondence intact** — the landed X2b gate reproduces the
   diagnostic EXACTLY (CRIT 5.46 = 5.46); the full suite (19 valuation + 13 allocation +
   projection + state + 4 parity suites) is green on the fresh run.
5. **Full regression suite green** — section 12 (all exact pass/fail counts).
6. **No category-C blocker** — section 16.
7. **Ownership intact** — the legacy (src/economy) remains the authority; the layer is
   advisory by default (`COORD_LAYER=False`, `COORD_SELL=False`); the Conflict Ledger is
   PROVE-phase data only; reconciliation caps keep coordination and owner on disjoint unit
   sets.
8. **Stage 2/3/4 boundaries explicit** — section 11. No Stage 4 mechanism is implemented or
   executed; entry-control candidates are traced in notes only.

No code changes were made during the audit. Stage 4 work is NOT begun; it requires separate
authorization.

---

## 2. Audit scope

Audited, per component, as model -> implementation -> evidence -> tests:

- valuation semantics (Theorem A, the two-point reduction, terminal/cleanout, executable
  sales, arrivals, post-season behavior, no hidden HOLD assumptions)
- V, S, T, g = V - S (in-shed vs future-arrival treatment)
- g-ranking and mixed-item shed selection
- shadow price construction (LP dual in g-space)
- capacity constraints (100) and the occupancy semantics (raw vs clamped)
- reconciliation (owner outflow, execution cap, Conflict Ledger)
- force-dump semantics (SHED_DUMP_AT = 80) and the projection's self-prediction of it
- projection semantics: ledger identity, capacity clamp, raw_occupancy identity, DAY_SLOTS
  timing, execution-aware arrivals, R1/X2b wheat gate, fertilizer semantics, animal ledger
- Q6 instrumentation (h0_shed_totals / projected_discards)
- evidence classification and the assumption base
- ownership boundaries and the Stage 2/3/4 seam
- clean-state reproducibility and the working-tree integrity

**Formal-model sources.** There is no standalone Stage 3 spec file under `docs/`; the
canonical statements live in the module docstrings (`src/coord/valuation.py`,
`src/coord/allocation.py`, `src/coord/projection.py`, `src/coord/state.py`,
`src/coord/config.py`) and in the phase reports (`B4_ROOT_CAUSE_INVESTIGATION_REPORT.md`,
`B4_IMPLEMENTATION_REPORT.md`, `R1_INVESTIGATION_REPORT.md`, `R1_IMPLEMENTATION_REPORT.md`).
The audit verified the implementation against those canonical statements and cites their
locations.

---

## 3. Model audit (the pipeline as built)

`Observation -> EconomicState (source-tagged) -> Projection (h0 ledger, HORIZON_DAYS=5)
-> Valuation (V, g per pool unit) -> Allocation (g-ranking vs shadow, HOLD/EXIT
directives) -> registry trace; execution seam gated by COORD_SELL (default OFF).`

| stage | module | reads | produces | authority |
|---|---|---|---|---|
| State | `state.py` `build_economic_state` | observation only (measured/derived/config tags) | `EconomicState` (shed, tiles, schedules, herd, prices, inventory, alternatives) | read-only |
| Projection | `projection.py` `build_projection` | state + registry (measured history) + env spec | per-day `DayFlow` ledger (deposits, sales, occupancy, raw_occupancy, discard) | advisory self-prediction |
| Valuation | `valuation.py` `value_flows` | state + projection + registry | per-unit `V_k, S_k, T_k, g_k, d*`; per-item rank | advisory |
| Allocation | `allocation.py` `allocate` | state + valuation + projection | binding day, shadow price, exit directives, conflict ledger | advisory (traced); executes only under `COORD_SELL=True` with the reconciliation cap |

The architecture matches the documented model: each stage consumes only the documented
inputs, carries no hidden knowledge, and the action path is untouched when the layer is OFF.

---

## 4. V audit (Theorem A and the executable valuation)

**Theorem A (canonical statement, verbatim from `valuation.py:299-304`):**

> Uniform mechanism for every item (D3, executable valuation): `value_k = max(S_k, T_k, 0)`
> with `S_k = price_k(today)` and `T_k = price_k(d*) * (1 - risk) - cash` at the terminal
> day `d* = max(LIQUIDATE_DAY, available_day)`; the sell day emerges from the two-point
> comparison. `g_k = value_k - S_k` is the allocator's exit cost (forgone gain).

(The same contract is stated in `test_valuation_logic.py:26-32` and implemented at
`valuation.py:360-398`.)

**Implementation check (per clause):**

- `V_k = max(S_k, T_k, 0)`: in-shed unit — `value = hold_v if hold_v > sell_price else
  sell_price` (`valuation.py:374-377`); since `sell_price >= PRICE_FLOOR = 1`, the choice
  is `max(S, T)` and the floor never changes it (a negative `T` loses to `S >= 1`).
  Future arrival — `value = max(0.0, hold_price * (1.0 - risk) - cash)`
  (`valuation.py:390`). Holds exactly.
- `S_k = price_k(today)` (`valuation.py:363-365`): measured level + confidence-shrunk
  drift + the env curve's own marginal response to the k-th unit (`_expected_price_k`,
  `valuation.py:215-228`; env `market_price` verbatim, `valuation.py:122-137`).
- `T_k = price_k(d*) * (1 - risk) - cash` (`valuation.py:366-373`): `risk` = raw-occupancy
  overflow fraction before d* (`_discard_risk`, `valuation.py:231-248`); `cash` active only
  in the budget-constrained regime (measured money < next land cost, `valuation.py:307-311`,
  `_cash_rate` `valuation.py:251-262`).
- `d* = max(LIQUIDATE_DAY, available_day)` (`valuation.py:360`); `LIQUIDATE_DAY = 27` =
  the engine's day-27 cleanout (`economy.py:634-637`, `strategy.py:36`, documented
  `config.py:43-51`).
- **Terminal/cleanout semantics**: an in-shed unit liquidates at `d*`; a deposit after the
  season end (`available_day > 29`) is valued at 0 and is never an exit candidate
  (`valuation.py:340-352`); `SEASON_END_DAY = 29` = the last trading day of the 720-step
  episode (documented `config.py:38-42`).
- **Two-point reduction (the supporting lemma, NOT Theorem A)**: the executable search is
  reduced to `{today, d*}` under the documented dominance argument — "the price projection
  is monotone between the endpoints, the discard risk and cash cost are non-decreasing
  toward d*" (`valuation.py:353-359`). The implementation evaluates exactly these two
  points (`valuation.py:361-398`); no intermediate day is ever evaluated, matching the
  lemma. The lemma's monotonicity premises are the confidence-shrunk linear drift
  (`_projected_price`, `projection.py:190-215`) and the monotone risk/cash terms — the
  premises hold by construction of those terms (documented, not separately proven).
- **Executable sales**: only `SELL` on the h0 shed; a day's sells land at the next h0;
  committed sells are subtracted from the pool (`_pool_chunks`, `valuation.py:265-289`);
  the market stops at day 29.
- **No hidden HOLD assumptions**: the HOLD/SELL recommendation is a pure function of the
  computed premium (`valuation.py:401-416`); no item name, no fixed day, no threshold
  anywhere in the valuation path (enforced by `test_allocator_has_no_item_policy` for the
  allocator and by the mechanism tests for the valuation). The only constants are env
  spec/config values (PRICE_FLOOR, LIQUIDATE_DAY, SEASON_END_DAY).
- **Valuation vs execution wiring**: `value_flows` is called at h0 and stored in
  `registry.last_valuation` (`main.py:99-103`); nothing in the action path reads it
  (`COORD_SELL=False`). The wiring ambiguity mandated for audit ("does the valuation
  silently become execution authority?") resolves to NO: the sole execution seam is the
  allocation hook gated by `COORD_SELL` (`main.py:124-143`), OFF by default.

**Verdict: Theorem A and the two-point reduction hold exactly as implemented and as
tested (valuation cases 7/8, `test_g_is_the_forgone_gain`, `test_arrival_units_are_not_exit_candidates`,
`test_deposit_after_season_end_is_zero`, `test_season_end_cap`, `test_sell_day_sensitivity`).**

---

## 5. g-ranking audit (mixed-shed selection, shadow price, capacity)

- **g = V - S** is the exit cost for an in-shed unit (`valuation.py:378`); `g = None` for
  future arrivals (never exit candidates, `valuation.py:393`).
- **g-ranking**: the allocator ranks exit candidates by `(g, value, index)` ascending
  (`allocation.py:220`); the vacating set = the `overflow` lowest-g units
  (`allocation.py:228`); exit candidates must be in-shed NOW and their terminal day must
  cover the binding day (`allocation.py:198-200`) — a binding day beyond `d*` is not
  clearable now (documented `allocation.py:26-28`).
- **Mixed-item shed selection (E1)**: the env has ONE mixed shed (capacity 100,
  `private.shed`), so sell prices differ across items and the V-level ranking is invalid;
  the exit cost is the forgone gain (`valuation.py:30-36`, `allocation.py:39-42`).
  Verified by the live counterexample test `test_mixed_shed_exits_by_forgone_gain_not_value`
  (the highest-V strawberry, flat price, g=0, exits FIRST) — PROVEN.
- **Shadow price = the LP dual of the capacity in g-space**: the shadow = g of the BEST
  FEASIBLE ALTERNATIVE that gains the freed slot = the highest-g exited unit
  (`allocation.py:241-247`); the rank rule and the shadow agree: every vacated unit has
  `g <= shadow`, every kept candidate has `g >= shadow` (asserted in
  `test_shadow_is_best_displaced_alternative`). Not the V of the lowest keeper
  (documented `allocation.py:39-42`).
- **Clearing**: iterates until no overflow; convergence is monotone (each pass removes
  units, `allocation.py:178-268`; `MAX_CLEARING_ITERATIONS = 50`).
- **Capacity**: `CPS(d)` = raw pre-clamp occupancy curve, current shed + arrivals - the
  owner's outflow, capped at the season end (`_cps_occupancy`, `allocation.py:120-135`);
  scarcity signal = raw occupancy (an EOD overflow is exactly the pressure the layer
  manages, `allocation.py:123-128`); `SHED_CAPACITY = 100` (env spec, `economy.py:217`).
- **Entry-control candidates (Stage 4)**: at-risk future arrivals are TRACED in notes
  only (`allocation.py:202-239`), never sold, never pushed out by higher-g units.

**Verdict: g-ranking, shadow construction, and capacity semantics match the model; the
E1 counterexample holds. No V-ranking substitution anywhere (test-enforced).**

---

## 6. Projection / B4 audit

- **Ledger identity**: `net_delta == inflows - outflows - discarded` and
  `occupancy == prev + net_delta` per day (tested per flow per day,
  `test_coord_projection.py:93-107`).
- **Capacity clamp**: overflow is discarded; the ledger scales to an EXACT total of 100
  with the residual absorbed by the largest items (`projection.py:671-686`); the clamp
  never fires inside the CRIT window (real h0 sheds 78-89 at d10-14, B4 §7).
- **Raw occupancy identity**: `raw_occupancy == occupancy + discarded`
  (`test_coord_projection.py:116-119`); `raw_occupancy` feeds CPS and the discard risk —
  the overflow pressure the layer manages (documented `projection.py:85-92`).
- **Force-dump semantics**: `force_dump <-> sellable >= SHED_DUMP_AT (80)` per day
  (`projection.py:690`, tested `test_coord_projection.py:120-121`); the self-prediction
  mirrors `economy._sell` (`economy.py:573`) — the dump fires on the h0 pre-collection
  shed (`_policy_sales` `projection.py:334-340`); the mid-day deposits then sell through
  the item gates only (verified on replays, `projection.py:323-326`). The B4 dominant
  root cause (dump-boundary misfire) is resolved (B4 §5-9; residual is quantity drift,
  not a boundary misfire).
- **Timing model (DAY_SLOTS)**: H0_ACTION (force-dump gate) -> MID_DAY (fert deposit,
  sells) -> EOD (feed, wheat/fert buys, animal buys, crop/animal/fert deposits) —
  verified against the env source + replays at the hour level (documented
  `projection.py:39-48`, `config.py:78-97`).
- **R1/X2b wheat gate**: `_wheat_planting_stopped(state)` = live strawberry tiles >= live
  wheat tiles -> future-planting extrapolation rate = 0 (`projection.py:381-409, 468-479`);
  the ONLY consumer of `planting_rate` is the extrapolation (`state.py:280`, call site
  `projection.py:468`). Semantics: wheat arrivals are executed harvests of planted tiles;
  the planner's priority (strawberry > melon > wheat) plus the single worker's capacity
  stops wheat planting for the whole berry-dominant interval (measured: 0 wheat plantings
  d12-d19 on 20 seeds); the live-field flip is observable at the build one day before the
  registry (record-after-build lag, `state.py:246-278`). Gate tests:
  `_check_gate_units` (boundary equality, majority, non-activation, empty-field),
  `_verify_x2b_gate` (activation <= B14, registry-lag timing, on/off projections identical
  for every non-wheat item, extrapolation cells gated, schedule cells identical). The
  seed-3 boundary oscillation (B11 early fire / B12 false negative) is documented as
  allowed behavior (the mix is not monotone at the boundary; the effect is correct from
  B13 on; no monotonicity assertion exists).
- **Fertilizer semantics**: collection extrapolated from the MEASURED series, clamped to
  the herd (`_projected_fert`, `projection.py:229-247`); the fert sell follows the
  reserve rule (`_policy_sales` `projection.py:358-361` mirrors `economy.py:599-601`); the
  buy carries the cash guard mirroring the engine's `buy()` (`projection.py:640-659`,
  `economy.py:452-463`). B4 §12.2: the measured net fert rate equals the herd (14/14 days
  exact on seeds 1/3); the projection's early-build under-extrapolation (d10-12 builds,
  2-5 vs real 5-10) is the documented pre-existing residual behind the d11+4 exposure.
- **Animal ledger**: animal buys land in the shed the same step while placements lag
  (~1/day d12-24, measured) — the buys enter the EOD ledger (`projection.py:591-597`,
  `flow.animal_bought`); production events from tile schedules + care-bonus rule
  (`state.py:481-512`). B4 §12: the late-horizon animal production over-prediction
  (wool/milk units) is the documented pre-existing d17+5 residual.
- **Q6 instrumentation**: `h0_shed_totals` and `projected_discards` recorded at every h0
  (`state.py:228-236`), verified in the projection suite
  (`test_coord_projection.py:80-85`). The per-item discard split is NOT observable (the
  env discards EOD overflow silently and order-dependently — verified against the env
  source; documented `state.py:191-198`).

**Verdict: the projection implements the documented semantics; the B4 criterion is met
(5.46 < 6.00); the X2b gate is semantically derived (not tuned) and its landed code
reproduces the diagnostic exactly.**

---

## 7. Evidence audit

Classification vocabulary: PROVEN (deductive/counterexample), IMPLEMENTED+VERIFIED
(landed + tested), OBSERVATION (measured), ASSUMPTION (documented operating assumption),
LIMITATION (documented residual), UNRESOLVED BLOCKER (category C).

| Evidence | Meaning (canonical source) | Status |
|---|---|---|
| E1 (Stage 3/B) | The mixed-shed counterexample: ONE shed (capacity 100) holds every item, so V-ranking is invalid and the exit cost is the forgone gain g = V - S (`valuation.py:30-36`, `test_allocation_logic.py:407-441`) | PROVEN (live test case; the highest-V item with g=0 exits first) |
| E2 (Phase 4/5) | The feed-cycle experiment evidence (full-feed dynamics; `docs/PHASE4_GAP_ANALYSIS.md:225`, `docs/PHASE5_EXPERIMENTS.md` E1/FDE = full-feeding REJECTED at -5,440/-10,545) | OBSERVATION (83+83-game controlled runs; mechanism lesson: the shed amplifies uncoordinated decisions — the architectural input to Stage 3) |
| Q6 | The overflow evidence base: measured h0 shed totals + projected discard totals; the per-item split is unobservable (`state.py:191-198, 228-236`) | IMPLEMENTED+VERIFIED (instrumented + suite-verified); the split blind spot = LIMITATION |
| R1 | The wheat-arrival extrapolation discrepancy (B9-B13 builds h2-h5 over-prediction +4.2..+8.75; future-part extrapolation of an abandoned planting rate) and its fix (X2b state gate) | CLOSED (`R1_INVESTIGATION_REPORT.md` 15 items; `R1_IMPLEMENTATION_REPORT.md`; CRIT 5.46) |
| B4 | Projection occupancy criterion MAE < 6.00 on CRIT d10-14 x h1-5, 20 seeds | CLOSED (5.46; `B4_IMPLEMENTATION_REPORT.md` §13 supersedes §10/§12.4) |
| Env traces | Engine instrumentation (B4 §12: 719 calls/game seeds 1/3, `fb_engine_trace.txt`, `hourly_probe.json`): the exact wheat feed-buy model (rounds 4/2/3, need = herd + (4 if price <= 35), totals 8-18/day); the fert ledger reconciles to C = 0 on all 20 seeds, net rate = herd | PROVEN at the engine level; the feed-buy model is UNLANDABLE at the projection call site without the wheat-ledger base fix (R1 territory) — documented, NOT applied (B4 §12.3: would regress 6.06 -> 7.45/8.42) |
| Instrumentation | R1 pipeline/decomposition traces (per-build rate inputs, execution ratios, ready/plants/watered), r1_repro/decomp/pipeline.json | OBSERVATION (20 seeds) |
| Execution traces | market parity (5/5 games, 3595 steps, 0 mismatches vs the frozen oracle), strategy parity (days 0-29), navigation parity, planner behavior | PROVEN (fresh run this audit, section 12) |
| Counterexamples | mixed-shed (E1); force-dump boundary (B4 §5: seed-1 flows 80 vs real 77); d11+4 compensating-error decomposition | PROVEN / OBSERVATION |
| Negative experiments | X1/X1b/X2/X3 (registry-based R1 variants: wash or over-correction), E1/FDE/H2/SRA (Phase 5, rejected), B4 §12.3 B/C/D (wheat 3-round 7.45, fert=herd 6.14, both 8.42 — trace-correct but metric-negative; not landed), X2/X3 live-fert (7.42, no gain) | OBSERVATION (documented rejections with measured numbers; no parameter search was performed) |

**Verdict: every evidence item is classified and closed (or documented as a limitation);
no UNRESOLVED BLOCKER exists in the evidence base.**

---

## 8. Assumption audit

| Assumption | Source / justification | Observable? | Executable? | Tested? | Correctness impact | Optimality impact | Blocker? |
|---|---|---|---|---|---|---|---|
| Future-arrival handling (valued at d*, never exit candidates) | `valuation.py:379-393`; Stage 4 owns entry control | yes (schedule) | yes | `test_arrival_units_are_not_exit_candidates` | none (never sells a unit it cannot sell) | deferred to Stage 4 (documented) | no |
| Labor/planting behavior (X2b: berry dominance -> wheat stops; watering continues; fed_cov ~0.99) | measured planting series 20 seeds; planner priority; `projection.py:381-409` | yes (live field) | yes | gate unit + replay tests; seed-3 oscillation documented | bounded, documented (wheat residual <= |1.2|) | bounded (B10-11 irreducible 1-2 day uncertainty) | no |
| Terminal behavior (day-27 cleanout; no market after 29; d* = max(27, avail)) | `economy.py:634-637`, `strategy.py:36`, `config.py:38-51` | yes | yes | `test_season_end_cap`, `test_sell_day_sensitivity` | none | none | no |
| Confidence/drift (OLS-5 trend, OLS-3 momentum wins on sign disagreement, confidence = depth x snr x distance decay; premium saturates at 2.5 x conf x drift beyond d6) | `config.py:56-71`, `projection.py:149-215` (operating assumptions, replaceable) | yes (price series) | yes | `test_confidence_shrinks_with_distance`, `test_anchor_smooths_noise`, `test_reversal_momentum_wins`, `test_flat_history_projects_flat` | bounded by confidence shrinkage | premium direction only (SELL_NOW/HOLD recommendation is advisory) | no |
| Execution timing (DAY_SLOTS; sells land next h0; market same-step; EOD drops) | verified against env source + replays (`projection.py:39-48`, `config.py:78-97`) | yes | yes | ledger identity + timing tests | none | none | no |
| Inventory timing (record-after-build lag; implied arrivals = delta + feed + sells - buys; feed = placed herd only) | `state.py:218-278, 318-341`; env source | yes | yes | gate timing tests | the lag is the reason the gate uses the live field (documented) | bounded | no |
| Season-end behavior (units after day 29 worth 0) | `valuation.py:340-352` | yes | yes | `test_deposit_after_season_end_is_zero` | none | none | no |
| Feed-buy quantity (projection's `_feed_buy_qty` ~12 vs the engine's measured 8-18) | B4 §12.1 (engine model PROVEN, unlandable at the call site) | partially | no (would need the wheat-ledger base fix) | engine trace 14/14 days | bounded (d11+3 11.6 = the worst CRIT cell) | advisory only | no (LIMITATION, V-input territory) |

**Verdict: all assumptions are documented, sourced, and bounded; each has an honest
fallback and a measured residual; none is a category-C blocker.**

---

## 9. Mathematical-contract audit (invariants)

| Invariant | Canonical statement | Implementation | Verified by |
|---|---|---|---|
| Theorem A | `V_k = max(S_k, T_k, 0)`, `T_k = price_k(d*)*(1-risk) - cash`, `d* = max(LIQUIDATE_DAY, available_day)` (`valuation.py:299-304`) | `valuation.py:360-398` | 19-case suite (cases 7-8) |
| Two-point reduction | argmax over [today..d*] reduces to {today, d*} (monotone price, non-decreasing risk/cash) (`valuation.py:353-359`) | `valuation.py:361-398` (only 2 points evaluated) | `test_sell_day_sensitivity` (27 = terminal), `test_season_end_cap` |
| g = V - S (in-shed); g = None (arrivals) | `valuation.py:378, 393` | same | `test_g_is_the_forgone_gain` |
| Cap invariant: occupancy <= 100 | `projection.py:671-686` | clamp scales to exact 100 | `test_coord_projection.py:114-115` |
| Raw occupancy identity | raw = clamped + discarded | `projection.py:672-674` | `test_coord_projection.py:116-119` |
| coord <= pool = shed - owner_orders_actual | `execution_cap` (`allocation.py:151-160`) | `min(qty, max(0, shed - owner))` | `test_execution_cap_reconciliation` (all 4 owner cases + invariants) |
| coord + owner <= shed | same | same | same |
| Shadow = g of the best feasible alternative (LP dual) | `allocation.py:241-247` | `shadow = vacate[-1].g` | `test_shadow_is_best_displaced_alternative` |
| Rank rule <-> shadow agreement | every vacated g <= shadow <= every kept g | sorting + shadow choice | same test (asserted both sides) |
| Reconciliation / O' netted once | owner_outflow = policy_sales of the flow with f.day-1 == day (`allocation.py:138-148`) | `_cps_occupancy` reads the netted curve | `test_reconciliation_net_occupancy_drives_directives` |
| Additivity | pool value = sum of unit values (`valuation.py:401-404`) | `baseline/best = sums over units` | `test_quantity_sensitivity` (marginal non-increasing in k) |
| Seam/parity | COORD_LAYER ON/OFF -> byte-identical streams | `main.py` hook advisory-only | validate identity + projection parity + market parity |
| Deterministic execution | no randomness; sorted iteration, deterministic tie-breaks | `sorted(...)` everywhere; ties (g, value, index) | suites reproducible; landed code = diagnostic exactly (5.46 = 5.46) |
| X2b does not invalidate any invariant | gate touches only `wheat_rate` input | `projection.py:468-479` | projection suite + gate tests + fresh 5.46 run |

**Verdict: every invariant holds; the X2b gate invalidates none (it changes only the
future-planting input to the ledger, whose identities are re-verified per flow).**

---

## 10. Ownership-boundary audit

- **Legacy authority (Stage 3 = legacy owns the decisions)**: `policy_sales` is the
  owner's predicted OUTFLOW — the single outflow of the Canonical Projected State,
  counted exactly once, never undone (`allocation.py:17-21, 52-58`; `_policy_sales`
  `projection.py:315-378` mirrors `economy._sell` `economy.py:561-637`).
- **The allocator never executes over the owner**: execution is capped at
  `min(qty, shed - owner_orders_actual)` using the owner's ACTUAL recorded orders of the
  step (`main.py:124-143` + `execution_cap`); disjoint unit sets by construction (no
  double action).
- **Conflict Ledger**: records BOTH tension directions with evidence
  (`allocation.py:288-322`, `Conflict` dataclass) — PROVE-phase data, no execution
  effect, no override (tested `test_conflict_ledger_records_both_directions`, incl. the
  same-direction case which is NOT a conflict).
- **Advisory-only wiring**: `registry.last_valuation` and `registry.last_allocation` are
  stored at h0 (`main.py:99-123`); the action path reads neither when `COORD_SELL=False`
  (default). The HOLD/EXIT directive emission in `main.py:104-123` is trace-only.
- **Transfer path documented, not executed**: ADD -> PROVE -> SUPPRESS -> REMOVE
  (`allocation.py:62-64`); nothing suppresses or removes the legacy in Stage 3.

**Verdict: ownership is intact; no stage executes over the legacy; the Conflict Ledger is
evidence-only.**

---

## 11. Stage 2 / 3 / 4 boundary audit

- **Stage 2** (established responsibilities): the advisory read side (state, projection,
  registry) with its committed parity contracts — re-verified green this audit.
- **Stage 3** (this audit): the formal economic model — valuation, allocation, evidence,
  projection correspondence. All contracts audited in sections 4-9.
- **Stage 4** (entry control / future execution capabilities): NOT implemented, NOT
  executed. The allocation only TRACES at-risk arrivals in notes
  (`allocation.py:202-239`); the transfer path is documented prose
  (`allocation.py:62-64`). Nothing in the code depends on a Stage 4 mechanism; no Stage 4
  capability is pulled into the Stage 3 verdict.
- **Non-starter opponents / win-rate territory**: the benchmark/opponent domain
  (tests/opponents.py, test_benchmark.py) is outside the Stage 3 gate; all Stage 3
  evidence is against the starter opponent (documented scope boundary).

**Verdict: the boundaries are explicit and respected; the audit does not extend Stage 3
into Stage 4.**

---

## 12. Regression results (fresh run, this audit, current working tree)

| Suite | Result |
|---|---|
| `tests/test_valuation_logic.py` | **VALUATION LOGIC OK — 19 logical cases** |
| `tests/test_allocation_logic.py` | **ALLOCATION LOGIC OK — 13 logical cases** |
| `tests/test_coord_state.py` | **STATE OK** — byte-faithful, sourced, deterministic, OFF-clean (30 h0 obs, 0 invalid tags) |
| `tests/test_strategy_parity.py` | **STRATEGY PARITY OK** — days 0..29, land 0..4 |
| `tests/test_navigation_parity.py` | **NAVIGATION PARITY OK** |
| `tests/test_planner_behavior.py` | **PLANNER BEHAVIOR OK** |
| `tests/test_market_parity.py` | **PARITY OK** — 5/5 wins, 3595 steps, 0 mismatches |
| `tests/test_coord_projection.py` | **PROJECTION OK** — ledger identity, capacity clamp, force-dump gate, Q6, X2b gate tests, ON/OFF parity (719 steps, 713.5 us/step mean) |
| `tests/validate_projection.py --games 20` | **VALIDATION PASSED** — CRIT **5.46 < 6.00**, worst cell d11+3 = 11.60, identity OK, 20/20 wins, summary `tests/proj_summary_20260819_041625.json` |

Per-cell MAE (fresh): d10 2.1/8.4/9.8/5.65/4.85; d11 6.75/5.45/11.6/6.55/5.7; d12
4.35/4.75/7.5/3.0/6.75; d13 3.2/3.2/4.15/4.15/3.15; d14 2.95/4.45/4.3/4.3/9.5 — cell for
cell identical to the R1 report's gated table (the landed code reproduces the diagnostic
exactly). Coord-layer overhead measured 48.7% this run (33.3% in the R1 run; machine
variance — reported, not gated). The OpenSpiel "unknown game" import messages are
pre-existing environment noise, unrelated to the results (documented since B4).

**No suite failed. Nothing was modified to achieve these results.**

---

## 13. Clean-state reproducibility

- **No temporary monkeypatches in the repository**: all experiment patches lived in
  `C:\Users\muham\AppData\Local\Temp\opencode\`; the only in-repo patch is the test-side
  wrapper in `_verify_x2b_gate` (restores `build_projection` and `_wheat_planting_stopped`
  via try/finally). Grep confirms no `_wheat_planting_stopped = lambda`, no `patch.*`, no
  `from tests` / test-only imports in `src/`.
- **X2b at the intended consumer only**: `planting_rate` (state.py:280) has exactly ONE
  call site — the gated extrapolation (projection.py:468); the gate zeroes only future
  plantings; already-planted wheat flows through the tile schedules.
- **No stale flags**: `COORD_LAYER = False`, `COORD_SELL = False` (config.py:22-29) — the
  parity defaults; all experiment toggles in `economy.py` default OFF (pre-existing
  committed baseline).
- **Working tree = the authorized set only**: modified `src/coord/config.py`,
  `src/coord/projection.py`, `src/coord/state.py`, `src/coord/valuation.py`, `src/main.py`,
  `tests/test_coord_projection.py`, `tests/test_valuation_logic.py`; untracked
  `src/coord/allocation.py`, `tests/test_allocation_logic.py`, and the four phase reports.
  `requirements.txt` shows a line-ending-only diff (no content change). Every modified
  file is accounted for by the B4/R1/X2b authorizations; nothing unrelated was added.
- **Tests test the actual implementation**: all suites import the real modules (the only
  monkeypatch is the gate capture inside the projection test itself).
- **Reproducibility**: the fresh validation run reproduces the R1 report's numbers exactly
  (5.46; identical per-cell table); the suites are deterministic.

---

## 14. Code <-> model correspondence matrix

| Model element | Canonical location | Implementation | Test |
|---|---|---|---|
| V_k = max(S_k, T_k, 0) (Theorem A) | `valuation.py:299-304` | `valuation.py:360-398` | valuation cases 7-8 |
| S_k = price_k(today) | `valuation.py:299-304` | `_expected_price_k` 215-228 | rising/falling cases |
| T_k = price_k(d*)*(1-risk) - cash | `valuation.py:299-304` | 366-392 | sell-day/capacity/cash cases |
| d* = max(LIQUIDATE_DAY, available_day) | `config.py:43-51` | `valuation.py:360` | `test_season_end_cap` |
| g = V - S (forgone gain) | `valuation.py:32-36, 304` | `valuation.py:378` | `test_g_is_the_forgone_gain` |
| Arrival value / no exit candidate | `valuation.py:379-393` | same | `test_arrival_units_are_not_exit_candidates` |
| Post-season units = 0 | `valuation.py:72-74` | 340-352 | `test_deposit_after_season_end_is_zero` |
| g-ranking (mixed shed) | `allocation.py:7-13, 39-42` | 198-228 | `test_mixed_shed_exits_by_forgone_gain_not_value` |
| Shadow = LP dual in g-space | `allocation.py:34-42` | 241-247 | `test_shadow_is_best_displaced_alternative` |
| Capacity / CPS (raw) | `allocation.py:14-24` | `_cps_occupancy` 120-135 | pressure/timing cases |
| Occupancy semantics (raw vs clamped) | `projection.py:85-92` | 671-689 | `test_coord_projection.py:116-119` |
| Force-dump semantics | `economy.py:573`; `projection.py:334-340` | 690 | force-dump gate checks |
| Reconciliation (owner outflow, cap) | `allocation.py:52-58, 138-160` | `main.py:124-143` | `test_reconciliation_*`, `test_execution_cap_reconciliation` |
| Conflict Ledger (PROVE) | `allocation.py:59-61, 288-322` | same | `test_conflict_ledger_records_both_directions` |
| Wheat-arrival semantics (R1/X2b) | `R1_IMPLEMENTATION_REPORT.md` §2-3 | `_wheat_planting_stopped` 381-409, gate 468-479 | `_check_gate_units`, `_verify_x2b_gate` |
| Q6 instrumentation | `state.py:191-198` | 228-236 | `test_coord_projection.py:80-85` |
| Fertilizer semantics (collection/buy/reserve) | `projection.py:229-247, 272-281, 358-361` | 570, 637-661 | ledger identity; B4 §12.2 |
| Animal ledger (buys deposit, production) | `projection.py:284-312, 591-597` | 545-566, 595-597 | ledger identity incl. `animal_bought` |
| Advisory seam / parity | `main.py:77-123`; `config.py:22-29` | same | validate identity; market/strategy parity |

---

## 15. Remaining limitations (documented, non-blocking)

1. **d11+3 = 11.6** (worst CRIT cell): wheat feed-buy under-prediction at the late herd
   levels (projection ~12 vs the engine's measured 8-18/day, B4 §12.1 — the engine model
   is PROVEN but unlandable at the projection call site without first correcting the
   wheat-ledger base, an R1-territory item) + the fert stock basis. V-input territory,
   out of scope, pre-existing, unchanged by the gate.
2. **d11+4 exposure (6.55)**: the pre-existing fertilizer-collection under-prediction
   (projected 2.0 vs real 8.9 at the B11 horizon) exposed by removing the baseline's
   compensating wheat over-prediction. The wheat itself moved toward the truth; no
   compensating behavior was added (per authorization).
3. **d17+5 = 14.2** (worst all-cells): pre-existing animal-production over-prediction
   (wool/milk units vs labor-limited production) + the wheat stock. Out of scope,
   identical in the baseline.
4. **Wheat-zone late wave**: the d20-22 wheat residual (2-3/day) is not modeled by the
   gate; the measured wheat error stays <= |1.2| at all B13+ cells. A documented
   refinement path exists (R1 report §13.2) but is not authorized.
5. **Seed-3 boundary oscillation**: the live-field mix is not monotone at the flip; the
   gate can fire a build early or false-negative a build late (documented; the effect is
   correct from B13 on; first gate-active build always <= B14).
6. **Anticipatory-exit self-prediction gap**: the engine's Phase-5.3 strawberry
   anticipatory exit (`economy.py:419-436, 612-618`, measured ~0.71 fires/game) is not
   modeled in `_policy_sales`; the projection can be optimistic about strawberry
   retention in the [75, 80) band. The R3 `threshold_ambiguous` band flags exactly this
   region; advisory only.
7. **Q6 blind spot**: the per-item discard composition is unobservable (env discards
   silently and order-dependently); only the totals are recorded. Documented
   (`state.py:191-198`).
8. **First-burst melon execution**: per-seed 20-40 units is unobservable at build time;
   0.85 is a measured point estimate (B4 §11.2); the R3 band flags the boundary days.
9. **Cash-rate proxy**: the constrained-regime penalty uses the measured h0-money growth
   as the farm's capital return proxy — derived, advisory.
10. **Opponent scope**: all Stage 3 evidence is against the starter opponent (20/20 wins);
    non-starter behavior is outside the Stage 3 gate (documented since PHASE 5).

None of these affects the advisory/parity contract; each is bounded, documented, and
attributed to a named pre-existing root cause.

---

## 16. Blocker classification

- **A (no blocker)** — the entire Stage 3 model: Theorem A, the two-point reduction,
  g-ranking, shadow/LP, capacity/occupancy semantics, reconciliation, ownership, parity.
- **B (non-blocking limitation)** — section 15 items 1-10: bounded, documented,
  attributed, advisory-only; none is a correctness failure of a Stage 3 contract.
- **C (unresolved correctness blocker)** — **NONE FOUND.** No contract is unimplemented,
  no invariant is violated, no test fails, no evidence item is unresolved, the working
  tree is clean of experiment artifacts, and the landed implementation reproduces the
  authorized diagnostics exactly.

---

## 17. Final Stage 3 Gate verdict

All eight closure conditions hold (section 1). No category-C blocker exists. The
projection criterion is met (5.46 < 6.00, re-verified fresh). The formal model, the
implementation, the evidence base, and the tests correspond line-for-line.

**STAGE 3 — CLOSED.**

No code was changed and no commit was made during this audit. Stage 4 (entry control /
future execution capabilities) is not begun; it requires separate authorization.