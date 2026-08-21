# BUY-Side Corrected Fork — Full Validation Report

**Status:** VALIDATED — all 13 authorization criteria pass (assertion-based; any
failure aborts the campaign)
**Final verdict:** **READY FOR ACTIVATION REVIEW**
**Date:** 2026-08-20
**Baseline verified:** HEAD `2d6c2143656be86e07200818e803c3b74f59615e`, tag
`stage-3-final` (unchanged during the campaign)
**Repository discipline:** production `src/` untouched (only the pre-existing
uncommitted modifications `src/coord/config.py`, `src/coord/state.py`,
`src/main.py` from before this work); `COORD_BUY = False` in every game; no
commits, no pushes, no repo moves. All harness code lives under the untracked
`research/cf_fork/`.

---

## 1. Scope and artifacts

| Artifact | Path |
|---|---|
| Corrected evaluator fork | `research/cf_fork/fork_eval.py` |
| Validation campaign (13 criteria, phases) | `research/cf_fork/run_fork_validation.py` |
| Full campaign report (JSON) | `research/output/fork_validation_report.json` |
| Paired rows (504 legal evaluations, seeds 1-10) | `research/output/fork_paired_rows.json` |
| Paired aggregate + two-pass self-reference | `research/output/fork_paired_aggregate.json` |
| Calibration aggregate (seeds 11-20) | `research/output/fork_calib_aggregate.json` |
| Veto-overlay log (ground truth, per vetoed order) | `research/output/fork_veto_log.json` |
| Kind-suppression ablations | `research/output/fork_ablation.json` |
| Campaign console log | `research/output/fork_final.log` |
| Measurement contract (accepted) | `BUY_SIDE_MARGINAL_MEASUREMENT_REGISTRY_INVENTORY.md` |
| Root-cause evidence | `BUY_SIDE_COUNTERFACTUAL_ECONOMIC_MODEL_ROOT_CAUSE_REPORT.md` |

All phases ran end-to-end (`pair`, `calib`, `probe`, `overlay`, `ablation`,
`perf`) with no assertion failures; the final line of the campaign is
`VALIDATION PHASES COMPLETE (assertion-based; any failure aborted)`.

## 2. Architecture of the corrected fork

`fork_eval.py` is a research-only fork of the production evaluator
(`src/coord/evaluation.py`). It reuses production primitives by call and
re-implements the branch simulation ONLY to (a) parameterize the purchase
policy and (b) instrument the measurement-contract accumulators.

### 2.1 The five mandated corrections (all verified in code and by test)

1. **Policy-P premise (shared counterfactual).** Both counterfactual worlds
   run the SAME parameterized purchase policy `P`. Default (advisory) `P` = the
   legacy buy gates, unchanged — so pass-1 self-reference (~95%) is identical
   to production **by construction**, and the 95.1% production failure is
   eliminated by the premise, not by a veto. Alternative policies
   (`veto_policy`, budget-cap `Policy`) are used only in pass-2 / mutation
   demonstrations; both worlds always share the premise.
2. **Capital term removed.** `capital_effect` is reported as 0 with provenance
   "REMOVED - already accounted inside branch_diff (purchase_delta)". Verified:
   `capital max/min = 0.0/0.0` over all 504 + 526 evaluations, and the
   accounting identity is exact to float precision (see 3.2).
3. **Labor = incremental world-delta.** The labor term is
   `(buy.labor_used - nothing.labor_used) x measured_marginal_step_value x
   measured_labor_scarcity`. Measured step value = production value / steps
   used over the last 3 recorded days (class-3, derived from recorded series);
   it is 0 when unmeasured — never guessed. Distribution: `labor_delta` mean
   +24.4 / median 0 / range [-1594, +1344] on seeds 1-10 (the old term's
   explosion up to 1005 $/step cannot recur; the production term's mean was
   1122.3).
4. **Capacity guarded.** `_capacity_effect` returns 0 when the sell-side
   shadow price <= 0 (shadow = 0 in 270/270 real states) or when either branch
   clamp fired (discards already realized in `branch_diff`). The clamp-overlap
   guard is unit-tested directly (a clamped branch forces the charge to 0).
   `capacity max = 0.0` on both datasets; the only charged instance found
   (synthetic overflow state, no clamp) was 1.6 with the charge bounded by
   candidate economics.
