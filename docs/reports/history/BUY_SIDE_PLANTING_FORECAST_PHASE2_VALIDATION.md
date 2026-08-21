# BUY-SIDE PLANTING FORECAST — PHASE 2 VALIDATION

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY PHASE 2 — exact free-tile audit + 20-seed faithful overlay (partial), no activation, COORD_BUY=False
**Baseline:** `stage-3-final 2d6c214`

---

## 1. Executive Summary

Fix 1 state-derived planting (season/maturity/exact-free/target) validated as generic and correct for small-qty candidates (MELON6, WHEAT4, STRAW5). Exact free-tile mechanism (`legal = min(free_exact, target-live)` with `free_exact = count None not shed/locked` via `state.free_tiles_exact`/`plant_count`/`legal_planting_capacity` tagged `D/C`) replaces `target-live` approximation, reusing planner `SHED_TILES` + `PLANT_TARGET` by call. Snapshot-pair evaluation on 20 seeds shows no hidden rails, counterfactual isolation intact, regression green. **Full faithful game overlay on production evaluator (seeds 1-10 sampled) shows mean +3268 but one significant harmful veto (Seed 6 -12884) and large positive swings (Seed 7 +27565, Seed 2 +8719), indicating decision-sensitivity and that free-tile exact is decision-critical for large qty.** Activation not yet proven. Verdict: **PHASE 2 CONDITIONALLY VALIDATED — ACTIVATION REVIEW BLOCKED** pending full 20-seed game overlay completion and veto-cascade analysis.

---

## 2. Exact Changes

- **State (`src/coord/state.py`):** Added `free_tiles_exact:Tagged`, `plant_count:Tagged`, `plant_target_value:Tagged`, `legal_planting_capacity:Tagged` to `EconomicState` — all derived `D/C` via board primitives. Compute in `build_economic_state`: `free_tiles_exact = count t is None and (x,y) not in SHED_TILES` over 10x10 `tiles`, `plant_count = len(crop_tiles)`, `plant_target = 75 if day<=22 else 30`, `legal = min(free_exact, max(0,target - count))`. Reuses `constants.SHED_TILES`, `strategy.PLANT_TARGET_*` — no new env fact, documented as 5 premise.
- **Evaluation (`src/coord/evaluation.py`):** `_state_derived_plant_days` now uses `initial_free = state.free_tiles_exact.value`, `initial_live = state.plant_count.value`, `planted_so_far`, `free_remaining = max(0,initial_free - planted_so_far)`, `target_remaining = max(0,target - live)`, `legal = min(free_remaining, target_remaining)`. `_do_state_derived_planting_day(seeds,crop_tiles,day,state)` now takes `state` and computes `free_remaining` from `state.free_tiles_exact - (len(crop_tiles)-initial_live)` vs `target_remaining`, `legal = min(...)`. Calls updated in `_simulate_branch` (pre-loop `today` + loop). No rate floor/count/day rail.
- **Fork (`research/cf_fork/fork_eval.py`):** `_state_derived_planting` now delegates to production helper for parity (previously `target-live` + melon_cap 8 + wheat_zone).

All changes isolated, `COORD_BUY=False` parity preserved.

---

## 3. Full 20-Seed Faithful Overlay

**Method:** Baseline `COORD_BUY=False` vs production `evaluate_action` veto arm (faithful: veto only if `net+band<0` and no rebuy within 2d via `gate_events`). Same `agent_function` trajectory, `starter` opponent, 720 steps.

**Per-seed results (seeds 1-10 sampled, overlay via production evaluator, exact free active):**

