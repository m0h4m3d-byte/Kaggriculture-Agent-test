# BUY-SIDE DECISION PRIMITIVE — REFINEMENT IMPLEMENTATION REPORT

**Status: IMPLEMENTATION SUCCESSFUL — REFINEMENT LAYER READY FOR ACTIVATION REVIEW**

This report documents the authorized implementation of the BUY-side Decision
Primitive as a **read-only refinement layer** (`src/coord/evaluation.py` plus
minimal additive production integration), per the authorization
`BUY-SIDE DECISION PRIMITIVE REFINEMENT IMPLEMENTATION`.

- Baseline (immutable): HEAD `2d6c2143656be86e07200818e803c3b74f59615e`,
  tag `stage-3-final`. No commits, no history rewrite, no pushes.
- Prior gate: `BUY_SIDE_DECISION_PRIMITIVE_IMPLEMENTATION_READINESS_GATE.md`
  (verdict CONDITIONALLY READY — conditions satisfied here).

---

## 1. Files created

| File | Role |
|---|---|
| `src/coord/evaluation.py` | The authorized production change: the Stage-4 BUY-side evaluator (refinement layer). Port of the validated prototype `research/evaluation_probe.py` plus the authorization-contract wrapper `evaluate` and the advisory selection helper `candidate_set`. |
| `research/run_refinement_validation.py` | Research harness (untracked): re-runs the complete A–J shadow validation against the **production** evaluator by rebinding the harness entry point, plus static scan, import-graph check, advisory-safety checks, runtime and memory measurement. |
| `research/smoke_buy_advisory.py` | Research harness (untracked): end-to-end advisory smoke — two full games on seed 1, COORD_BUY OFF vs ON, byte-identical action stream check, dynamic registry content check, timing overhead. |
| `BUY_SIDE_DECISION_PRIMITIVE_REFINEMENT_IMPLEMENTATION_REPORT.md` | This report. |

No other files were created. No files under `tests/` were created or touched.

## 2. Files modified

| File | Change |
|---|---|
| `src/coord/config.py` | Added `COORD_BUY = False` immediately after `COORD_SELL` (Stage 4 BUY-side refinement parity toggle; OFF by default = never imported or called). |
| `src/coord/state.py` | Added registry fields `h0_buy_evaluations: Dict[int, object] = {}` and `last_buy_evaluation = None` after `executed_directives` (typed `object` to avoid an import cycle). |
| `src/main.py` | Added the Stage-4 advisory block inside the existing `if coord_cfg.COORD_LAYER:` h0 branch, immediately after the Stage-3 allocation build and before the COORD_SELL block, guarded by `if coord_cfg.COORD_BUY:` (see §3). |

All three edits are strictly additive. The git diff contains only these three
files; the regression suite runs byte-identical action streams at the default
config (see §13, §15).

## 3. Exact architectural integration

```
Existing Agent (src/main.py agent_function)
   │  (day/h0 decision point, COORD_LAYER h0 block)
   ├── build_economic_state → build_projection → registry.record          [stage 1]
   ├── value_flows → registry.last_valuation / h0_valuations              [stage 2]
   ├── allocate   → registry.last_allocation / h0_allocations             [stage 3]
   ├── [NEW] if coord_cfg.COORD_BUY:
   │       for cand in candidate_set(state, registry, projection):
   │           evaluate_action(state, registry, projection, cand)
   │       registry.h0_buy_evaluations[day] = ...
   │       registry.last_buy_evaluation = ...                              [stage 4]
   └── legacy buy/sell gates (src/economy.py) keep FULL ownership of
       every order; the evaluator never emits, vetoes, or edits anything
```

- The evaluator block runs at **h0 only** (inside the existing `hour == 0`
  branch), after the projection/valuation/allocation are built, so it reuses
  prebuilt structures and adds no duplicate work.
- **Advisory only, by construction**: the block writes exclusively to
  `registry.h0_buy_evaluations` / `registry.last_buy_evaluation`. It does not
  touch `orders`, `jobs`, `actions`, or any legacy gate; `COORD_SELL` and the
  legacy gates are downstream of the block and unmodified.