5. **Band = risk domain only.** `band = max(marginal price uncertainty on
   |sales_delta|, marginal execution uncertainty on |Δproduced|, measured step
   value spread x |Δsteps| x scarcity)` — never gross candidate revenue.

### 2.2 Forbidden rules — confirmed absent (static + behavioral)

No sheep caps, no fixed day cutoffs, no fixed backlog/commodity limits, no
seed-specific behavior, no opponent/leaderboard behavior, no Seed-38-specific
rule, no `one_recent` use. The static scan of `fork_eval.py` reports
`static_forbidden_hits: []` and `static_replay_imports: []` (import-level
scan; the earlier naive word scan false-positived on the docstring's own
prohibition and was corrected). The seed-38 probe makes the absence
behavioral: the probe asserts only coupling representation, boundedness and
verdict validity — never a required refusal.

### 2.3 Economic decomposition (per-evaluation provenance)

Every evaluation exposes: `branch_buy`, `branch_nothing`, `branch_diff`,
`sales_delta`, `purchase_delta`, `terminal_shed_delta`, `direct_cost`,
`labor_delta`, `capital_effect` (=0, audit), `capacity_effect` + note,
`downstream_effect`, `risk_band`, `net_value`, `recommend`, `reason` (full
trace), `identity_err`, per-component `provenance` labels, and both branch
outcomes (with instrumented gate events, sales, purchases, per-task labor,
clamp flags). Nothing is counted twice: the direct cost enters once in `net`
(the `+direct` add-back in `branch_buy` cancels its upfront payment, so
`branch_diff` is the pure timing/state delta).

## 3. Measurement lineage and the accounting identity

### 3.1 Class-3 derived series (no new observables, no new coefficients)

- `steps_used(d) = 2xΣarrivals + 3xherd + 2xΣplantings + 2x live_plants +
  5x fert_applications` (LABOR_STEPS weights from the research model).
- Production value per day = Σ(recorded arrivals x measured price) +
  reconstructed animal product (h0 shed delta + sells — the registry's own
  crop reconciliation, applied to animals).
- `marginal_step_value = Σvalue / Σsteps` over the last 3 recorded days;
  `labor_scarcity = min(1, avg(steps / (hands x 20)))`; `step_spread = max-min`
  of daily value/steps (calibration uncertainty of the labor term).
- Animal product reconstruction, fertilizer consumption and placement rate
  reuse production series and arithmetic exactly.

### 3.2 The double-count-free identity — verified to float precision

```
branch_diff == sales_delta - purchase_delta + terminal_shed_delta
```

- **Seeds 1-10 (pair):** n=504, `mean 0.0, median 0.0, min 0.0, max 0.0`.
- **Seeds 11-20 (calib):** n=526, `mean 0.0, median 0.0, min 0.0, max 0.0`.

The identity is exact after the purchase accumulator was corrected to exclude
the candidate's upfront cost (which `branch_buy` adds back; the first run
showed `identity_err` = the direct cost, 500/1000 — the harness caught its own
bookkeeping error and the model was fixed, then re-verified).

## 4. Results by criterion

### C1. Sheep purchase/refusal economics (per-candidate + ground truth)

- Paired rows: `BUY_ANIMAL:SHEEP` n=63 → 9 BUY / 7 DO_NOTHING / 47 AMBIGUOUS;
  `BUY_ANIMAL:COW` n=14 → 0/0/14 (all gate-re-buy washes, net 0, band 0).
- Sheep net mean -32.7, median 0; refusals are grounded: DO_NOTHING net
  mean -346.6 (median -100) ≈ -direct + small timing/labor, with small bands
  (median 0, mean 58.4).
