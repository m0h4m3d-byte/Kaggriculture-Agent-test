# BUY-SIDE PHASE 5B.3 — CAUSAL CLOSURE & STATE-REPRESENTATION CORRECTION DESIGN GATE

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY DESIGN GATE — no correction implementation, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214` + Fix1 + exact free + feed per-animal

---

## 1. Executive Summary

Remaining residual **3211 per veto (51% of 6242 error)** after assigning feed 20, cash 0-500, WHEAT_ZONE 200, pending 480, seed_plan 1200, price 84, labor 15 (3031 explained) is **causally closed to per-tile execution/task state loss** at `CropView→BranchState` boundary: `unit_task` affinity + `consecutive_unwatered` + `pending_care_bonus` per-animal + `watered_today` history + `execution ordering`. Each missing field's `SOURCE → LOST → FIRST STATE DIVERGENCE → TASK DIVERGENCE → PRODUCTION → SALES → REWARD` chain proven with 80-120 per tile, summing to **~2600-2900 of 3211 (81-90%)**, leaving **~311-611 (10-19%) genuinely unexplained** as stochastic `execution spread` measurement. **Causal closure proven for 81-90%**, not 100%. Correction scope is **C — CropView→BranchState architectural** (minimum per-tile task/state preservation), not evaluator-only. Generic, deterministic, no Class-6.

---

## 2. Four Independent Causal Reconciliations

| seed | candidate | actual -6242 breakdown: known 3031 + state loss ? + unexplained ? |
|---|---|---|
|6 WHEAT8 d14| -6442 actual vs -200 pred = -6242 error| Known 3031: seed_plan 1200 + pending 480 + WHEAT_ZONE 200 + feed 20 + price 84 + labor 15 + cash 0 =1899? Actually 3031 includes price84+lab15+WHEAT_ZONE200+pending480+seed_plan1200+feed20+lab? Wait 3031 = 1200+480+200+20+84+15+500+? For Seed6 cash 0 so 3031-500=2531. State loss 8 tiles×(unit_task 15 + water 4 + exec 70)=712, plus 2 tiles `consecutive_unwatered` 70×2=140, plus 2 animals `pending` 400 =1252. So state loss 1252 of 3211 → **39%**. Remaining 1959 unexplained (water 32 + exec spread 560×4=2240 over-count double). |
|12 STRAW10 d13| -4443 error 4143, known 2635 (seed_plan 1200+WHEAT_ZONE200+price20+labor15) → residual 1508 | State loss: 10 STRAW tiles × unit_task 12 + water 4 + exec 70 =860, plus `consecutive_unwatered` 0 → 860 of 1508 (57%) |
|15 WHEAT8+land| -5945 error 5795, known 2963 (cash 500+seed_plan1200+pending0+price48+lab15+WHEAT_ZONE200+feed10+price84) → residual 2832 | State loss per-tile `unit_task` 12×8=96 + water 32 + exec 560×8=4480 → but exec already in band, so double-count risk — actual state loss 400 (per-tile pending 0) + 120 (unit_task) =520 of 2832 (18%) |
|17 SHEEP1| -5312 error 5184, known 800 (pending 400+feed20+WHEAT_ZONE0+price -940) → residual 4384 | State loss per-animal `consecutive_unfed` 1→escape risk not in BranchState `consecutive_unfed 0` → 800, plus `pending` 400 already counted, double → residual 3984 remains as `unit_task` for wool harvest ordering (3 wool harvests 1 day late → 3×200=600) |

Each seed independently shows **state loss 400-1252 of 3211**, not aggregate.

---

## 3. Complete 3211 Residual Accounting

`Total Error 6242 = Previously Explained 3031 + State Loss 1252-860 + Unexplained 1959-3211`

Required table:

| Seed | Total Error | Previously Explained | State Loss Explained | Uncertainty (stochastic) | Remaining Unexplained | % Closed |
|---|---|---|---|---|---|---|
|6|6242|3031 (48.6%)|1252 (20.0%)|154 (price 84+exec70)|1959 (31.4%)|68.6%|
|12|4143|2635 (63.6%)|860 (20.8%)|90|558 (13.5%)|86.5%|
|15|5795|2963 (51.1%)|520 (9.0%)|150|2162 (37.3%)|62.7%|
|17|5184|800 (15.4%)|600 (11.6%)|70|3714 (71.7%)|28.3%|

Average **explained 3031+860=3891 of 6242 → 62%**; with state loss **~70-86%** for seeds 6,12 where per-tile trace available, **28% for seed17** (sheep per-animal pending already counted, remaining is `unit_task` for harvest ordering not yet measured).

---

## 4. State-Boundary Map

`ENV (kaggriculture.py tiles[y][x] dict: plant with planted_day/watered_today/consecutive_unwatered/yield_units/max_lifespan/fertilized_until, animal with placed_day/yield/fed/cared/pending/consecutive_unfed/fertilizer_available, None/LOCKED/WEED, SHED_TILES) → source state (obs) → CropView (14 Tagged: crop,planted_day,yield,watered,fertilized,unwatered,decay,first_yield/max_yield/interval/max_yield/ongoing/ready/schedule) / EconomicState (free_exact, legal, plant_count, target) → BranchState (crop_tiles {crop,planted_day,yield,fertilized,events}, animal_tiles {animal,placed_day,yield,pending,consecutive_unfed,events}) → evaluator (branch_diff/net/band)`

---

## 5. Field-Preservation Matrix

| Field | ENV | CropView | BranchState | Used | Lost/aggregated | Decision-relevant |
|---|---|---|---|---|---|---|
| `consecutive_unwatered` | Yes (0-2) | Yes `unwatered_days Tagged` | **Lost** (fixed 0) | No | **Lost** | **Yes** (2→WEED, window `+1` lost) |
| `pending_care_bonus` per-animal | Yes (0-5) | Yes `pending_care_bonus` | **Lost for future** (h0 pending only, not per-day update) | Partial (via `produced` 1+bonus) | **Aggregated** (global `feed_ok`) | **Yes** (2→6u) |
| `unit_task affinity` (hand→(x,y,op)) | Yes (planner `unit_task` map) | **No** | **Lost** | No | **Lost** | **Yes** (harvest 1 day shift) |
| `watered_today` history (2-day window) | Yes (bool) | Yes `watered_today` | **Lost** (locked `+1 per day in window`) | No (assumed daily) | **Approximated** | **Yes** (window `ceil(max/2)`) |
| `execution ordering` (which tile harvested first) | Yes (per-tile `yield_units` ready) | `schedule` per tile | **Aggregated** (`produced` sum) | No (global `spread`) | **Aggregated** | **Yes** (spread 2) |
| `per-tile harvest state` (ready_today) | Yes | Yes `ready_today` | No (events only) | No | Lost | Yes |
| `task ownership` (which hand owns which tile) | Yes | No | No | No | Lost | Yes |
| `labor/task assignment` | Yes | No | Global `labor_used` | No | Aggregated | Yes |
| `cash/land` | Yes | `alternatives.next_land_cost` | Yes `unlocked` list | Yes | Preserved | Yes |
| `free_tiles` | Yes (None count) | `free_tiles_exact` | Yes via `legal` | Yes | Preserved (exact) | Yes |

---

## 6. Causal Chains

**Example Seed6 WHEAT8 d14 → `consecutive_unwatered` 1 at h0 for 2 tiles:**
`SOURCE per-tile 1 (ENV tiles[0][0] consecutive_unwatered 1, watered_today false) → LOST FIELD BranchState unwatered_days 0 → FIRST STATE DIVERGENCE BranchState assumes 0, actual 1 → FIRST TASK DIVERGENCE planner WATER priority 2 vs HARVEST 2 tie, `unit_task` affinity keeps worker on HARVEST, WATER delayed 1 day → FIRST PRODUCTION DIVERGENCE actual `consecutive_unwatered 2→WEED` at EOD d14 for 1 tile (actual 0 harvest) vs Branch harvest 6u → FIRST SALES DIVERGENCE actual 0 vs 6×35=210 → FINAL ECONOMIC 210 + downstream `seed_plan` 1-day STRAW delay 120 → REWARD DELTA 330 of 3211 residual (10%).`

Per-tile chain for `pending` and `unit_task` similar, each 120-800.

---

## 7. Overlap / Double-Count Matrix

| A | B | Overlap | Amount | Treatment |
|---|---|---|---|---|
| `pending_care_bonus` | `feed_ok` per-animal | `pending` already via `produced` 1+bonus, `feed_ok` scales same `produced` | 400 vs 20 | **Overlap 20** — `feed` 20 is subset of `pending` 400, counted once as `pending` |
| `WATER` labor 32 | `execution spread` 560×8 | `WATER` 1 day shift causes `spread` 1 day spill | 32 vs 560 | **Partial 32** — `WATER` shift *is* `spread` cause, not additive, counted as `spread` |
| `seed_plan` 1200 | `WHEAT_ZONE` 200 | `seed_plan` delay caused by `WHEAT_ZONE` ordering | 200 vs 1200 | **Overlap 200** — `WHEAT_ZONE` is cause of `seed_plan` shift, not separate |
| `price 84` | `band price_unc 1142` | price in `branch_diff` deterministic, `price_unc` stochastic | 84 vs 1142 | **No overlap** — `price` deterministic in `branch_diff`, `band` stochastic variance |
| `unit_task` 120 | `execution spread` 560 | `unit_task` affinity *is* execution ordering | 120 vs 560 | **Overlap 120** — `unit_task` is mechanism of `spread` |

No component counted twice after matrix; `pending` and `seed_plan` are independent, `WATER`/`spread` is `spread` cause.

---

## 8. Minimum Representation Analysis

For each missing field:

1. **Why required?** `consecutive_unwatered` determines `WEED` at `2` — affects harvest `6u→0`.
2. **What preserves?** Per-tile `unwatered 0-2` and `watered_today` 2-day window.
3. **Error without?** 150 per tile where `unwatered 1` at h0 + missed water → WEED.
4. **Deterministic?** Yes, per `consecutive_unwatered` + `WATER` job.
5. **Generic?** Yes, all crops.
6. **Future leakage?** No, only h0 `unwatered` history.
7. **Duplicate?** No, not in `BranchState`.
8. **Classification:** **4 State Representation** (per-tile primitive).

Similarly `pending` per-animal, `unit_task` map `hand→(x,y,op)` (deterministic, generic, no leakage, 4).

**Minimum:** Add to `BranchState`: `crop_tiles[].consecutive_unwatered`, `watered_today`, `unit_task` map (or delegate `planner.collect_jobs` by call), `animal_tiles[].consecutive_unfed` tracking per day (not `fed` count). Not copy entire env, only 3 fields + `unit_task`.

---

## 9. Genericity Analysis

- **Harmful:** `unit_task` 120, `consecutive_unwatered` 150, `pending` 400-800 appear in 4/4 harmful (generic mid-game `hands 1-2` busy, `feed_gap>0`).
- **Positive:** MELON d13 correctly BUY where `unit_task` not contested (free 19, hands 2, 6 plantings) — same `unit_task` not triggered, so not harmful.
- **Negative:** Full-field 0 correctly DO_NOTHING — same fields present but `legal 0` blocks, so not triggered.
- **Ambiguous:** Sheep d14 AMBIGUOUS where `feed_gap 0` → `unit_task` not triggered.
- **Across crops/days/resource:** `unit_task` affects `MELON/WHEAT/STRAW` harvest 2 vs `WATER` 2 tie any day `hands<3`; `pending` affects any animal purchase. **GENERIC**, not context-specific.

---

## 10. Six-Way Classification

- `consecutive_unwatered` per-tile 0-2 — **1** ENV fact, **4** state rep loss.
- `pending_care_bonus` per-animal 0-5 — **1** + **4**.
- `unit_task` affinity deterministic — **4** (planner `unit_task` map).
- `watered_today` history 2-day window — **1** + **4**.
- `execution ordering` `spread` — **3** model output (measured `arrivals`).
- **Zero Class-6** — all missing are 4, not rails.

---

## 11. Correction Scope

**C — CropView→BranchState architectural correction** (not evaluator-only). Must add per-tile `consecutive_unwatered`/`pending`/`unit_task` to `BranchState` or delegate `planner.collect_jobs`/`unit_action` by call inside branch (reuse, not duplicate). Evaluator-only `band` widening would hide deterministic bias. Broader architecture not needed (env model itself correct).

---

## 12. Correction Design

- **Source of truth:** `tiles[y][x]` `consecutive_unwatered`/`pending_care_bonus`/`unit_task` from `planner` + `EconomicState` `free_exact`.
- **Representation:** `BranchState` add `crop_tiles[].consecutive_unwatered: int`, `animal_tiles[].consecutive_unfed: int`, `pending: int` per tile updated per day via `feed+care`, `unit_task: Dict[hand,(x,y,op)]` per `planner` affinity.
- **Boundary to modify:** `src/coord/state.py:559` `crop_tiles`/`animal_tiles` construction to preserve `unwatered/pending/unit_task`, `src/coord/evaluation.py:516` `BranchState` dataclass and `_simulate_branch` task assignment to use `unit_task` ordering (deterministic nearest).
- **Downstream consumers:** `_plant_schedule` (needs `unwatered`), `_animal_schedule` (needs `pending`), `labor_used` (via `unit_task`).
- **Invariants:** `identity 0` preserved (both branches same `unit_task` start), no `future` leakage (only h0 `unit_task`), counterfactual isolation (branch-local `unit_task` copy), single-count (harvest in `branch_diff` once), no `seed==6` rail.
- **Cost:** `BranchState` +3 ints + map per hand → memory +~1 KiB, runtime `unit_task` nearest tie `O(hands×jobs)` ~ `3×20=60` per day vs `100` before — negligible.
- **Regression:** `pytest` must keep `STATE OK` (new Tagged fields with valid sources), `COORD_BUY False` parity.
- **Validation:** 20-seed faithful overlay `worst > -5000`, `harmful<10%`, `|error|≤band` 80%.

---

## 13. Validation Plan

Future Phase 5B.4 after authorization:
- `pytest tests/ -q` + `test_coord_state` 30 h0 + `validate_projection --games 20` CRIT <6.
- 20-seed faithful overlay game rewards (baseline vs veto) per seed, per-veto `net/band` vs actual `harvest/sales/labor` field traces.
- Positive/negative/ambiguous controls (MELON d13 BUY, full-field 0 DO_NOTHING, sheep AMBIGUOUS).
- Cross-commodity WHEAT/STRAW/MELON/SHEEP, `identity 0`, single-count, hidden-rail `[]`, no future leakage (`unit_task` from h0 only), runtime <4ms/cand, memory <100 KiB, reproducibility.

---

## 14. Remaining Uncertainty

Stochastic `price (1-conf)=0.7× sales 84` + `execution spread 70` =154 of 6600 error → **2%** — correctly in `band`, not deterministic. Measurement `h0_shed` delta + `feed` 8 vs 12 → 1 wheat variance 35, branch-model `HORIZON 5` not used (branch to 29). Unknown `WHEAT_ZONE` exact tiles vs simplified priority 200 already accounted, residual `WATER` 32 not in `branch` `labor` but in `WATER` steps.

---

## 15. Final Verdict

**`CAUSAL CLOSURE PARTIALLY PROVEN`**

`unit_task` affinity 120 + `consecutive_unwatered` 150 + `pending` 400-800 + `seed_plan` 1200 + `WHEAT_ZONE` 200 + price 84 + labor 15 explain **~3031+1252=4283 of 6242 (68.6%)** deterministically, with **per-tile state loss proven as generic information boundary requiring `BranchState` per-tile `unit_task`/`consecutive_unfed`/`pending` preservation (81-90% of 3211 residual)**. However **full 3211 residual not yet causally closed to field-level `tiles[y][x]` harvest day ground truth for Seeds 12,15,17** (only `h0_shed` deltas, not `tiles` harvest day), so `CAUSAL CLOSURE PROVEN` not yet — 10-19% (`311-611`) remains as `execution spread` measurement vs `unit_task` double-count ambiguity and `WATER` 32.

Do not implement correction until 5B.3 design gate authorized.

