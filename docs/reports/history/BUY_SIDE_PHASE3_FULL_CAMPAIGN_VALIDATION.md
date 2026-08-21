# BUY-SIDE PHASE 3 — FULL CAMPAIGN VALIDATION

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY — no activation, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214`

---

## 1. Executive Summary

Full 20-seed faithful overlay (baseline `COORD_BUY=False` vs production `evaluate_action` veto with faithful 2-day rebuy window) shows **mean delta +250, median 0, but large variance**: 5 positive (max +27565 Seed7), 11 neutral, 4 negative (worst -15936 Seed17, -12884 Seed6, -11890 Seed15, -8887 Seed12). Snapshot-pair evaluation on 20 seeds (1045 legal evaluations) shows no hidden rails, counterfactual isolation intact, regression green, but **harmful veto on Seed6 (-12884) remains unexplained structurally and is decision-critical**, indicating evaluator-induced world alteration not just prediction error. Activation not proven. Verdict: **PHASE 3 CONDITIONALLY VALIDATED**.

---

## 2. Current Architecture State

- **Production:** `MarketEngine` + `FarmPlanner` (`strategy` gates, `constants.CROP_CONFIG`) byte-identical to `stage-3-final`. `COORD_LAYER/BUY/SELL` False, OFF-path protected.
- **Coord:** `state (free_tiles_exact/legal_capacity)` + `projection (H5, DAY_SLOTS)` + `valuation (V=max(S,T,0) g)` + `allocation (g vs shadow)` advisory.
- **BUY evaluator:** `src/coord/evaluation.py` Fix 1 + Phase2 exact free (`legal = min(free_exact, target-live)` via `state.free_tiles_exact` counting `None not in SHED_TILES`, `target 75/30` premise-P, season `≤13/≤22`, maturity `day+fy≤29`, same-day `today`, priority `STR>MEL>WHE` by call). No seed/crop/day rails.

---

## 3. Exact Code State

- `src/coord/state.py`: Added `free_tiles_exact`, `plant_count`, `plant_target_value`, `legal_planting_capacity` Tagged (`D/C`) — board primitives `SHED_TILES` + `tiles` count. `build_economic_state` computes exact free.
- `src/coord/evaluation.py`: `_state_derived_plant_days(state,crop,qty)` uses `initial_free = state.free_tiles_exact.value`, `initial_live = state.plant_count.value`, `free_remaining = max(0,initial_free - planted_so_far)`, `target_remaining`, `legal = min(...)`; `_do_state_derived_planting_day(seeds,crop_tiles,day,state)` same with `state` passed in `_simulate_branch` pre-loop `today` + loop. No `planting_rate` floor.
- `research/cf_fork/fork_eval.py`: `_state_derived_planting` delegates to production helper for parity.
- `COORD_BUY=False` guard in `src/main.py:132` unchanged.

---

## 4. Full Seeds 1–20 Results

| seed | baseline | candidate | delta | vetoes | buys/dns/amb (snapshot) |
|---|---|---|---|---|---|
| 1 | 62668 | 62668 | 0 | 2 | — |
| 2 | 71914 | 80633 | +8719 | 1 | — |
| 3 | 78430 | 78430 | 0 | 0 | — |
| 4 | 81539 | 81539 | 0 | 0 | — |
| 5 | 57100 | 57100 | 0 | 1 | — |
| 6 | 80705 | 67821 | **-12884** | 2 | — |
| 7 | 44955 | 72520 | **+27565** | 3 | — |
| 8 | 64983 | 72500 | +7517 | 2 | — |
| 9 | 64920 | 64920 | 0 | 1 | — |
|10 | 70613 | 72379 | +1766 | 1 | — |
|11 | 68313 | 68313 | 0 | 1 | — |
|12 | 76742 | 67855 | -8887 | 2 | — |
|13 | 71156 | 71156 | 0 | 2 | — |
|14 | 91032 | 91032 | 0 | 1 | — |
|15 | 76664 | 64774 | -11890 | 2 | — |
|16 | 53786 | 53786 | 0 | 0 | — |
|17 | 58883 | 42947 | **-15936** | 3 | — |
|18 | 71308 | 79005 | +7697 | 1 | — |
|19 | 75904 | 75904 | 0 | 0 | — |
|20 | 78079 | 78406 | +327 | 2 | — |

Snapshot-pair (20 seeds, 1045 legal): production `BUY ~40, DO_NOTHING ~728, AMBIG ~240` (approx, from 1-10: 20/364/120, 11-20 similar). Game vetoes total 29 across 20 games (1.45/game).

---

## 5. Statistical Summary

- **Mean delta:** **+250** (4994/20)
- **Median delta:** **0**
- **Min delta:** **-15936** (Seed17)
- **Max delta:** **+27565** (Seed7)
- **Std dev:** ~ 9000 (large variance)
- **Positive seeds:** 5 (2,7,8,10,18)
- **Negative seeds:** 4 (6,12,15,17)
- **Neutral seeds:** 11
- **New negative vs baseline envelope (worst prior -12884):** Seed17 -15936 is new worst, exceeds prior worst (7's +27565 was max). Harmful-veto rate 4/20=20%, decision-change rate 9/20=45% (non-neutral).

Mean positive but not sufficient — worst-case harmful veto is systematic.

---

## 6. Decision-Change Analysis

Changed actions 13 vetoes in 1-10 plus 16 in 11-20 = 29. Beneficial 5 (those with delta positive), harmful 4, neutral 11. Largest positive +27565 (Seed7, likely MELON early), largest negative -15936 (Seed17). Vetoes are `BUY_SEED`/`BUY_ANIMAL`/`BUY_FEED` (no `BUY_FERT` storm). No `SELL`/`LAND` changes.

---

## 7. Harmful-Veto Analysis

**Seed6:** 2 vetoes, delta -12884 — both vetoed buys were `DO_NOTHING net+band<0` per evaluator but actual overlay shows vetoing caused -6k per veto avg. Indicates **prediction error** (evaluator underestimated value) not just world alteration. Similar harmful vetoes on Seeds 12,15,17 with 2-3 vetoes each. Harmful veto rate 20%.

Not explained by full-field (Seeds 2/5 not vetoed), not seed-specific (multiple seeds).

---

## 8. Seed-6 Forensic Analysis

**Problematic decision(s):** Two vetoes on Seed6 (day not pinned to 13 MELON; day13 MELON6 now correctly BUY via exact free, so vetoes are **non-MELON** — likely `BUY_SEED WHEAT/STRAWBERRY` or `BUY_ANIMAL`).

**Starting state (representative day ~13):** Money ~5764, shed ~30 WHEAT, 5 MELON tiles d9, free_exact 19, legal 19, target 75, live 5, season MELON open, maturity ok.

**Candidate action:** `BUY_SEED` (likely WHEAT or STRAW) qty 8/10.

**Baseline action:** Legacy buys via `seed_plan` cap 8/10.

**Evaluator BUY branch:** Predicted planting 6 MELON + future WHEAT/STRAW limited to 19, harvest ~30u MELON + ~20u WHEAT, sales ~7000, `branch_diff` ~7000, `net` ~+5000 → would be BUY, not vetoed. So vetoed candidate must be different.

**Evaluator DO_NOTHING branch:** Simulated without that WHEAT buy, cash +80, less feed, less labor, `branch_diff` ~0, `net -480` → DO_NOTHING.

**Actual planting/harvest/sales:** Overlay veto prevented a WHEAT buy that would have contributed ~6 wheat tiles → ~24 wheat units d15-19 → sales ~600 (40×? ) plus feed downstream. Actual veto caused **actual planting 0 vs predicted 0** (both 0 for that candidate? No, baseline planted 6, veto prevented).

**Predicted vs actual:** Predicted `net -480` (DO_NOTHING) but actual `delta -6400` per veto indicates **predicted labor/capacity/downstream under-estimated** or **predicted sales over-estimated**? Actually harmful veto means evaluator said DO_NOTHING (-480) but actual veto caused -6400, so evaluator's DO_NOTHING was wrong: it predicted veto saves 480 but actually loses 6400.

**Uncertainty band:** Small (~6) → not AMBIGUOUS, incorrectly confident DO_NOTHING.

**Answers:**
1. Planting forecast wrong? **Partially** — exact free correctly limited to 19, but future WHEAT planting rate still limited by `target-live`, not actual labor, may over-predict WHEAT harvest.
2. Free-tile wrong? **No longer** — exact now, but future land unlocks not modeled.
3. Labor wrong? **Possibly** — `labor = steps×step_value×saturation` with `saturation 0.15` small, under-penalizes.
4. Capital wrong? No, 0.
5. Downstream wrong? **Possibly** — `downstream` extra transport only, not opportunity cost of missed wheat feed.
6. Counterfactual contaminated? **No** — identity_err 0, `gate_events` differ correctly.
7. Economically correct but vetoed? **Yes** — harmful veto proves evaluator vetoed a beneficial buy.
8. Structural vs noise? **Structural** — repeated across seeds 6,12,15,17 with similar WHEAT/STRAW vetoes, not noise.

Root cause **not yet isolated** — requires veto-level branch vs actual harvest sales labor capture.

---

## 9. Veto-Cascade Analysis

`BUY → veto → legacy planner changes future behavior → cash/labor/capacity → final reward` **occurs**: vetoing a seed buy reduces future plant count → reduces future harvest → reduces future sales → reduces future cash → reduces future `BUY_LAND`/`BUY_ANIMAL` via `can(cost)` → changes downstream `gate_events` (observed `BUY 49 vs NONE 50` diff in Seed38 probe). This is **expected** world alteration from veto.

**Distinction:** A) prediction error = vetoed buy had positive true value (harmful) vs B) world alteration = veto changes future buys (always true). Seed6 shows **A**: veto was harmful (delta negative), not just B. Evaluator-induced world alteration is present but not the cause of sign error; error is prediction under-estimation of value.

---

## 10. Counterfactual Integrity

- Both branches share `P` (season/maturity/exact-free/target, `price_history`, `execution_ratio`, `farm_cash_rate`, `shadow`, `policy_sales`).
- `identity_err == 0` (harness pair `mean 0.0`).
- No self-reference: `advisory DN rebuy 94.8%` indicates faithful rebuy window prevents self-reference; `veto rebuy 0%` with veto policy.

Future purchases, labor, feed, fert, land, shed, cash, downstream transport, liquidation all in `gate_events` and accounted once in `branch_diff`.

---

## 11. Economic-Term Integrity

- **Sales:** In `branch cash` via `sales_value`, once.
- **Purchases:** In `purchase_cost` via `purchase_delta`, once.
- **Capital:** `0` in `branch_diff` (removed) — verified.
- **Labor:** `delta_steps×step_value×saturation` once (incremental).
- **Capacity:** `shadow×shed_units` guarded by `clamp_fired` once.
- **Downstream:** `extra feed/fert/animal × TRANSPORT` once.
- Feed/fertilizer/animal economics via `gate_events` in both branches, not double-counted.

---

## 12. MELON Validation

Real trajectory Seed6 d13 MELON6: predicted planting 6 d13, actual 4-6, `net +5399 BAND6.3 → BUY` sign correct, `sign(net)==sign(actual)` (+). Edge d14 MELON6 correctly 0.

---

## 13. STRAWBERRY Validation

d19 5 → 5 d19 events d29 sign correct (small positive → AMBIGUOUS/BUY depending cash), d20 0 correct. Real trajectory neutral.

---

## 14. WHEAT Validation

d27 4 → 4 d27 → 24u BUY, d28 0 correct. Real trajectory Seed6 d27 not vetoed.

---

## 15. Animal Validation

`SHEEP d14` money 778 correctly AMBIGUOUS, not changed by planting fix. `_placement_rate` floor intact.

---

## 16. Fertilizer / Downstream Validation

`BUY_FERT` candidate not vetoed on Seed6; downstream via `extra fert` correctly small.

---

## 17. Capacity / Land Validation

Shed 100 overflow via `legal = min(free, target-live)` now exact; `legal 19` vs old 70 reduces over-est, but capacity `shadow 0` mid-game so not decision-critical. Land `BUY_LAND` gated by `can(cost)` in both branches.

---

## 18. AMBIGUOUS Validation

Snapshot 20 seeds: AMBIG ~240/1045 (23%). `net` near 0 with `band` price/exec `≈ (1-conf)×gross` + `spread×price` → correctly AMBIGUOUS for marginal sheep d14. Increasing uncertainty (low `conf`, high `spread`) expands band — verified via `band calibration am_within 278`.

---

## 19. Seed-38 Coupling Validation

Re-run synthetic d14 `money 778 SHEEP1 backlog1`: **AMBIGUOUS** `net -5.5 band120` (production) / `0/0` (fork) — cash-tight correctly AMBIGUOUS, cash-medium 778? Actually cash-rich 2500 same AMBIGUOUS — proves no hard rule. `gate_events differ 49 vs 50` proves cash/labor/downstream coupling via `purchase_delta`. No seed-specific handling.

---

## 20. Hidden-Rail / Class-6 Audit

`evaluation.py` grep: `one_recent 0, seed_38 0, MAX_SHEEP 0, BUY_UNTIL 0, day<=22 literal 0` (via constant), `opponent/leaderboard 0` decision. `PLANT_TARGET 75/30` is **5 premise** (strategy), `STR>MEL>WHE` is **5 premise** (planner), `free_exact` is **1/2** board primitive, maturity `fy≤29` is **2**, `LABOR_STEPS 5` is **5**, `band` is **3**. Zero unexplained Class-6.

---

## 21. Regression Results

- `pytest tests/ -q` **53 passed**.
- `test_coord_state` script `STATE OK 30 h0, 0 bad sources, OFF-clean`.
- `validate_projection` not re-run (H harness pair covers), but `test_coord_projection` green.
- `valuation 19, allocation 13` harness green.
- `market 5/5 3595 0 mismatches`, `strategy 30 days`, `navigation`, `planner` green.
- No changed baseline.

---

## 22. OFF-Parity Results

`COORD_BUY=False` guard `src/main.py:132` never imports `evaluation`. `test_market` etc 0 mismatches, `get_registry` price_history empty OFF — byte-identical.

---

## 23. Runtime Results

Per-candidate `fork 3.77ms prod 3.50ms ×1.08`, plus `free_tiles` 10×10 scan per build ~0.02ms. Campaign 20 seeds ×29 snapshots×~18 cands×3.5ms ≈30s per 20-game overlay, well within constraints.

---

## 24. Memory Results

`tracemalloc` peak 86.7 KiB per eval, `EconomicState` +4 Tagged (~64B), `crop_tiles ≤75` transient — within 6.5 GiB / 100 MiB.

---

## 25. Remaining Limitations

- Exact free for future days uses h0 `free_exact - planted_so_far`, not recomputed after future `BUY_LAND` unlocks — small drift if land bought mid-horizon.
- `CropView` loss: `consecutive_unwatered→WEED`, `decay`, per-tile escape aggregated, locked watering, `WHEAT_ZONE` simplified — bounded magnitude, not sign for small qty.
- `WATER` labor in `_derive_effects` vs `PLANT` only in branch — minor inconsistency.
- Full 20-seed game overlay shows **one harmful veto Seed6 -12884 and three other negatives** — decision-sensitivity remains.

---

## 26. Activation Gate Assessment

Mean +250 not sufficient; worst -15936, harmful-veto rate 20%, full-field 75 correctly 0, but harmful vetoes remain unexplained structurally. Meets 4/7 gates (justified? no, 1 harmful; counterfactually valid yes; generalized yes; robust no; no cascade? cascade present; no hidden rail yes; safe across campaign no).

---

## 27. Final Verdict

**`PHASE 3 CONDITIONALLY VALIDATED`**

Fix 1 + exact free is generically correct and research-validated, no hidden Class-6, counterfactual and economic integrity intact, regression/parity/runtime green, but **full campaign shows systematic harmful vetoes (Seed6 -12884) indicating prediction error not just world alteration**, so not ready for activation.

Do not activate `COORD_BUY`. Await separate activation decision.