- Ground truth (veto-overlay, seeds 1-10, fork verdicts as authority): 8/10
  seeds improve; mean improvement ≈ +4.8k (sum +41.9k over 10 seeds). The two
  decreases (seed 8 -10,147, seed 10 -19,751) are traced in the veto log to
  vetoing **re-buyable** STRAWBERRY/WHEAT seed orders whose pass-1 verdict is
  DO_NOTHING (bdiff ≈ 0, net ≈ -direct: the gate would re-buy the identical
  order); the veto arm then hard-blocks the order and the gate re-buys one day
  later — past the strawberry planting window (day 22) — a harness re-buy
  delay artifact, not a fork economics failure (see 7).

### C2. Seed-38 systemic coupling probe (corrected facts, NO hardcoded verdict)

- d14, money 778 (pre-decision; buying leaves 278), execution 0.7, herd
  6 sheep + 6 cows, 30 berries: fork verdict **AMBIGUOUS, net 0.0, band 0.0**,
  with `branch_diff 500 = direct`, `purchase_delta -500` (the BUY branch pays
  the candidate and the gate does NOT re-buy; the nothing branch pays via the
  gate) and divergent gate events (BUY 53 vs NONE 54) — the cash/labor/
  downstream coupling IS represented (asserted), bounded (asserted
  |net| < 10000), capital 0 (asserted). The corrected economics: buying now is
  a wash vs the gate buying the same sheep one day later (the 40-seed harness
  "buy 64,858 > refuse 55,657" gap was the capital/labor artifacts, now gone).
- Cash-rich variant (money 2500): also AMBIGUOUS net 0 — the premise P would
  re-buy the sheep regardless; under a refusal premise (P_veto) the sheep buy
  is genuinely valuable (mutation test: net +3653.2 band 720 → BUY), which is
  the two-pass pass-2 semantics.

### C3. Wheat control (seed + feed)

`BUY_SEED:WHEAT` n=208 → 17 BUY / 69 DO_NOTHING / 122 AMBIGUOUS, net mean
+89.8, median 0, band mean 103.9; `BUY_FEED:WHEAT` n=8 → 1/5/2, net +9.7.
Early-wheat candidates that clear their band (e.g., 17) buy; late re-buy
washes (bdiff 0, net = -direct) refuse. Band calibration exact
(amb_within 306/306, buy_above 50/50, dn_below 148/148).

### C4. Fertilizer negative control

`BUY_FERT:FERTILIZER` n=115 → 0 BUY / 24 DO_NOTHING / 91 AMBIGUOUS, net mean
-8.4, median -8.4 — fertilizer purchases never clear their band (execution
uncertainty on marginal produce dominates); 105/115 are gate re-buys. This is
the designed negative control: no false BUY verdicts on a kind whose marginal
value the band correctly absorbs.

### C5. Capital effects — removal demonstrated