- **Off by default**: `COORD_BUY=False` means the module is never imported
  (`from src.coord.evaluation import ...` sits inside the guard) and the block
  is dead code — production is byte-identical to the stage-3 baseline.
- **Enabled advisory**: `COORD_BUY=True` observes and publishes only; the
  advisory smoke (see §15) proves the action stream is unchanged.

## 4. Evaluator contract

```
evaluate_action(state, registry, projection, candidate) -> ActionValuation
evaluate(candidate, state, context) -> ActionValuation   # authorization
    # contract; context carries prebuilt 'registry' and 'projection'

ActionValuation:
  candidate, legal
  branch_buy / branch_nothing / branch_diff      # E[V|BUY], E[V|DO_NOTHING]
  direct_cost, capital_cost, labor_cost,
  capacity_cost, downstream_effects              # the six economic terms
  risk_band                                      # MEASURED uncertainty band
  net_value, recommend (BUY | DO_NOTHING | AMBIGUOUS)
  reason                                         # full trace with every term
  buy_outcome / nothing_outcome                  # BranchOutcome:
      terminal_cash, cash_curve, shed_curve, gate_events, produced,
      unfed_days, terminal_shed_value, feed_bought, fert_bought,
      animals_bought, seeds_bought, labor_used

Decision rule (class-5 labeled policy, in the trace):
  MV = E[V|BUY] − E[V|DO_NOTHING] − direct − capital − labor − capacity − downstream
  BUY iff net − band > 0;  DO_NOTHING iff net + band < 0;  else AMBIGUOUS.
  E[V|branch] = gross terminal cash (candidate upfront excluded)
                + terminal shed value; the branch diff already embeds the
                candidate cost, subtracted once via direct_cost.
```

`candidate_set(state, registry, projection)` returns the candidates the
current agent's own documented production gates would consider buying today —
a **selection** helper (which candidates get published in the advisory trace),
never a decision bound. Verdicts come exclusively from `evaluate_action`.

## 5. Dependency graph

```
src/coord/evaluation.py
   ├── src.coord.config      (HORIZON_DAYS, SEASON_END_DAY, LIQUIDATE_DAY,
   │                          ENV_ANIMALS/CROPS/LAND_*, ENV_FIB)
   ├── src.coord.state       (CoordRegistry, EconomicState, _plant/_animal_schedule)
   ├── src.coord.projection  (_projected_price, price_confidence, _feed/_fert/_animal
   │                          _buy_qty, _projected_buys, _policy_sales, _milk_classification)
   ├── src.coord.valuation   (value_flows — shadow-price source)
   ├── src.coord.allocation  (allocate — shadow-price source)
   └── src.economy           (SHED_CAPACITY, SHED_DUMP_AT, SELLABLE, SEED_COST,
                              PLAN, FEED_RESERVE, RESERVE, LAND_DAYS)

NO module imports evaluation.py (verified: economy, state, projection,
valuation, allocation, main are import-free of it). economy.py stays a leaf.
No circular import; the module loads lazily inside the COORD_BUY guard.
```

## 6. Six-way parameter classification (every evaluator input, exactly once)

