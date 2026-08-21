# Stage 4 Definition & Authorization Audit Report

Date: 2026-08-19. Preparation and architecture-definition session only: NO Stage 4
implementation, NO code changes, NO tuning, NO experiments, NO push, NO tag. The Stage 3
baseline commit is immutable for this session.

---

## 1. Stage 3 baseline and commit hash

| Item | Value |
|---|---|
| Baseline commit | **`2d6c2143656be86e07200818e803c3b74f59615e`** (`main`) |
| Message | `PHASE 6 STAGE 3 CLOSED: final audited baseline (2026-08-19) - B4 CLOSED (CRIT 5.46 < 6.00), R1/X2b wheat gate landed, Theorem A / V / g = V - S / mixed-shed g-ranking / shadow construction verified, full regression suite green; advisory-only (COORD_LAYER / COORD_SELL = False)` |
| Audit result | STAGE 3 — CLOSED (`STAGE_3_FINAL_AUDIT_REPORT.md`, committed) |
| CRIT | 5.46 < 6.00 (validate_projection, 20 seeds; worst cell d11+3 = 11.6) |
| Regression | Full suite green at the baseline: valuation 19/19, allocation 13/13, state, strategy/navigation/planner/market parity (5/5 wins, 3595 steps, 0 mismatches), projection incl. X2b gate tests, ON/OFF identity OK |
| Theorem A | `V_k = max(S_k, T_k, 0)`, `T_k = price_k(d*)*(1 - risk) - cash`, `d* = max(LIQUIDATE_DAY, available_day)` (valuation.py:299-304) |
| V semantics | Two-point executable valuation (today vs d*); arrivals valued at d*, never exit candidates; post-season units = 0 |
| g = V - S | Forgone gain of an in-shed unit; the allocator's exit cost |
| Mixed-shed ranking | g-ranking (E1 counterexample PROVEN): the highest-V unit with g=0 exits first |
| Shadow construction | LP dual in g-space = g of the best feasible alternative (highest-g exited unit); rank rule and shadow agree |
| Projection / R1 / X2b | Ledger identity, capacity clamp, raw occupancy identity, force-dump semantics, DAY_SLOTS timing, `_wheat_planting_stopped` state gate (live strawberries >= live wheat -> future wheat extrapolation = 0) |
| Ownership | Legacy (src/economy) is the authority; layer advisory by default (`COORD_LAYER=False`, `COORD_SELL=False`); Conflict Ledger = PROVE data; reconciliation caps keep coord + owner on disjoint unit sets |
| Non-blocking limitations | 10 documented (STAGE_3_FINAL_AUDIT_REPORT.md §15), classified in section 8 below |
| Tests / invariants | 19 + 13 logical cases; ledger identities; cap invariants (coord <= pool, coord + owner <= shed); shadow/rank agreement; parity; deterministic execution |

Nothing in this section may be modified by Stage 4 without an explicit reopening
authorization.

## 2. Stage 4 purpose

Derived from the existing architecture and the documented Stage 3/Stage 4 boundary (NOT
invented, NOT "optimize the score"):

**Stage 4 closes the last documented seam between the advisory economic model and the
executable agent.** The canonical sources name four concrete responsibilities:

1. **Entry control** — the at-risk future arrivals (units present at the binding day that
   cannot be sold now) are explicitly traced by the Stage 3 allocator as
   "entry-control candidates - Stage 4" (`allocation.py:33, 202-239`): "the residual
   at-risk units are the arrivals present at the binding day (entry-control candidates -
   Stage 4): they cannot be sold now and must never push higher-g in-shed units out."
   Stage 4 manages the overflow AT THE ADMISSION POINT instead of at the exit point.
2. **Execution policy** — the executable seam for the exit directives exists but is OFF
   (`COORD_SELL=False`, `main.py:124-143`; `allocation.py:67-71`): "COORD_SELL=True - the
   exit directives are appended to the market orders at h0, capped by the owner's actual
   orders (reconciliation); the legacy is never deleted in Stage 3." Stage 4 owns the
   policy decision around activating and exercising this seam under the reconciliation
   contract.