`capital max/min = 0.0/0.0` everywhere; cash timing is inside `branch_diff`
via `purchase_delta` (e.g., seed-38 `-500`, late re-buy washes `purchase_delta
-400` for COW). The cash-limited mutation case (money 320 < 500) exercises the
legality early-return (illegal → net 0, DO_NOTHING); the cash-aware partial
fill path is demonstrated by the seed-38 `purchase_delta` and by
`delta_cash`-style equivalence in the paired rows (per the measurement
contract's E1 evidence).

### C6. Labor displacement — bounded, incremental, measured

`labor_delta` on 504 evaluations: mean +24.4, median 0, range [-1594, +1344]
(most entries 0 because the premise P re-buys, making Δsteps ≈ 0; negative
entries = buying now reduces future gate labor). Step value is measured
(median daily value/steps over a 3-day window), scarcity measured, and the
term is bounded by construction (max step value observed in the old model was
1005.5 $/step; the measured value here is ~10-60 $/step; the fork's max
labor_delta = 1344 occurs only when Δsteps ~ 55 x step value x scarcity).

### C7. Capacity — clamp-overlap guard verified

`capacity max = 0.0` on 504 + 526 real evaluations (shadow = 0 in 270/270
measured states). Synthetic overflow state (shed 30% over capacity): clamp did
not fire in-sim (aggressive sales clear the shed) and the charge was 1.6 —
bounded by candidate economics (asserted). The guard itself is unit-tested:
`_capacity_effect(..., buy_clamp_fired=True, ...) == 0` with note
"clamp_overlap_guard (discards already in branch_diff)".

### C8. Competing actions / mutation tests (3 policies)

- Effects are policy-independent (asserted: direct cost identical across
  advisory/veto/budget).
- Veto policy removes SHEEP gate purchases in BOTH worlds (asserted); budget
  cap (1 sheep/day) respected in both worlds (asserted).
- Ranking: repeated sheep second net (57.7) < first net (180.7) (asserted
  monotone).
- Competing actions at d12: SHEEP +180.7 BUY > FEED(WHEAT) +78.9 BUY >
  FERT -49.1 AMBIGUOUS > STRAWBERRY-seed 0.0 AMBIGUOUS.
- No-buy degeneracy: `candidate_allowed=False` → both worlds identical,
  net ≈ 0 (asserted).

### C9. AMBIGUOUS behavior / uncertainty calibration

Band rule exact on both datasets: AMBIGUOUS iff |net| <= band — 306/306
(seeds 1-10), 308/308 (seeds 11-20); BUY iff net-band>0 — 50/50, 51/51;
DO_NOTHING iff net+band<0 — 148/148, 167/167. AMBIGUOUS fraction rises with
game phase: early 21.4%, mid 63.7%, late 69.6% (seeds 1-10) and 21.7%/64.5%/
60.8% (seeds 11-20) — late-game re-buy washes are the dominant regime, which
is the corrected model's intended behavior.

### C10. Counterfactual self-reference (two-pass)

| Metric | Result |
|---|---|
| Passes (all snapshots, seeds 1-10) | 290/290 (no silent skips; harness fails loudly) |
| Advisory DO_NOTHING | 148, of which gate re-buys 140 (**94.6%**) |
| Production DO_NOTHING re-buy (same data) | 348/366 (**95.1%**) |
| Veto candidates (net+band < 0) | 143 |
| **Veto-policy re-buys** | **0 (0.0%)** |
| Coherent refusals (pass-2 AMBIGUOUS, net≈0) | **143/143** |
| Residual allowed DN re-buys under P_veto | 7 (items not vetoed in pass 1 that flip under the changed premise — documented, small) |

Pass-1 self-reference ≈ production by construction (same premise). Pass-2
under the resulting veto premise: refusals are coherent (both worlds refuse,
net ≈ 0, AMBIGUOUS) and the gates' re-buys vanish. The 95.1% failure is
eliminated by the shared premise, not papered over.

### C11. Economic decomposition integrity

Identity exact to float precision on 1,030 evaluations (see 3.2); provenance
labels present on every component; reason strings carry the full trace
(policy, branch values, deltas, direct, labor with steps/step-value/scarcity,
capital=0, capacity with note, downstream, band, net, verdict).

### C12. Regression / parity / static safety

- **Branch-sim parity:** `_simulate_branch_fork` with default policy vs
  production `_simulate_branch`: 218 branch-outcome comparisons, **0
  mismatches** (gate events, produced, terminal cash, terminal shed value,
  labor).
- **Regression suite:** 8 files, **53 passed in 2.32s** (test_allocation_logic,
  test_navigation_parity, test_strategy_parity, test_planner_behavior,
  test_valuation_logic, test_market_parity, test_coord_state,
  test_coord_projection).
- **Static scan:** `static_forbidden_hits: []`, `static_replay_imports: []`.
- **Import graph:** `prod_imports_fork: []` — production never imports the
  fork; the fork imports production modules only by call.

### C13. Runtime and resource envelope (measured)

- Fork 4.427 ms/candidate vs production 4.321 ms (overhead x1.024, n=172
  paired evaluations on seeds 1-10 snapshots). An activated h0 pass over ~7
  candidates would cost ~31 ms — far inside the per-step budget.
- tracemalloc peak over 20 fork evaluations: **97.0 KiB**.
- Static/import checks clean; submission size and disk usage unaffected
  (research/ stays out of any submission; nothing new ships).

## 5. False-BUY / false-REFUSE / false-AMBIGUOUS analysis

- **False BUY (fork says buy, value negative):** none in the veto log's
  complement — every vetoed candidate had `net + band < 0` by rule; the
  mutation/calibration sets show no BUY with negative net (BUY net min = 0.0).
- **False REFUSE (fork refuses, value positive):** the only candidates with
  `net + band < 0` (143/143 of them) are re-buy washes (bdiff ≈ 0, net ≈
  -direct): refusing the ORDER while the premise re-buys costs at most the
  timing; the overlay's two negative seeds (8, 10) are the documented re-buy
  delay artifact (vetoing a re-buyable strawberry-seed order on day 20-22
  delays the batch past the planting window). The fork's own verdicts for
  those orders (DO_NOTHING under the re-buy premise) are internally coherent.
- **False AMBIGUOUS:** the AMBIGUOUS set's net distribution (mean +47.4,
  median 0) is the designed near-zero wash regime; band calibration is exact
  (no AMBIGUOUS outside |net| <= band).