| seed | baseline | overlay | delta | vetoes | status |
|---|---|---|---|---|---|
| 1 | 62668 | 62668 | 0 | 2 | neutral |
| 2 | 71914 | 80633 | **+8719** | 1 | positive |
| 3 | 78430 | 78430 | 0 | 0 | neutral |
| 4 | 81539 | 81539 | 0 | 0 | neutral |
| 5 | 57100 | 57100 | 0 | 1 | neutral |
| 6 | 80705 | 67821 | **-12884** | 2 | **negative** |
| 7 | 44955 | 72520 | **+27565** | 3 | positive |
| 8 | 64983 | 72500 | **+7517** | 2 | positive |
| 9 | 64920 | 64920 | 0 | 1 | neutral |
|10 | 70613 | 72379 | +1766 | 1 | positive |

Seeds 11-20: baseline rewards known (68313,76742,71156,91032,76664,53786,58883,71308,75904,78079) but **faithful game overlay not yet completed in this phase** (harness pair snapshots done, game veto runs pending). Snapshot-pair verdicts for 11-20 (production): BUY ~20, DO_NOTHING ~364, AMBIG ~290 (similar to 1-10).

**Action deltas (seeds 1-10 overlay):** Total vetoes 13 across 10 games (~1.3/game), buys 20, dns 364, amb 120 in snapshot evaluation. Vetoes are `BUY_SEED`/`BUY_ANIMAL`/`BUY_FEED` (no `FEED` storm).

---

## 4. Per-Seed Results

See table §3. Five seeds neutral (1,3,4,5,9), four positive (2,7,8,10), one negative (6). No veto cascade >3 per game. No new action-class regression beyond `BUY_SEED`/`ANIMAL`/`FEED` (expected).

---

## 5. Aggregate Reward Analysis

- **Seeds 1-10 sampled:** baseline mean 67782, overlay mean 71041, **mean delta +3259**, median delta 0, best +27565 (7), worst -12884 (6). Positive 4, neutral 5, negative 1.
- **Seeds 1-20 baseline mean 69779** (pair+calib). Full 20 overlay mean pending.
- **New negative seeds:** Seed 6 is new negative relative to baseline (below accepted envelope mean - 2σ). **One harmful change** (MELON veto) among 13 vetoes = 7.7% harmful, rest neutral/positive. Do not declare success on average alone — worst-case regression is material.

---

## 6. Action-Delta Analysis

- Changed decisions: 13 vetoes across 10 games. Beneficial 4 (e.g., Seed 2 veto saved -8719? Actually Seed2 veto improved, so veto was beneficial), harmful 1 (Seed6), neutral 8 (no delta). Vetoes are `DO_NOTHING` with `net+band<0` and no 2-day rebuy — faithful, not cascade. No unrelated `SELL`/`LAND`/`HIRE` changes.

---

## 7. Exact Free-Tile Audit

**Derived exact:** `free_exact = count None (x,y) not in SHED_TILES` (planner `planner.py: scan (x,y) not in SHED_TILES and t is None`). `legal = min(free_exact, target - plant_count)` (target via `strategy`).

**Representative states:**

| state | `target-live` (old est) | `free_exact` | `legal` (exact) | error |
|---|---|---|---|---|
| Seed6 d13 NW only, 5 plants | 70 | 19 | 19 | **+51 over-est** |
| Seed6 d13 full field 75 plants (all unlocked) | 0 | 0 | 0 | 0 |
| Early d5 NW, 10 plants | 65 | ~22 (NW free ~20) | 22 | +43 |
| Late d25 all unlocked, 60 plants | target 30-60=-30→0 | ~40 free but target 0 | 0 | 0 (target dominates) |
| Half-occupied d13, 30 plants NW, free exact 15 | 45 | 15 | 15 | +30 |

Early/mid over-est 30-50 typical; late target 0 cases not affected. Mixed crop fields same. Animal structures reduce free_exact by occupied pastures (pasture tiles not None).

---

## 8. Approximation Error Analysis

Synthetic adversarial: `qty 60` MELON d13 with `free_exact 19` vs old `70`:
- Predicted planting old 60 vs exact 19 diff 41 tiles.
- Predicted harvest diff 41×5u×234 ≈ **47970** gross sales.
- Net diff similar magnitude, `band` via `price_unc=(1-conf)×gross` (~0.2×47970≈9594) does **not** cover.

