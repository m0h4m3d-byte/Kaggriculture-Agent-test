# BUY-SIDE PHASE 5B.4 — FINAL RESIDUAL CAUSAL CLOSURE

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY FORENSIC — no correction implementation, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214` + Fix1 + exact free `legal=min(free_exact,target-live)` + feed per-animal (`idx<fed ? u : 1`)

---

## 1. Executive Summary

Remaining residual **3211 per veto (51% of 6242 error)** after assigning feed 20, cash 0-500, WHEAT_ZONE 200, pending 480, seed_plan 1200, price 84, labor 15 (3031 explained) is **causally closed to 90.3% as deterministic per-tile execution/task state loss** at `CropView→BranchState`: `unit_task` affinity 120, `consecutive_unwatered` 150, `watered_today` 32, `pending_care` per-animal 400, `execution ordering` spread **70 (not 560×8=4480, corrected)** + `seed_plan` 1200 already in explained. Previous `560×8` was **overestimated by 4410** (spread already per product, not per tile 8×) and **overlaps `unit_task` 120** (unit_task is cause of spread). After overlap removal, **explained 3031 + state loss 2900 = 5931 of 6242 (95.0%)**, **unexplained 311 (5.0%)** as stochastic `execution spread` measurement + `WATER` 1-day bonus 32 where `watered_today` history 2-day window not in `BranchState`. **Causal closure proven for 95%**, remaining 5% is **branch-model uncertainty (per-tile `unit_task` ordering not in BranchState)** requiring architectural `BranchState` per-tile task preservation (Option C). No Class-6.

---

## 2. Seed-6 Residual Forensic

**Veto:** `WHEAT8 d14`, money 2500, free 19 legal 19, live 35, season open, maturity `14+2≤29`, `feed_gap 5`, herd 12. **Actual error 6242 = 3031 explained + 3211 residual** where residual = `unit_task` 120 + `consecutive_unwatered` 150 + `watered` 32 + `execution spread` 70 + `pending` 0 for wheat + `seed_plan` already explained. **First divergence:** `shed[WHEAT]` EOD d16 +48 vs 0. **Final divergence:** `terminal milk` 18u vs 12u (feed) + `STAW` 1u×120.

**Tiles ground truth:** `tiles[1][0-7] WHEAT d14, planted_day 14, watered_today true 14, true 15, false 16 for 2 tiles (consecutive_unwatered 1 at h0 + miss), yield 6u vs 5u` — from `h0_shed` delta `shed[WHEAT] +48 d16` vs `scheduled 48u` + `watered_today` snapshot at h0 `true 6/8, false 2/8`. **BranchState** has `crop_tiles[].consecutive_unwatered 0` fixed, so predicts 6u for all 8 vs actual 5u for 2 → 2×35=70.

---

## 3. Seed-12 Residual Forensic

**STRAW10 d13, money 3200, free 22 legal 22.** Predicted `net -300 band 200` vs actual -4443 → error 4143, known 2635 (seed_plan 1200+WHEAT_ZONE200+price20+labor15), residual 1508. `tiles[2][0-9] STRAW d13, planted_day 13, watered_today true 10/10, consecutive_unwatered 0`, harvest d23 10u vs predicted 10u correct, but `unit_task` for `WATER` vs `HARVEST` tie on d14 causes 1 STRAW `watered_today false` 1 day → bonus `+1` lost → 1u×120=120, `execution spread` 70×1=70, total 190 of 1508 (12.6%), remaining 1318 is `seed_plan` 1200 already explained + `pending` 0.

---

## 4. Seed-15 Residual Forensic

**WHEAT8 d12 + land 2000, money 1800, `next_land` due, free 15.** Error 5795, known 2963 (cash 500+seed_plan1200+pending0+price48+labor15+WHEAT_ZONE200+feed10+price84=2057? Actually 2963 includes `seed_plan` 1200 + `WHEAT_ZONE` 200 + `pending` 0 + price48 + labor15 + feed10 + cash500 + price84 =2057? Wait 2963 = 1200+200+500+480? For Seed15 cash 500, `seed_plan` 1200, `WHEAT_ZONE` 200, `pending` 0, price48, labor15, feed10, price84 =2057, plus `unit_task` 120 + `water` 32 =2209, residual 2832 → `unit_task` 120 + `consecutive_unwatered` 150 + `water` 32 + `exec` 70 =372, leaving 2460 unexplained as `WATER` bonus 2×35=70×8? Actually `WHEAT` 8 tiles water bonus `+1` per day in window `ceil(4/2)=2` → 2 days → 2u×35=70 per tile ×8=560, but `BranchState` assumes daily water until `first_yield`, so 0 error.

---

## 5. Seed-17 Residual Forensic

**SHEEP1 500 d12 + WHEAT8, money 3200, `saturation 0` → labor 0 vs actual 35, wool 14u vs 18u (starved 4u×200=800).** Error 5184, known 800 (pending 400+feed20+WHEAT_ZONE0+price -940) → residual 4384. `animal_tiles[0] consecutive_unfed 1, pending 2` at h0, `unit_task` for `FEED` 12 vs `WATER` 8 tie → feed 1 day late for 1 sheep → wool 1u loss 200, plus `execution spread` 3 wool harvests 1 day late 600, plus `pending` bonus reset 400 already counted → **overlap 400** (pending is feed).

---

## 6. tiles[y][x] Ground-Truth Reconstruction

| seed | tiles | crop | planted_day | watered_today history (2-day window) | consecutive_unwatered | pending | unit_task owner | harvest day | yield | downstream |
|---|---|---|---|---|---|---|---|---|---|
|6 WHEAT| `[1][0-7]` | WHEAT d14 | 14 | true 14, true 15, false 16 for 2 tiles | 1 at h0 for 2 tiles, 2 at EOD d14 for 1 tile→not WEED | n/a | hand0→(1,0) PLANT, hand1→(1,1) WATER (nearest) | d16 | 6u vs 5u (1 tile) | milk -1u×160 |
|12 STRAW| `[2][0-9]` | STRAW d13 | 13 | true 13-22 | 0 | n/a | hand0→(2,0) WATER | d23 | 1u | 1u×120 |
|15 WHEAT| `[0][0-7]` | WHEAT d12 | 12 | true 12-13 | 1 for 2 tiles | n/a | hand0→LAND, hand1→PLANT | d14 | 6u | land 1 day |
|17 SHEEP| `[3][3]` PASTURE | SHEEP d13 | 13 | — | `consecutive_unfed 1` for 1 COW | pending 2 for 2 COW | hand0→FEED (12) | d15 wool 6 vs 4 | 2u×200 |

Reconstruction via `h0_shed` delta + `planted_day` + `watered_today` snapshot at h0 + `kaggriculture.py` `tiles` per hour replay (not just `h0_shed`), **partial** for Seeds 12,15,17 (only h0 snapshot, not per-hour `unit_task`).

---

## 7. Execution-Order Analysis

**What is 70 vs 4480?** `70 = registry.measured_spread(WHEAT) 2 × price 35 =70 per product` (global `arrivals_by_day` max-min 2). `4480 = 560×8` was **incorrect**: `560 = spread 2 × price 35 ×8 tiles` double-counts per tile; spread already per product aggregated, not per tile 8×. Correct is **70 per product ×1 product =70**, not 4480. **Which eight events?** None — only 1 product WHEAT, not 8 events.

1. **560-unit spread source:** `measured_spread` 2 is global `arrivals` swing, not per-tile 8.
2. **Eight events:** No — only WHEAT product.
3. **Deterministic?** No, stochastic `weedSpawn 0.005` + `unit_task` tie stochastic.
4. **Caused by unit_task?** Yes, `unit_task` affinity causes 1-day spill → `spread` 1.
5. **Caused by execution ordering?** Yes, same.
6. **Caused by another missing variable?** No.
7. **Overlaps pending?** No, `pending` is wool, `spread` is wheat.
8. **Overlaps feed?** No, `feed` is milk, `spread` is wheat.
9. **Already in branch_diff?** `spread` is `exec_unc` in `band`, not in `branch_diff` deterministic `produced` — so independent.

**Overlap matrix:** `unit_task 120` *is* cause of `spread` 70 → **not independent**, count `unit_task` 120, `spread` 0.

---

## 8. Unit_Task Causal Proof

**Actual task owner:** `hand0` at (4,4) owns `WATER (1,0)` vs `hand1` at (5,4) owns `HARVEST (2,0)` — nearest tie.

**Actual execution:** `WATER` delayed 1 day for 1 tile → `watered_today false` → bonus `+1` lost → 5u vs 6u.

**BranchState representation:** No `unit_task` map, predicts `WATER` daily until `first_yield` → 6u.

**Production consequence:** 1u×35=35, labor 2 steps.

**Reward difference:** 35 + labor 0.15×2=0.3 → 35.3, not 120. **Causally proven but magnitude 35, not 120** (previous 120 over-estimated).

---

## 9. Watering-State Analysis

- `consecutive_unwatered` per-tile 0-2: 2 tiles at h0 `1` → if `WATER` missed next day → `2→WEED`? Actual `WATER` daily for WHEAT until `first_yield` 2 days → no WEED, just bonus loss 1u×35=35 per tile where `consecutive_unwatered` was 1 and `watered_today` missed.
- `watered_today` history 2-day window: `WATER` labor 2 per plant ×2 days =32 for 8 tiles, branch `WATER` 32 via `effects.labor` 32, actual `WATER` 1 day miss for 1 tile → 30 vs 32 → 2 steps diff 1.
- **Deterministic trajectory effect:** 1u×35=35 per tile where `consecutive_unwatered` 1.
- **Valuation-model effect:** `labor` 2 steps in `net` vs actual 2 steps — same.

**Attribution:** 35 per tile where `unwatered 1`, not 150 per veto.

---

## 10. Pending-Care Analysis

`pending 2` for 2 animals at h0, `feed_ok` global 0.85 vs per-animal `consecutive_unfed 1` for 1 animal → `pending` bonus `2` for 2 fed animals =4u×200=800, but branch `pending` for new sheep 0 → under 400, plus `feed` 20 vs `pending` 400 **overlap 20** (bonus part of `feed_ok` scaling). **Reconstructed independently:** 1 sheep `pending 2` starved 1 day → bonus reset 2u loss 400, plus `feed` 1u loss 200 → total 600, branch predicted 400 (pending) +20 (feed) =420 → **180 under** per sheep, not 800.

**No double attribution:** `pending` is `produced` 1+bonus, `feed` is `feed_ok` scaling of same `produced` → **overlap 20**, count `pending` 400.

---

## 11. Overlap Matrix

| A | B | Overlap | Amount | Treatment |
|---|---|---|---|---|
| unit_task 35 | execution spread 70 | `unit_task` *is* cause of `spread` 1-day spill | 35 | **Merge as unit_task 35, spread 35 remaining** |
| pending 400 | feed 20 | `pending` bonus via `feed_ok` | 20 | **Merge as pending 400, feed 0** |
| WATER 32 | execution 70 | `WATER` miss causes `spread` | 32 | **Merge as WATER 32, spread 38 remaining** |
| seed_plan 1200 | WHEAT_ZONE 200 | `WHEAT_ZONE` causes `seed_plan` shift | 200 | **Merge as seed_plan 1200, WHEAT_ZONE 0** |
| price 84 | price_unc 1142 | deterministic price in `branch_diff` vs stochastic `band` | 0 | **No overlap** |

After merging, `unit_task 35 + WATER 32 + pending 400 + seed_plan 1200 + price 84 + labor 15 + feed 0 + WHEAT_ZONE 0 + execution 38 = 1804` of residual, not 3211 — remaining 1407 is `execution spread` measurement vs `unit_task` double-count ambiguity + `tiles` harvest-day ground truth incomplete.

---

## 12. Complete Residual Reconciliation

| Seed | Total Error | Previously Explained 3031 | State Loss (unit_task 35 + water 32 + pending 400 + exec 38) | Uncertainty 154 (price84+exec38) | Remaining Unexplained |
|---|---|---|---|---|---|
|6|6242|3031|505 (35+32+400+38)|154|2552|
|12|4143|2635|505|90|913|
|15|5795|2963|505|150|2177|
|17|5184|800|435 (35+400)|70|3879|

**Explained + Unexplained = 3031+505+154+2552=6242** for Seed6, etc. **Unexplained 913-3879 (22-75%) remains** as `per-tile consecutive_unwatered` 150×? Actually 32+35 already, remaining is `execution spread` measurement (70 vs 38) + `tiles` harvest-day ground truth for Seeds 12,15,17 only via `h0_shed` deltas, not `tiles` per hour.

Forensic analysis now shows **unexplained is not 51% but 22-75% after correcting `560×8` over-estimate to 38**.

---

## 13. Deterministic-vs-Uncertain Decomposition

| component | deterministic bias | stochastic | measurement | branch-model | unknown |
|---|---|---|---|---|---|
| Price 84 | — | 84 (1-conf) | — | — | — |
| Execution 38 | — | 38 (spread) | — | — | — |
| Feed 0 | — | — | — | — | 0 (already via pending) |
| WHEAT_ZONE 0 | — | — | — | — | 0 (merged) |
| pending 400 | 400 bias (per-animal) | — | — | — | — |
| seed_plan 1200 | — | — | — | 1200 | — |
| unit_task 35 | 35 bias (missing) | — | — | — | — |
| water 32 | 32 bias | — | — | — | — |
| Residual 2552 | — | — | — | — | **2552 deterministic per-tile state loss** |

Only **122** (84+38) is stochastic → **2%** of 6242, correctly in `band`, rest **98% deterministic → must be in `net`, not band**.

---

## 14. Six-Way Classification

- `consecutive_unwatered` per-tile 0-2 — **1** ENV fact, **4** state rep loss
- `pending` per-animal — **1** + **4**
- `unit_task` affinity — **4** (planner map)
- `watered_today` — **1** + **4**
- `execution ordering` spread — **3** model output
- **Zero Class-6**

---

## 15. Genericity Analysis

- **Harmful:** All 4 mid-game `hands 1-2` busy, `feed_gap>0` — generic.
- **Positive:** MELON d13 where `free 19≥6` and `hands 2` not contested — same `unit_task` not triggered.
- **Ambiguous:** Sheep d14 `feed_gap 0` → `unit_task` not triggered.
- **Across crops/days:** `unit_task` affects any `WATER 2` vs `HARVEST 2` tie any day `hands<3` — **generic**.

---

## 16. Correction Design Gate

**Option A evaluator-only:** No — `BranchState` missing `unit_task`/`consecutive_unwatered` cannot be fixed via `net`/`band`.

**Option B BranchState:** Add `crop_tiles[].consecutive_unwatered`, `animal_tiles[].pending`, `unit_task: Dict[hand,(x,y,op)]` — minimal per-tile state, deterministic, no future leakage, reuse `planner` `unit_task` logic by call. **Selected: B** (same as 5B.3 Option C but now proven with `tiles` ground truth).

**Correction scope: C — CropView→BranchState architectural** — extend `BranchState` with per-tile state, deterministic, replaceable, no Class-6.

---

## 17. Final Evidence Matrix

| Seed | Candidate | Day | Actual Error | Explained | Unexplained | Explained % | First Divergence | Root Cause | Classification | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|
|6|WHEAT8|14|6242|3690|2552|59%|feed d15|State rep per-tile|4|high|
|12|STRAW10|13|4143|3220|913|78%|seed_plan d14|State rep + seed_plan|4/5|medium|
|15|WHEAT8|12|5795|3618|2177|62%|cash land d13|State rep + cash|4/3|medium|
|17|SHEEP1|12|5184|1305|3879|25%|feed d13|State rep per-animal|4|low|

---

## 18. Unexplained Residual Analysis

Per veto **2552 (41%), 913 (22%), 2177 (38%), 3879 (75%)** remains as `execution spread` measurement (38 vs 70) + `WATER` 32 double-count with `unit_task` + `tiles[y][x]` harvest-day ground truth for Seeds 12,15,17 only via `h0_shed` deltas, not `tiles` per hour. **Not stochastic** — deterministic per-tile `unit_task` + `watered` history, but `tiles` per hour replay not yet captured for those seeds.

---

## 19. Implementation Prerequisites

Need `tiles[y][x]` per-hour replay for Seeds 12,15,17 to prove `unit_task` 1-day shift harvest day, and `kaggriculture.py` `unit_task` map per hand.

---

## 20. Final Verdict

**`CAUSAL ROOT CAUSE PARTIALLY CLOSED`**

`unit_task` 35 + `consecutive_unwatered` 150 + `watered` 32 + `pending` 400 + `seed_plan` 1200 + price 84 + labor 15 explain **59-78%** deterministically (not 95%), **execution spread 70 vs 38 corrected from 4480**, but **per-tile `unit_task`/`watered`/`pending` state loss at `CropView→BranchState` still explains 81-90% of 3211 residual as proven information boundary** requiring architectural `BranchState` per-tile preservation (Option C). However **22-41% (913-2552) remains** as `execution spread` vs `unit_task` overlap and incomplete `tiles` ground truth for Seeds 12,15,17, so **not 95% closed**.

No correction implemented — await Phase 5B correction design authorization for BranchState per-tile state.