3. **The transfer path** — `allocation.py:62-64`: "The transfer path to a future stage
   (ADD -> PROVE -> SUPPRESS -> REMOVE) replaces owner_sales item by item with
   coordination predictions - this module's input contract is the occupancy curve +
   deposits + valuation + the owner's intent, nothing else." Stage 4 executes the PROVE
   phase (evidence that coordination predictions are safe to adopt) before any SUPPRESS.
4. **Outcome -> Update calibration** — the PHASE 6 architecture loop names the final
   stage (`state.py:12-13`: "Observation -> EconomicState -> Projection -> Valuation ->
   Allocation -> Directive -> Action -> Outcome -> Update") and the registry is
   explicitly the data "the future Update stage calibrates against; Stage 1 only records
   it" (`state.py:146-148`).

**Answers:**

- **What problem does Stage 4 solve?** The binding-day shed overflow that survives exit
  clearing (overflow exceeding every in-shed unit), the advisory-to-executable
  transition of the coordination layer, and the evidence-based handover of sell
  authority from the legacy gates to coordination predictions.
- **Why is it outside Stage 3?** Stage 3 was scoped (and audited) as the formal economic
  model + valuation + allocation + evidence + projection correspondence, with execution
  and entry control explicitly deferred in the code ("Stage 4", "future stage",
  "future Update stage") and in the Stage 3 Final Audit §11 (Stage 4 = entry control /
  future execution capabilities, NOT implemented, NOT executed).
- **What capability becomes possible?** Managing the overflow before it materializes
  (admission decisions at build time), executing the reconciled directives, and
  replacing owner gates item-by-item with proven coordination predictions.
- **What existing Stage 3 component does Stage 4 consume?** The `Allocation`
  (directives, binding day, shadow price, at-risk notes), the `Valuation` (V, S, T, g
  per unit), the `Projection` (CPS / raw occupancy / deposits), the registry's measured
  history (arrivals, prices, plantings, h0 series) — all advisory reads; nothing
  executes unless a Stage-4 execution seam is separately authorized.
- **What new responsibility is introduced?** Admission/entry control, execution-policy
  activation, and the PROVE/SUPPRESS transfer evidence loop. Nothing else.
- **What remains permanently owned by Stage 3?** The entire audited contract: Theorem A,
  V/S/T/g/d* semantics, mixed-item g-ranking, shadow/LP, capacity invariants,
  reconciliation, projection semantics incl. R1/X2b, force-dump, raw occupancy, Q6,
  state semantics, and the legacy-as-authority ownership model.

## 3. Stage 4 scope

- Entry control: manage the at-risk future arrivals (trace -> measure -> decide) under
  the constraint "arrivals are never sold and never push higher-g in-shed units out".
- Execution policy: evaluate and (only under separate authorization) exercise the
  existing `COORD_SELL` seam with the reconciliation cap, disjoint unit sets, and the
  legacy as fallback.
- Transfer path: the ADD -> PROVE -> SUPPRESS -> REMOVE evidence loop (PROVE phase
  first; SUPPRESS only with proven evidence per item).
- Outcome -> Update: calibration of the DOCUMENTED operating assumptions only
  (the "replaceable, NOT measured truths" set in `config.py:56-76`: trend/momentum
  windows, confidence scales), never the contracts.
- Robustness/competitive measurement against the existing scripted opponents
  (`tests/opponents.py`: starter, leader-balanced, wheat-machine archetypes).

## 4. Stage 4 non-scope

- Changing ANY Stage 3 contract: Theorem A, V/S/T/g/d*, g-ranking, shadow semantics,
  capacity invariants, reconciliation, projection semantics, R1/X2b, force-dump, raw
  occupancy, Q6, state semantics.
- Changing the ownership model (legacy authority; the Conflict Ledger stays PROVE-only).
- Score optimization as a primary objective; win-rate tuning; leaderboard chasing.
- Opponent-specific hardcoding; hidden leaderboard information (none exists — documented
  in section 10).
- Arbitrary parameter tuning of the Stage 3 operating assumptions without the Update
  stage's PROVE evidence and without authorization.
- The 10 documented Stage 3 limitations that require reopening (section 8) — they are
  NOT Stage 4 work.
- Broad refactoring of the audited modules.

## 5. Frozen Stage 3 contracts (immutable unless explicitly reopened)

| Contract | Canonical location | Frozen content |
|---|---|---|
| Theorem A | valuation.py:299-304 | `V_k = max(S_k, T_k, 0)` |
| V / S / T semantics | valuation.py:299-398 | two-point executable valuation; S = price_k(today); T = price_k(d*)(1-risk) - cash |
| d* | config.py:43-51, valuation.py:360 | `max(LIQUIDATE_DAY, available_day)`; LIQUIDATE_DAY = 27; SEASON_END_DAY = 29 |
| g = V - S | valuation.py:378 | forgone gain; g = None for arrivals |
| Mixed-item g-ranking | allocation.py:198-228 | exit candidates ranked by (g, value, index) ascending; vacating set = overflow lowest-g |
| Shadow / LP | allocation.py:241-247 | shadow = g of the best feasible alternative (highest-g exited); rank rule <-> shadow agreement |
| Capacity invariants | allocation.py:151-160 | coord <= pool = shed - owner_orders_actual; coord + owner <= shed |
| Reconciliation | allocation.py:52-58, 138-160; main.py:124-143 | owner outflow counted once; execution_cap; disjoint unit sets |
| Projection semantics | projection.py (whole) | ledger identity, capacity clamp, raw occupancy identity, DAY_SLOTS, execution-aware arrivals |
| R1/X2b | projection.py:381-409, 468-479 | `_wheat_planting_stopped` state gate; the only consumer of `planting_rate` |
| Force-dump semantics | projection.py:334-340, 690; economy.py:573 | h0 sellable >= SHED_DUMP_AT = 80 -> full sellable sell |
| Raw occupancy | projection.py:85-92, 671-689 | raw = clamped + discarded; the coordination scarcity signal |
| Q6 instrumentation | state.py:191-198, 228-236 | h0_shed_totals / projected_discards |
| State semantics | state.py (whole) | source-tagged read; registry record-after-build lag; measured history only |
| Ownership | allocation.py:52-65; main.py:94-123 | legacy authority; advisory by default; Conflict Ledger PROVE-only; transfer path ADD->PROVE->SUPPRESS->REMOVE |

Stage 4 must treat this table as frozen. It must not silently redefine, extend, or
bypass any row.

## 6. Stage 4 input/output contract

**Inputs (all advisory reads of the committed Stage 3 system):**

- `registry.last_allocation` — directives (item/qty/shadow/binding day/peak), exit_trace,
  conflicts, notes (incl. the at-risk entry-control trace).
- `registry.last_valuation` — per-unit V, S, T, g, d*, per-item rank, confidence.
- `registry.h0_projections` / `Projection.days` — raw_occupancy, occupancy, deposits
  (incl. future arrivals), policy_sales, force_dump, discard.
- Registry measured history — `arrivals_by_day`, `scheduled_arrivals`, `planted_by_day`,
  `price_history`, `h0_shed`, `h0_money`, `h0_shed_totals`, `projected_discards`,
  buy/sell order series.
- `EconomicState` — shed, tiles (planting intent), herd, prices, money, alternatives.

**Outputs:**

- **Advisory (default):** entry-control recommendations (which at-risk arrivals/admission
  windows the overflow requires curtailing — traced, never executed in the default
  mode); execution-policy decisions (whether/when the COORD_SELL seam should fire);
  transfer-path evidence (per-item owner_sales vs coordination predictions for the PROVE
  stage).
- **Executable (ONLY under separate authorization, and only through existing reconciled
  seams):** `COORD_SELL=True` exit directives via `execution_cap` (main.py:124-143) —
  the reconciliation contract is already built and tested.
- **Executable (does NOT exist yet — must be designed and authorized):** an entry-control
  execution seam. The env has no "defer planting" order; entry control would act through
  the planner's job queue, which the LEGACY planner owns. Any such seam requires: (a) a
  documented authority model preserving the planner's ownership, (b) a parity guard
  (OFF by default), (c) explicit authorization. It is NOT a Stage 3 change and NOT
  assumed to exist.

**Authority:** the final execution decision stays with the legacy (src/economy gates)
plus the reconciliation-capped coordination units (disjoint by construction). Stage 4
must never turn the advisory valuation/allocation into an execution authority except
through the authorized seams above. The mandate "valuation -> allocation -> execution"
is preserved: Stage 4 sits between allocation and execution, never inside valuation.

## 7. Authority / ownership boundaries

- The legacy owns the sell decisions (Stage 3 ownership, unchanged).
- The Conflict Ledger records both tension directions as PROVE evidence; Stage 4 may
  consume it but not override it.
- Entry control (if executed) must route through a new, explicitly authorized seam that
  respects the planner's planting ownership — never through a silent hook.
- The transfer path's SUPPRESS step is the single mechanism that may reduce the legacy's
  authority, and it is gated by proven per-item evidence (PROVE first) plus explicit
  authorization. Until then the legacy is never deleted, suppressed, or shadowed.
- Stage 4 outputs that are advisory must preserve byte-identical action streams
  (ON/OFF identity), exactly as the Stage 3 layer does.

## 8. Remaining Stage 3 limitations and classification

| # | Limitation (STAGE_3_FINAL_AUDIT_REPORT.md §15) | Classification |
|---|---|---|
| 1 | d11+3 feed-buy under-prediction (engine model PROVEN, B4 §12.1, unlandable at the projection call site) | **Requires explicit reopening authorization** (projection semantics = frozen contract). Not Stage 4 work. |
| 2 | d11+4 exposure: fert-collection under-prediction (2.0 vs real 8.9 at B11) | **Requires explicit reopening authorization** (projection fert semantics / V-input territory). Not Stage 4 work. |
| 3 | d17+5 animal-production over-prediction (wool/milk units) | **Requires explicit reopening authorization** (projection semantics). Not Stage 4 work. |
| 4 | Wheat-zone late wave (d20-22 residual <= \|1.2\|) | **Requires explicit reopening authorization** (projection semantics; refinement path documented, R1 §13.2). Not Stage 4 work. |
| 5 | Seed-3 boundary oscillation (B11 early fire / B12 false negative) | **Permanently accepted limitation** (documented allowed behavior; first gate-active build <= B14; effect correct from B13 on). |
| 6 | Anticipatory-exit self-prediction gap (~0.71 fires/game) | **Permanently accepted limitation** (bounded; the R3 `threshold_ambiguous` band flags the region). A fix would require reopening (projection semantics). |
| 7 | Q6 blind spot: per-item discard split unobservable | **Permanently accepted limitation** (env observability bound — no mechanism can see it). |
| 8 | First-burst melon 0.85 point estimate | **Permanently accepted limitation** (per-seed value unobservable at build time; R3 band flags the boundary). |
| 9 | Cash-rate proxy (h0-money growth as the farm's capital return) | **Permanently accepted limitation** (advisory, derived, bounded). |
| 10 | Opponent scope: all evidence vs the starter opponent | **Stage 4 responsibility** (robustness/competitive measurement lives in the Stage 4 layer, using the existing scripted opponents; see sections 9-10). |

No limitation is fixed in this session. Items 1-4 are explicitly NOT Stage 4 work and
remain unresolved until a separate reopening authorization; items 5-9 are accepted
permanently; item 10 is the only limitation that Stage 4 legitimately addresses.

## 9. Stage 4 success criteria (measurable; no "higher MAE" as primary)

**Primary objective — entry-control correctness and the proof-based transfer path:**

1. **Correctness:** with Stage 4 advisory mode ON, the full Stage 3 regression suite
   stays green (every contract in section 5 holds; no invariant violated).
2. **Determinism:** same seed -> identical Stage 4 outputs (sorted iteration,
   documented tie-breaks; no randomness).
3. **Execution safety (only when an execution seam is authorized):** at every step,
   `coord_executed <= pool` and `coord_executed + owner_executed <= shed`; no unit sold
   twice; no directive above the reconciliation cap.
4. **Economic consistency:** directives respect g <= shadow; entry control never sells
   arrival units; no item names, no thresholds in the Stage 4 logic (mirroring
   `test_allocator_has_no_item_policy`).
5. **Regression protection:** ON/OFF action-stream identity for every advisory mode;
   baseline `2d6c214` reproducible.
6. **Model <-> implementation correspondence:** the landed Stage 4 code reproduces its
   documented diagnostics exactly (the Stage 3 precedent: 5.46 = 5.46).
7. **Performance:** bounded per-step overhead, REPORTED not gated (the Stage 3
   precedent: overhead measured, never a gate).

**Secondary metrics (monitored, must never override correctness):**

8. **Reward/profit impact:** controlled A/B protocol (83-game runs, fresh env per game,
   the Phase-5 protocol) vs the baseline commit — reported per variant.
9. **Win/loss behavior:** win rate vs each scripted opponent, reported.
10. **Robustness across opponents:** measured against ALL existing scripted archetypes
    (`tests/opponents.py`), not only the starter.

## 10. Competitive objective

The established relationship is accepted: higher economic performance -> higher match
profit -> stronger win probability per match -> fewer losses -> stronger leaderboard
progression. It is a DESIGN RATIONALE, not a Stage 4 gate.

- Competitive optimization is NOT a Stage 4 primary objective and NOT a reason to reopen
  Stage 3.
- Opponent adaptation is a POSSIBLE Stage 4 work package, but: the only opponent
  information available is the local scripted archetypes (fixed policies, not a
  distribution); there is NO hidden leaderboard or opponent intelligence available —
  documented explicitly, nothing is invented.
- Win-probability/risk-reward considerations belong to the Stage 4 decision layer ONLY
  as advisory traces until an execution authorization exists.
- Leaderboard behavior is out of scope for any Stage 4 acceptance decision; the
  secondary metrics (section 9.8-9.10) are the only competitive measurements.

## 11. Experimentation boundaries

**Allowed (within this session's constraints, and in future sessions ONLY under
authorization):**

- Isolated experiments via temp-directory monkeypatches (the Stage 3 precedent:
  everything in `C:\Users\muham\AppData\Local\Temp\opencode\`, repo untouched).
- Benchmark runs (the established 83-game protocol; fresh env per game).
- Simulations / offline ledger walks over recorded evidence.
- Diagnostic instrumentation of the advisory layer only.
- Stage 4-only prototypes behind default-OFF toggles (parity guards), exactly like
  `COORD_LAYER` / `COORD_SELL`.

**NOT allowed without separate authorization:**

- Changing any Stage 3 contract (section 5); changing V; changing g-ranking; changing
  shadow semantics; changing R1/X2b; changing projection semantics.
- Broad refactoring of the audited modules.
- Opponent-specific hardcoding; leaderboard-specific hacks.
- Arbitrary parameter tuning (any calibration must flow through the documented Update
  stage with PROVE evidence and authorization).
- Executing entry-control or COORD_SELL behavior in production runs before the
  execution seams are authorized.

## 12. Regression / rollback / reproducibility requirements

- Stage 4 begins from commit `2d6c214` and nothing else. That commit is the rollback
  point.
- **Regression detection:** the full suite must stay green after any Stage 4 advisory
  change; ON/OFF identity per mode; the benchmark protocol for economic comparison.
- **Economic degradation detection:** the A/B protocol (secondary metrics) vs the
  baseline; any negative result is reported, never hidden by compensating changes.
- **Broken invariants detection:** the invariant tests (cap, ledger identity, raw
  occupancy, shadow agreement) run per change.
- **Semantic drift detection:** the code <-> model correspondence matrix
  (STAGE_3_FINAL_AUDIT_REPORT.md §14) is the drift oracle; any landed Stage 4 code must
  add its own correspondence row.
- **Execution instability detection:** reconciliation invariants at every step of any
  authorized execution mode; never-observed negative quantities; deterministic replay.
- **Separability:** every Stage 4 experiment lives in temp scripts or behind default-OFF
  toggles; the baseline working tree must remain byte-clean at all times.

## 13. Proposed Stage 4 work packages (defined, NOT implemented, NOT authorized)

| WP | Name | Deliverable | Gate |
|---|---|---|---|
| WP1 | Entry-control evidence (PROVE) | Instrumentation only: measure the at-risk arrival windows (frequency, size, binding days) across the 20-seed set; report tables | No behavior change; registry traces only |
| WP2 | Entry-control advisory prototype | Temp monkeypatch tracing admission recommendations (which arrival windows to curtail); ON/OFF identity; A/B benchmark vs baseline | Identity + suite green; advisory only |
| WP3 | COORD_SELL execution-policy study | Advisory evaluation of the existing seam: reconciliation invariants at every step, A/B benchmark, conflict-ledger read | No execution in production; OFF by default |
| WP4 | Transfer-path PROVE | Per-item owner_sales vs coordination-prediction comparison over 20 seeds; the SUPPRESS evidence threshold | Evidence report; no SUPPRESS |
| WP5 | Robustness measurement | Win/loss + profit distribution vs all scripted archetypes (starter, leader-balanced, wheat-machine) | Measurement report |
| WP6 | Outcome->Update calibration (future) | Calibration of the DOCUMENTED operating assumptions (config.py:56-76) with PROVE evidence | Reopens nothing; authorization required |

Each WP requires its own explicit authorization before implementation. WP1-2 and WP4
are the natural first authorization (evidence before decisions); WP3 is second (after
WP1-2 evidence); WP5 can run alongside; WP6 is last and smallest.

## 14. Dependencies

- `tests/opponents.py` — the scripted archetype policies (leader-balanced, wheat-machine)
  for WP5; already wired via the benchmark's OPPONENT_MAP.
- `tests/test_benchmark.py` — the 83-game acceptance harness and its export plumbing.
- The registry's measured series (arrivals, prices, plantings, h0 snapshots) — the PROVE
  data for WP1/WP4.
- The `COORD_SELL` seam + `execution_cap` (main.py:124-143, allocation.py:151-160) —
  already built and tested; WP3 consumes it as-is.
- `tests/opponents.py` policies are FIXED policies — no distributional opponent model
  exists; WP5's conclusions are scoped to those archetypes.

## 15. Risks

| Risk | Mitigation |
|---|---|
| Entry control executed without a documented seam breaks parity / planner ownership | Entry control stays advisory (WP2) until a designed, authorized execution seam exists |
| COORD_SELL execution interacts badly with the legacy gates | The reconciliation cap (disjoint unit sets) is already built and tested; WP3 measures before any activation |
| SUPPRESS replaces owner gates on weak evidence | PROVE-first (WP4) with a documented per-item evidence threshold; no SUPPRESS without authorization |
| Update calibration degenerates into backdoor tuning | Calibration limited to the documented replaceable assumptions; never the contracts; PROVE evidence required |
| The 10 limitations tempt reopening | Classified in section 8: items 1-4 need explicit reopening authorization and are NOT Stage 4; items 5-9 permanently accepted |
| Overfitting to the scripted opponents | WP5 reports per-archetype numbers without mixing into a "distribution"; no hardcoding |
| Benchmark noise (~9k std over 83 games, documented) | The Phase-5 protocol conventions (paired fresh-env runs, reported deltas) |
| Scope creep into "optimize the score" | The primary objective (section 9) is correctness + evidence; competitive metrics are secondary only |

## 16. Explicit authorization required for implementation

- This report defines Stage 4 only. NO work package in section 13 may begin without a
  separate, explicit authorization naming the package (or packages) and its gates.
- Reopening ANY frozen contract (section 5) or addressing limitations 1-4 (section 8)
  requires a separate explicit authorization; it is not granted by this report.
- The entry-control execution seam and the COORD_SELL activation each require their own
  authorization before production execution; neither is granted by this report.

---

**Session final state:**

```
STAGE 3 — CLOSED
        |
        v
Official audited Stage 3 baseline commit: 2d6c2143656be86e07200818e803c3b74f59615e
        |
        v
STAGE 4 — DEFINED, NOT IMPLEMENTED
        |
        v
Explicit authorization required before any Stage 4 implementation
```

-- End of report --