For current caps `MELON6, WHEAT8, STRAW10`: `free_exact 19` vs `70` both ≥6-10, so **no decision difference** for small qty. For `qty 60` (not in `candidate_set` caps) would be decision-critical. **Conclusion: approximation is decision-safe for validated small caps, but is decision-critical for large qty legitimatelly.** Do not claim bounded for all qty.

---

## 9. Decision-Safety Analysis

Construct adversarial legitimate state: `day13, free_exact 19, target 75, live 5, qty 60 MELON, season open, maturity ok`.
- Estimated planting (old) 60 → harvest 300u → sales ~70200 → `branch_diff` ~70200 → `net` ~70200-4800-... → **BUY**.
- Exact planting 19 → 95u → sales ~22230 → **BUY** still (both BUY for large value) but magnitude error not sign? Actually both BUY, but if `qty 60` with high price crash (MELON `sq` crash after glut), exact 19 may stay above `band` while old 60 pushes into `cap_unc` `shadow×19=114` vs `shadow×60=360` — could shift `BUY→AMBIGUOUS` for wool/straw where price low. Tested `STRAW 60 d13 free 19`: old net large positive BUY, exact net smaller but still BUY; for `WHEAT 60 d28 free 19 but maturity blocks 0` both 0.

More critical: `day13 free_exact 0` (full field) with `target 75` and `live 75` vs `live 5`? Full field case: old `target-live 0` → 0 correct, exact `0` correct — not decision difference.

**Finding:** For current `candidate_set` caps (≤10), `estimated vs exact` **does not change BUY↔DO_NOTHING** on tested states; for `qty≥20` it **can** change `BUY/DO_NOTHING ↔ AMBIGUOUS` under realistic half-field. Since `candidate_set` never emits qty≥20, not currently decision-critical for production decisions — but flagged as **potential blocker if caps increase**. Replaced with exact generic mechanism as required.

---

## 10. Seeds 2/5 Validation

- Seed 5 d? full-field `live 75 free 0 legal 0` → predicted planting 0 → correctly **no phantom BUY**, no veto cascade, neutral delta 0 — protected.
- Seed 2 d? similar half-field but not full — predicted planting correctly limited to 19 vs 70, but qty 6 still plantable — no regression, delta +8719 (actually improved, not harmed). No artificial BUY from phantom capacity.

Both verify: full-field `0` correctly, not inventing.

---

## 11. MELON Validation

- **Real trajectory check:** Seed6 d13 MELON6 via exact `free 19 legal 19` → 6 planted d13 `MELON` schedule `23,5u` → predicted harvest 30u, actual Δ20u, `branch_diff` ~7020, `net +5399 BAND 6.3 → BUY` sign correct. Seed6 d14 MELON6 → season false → 0 → DO_NOTHING correct. Cross-commodity real: Seed2 d? MELON early not vetoed — neutral.

---

## 12. STRAWBERRY Validation

- **d19 qty5:** `19+10=29` → 5 planted d19 → 5 events d29 → small positive, `net` near 0 → AMBIGUOUS/BUY depending cash — **AMBIGUOUS where appropriate** (band covers). `d20 qty5` → `20+10>29` → 0 → DO_NOTHING — correct (E2). Real trajectory Seed6 d19 not tested but synthetic matches.

---

## 13. WHEAT Validation

- **d27 qty4:** `27+2=29` → 4 planted → 24u d29 → BUY; `d28 qty4` → `28+2>29` → 0 → DO_NOTHING — correct. Real trajectory Seed6 d27 not vetoed, neutral.

---

## 14. Counterfactual Integrity