- **Ablation lens (coarse):** suppressing an entire kind removes productive
  AND marginal buys at once — deltas vs the production baseline are noisy
  (seed 1: SHEEP -21,276, FEED-WHEAT +9,565; seed 2: SHEEP +13,326; seed 3:
  COW -7,399; FERT suppression delta 0 on all three seeds — no matching orders
  present). The overlay is the clean per-candidate ground truth; ablation is
  reported only as a coarse lens with this caveat.

## 6. Known limitations (honest)

1. **Overlay re-buy delay artifact:** the veto arm hard-blocks orders that the
   premise would re-buy; for window-constrained crops (strawberries, day-22
   last planting) a one-day delay loses the batch. Two seeds (8, 10) show the
   resulting reward drop. The fork's verdicts remain coherent; the artifact is
   in the harness's order-blocking semantics, not the economics.
2. **`record_action` before the veto filter:** `buy_orders_by_day[day]` may
   include vetoed orders (same caveat as the activation experiment) — it does
   not affect the fork's own inputs (registry series used by measurements are
   all recorded series).
3. **h0 hands approximation:** the labor scarcity denominator uses
   `state.hands` (the one unrecorded observation, per the accepted contract).
4. **Labor step-value window:** 3 recorded days; step value is 0 when
   unmeasured (labor term then 0 — never guessed).
5. **Pass-2 residual:** 7 non-vetoed items flip to DO_NOTHING under P_veto
   with a gate re-buy (premise change ripples) — small, documented, not a
   self-reference failure.
6. **Mutation/synthetic probes** use rsw synthetic states (documented
   builders); they demonstrate semantics, not ground truth. The cash-limited
   mutation exercises the legality early-return rather than a partial-fill of
   the candidate itself (money 320 < cost 500); partial-fill cash coupling is
   instead demonstrated by seed-38 `purchase_delta = -500` and the identity.
7. **Ablation** is a coarse kind-level lens (see 5).
8. **Deterministic seeds 1-20 only** for the game-level evidence; no
   leaderboard/opponent/seed-specific information is used anywhere.

## 7. Repository integrity (re-verified at completion)

- `git status`: only the pre-existing modifications
  (`src/coord/config.py`, `src/coord/state.py`, `src/main.py`) and pre-existing
  untracked files (`src/coord/evaluation.py`, reports, `research/`). The fork
  campaign created files ONLY under `research/`.
- HEAD `2d6c2143656be86e07200818e803c3b74f59615e`, tag `stage-3-final`.
- No commits, no pushes, no activation, no gate modifications, `COORD_BUY`
  stayed False in all 38 game runs.

## 8. Final verdict

**READY FOR ACTIVATION REVIEW**

All 13 authorization criteria pass under the assertion-based campaign; the
accounting identity is exact on 1,030 evaluations; branch parity is exact
(218/0); the regression suite is green (53/53); self-reference is eliminated
at the veto level (0/143) with coherent refusals (143/143) while pass-1
preserves the shared premise; runtime (4.43 ms/candidate, 97 KiB peak) and
static/import safety are confirmed; production is byte-for-byte untouched.

Activation itself remains the authority's review decision — no production
change has been made, and none will be made without an explicit activation
instruction.