| Parameter | Class |
|---|---|
| Animal costs, seed costs, land costs, FIB hire curve, production schedules (first_yield_day, interval, max_yield, max_held, product), market curves/base prices, SHED_CAPACITY 100, SEASON_END_DAY 29, SHED_DUMP_AT 80, SEED_COST, LAND_DAYS | 1. OBSERVED FACT (env spec, verbatim) |
| Sheep/cow event-feasibility N(p) arithmetic (placement + first_yield + k·interval, capped at max_held), crop schedule arithmetic, placement-day estimate, affordability bounds | 2. DERIVED CONSTRAINT (spec arithmetic) |
| Price drift + confidence, arrival execution ratio, planting rate, placement rate, farm cash rate, shed shadow price, measured arrival spread | 3. MODEL OUTPUT (measured series) |
| day, money, shed, seeds, placed herd, field rows, hands, hires, market prices/inventory, tile views | 4. STATE VARIABLE (measured inputs) |
| HORIZON_DAYS 5, LIQUIDATE_DAY 27 (= SELL_ALL_AFTER, the legacy liquidation day — the current agent's own gate, self-predicted, not an env fact), LABOR_STEPS + STEPS_PER_WORKER_PER_DAY 20, the risk policy (band = measured spread; BUY iff net−band>0 …), the milk bull/bail self-prediction | 5. POLICY ASSUMPTION (shared operating frame, labeled, in the trace) |
| Legacy buy/sell gates (feed/fert/animal/seed/land), PLAN targets, seed-plan caps, sell hold days, `_feed_buy_qty`/`_fert_buy_qty`/`_projected_buys`/`_policy_sales` (reused by call), `candidate_set` selection gates | 6. HARD-CODED HEURISTIC (self-prediction inside the DO_NOTHING branch and inside candidate_set ONLY — never decision bounds) |

Group-6 values appear **only** as self-prediction of the current agent's
behavior inside the counterfactual DO_NOTHING branch (and as selection gates
in `candidate_set`) — never as verdict bounds. The verdict is a function of
`net_value` vs the measured `risk_band` only.

## 7. Proof of no hidden Class-6 decision parameters

- **Static scan**: `src/coord/evaluation.py` contains none of the forbidden
  literals (`MAX_`, `MAX_SHEEP`, `max_sheep`, `BUY_UNTIL`, `buy_until`,
  `day <= 22`, `day < 23`, `unplaced <= 1/2`, `UNPLACED_`, `<= 1 or`,
  `<= 2 and`, `tests/`, `replays`, `opponent`) — verified by the harness
  re-scan (see §16) and a direct grep during implementation.
- **No sheep rule**: the validated sheep policy (day≤22 / unplaced 1/2 /
  momentum) is absent from the production module; it exists only as the
  harness-side oracle `one_recent` in `research/run_shadow_validation.py`
  (never an evaluator input). Sheep legality = env affordability only.
- **No caps, no days, no commodity rules**: there is no sheep count limit,
  no cap-6/cap-8 constant, no day-22 rule, no one-recent logic, no sell-hour
  rule, no fallback threshold, no unexplained risk coefficient or tie-breaker.
  The only day-conditional logic is the self-predicted legacy gates inside
  the DO_NOTHING branch and the selection gates of `candidate_set`, both
  documented group-6 (§6).
- **Every numeric policy choice is labeled class 5 and appears in the reason
  trace**; every measured quantity is class 3 and comes from the registry
  series.
- During implementation, the prototype's `FERT_BUY_*` literals were removed
  from the port in favor of reusing the exact gate function `_fert_buy_qty`
  (self-prediction by call) so that no group-6 constant is even re-declared
  in the evaluator.

## 8. Baseline separation (contamination audit)

The branch simulation marks its own parts explicitly (documented in the
module docstring and mirrored here):

| Part | Attribution |
|---|---|
| Self-predicted legacy gates in the DO_NOTHING branch (`_policy_sales`, `_feed_buy_qty`, `_fert_buy_qty`, `_projected_buys`, seed plan, land gate), LIQUIDATE_DAY/SELL_ALL_AFTER, milk bull/bail | **production policy** (group 6/5) — the counterfactual is the current agent's own behavior |
| Price drift/confidence, execution ratio, planting/placement rates, farm cash rate, shed shadow price, arrival spread | **forecast/model** (group 3) — measured series, never assumed |
| Legality, availability, schedule arithmetic, event-feasibility N(p), affordability | **state-derived** (groups 1/2/4) — observation + env spec |
| The MV formula (branch_diff minus direct/capital/labor/capacity/downstream) and the band rule | **economic consequence** — the only decision input; net vs band |

The separation is mechanically clean: the legacy gates are called by
reference from `src/coord/projection.py`/`src/economy.py` (unchanged stage-3
code), never re-implemented, so there is no contamination by copy. The
contamination concern from the readiness gate (sharing the current agent's
operating frame on both sides of the comparison) is bounded: both branches
share the identical frame, so frame errors cancel in the difference, and the
frame itself is labeled class 5 in the trace.

## 9. AMBIGUOUS behavior

- `AMBIGUOUS` is a genuine third state returned whenever the **measured**
  band covers zero: `net − band <= 0` and `net + band >= 0`. It is never
  silently collapsed to DO_NOTHING. The only folding in the codebase is the
  *illegal* candidate path (not affordable / not available), which returns
  `legal=False, recommend='DO_NOTHING'` with the reason
  `'illegal: not affordable or not available'` — a documented, labeled
  policy decision, not a default.
- The band is measured (max of price uncertainty via `price_confidence`,
  measured arrival spread, and capacity uncertainty via the shed shadow
  price) — never a fixed fraction (probe J: short 2-day history ⇒ wide
  band 12.0; the real-game smoke recorded `AMBIGUOUS net=5.0 band=66.0` on
  day 0 with a 1-day history).
- Probe J asserts the consistency property: AMBIGUOUS iff the band covers
  zero, BUY iff net−band>0, DO_NOTHING iff net+band<0.

## 10. Seed-38 behavior

Probe C (the mandatory seed-38 acceptance probe) runs against the production
evaluator on the corrected d14 state (pre-decision money 778, refusal frees
+500). Results on the production port:

- gate events differ between the BUY and DO_NOTHING branches (cash-path
  coupling represented — the feed gate / animal-gate refire is visible);
- capital term 3314.4 (> 0 — the cash-path opportunity cost measured);
- labor saturation measured and the labor term positive;
- downstream term computed; the reason trace attributes the drivers;
- no-capital and no-labor mutation probes each weaken the refusal
  (the terms genuinely drive the verdict);
- **there is no Seed-38 special case** — no seed check, no fixed refusal,
  no seed data anywhere in the evaluator. The seed's effect enters
  exclusively through the three general signals (cash, labor, downstream)
  from the observation.

## 11. Supported candidates

`BUY_ANIMAL` (SHEEP, COW — and any ENV_ANIMALS entry with a PLAN target, by
genericity), `BUY_SEED` (STRAWBERRY, MELON, WHEAT), `BUY_FEED` (WHEAT),
`BUY_FERT` (FERTILIZER). All are commodity-agnostic in the evaluator: the
only commodity strings are env-spec keys and the self-predicted legacy gate
names. Probes A–J + I exercise SHEEP, COW, WHEAT (feed), FERTILIZER,
STRAWBERRY (seed).

## 12. Disabled candidates

- `HIRE` and `BUY_LAND`: the evaluator's `_derive_effects` implements their
  cost side (needed to keep `_legality` total), but their **benefit models
  are incomplete** (hire's `hands_delta` is unused; land's tile effect is
  unmodeled) — exactly as the readiness gate concluded. Therefore
  `candidate_set` **never emits** HIRE or BUY_LAND candidates and the
  advisory integration can never evaluate them. A future authorization is
  required to complete these benefit models and activate the candidates
  (see §20).

## 13. Regression results

All 8 regression tests re-run at the default config (COORD_LAYER=False,
COORD_BUY=False) after integration — **8/8 PASS**:

| Test | Result |
|---|---|
| test_allocation_logic | ALLOCATION LOGIC OK — 13 logical cases |
| test_navigation_parity | NAVIGATION PARITY OK |
| test_strategy_parity | STRATEGY PARITY OK — all gates match monolith, days 0..29, land 0..4 |
| test_planner_behavior | PLANNER BEHAVIOR OK |
| test_valuation_logic | VALUATION LOGIC OK — 19 logical cases |
| test_market_parity | PARITY OK — 5 games, 3595 steps, 0 mismatches, 5/5 wins |
| test_coord_state | STATE OK — byte-faithful read, OFF-clean (COORD_LAYER=False leaves the registry untouched) |
| test_coord_projection | PROJECTION OK — ledger identity, capacity clamp, force-dump gate, ON/OFF parity hold |

(The OpenSpiel "unknown game" lines in the output are pre-existing harness
noise from kaggle_environments import, present at baseline too.)

## 14. Shadow validation results (A–J re-run against the PRODUCTION evaluator)

`research/run_refinement_validation.py` rebinds the harness entry point
(`evaluate_action`, `ActionCandidate`) to `src.coord.evaluation` and re-runs
every probe with its assertions. **ALL PROBES PASS.** Every number matches the
validated prototype exactly:

| Probe | Production evaluator | Prototype (reference) |
|---|---|---|
| A sheep, pipeline open (d16) | BUY +227.3 band 1.2 | BUY +227.3 band 1.2 |
| B sheep, late window (d22) | DO_NOTHING −615.1 band 0.0 | DO_NOTHING −615.1 |
| C seed-38 coupling (d14) | DO_NOTHING −3418.8 band 0.4 | DO_NOTHING −3418.8 |
| D1 wheat, money-constrained (d12) | BUY +5808.7 band 0.0 | BUY +5808.7 |
| D2 wheat-alone post-refusal (d14) | BUY +1115.5 band 0.0 | BUY +1115.5 |
| E1 fert near-neutral (d12) | DO_NOTHING −195.9 band 1.8 | DO_NOTHING −195.9 band 1.8 |
| E2 fert negative (d24) | DO_NOTHING −673.3 band 0.0 | DO_NOTHING −673.3 |
| F capacity-constrained (d16) | DO_NOTHING −283.3 band 0.0 | DO_NOTHING −283.3 |
| G capital-constrained (d14) | DO_NOTHING −13815.8 band 0.0 | DO_NOTHING −13815.8 |
| H labor-constrained (d14) | DO_NOTHING −304.3 band 0.8 | DO_NOTHING −304.3 |
| I competing candidates (d12) | 4 candidates, strict ranking | 4 candidates, strict ranking |
| J uncertain, short history (d12) | DO_NOTHING −220.3 band 12.0 | DO_NOTHING −220.3 band 12.0 |

The A–J **assertion set** also re-ran (A buy-branch wool gain, B value term
binding, C mutation probes and gate-event coupling, D categoricals, E
near-neutral/negative controls, F capacity term, G gate-refire delta, H labor
saturation, I strict ranking, J band-consistency) — all green.

## 15. Parity results

- **Default parity (OFF = stage-3 baseline)**: at the production default
  both toggles are False; the evaluator module is never imported. The 8-test
  suite (including test_market_parity's 5-game, 3595-step, 0-mismatch run and
  test_coord_projection's ON/OFF stream parity) passes identically to
  baseline.
- **Advisory-enabled parity (COORD_BUY=True cannot change decisions)**:
  `research/smoke_buy_advisory.py` ran seed 1 twice — COORD_BUY False vs
  True (COORD_LAYER True both) — and the action streams are **byte-identical**
  (0 mismatches, identical rewards). The evaluator populated
  `h0_buy_evaluations` dynamically (e.g. day 0 sample: `BUY_ANIMAL(COW) qty=1
  -> AMBIGUOUS net=5.0 band=66.0` — a measured-band verdict from a 1-day
  price history), i.e. real state-derived advisory content with zero decision
  impact.

## 16. Static scan results

`src/coord/evaluation.py` re-scanned inside the validation harness and by
direct grep with the full forbidden list (`MAX_`, `MAX_SHEEP`, `max_sheep`,
`BUY_UNTIL`, `buy_until`, `day <= 22`, `day<=22`, `day < 23`, `day<23`,
`unplaced <= 1`, `unplaced<=1`, `unplaced <= 2`, `unplaced<=2`, `UNPLACED_`,
`<= 1 or`, `<= 2 and`, `tests/`, `replays`, `opponent`):

- **0 hits** in the production module (pass).
- No test/replay/opponent data of any kind (the docstring's former literal
  mention of the word was reworded so even the scan of the source text is
  clean).

## 17. Import results

- `import src.main` and `import src.coord.evaluation` clean (Python 3.13.14).
- Module load order verified: config → state → projection → valuation →
  allocation load before evaluation; economy and state **do not** import
  evaluation (asserted in the harness); no circular import.
- The evaluation module is loaded lazily inside the COORD_BUY guard, so even
  its import cost is zero in the default config.

## 18. Runtime measurements (measured, not guessed)

| Metric | Value | Envelope |
|---|---|---|
| Per-call (one candidate, both branches) | 13.06 ms (20 calls) | 1.6 vCPU — feasible |
| Worst-case day (1 candidate × 24 h) | 313.4 ms/day | < 1 s/day — feasible |
| Memory peak (tracemalloc, one evaluation) | 65.4 KiB | 6.5 GiB RAM — negligible |
| Real-agent overhead (seed 1, COORD_BUY ON vs OFF) | +0.81 ms/step mean (1.16 → 1.96 ms) | 100 MiB submission — negligible |
| Prototype reference per-call | 13.47 ms, worst day 323 ms | identical magnitude |

Total game impact: the evaluator runs once per h0 for a handful of candidates
(≤ 6); even a 6-candidate day costs ~80 ms once per day out of a 24-step day,
well inside every budget.

## 19. Remaining risks (unchanged from the readiness gate)

1. **Model risk (forecast)**: branch outcomes depend on the measured price
   drift, execution ratios, and rates; the band captures price/arrival/
   capacity uncertainty but not regime changes. Advisory only — the legacy
   agent is unaffected.
2. **HIRE / BUY_LAND benefit models incomplete**: candidates are not
   activated (see §12); must not be enabled without a new authorization.
3. **Shared operating frame**: both branches share the class-5 frame
   (LIQUIDATE_DAY 27, labor-step model, risk policy); frame errors cancel in
   the difference but are not zero-risk. The frame is labeled in every trace.
4. **Placement-rate measurement**: `_placement_rate` uses a 3-day measured
   window with a documented 1.0/day research fallback when the history is
   empty (the fallback is a labeled class-3 default, and it appears
   symmetrically in both branches).
5. **Activation review pending**: flipping COORD_BUY to True for control is a
   separate authorization (see §20); the advisory integration itself is
   verified decision-neutral (byte-identical streams).

## 20. Explicit next authorization boundary

The next authorization is a **BUY-SIDE ACTIVATION REVIEW** (a separate,
future message). It would cover at minimum:

1. **When/if COORD_BUY may be enabled** in production (advisory-trace
   collection) — with re-verification of parity and runtime on the target
   harness (100 MiB / 6.5 GiB / 1.6 vCPU, `/kaggle_simulations/agent/`).
2. **Whether the evaluator may ever feed the legacy gates** (control
   activation) — this is a NEW architectural change (refinement layer →
   decision layer) and is explicitly NOT part of this implementation.
3. **Completing the HIRE and BUY_LAND benefit models** before those
   candidates can be activated.
4. Any adjustment to the class-5 policy assumptions (labor-step model, risk
   policy, liquidation frame) — all currently documented decisions of the
   research model.

Until such an authorization arrives, the repository remains at the
stage-3-final baseline + the additive refinement layer, with COORD_LAYER,
COORD_SELL, and COORD_BUY all OFF by default.

---

## Repository state at completion

- HEAD: `2d6c2143656be86e07200818e803c3b74f59615e` (unchanged, no commits)
- Tag `stage-3-final`: intact (points at the baseline HEAD)
- Modified (tracked): `src/coord/config.py`, `src/coord/state.py`,
  `src/main.py` (all additive; see §2)
- New (untracked): `src/coord/evaluation.py`,
  `research/run_refinement_validation.py`, `research/smoke_buy_advisory.py`,
  this report (plus the pre-existing untracked research/ and gate report)
- `git diff` against HEAD: the three additive edits only — no deletions, no
  renames, no re-architecture, no test changes.
- Stopped here by design: **no commit, no push, no history rewrite**.