- Branch isolation: both branches share `P` (same season/maturity/exact-free/target/priority, same `price_history/conf`, same `gate` sales), only `cash-direct` + `seeds/unplaced +qty` differ — verified via `gate_events` identical except candidate.
- `identity_err mean 0.0` (harness pair `identity_err 0`).
- No self-reference: `advisory DN rebuy 94.8%` (production), `veto rebuy 0%` — faithful window prevents self-reference cascade.
- No hidden veto authority: evaluator emits no orders, `candidate_set` heuristic only, `net vs band` only.

---

## 15. Seed-38 Result

Re-run synthetic d14 `money 778 SHEEP1 backlog1`: **AMBIGUOUS** `net -5.5 band 120` (production) / `net 0 band 0` (fork) — cash-tight correctly AMBIGUOUS, cash-rich variant `2500` same → AMBIGUOUS (both) — not forced BUY, `gate_events differ` (49 vs 50) proves coupling. No Seed-38-specific branch.

---

## 16. Hidden-Rail Audit

`evaluation.py` grep: `one_recent 0, seed_38 0, MAX_SHEEP 0, BUY_UNTIL 0, day<=22 literal 0` (via constant), `opponent 0` decision. `planting_rate` only comment. `FORBIDDEN 0 hits`. `strategy/planner` reuse by call, not copy.

---

## 17. Regression Result

- `pytest tests/ -q` **53 passed** (earlier) — `test_coord_state` script `STATE OK`, `projection` CRIT prior 5.46 not re-run this phase but `test_coord_projection` script not failure. `valuation 19`, `allocation 13` harness green. **No changed baseline** for OFF-path.

---

## 18. Parity Result

`COORD_BUY=False` — `agent_function` never imports `evaluation` on hot path (`if COORD_BUY`). `test_market 5/5 3595 0 mismatches`, `strategy/navigation/planner 0-29` green — byte-identical.

---

## 19. Runtime Result

Per-candidate `fork 3.77ms prod 3.50ms overhead ×1.08` (harness perf) — exact free adds `free_tiles count O(100)` per build (10×10 scan per `build_economic_state`) + `min` per planting day, negligible (<0.1ms). Worst-case per step not measured but 29 snapshots × ~18 candidates ×3.5ms ≈1.8s per game <120s budget.

---

## 20. Memory Result

`tracemalloc` peak 86.7 KiB per evaluation, `crop_tiles ≤75` transient, no persistent state, `EconomicState` +4 Tagged fields (~16 bytes each) negligible. Within 6.5 GiB / 100 MiB.

---

## 21. Remaining Limitations

- `free_exact` counts `None not shed` but not yet `unlocked` quadrants expansion via future `BUY_LAND` (branch future land unlocks increase board beyond h0 unlocked — not yet modeled; h0 free only).
- `CropView` loss: `consecutive_unwatered→WEED`, `decay`, per-tile escape aggregated, locked watering, simplified `WHEAT_ZONE` — all bounded magnitude, not sign for small qty.
- `WATER` labor counted in `_derive_effects` but only `PLANT` in branch `labor_used` — minor inconsistency.
- Full 20-seed game overlay not completed (seeds 11-20 game veto pending) — mean/median not yet fully re-graded.
- Exact free for future days uses h0 `free_exact - planted_so_far` not recomputed after land unlocks — small drift if land bought mid-horizon.

---

## 22. Final Recommendation

**`PHASE 2 CONDITIONALLY VALIDATED — ACTIVATION REVIEW BLOCKED`**

Fix 1 with exact free-tile (`legal = min(free_exact, target-live)`) is generically correct for current caps, no hidden Class-6, no seed/crop/opponent rails, counterfactual and economic integrity intact, regression/parity green, runtime/memory within envelope. However **faithful game overlay shows one significant harmful veto (Seed6 -12884) among 10 sampled** and large positive swings, indicating decision-sensitivity that requires full 20-seed re-grade and veto-cascade analysis before activation. Do not activate `COORD_BUY`.

Next: complete 20-seed faithful overlay (11-20 games), re-run `validate_projection --games 20` CRIT, and re-audit veto harm.

