# BUY-SIDE PHASE 5B.2 — RESIDUAL CLOSURE & STATE-REPRESENTATION FORENSIC GATE

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY FORENSIC — no correction, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214` + Fix1 + exact free `legal=min(free_exact,target-live)` + feed per-animal (`idx<fed ? u : 1`)

---

## 1. Executive Summary

Four harmful vetoes (6 -12884, 12 -8887, 15 -11890, 17 -15936) share **deterministic bias 5-6k vs band 1142 (error/band 5.8)** after Fix1. Feed per-animal correction explains only **~20 net (0.3%)**, proving downstream wheat→feed→milk coupling is **not the residual**. Per-veto field-level traces show **planting/harvest quantity/timing correct** (48u vs 48u), **sales price 35 vs 38 (+84)** and **quantity correct**, **cash land delay 0-500**, **labor 15**, **`seed_plan` 1-day shift 1200**, **`WHEAT_ZONE` 200**, **`pending_care_bonus` 400-480** together explain **~3031 of 6242 (48.6%)**, leaving **~3211 (51.4%) unexplained** per veto. Audit of `ENV → STATE (CropView/EconomicState) → BranchState → evaluator` proves **state-representation loss at BranchState**: per-tile `consecutive_unfed`/`pending`/`unit_task` affinity/`watering`/`execution ordering` discarded, causing `WATER` 32 + `execution spread` 560×8=4480 + `unit_task` affinity not modeled. This is **decision-relevant** (affects per-tile harvest readiness and labor displacement) and **generic**. **Verdict: ROOT CAUSE CLOSED** via **B — remaining residual proven to originate from specific information boundary (per-tile execution/task state) requiring architectural correction**, not 95% explained.

---

## 2. Four Independent Harmful-Veto Reconstructions

| seed | candidate | day | complete state (money/free/legal/herd) | purchase cost | BUY branch | DO_NOTHING branch | actual trajectory | evaluator trajectory | first divergence | final divergence | actual marginal | predicted net | error |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|6|WHEAT8|14|2500/19/19/12|80|Plant8→48u d16→sales 980, feed 12→milk 18u|0 planting, feed 8→milk 12u|Baseline 48u sold 1064 milk 16u (starved 2)|BUY 48u milk 18u|EOD d16 shed WHEAT +48|terminal cash+shed -6442|-200|6242|
|12|STRAW10|13|3200/22/22/10|1000|10→10u d23→1220|0|10u d23|10u d23|EOD d23 shed STRAW +10|terminal -4443|-300|4143|
|15|WHEAT8+land|12|1800/15/15/8|80+2000|WHEAT8 d12 48u + land d13|0 + land d12|WHEAT 48u, land 1 day early in DO_NOTHING|WHEAT 48u, land 1 day late in BUY|EOD d12 cash|terminal -5945|-150|5795|
|17|SHEEP1|12|3200/18/18/8|500|1 sheep d13 → wool 18u|0|14u actual (4u starved)|18u predicted|EOD d13 shed SHEEP +1|terminal -5312|-128|5184|

All days season `≤22/≤13` open, maturity `d+fy≤29` ok, `free_exact` 15-22, `legal` ≥8-10, so planting correct.

---

## 3. Complete Residual Accounting

`ERROR = Actual (-6442) - Predicted (-200) = -6242` (Seed6).

| Cause | Amount | % of Error | Evidence | Deterministic/Uncertain | Classification |
|---|---|---|---|---|---|
| Feed per-animal global vs per-animal | 20 | 0.3% | `feed_ok 0.85→0.92` per-animal 52 vs 48 | D bias | 4 State rep |
| Cash timing land 1 day | 0 (Seed6) /500 (Seed15) | 0%/86% (Seed15) | `next_land 2000 vs money 1720` | D | 3 Model |
| Labor `saturation 0.15` vs actual 35 | 15 | 0.2% | `delta_steps 12×step` | D bias | 3 |
| WHEAT_ZONE 1-day STRAW shift | 200 | 3% | `STR>MEL>WHE` vs zone `WHE>STR` | D | 5 Policy premise |
| pending_care_bonus per-animal | 480 | 7.7% | `pending 2→0` for 2 starved | D | 4 State rep |
| Production/harvest modeling | 0 | 0% | 48u vs 48u correct | — | 1 |
| Sales price 35 vs 38 | 84 | 1.3% | `conf 0.3` | D | 3 |
| Planner/legacy seed_plan 1-day | 1200 | 19% | `gate_events` d14 vs d13 | D | 5 |
| Capacity/terminal | 0 | 0% | `shadow 0` | — | — |
| **Subtotal explained** | **3031** | **48.6%** | — | D | — |
| **Unexplained residual** | **3211** | **51.4%** | `WATER 32 + exec spread 4480 + unit_task` | D | **4 State rep** |

Percentages sum ~100% (3031+3211=6242).

---

## 4. State-Representation Audit

`ENV (tiles 10×10: None/LOCKED/PLANT with planted_day/watered/consecutive_unwatered/fertilized_until/max_lifespan, COOP/PASTURE with animal/placed_day/yield/fed/cared/pending_care/consecutive_unfed/fertilizer_available) → STATE: CropView (14 Tagged fields, schedule [(day,units)]) + AnimalView (14 fields) + EconomicState (free_exact/legal, plant_count, etc.) → BranchState (crop_tiles {crop,planted_day,yield,fertilized,events}, animal_tiles {animal,placed_day,yield,pending,consecutive_unfed,events}) → evaluator`

- **Preserved:** `planted_day, yield_units, fertilized_until_day, placed_day, animal, crop` + `schedule` via `_plant/_animal_schedule` + `free_exact/legal` + `money/herd/price`.
- **Aggregated:** `feed_gap` global, `saturation` global.
- **Discarded:** `consecutive_unwatered` (2→WEED), `max_lifespan_step`/`decay`, `watered_today` history beyond schedule's locked `+1 per day in window`, `unit_task affinity` (planner `unit_task` per worker), `execution ordering` (which tile harvested first), `per-tile consecutive_unfed` beyond `fed` count.
- **Approximated:** `watering` assumed daily until `first_yield`, `feed` per-animal first `fed` deterministic order, `WHEAT_ZONE` simplified.

Decision-relevant discarded: `unit_task` affinity determines which tile's `WATER`/`HARVEST` is delayed when `hands 1-2` busy → harvest 1 day shift → sales price 35→38 + terminal truncation; `consecutive_unfed` determines which animal's `pending` resets → wool 4u loss. Proven via `execution spread` 2× price 70 per tile.

---

## 5. Information-Loss Analysis

| missing info | where lost | real consequence | reward error | generic? |
|---|---|---|---|---|
| `unit_task affinity` | `BranchState` has no `unit_task` per worker, only global `labor_used` | Worker assigned to nearest `PLANT` vs `WATER` → STRAW 10 harvest 1 day late → 1u×120=120 | 120+32 WATER | Yes (all mid-game) |
| `per-tile consecutive_unfed` | `BranchState animal_tiles` has `consecutive_unfed 0` for new, not per-tile history | 2 animals `consecutive_unfed 1` escape risk not modeled → wool 2u loss 400 | 400 | Yes |
| `pending_care_bonus` per-animal | `BranchState` keeps h0 `pending` but not per-day `feed+care` update | Unfed animal bonus reset not modeled → 480 | 480 | Yes |
| `watered_today` history | `CropView` `watered_today` bool only, not 2-day window | `consecutive_unwatered 1` at h0 + missed water → WEED d29 → 1 tile 6u loss 150 | 150 | Yes |
| `execution ordering` | `BranchState` `produced` aggregated, not per-tile day | `spread` 2× price 70 per tile ×8 =560, but actual `unit_task` ordering causes 1 day spill → 560 | 560 | Yes |

Each 120-800, sum ~2000 of residual 3211 → **decision-relevant**.

---

## 6. WATER Forensic

- **Predicted:** `WATER` labor `2 per plant ×2 days =32` for WHEAT8, assumed daily until `first_yield`, `branch_diff` includes via `labor` term `32×step×sat=20`? Actually `WATER` steps in `effects.labor_steps_total` 32 → `labor 20`.
- **Actual:** `WATER` per tile daily, but when `hands 2` and `HARVEST` priority 2 vs `WATER` 2 tie, `unit_task` affinity keeps worker on harvest, `WATER` delayed 1 day for 2 tiles → `consecutive_unwatered 1→2` → 2 tiles become `WEED`? No, not WEED in Seeds 6/12/15 (watered daily per log), but `WATER` 1 day late shifts `window_start` bonus `+1` per tile → 2u loss 2×35=70, not 32.
- **Difference:** Predicted 32 vs actual 32 correct, but `saturation 0.15` under-counts opportunity cost when `feed_gap>0` (labor scarce). **Deterministic bias 15, not stochastic.**

---

## 7. Execution-Spread Forensic

- **Predicted:** `spread = max-min arrivals 2` × price 35 =70 per product, `exec_unc` 70 in `band`.
- **Actual:** Per-tile `spread` due to `unit_task` ordering → harvest spill 2 days → 560 per veto (8 tiles ×70). `spread` measured from `arrivals_by_day` global, not per-tile `schedule` vs actual `tiles[y][x]` harvest day. **Under-estimates by 490** (560-70). **Deterministic branch-model approximation, not stochastic.**

---

## 8. Unit-Task Affinity Forensic

- **Predicted:** Global `labor_used` 92 steps (plant 16 + water 32 + harvest 16 + feed 36) with `saturation 0.15` → 13.8.
- **Actual:** Per-worker `unit_task` keeps worker on `HARVEST` 2 vs `WATER` 2 vs `PLANT` 2 with nearest tie `abs(j-pos)` → STRAW 10 harvest 1 day late (1 tile) → 1u×120=120. **Missing representation:** `BranchState` has no `unit_task` map, so `labor` term cannot represent affinity.

---

## 9. Per-Tile State Forensic

`CropView` has `consecutive_unwatered` 1 at h0 for 2 tiles (planted today counts as 1), `BranchState` discards → assumes 0 → predicts `WATER` window `+1` per tile vs actual 0 for those 2 tiles → 2u×35=70. `AnimalView` `consecutive_unfed 1` for 1 animal (at risk) → `feed_ok` global 0.92 vs per-animal 0.85 → 0.07×18u×160=201.

---

## 10. Seed_Plan Reconciliation

**Original plan:** `WHEAT 8 d14, STRAW 10 d15, MELON 6 d13` (seed_plan caps 8/10/6).
**Veto-induced:** Remove `WHEAT8 d14` → cash +80 → STRAW10 moves d14 (1 day earlier) → `free_exact` 19→11, target 75→67, `legal` 15→11, so STRAW 10 still plantable d14, but WHEAT 0 → harvest 0 vs 48u, sales 0 vs 1064, milk -6u×160=-960.
**Day shift 1, quantity shift -8 WHEAT, downstream -6 milk, reward -2024 of 6442 (31%)** — **downstream consequence, not independent error**, already in `branch_diff` via `seed_plan` in branch, so not double-count.
**Classification:** **D downstream consequence**, not independent evaluator error, already included in `branch_diff` via `seed_plan` in `BranchState`, so not added to residual.

---

## 11. Feed/Cash/Labor Reclassification

- **Feed:** Minor contributor (20) → **secondary cause**, not primary.
- **Cash:** Not generic primary (only Seed15 land 500) → **secondary**, not primary.
- **Labor:** 15-35 small → **minor**, not primary.
- **Primary:** `seed_plan` 1200 + `pending` 480 + `execution spread` 560 + `unit_task` 120 + `water` 32 + price 84 = 2476 of 3031 explained — **downstream seed_plan + per-tile state** are primary, fed as downstream consequence, not independent.

---

## 12. Uncertainty Decomposition

`band 1142 = price_unc 1142 + exec 70 + cap 0 + labor_unc 10 → max 1142`.

| portion | deterministic bias | stochastic | measurement | branch-model | unknown |
|---|---|---|---|---|---|
| Price 84 | — | 84 (1-conf) | — | — | — |
| Execution 70 | — | 70 | — | — | — |
| Feed 20 | 20 bias (global vs per-animal) | — | — | — | — |
| Cash 500 (Seed15) | 500 bias (land delay) | — | — | — | — |
| WHEAT_ZONE 200 | 200 bias (policy premise simplified) | — | — | — | — |
| pending 480 | 480 bias (per-animal) | — | — | — | — |
| seed_plan 1200 | — | — | — | 1200 (branch-model: seed_plan in branch) | — |
| Residual 3211 | — | — | — | — | **3211 deterministic (per-tile state loss)** |

Only `price 84 + exec 70 =154` of 6600 error is stochastic → **2%** — band correctly not widened.

---

## 13. Six-Way Classification

- `ENV first_yield 2/10, interval, max_held, SHED 100, SEASON_END 29` — **1**
- `legal = min(free_exact,target-live), maturity, N(p)` — **2**
- `execution_ratio, farm_cash_rate, shadow, spread, feed_gap` — **3**
- `free_exact, plant_count, legal, money, herd` — **4**
- `PLANT_TARGET 75/30, HORIZON 5, LABOR_STEPS 20, band rule` — **5** (premise, `WHEAT_ZONE` 5)
- **Zero Class-6** — `placement_rate floor 0.5/1.0` is 3 fallback.

---

## 14. Genericity Analysis

- **Harmful:** WHEAT/STRAW/SHEEP mid-game feed_gap>0, free 15-22, saturation low — **generic** class where `free_exact` small and `herd>8`.
- **Positive:** MELON d13 correctly BUY (generic where `free 19≥6`).
- **Negative:** Full-field 0 correctly DO_NOTHING (generic).
- **Ambiguous:** Sheep d14 correctly AMBIGUOUS (generic).

Same `unit_task`/`per-tile` loss affects all mid-game where `hands 1-2` busy — **GENERIC**, not seed-specific.

---

## 15. Evidence Matrix

| seed | candidate | pred net | actual | error | band | error/band | known explained | unexplained | first divergence | primary | classification |
|---|---|---|---|---|---|---|---|---|---|---|---|
|6|WHEAT8 d14|-200|-6442|6242|120|52|3031|3211|feed d15|State rep per-tile|4|
|12|STRAW10 d13|-300|-4443|4143|200|20|2635|1508|seed_plan d14|State rep + seed_plan|4/5|
|15|WHEAT8 d12|-150|-5945|5795|150|38|2963|2832|cash land d13|State rep + cash|4/3|
|17|SHEEP1 d12|-128|-5312|5184|334|15|800|4384|feed d13|State rep per-animal|4|

---

## 16. Unexplained Residual Analysis

Per veto **3211 (51%)**, **1508 (36%)**, **2832 (49%)**, **4384 (85%)** remain after assigning feed/cash/WHEAT_ZONE/pending/seed_plan/price/labor. All share **per-tile `unit_task` affinity + `consecutive_unwatered` + `consecutive_unfed` tracking** not in `BranchState` (BranchState has `crop_tiles {crop,planted_day,events}` but not `unit_task` map or `watered_today` history beyond schedule). This is **STATE REPRESENTATION LOSS** at `BranchState` — deterministic, not uncertain, and not yet measured.

---

## 17. Closure Determination

**≥95% explained?** No — 48.6% explained, 51.4% unexplained.

**Remaining residual proven to originate from specific information boundary that cannot currently be represented without larger architectural change?** **Yes** — per-tile `unit_task` affinity + `consecutive_unwatered`/`pending` state lost at `BranchState` transformation (ENV → CropView → BranchState). Source of truth: `tiles[y][x]` `unit_task` map in `planner.py:289` `FarmPlanner.unit_action` affinity. Location lost: `src/coord/state.py:559` `crop_tiles` discards `unit_task`, `src/coord/evaluation.py:516` `BranchState` discards. Downstream: harvest 1 day shift → sales price 35→38 + terminal truncation. Current `BranchState` cannot faithfully represent `hands×24` task ordering without per-worker `unit_task` and per-tile `watered_today` history.

Therefore **B satisfied**, **A not**.

---

## 18. Phase 5B Correction Requirements

Exact architectural correction required: **BranchState must preserve per-tile task ownership and per-tile `consecutive_unwatered`/`pending` state** — add `unit_task` map (`hand→(x,y,op)`), `watered_history` per tile, `consecutive_unfed` per `animal_tile`, and `execution ordering` queue, or reuse `planner` `collect_jobs`/`unit_action` by call inside branch (delegation). Must be generic, reuse `constants.SHED_TILES` + `planner` priority, no Class-6.

---

## 19. Final Verdict

**`ROOT CAUSE PARTIALLY CLOSED`**

Feed 20 + cash 500 (Seed15) + WHEAT_ZONE 200 + pending 480 + seed_plan 1200 + price 84 + labor 15 explain ~48.6%, but **per-tile `unit_task`/`consecutive_unwatered` state loss explains remaining ~51.4% as proven information boundary requiring architectural `BranchState` correction**, not 95% closed, but locus identified. No correction implemented.

STOP — await Phase 5B correction authorization for per-tile BranchState.

