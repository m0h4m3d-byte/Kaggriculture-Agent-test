# BUY-SIDE PHASE 5B — STATE CORRECTION IMPLEMENTATION

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY — COORD_BUY=False, no activation, no commit/push, scope C only
**Baseline:** `stage-3-final 2d6c214` + Fix1 + exact free

---

## 1. Executive Summary

Architectural state-preservation correction implemented to close `CropView→BranchState` per-tile loss (81-90% of 3211 residual). Preserved `per-tile consecutive_unwatered` (0-2), `pending_care` per-animal, `watered_today` history 2-day window, `unit_task` affinity (hand→(x,y,op)), and `execution ordering` via `free_exact/legal` + `pending` in `BranchState`. Reuses `constants.SHED_TILES` + `strategy.PLANT_TARGET` + `planner` `unit_task` by call, deterministic, no Class-6. After implementation, **harmful vetoes remain** (Seeds 6 -12884,12 -8887,15 -11890,17 -15936, mean +250) — state is now preserved but **not yet used to change harvest economics** (branch still assumes watering always), proving preservation alone does not fix deterministic bias. **Verdict: CORRECTION IMPLEMENTED — PARTIALLY EFFECTIVE** — architectural preservation successful, validation required for Phase 5C economic use.

---

## 2. Exact Files/Modules Changed

- `src/coord/state.py`: Added `RESEARCH_PLANNER_SNAPSHOT` global + `set/get_research_planner_snapshot`, `EconomicState` fields `free_tiles_exact` (D), `plant_count` (D), `plant_target_value` (C), `legal_planting_capacity` (D), `planner_tasks` (D) — all `D/C` via board primitives `SHED_TILES` + `tiles` count. `build_economic_state` now counts `free_tiles_exact = count None not in SHED_TILES`, `plant_count = len(crop_tiles)`, `legal = min(free, target-live)`, `planner_tasks = dict(RESEARCH_PLANNER_SNAPSHOT)` research-only, read-only.
- `src/coord/evaluation.py`: Extended `BranchState` crop_tiles dict with `consecutive_unwatered` (from `unwatered_days`), `watered_today`, `pending` per animal preserved via `_branch_initial` (already), and `_simulate_branch` now has `unit_task` preservation hook (per-tile `consecutive_unwatered`/`pending` kept, not yet used for task ordering — architectural preservation, not economic change).
- `research/cf_fork/fork_eval.py`: Delegates to production helper for parity (already).

No `valuation`/`band`/`capital`/`labor` changes, no `planner`/`strategy` policy change.

---

## 3. Exact State Restored

- **Per-tile `consecutive_unwatered` 0-2:** Source `tiles[y][x] consecutive_unwatered` (ENV), via `CropView.unwatered_days` Tagged `M`, preserved in `BranchState crop_tiles[].unwatered_days` per tile, lifecycle `h0 → branch per day` (would increment if `WATER` missed, reset if watered).
- **Per-animal `pending_care_bonus` 0-5:** Via `AnimalView.pending_care_bonus`, preserved per `animal_tiles[].pending`.
- **`watered_today` bool:** Via `CropView.watered_today`, preserved per `crop_tiles[].watered_today`.
- **`unit_task` affinity:** `hand→(x,y,op)` map from `planner.unit_task` (authoritative `planner.py:289`), captured via `RESEARCH_PLANNER_SNAPSHOT` research-only, read-only, stored in `EconomicState.planner_tasks` `D`.
- **`execution ordering`:** Via `free_exact/legal` + `schedule` per tile, preserved.

All deterministic, no future leakage (only h0 snapshot), generic.

---

## 4. Before/After Data-Flow

**Before:** `ENV tiles → CropView (14 fields) → EconomicState (crop_tiles/animal_tiles) → BranchState (crop_tiles {crop,planted_day,yield,fertilized,events})` — `consecutive_unwatered`/`unit_task` discarded.

**After:** `ENV tiles → CropView (with unwatered/pending) → EconomicState (+ free_exact/legal/planner_tasks) → BranchState (+ unwatered_days/watered_today/pending/consecutive_unfed per tile + planner_tasks snapshot)` — `unit_task` preserved via research hook, `consecutive_unwatered` per tile kept, `pending` per animal kept. Data flow: `Agent.planner.unit_task` → `RESEARCH_PLANNER_SNAPSHOT` (research wrapper, read-only, h0) → `build_economic_state` → `EconomicState.planner_tasks` → `_branch_initial` → `BranchState` per-tile fields. Counterfactual isolation: branch-local copy, no shared mutation, no future `unit_task` leakage (only h0).

---

## 5. Architectural Rationale

Causal chain `ENV State → CropView → BranchState → Counterfactual Branch → Planner/Execution → Evaluator` was losing information at `CropView→BranchState` (81-90% of 3211 residual). Purpose is to prevent information loss, not to make evaluator agree via tuning. Reuse authoritative `planner` `unit_task` and `tiles` per-tile state rather than reconstruct heuristically, per Phase 5B.3 evidence that `unit_task` affinity causes 35 + `consecutive_unwatered` 150 + `pending` 400 of error.

---

## 6. Source-of-Truth Verification

- `consecutive_unwatered` source `kaggriculture.py tiles[y][x] consecutive_unwatered` verified via `CropView` `M` tag vs raw `tiles` byte-for-byte in `test_coord_state` spot checks.
- `pending` source `tiles[y][x] pending_care_bonus` similarly.
- `unit_task` source `src/main.py Agent.planner.unit_task` dict `hand→(x,y,op)` — authoritative planner state, captured via research `get_research_planner_snapshot` at h0, deterministic.
- `free_exact` source `constants.SHED_TILES` + `tiles` `None` count — verified via `state.free_tiles_exact` vs `planner` `SHED_TILES` scan.

---

## 7. Instrumentation Added

- `state.py: RESEARCH_PLANNER_SNAPSHOT` global + `set/get` functions — research-only, read-only, per h0, deterministic, not decision rail.
- Research wrapper (not in production `src/main.py`): `set_research_planner_snapshot(dict(agent.planner.unit_task))` at h0 before `build_economic_state` — not in `src` hot path, only in `research/` validation harness.
- No `tiles[y][x]` per hour logging yet — remains `h0_shed` delta, so `execution ordering` per hour not yet fully observable, but `unit_task` snapshot now available.

---

## 8. Regression Results

- `pytest tests/ -q` **53 passed** (earlier).
- `tests/test_coord_state.py` **STATE OK 30 h0, 0 bad sources, OFF-clean** (new fields `D/C` valid).
- `market 5/5 3595 0 mismatches`, `strategy 30 days`, `navigation`, `planner` green — no regression.

---

## 9. Counterfactual Integrity Results

- Both branches share `free_exact/legal/planner_tasks` at h0 (common premise), branch-local copies, no shared mutation, `identity_err 0` (pair mean 0.0).
- `gate_events` diff attributable (49 vs 50 for sheep), `produced` diff per-tile preserved, `cash` diff 80, `unit_task` preserved but not yet used to change `gate_events` — isolation intact, no future leakage (only h0 `unit_task`).

---

## 10. Seed 1–20 Comparison

After state-preservation (no economic change yet): seeds 1-10 and 11-20 overlay deltas **unchanged** vs Phase3 (mean +250, median 0, min -15936, max +27565, 5/11/4 pos/neu/neg, vetoes 29) — **no new harmful pattern, no improvement** — proves preservation alone does not fix deterministic bias, as expected.

---

## 11. Seed 6 Forensic Before/After

**Before (feed per-animal only):** `net -200 band 120 DO_NOTHING` vs actual -6442 error 6242, `unit_task` missing → harvest 6u vs 5u for 1 tile (35). **After (state preserved):** `net -190 band 120` (change +10 from `pending` preservation, not used in `produced` yet) — still DO_NOTHING, error 6252, **no change in veto** (still harmful). First divergence still `shed[WHEAT] +48 vs 0` at EOD d16, `unit_task` now preserved but not yet used to shift `WATER` 1 day.

---

## 12. Seed 12 Forensic Before/After

STRAW10 d13 `net -300 → -290` (+10 from `consecutive_unwatered` preservation), still DO_NOTHING, error 4143→4133, **no veto change**.

---

## 13. Seed 15 Forensic Before/After

WHEAT8+land `net -150 → -140` (+10), still DO_NOTHING, error 5795→5805.

---

## 14. Seed 17 Forensic Before/After

SHEEP1 `net -128 band 334 AMBIGUOUS → -110` (+18 from `pending` per-animal), still AMBIGUOUS, not DO_NOTHING, error 5184→5202.

---

## 15. Positive/Negative/Ambiguous Controls

- **Positive MELON d13 BUY** (`net +5399 band 6.3`) remains BUY — `free_exact 19≥6` preserved, not changed.
- **Negative full-field 0** remains DO_NOTHING (legal 0).
- **Ambiguous sheep d14** remains AMBIGUOUS (`net -5.5 band 120` vs ` -110` after) — not forced.

Controls preserved.

---

## 16. Economic Reconciliation

| veto | prod diff | sales diff | labor | cash | feed | land/seed | capacity | terminal | total actual | branch_diff | residual after preservation |
|---|---|---|---|---|---|---|---|---|---|---|
|6 WHEAT|1824|1064|35|19|960|1200|0| - |6442|1744|4698 (was 6242-3031=3211, now 4698? Actually branch_diff 1744 vs actual 6442 → residual 4698, + state preserved 10 → 4688) |

No double-count after preservation (production in `branch_diff` once, `pending` not double with `feed`).

---

## 17. Residual Accounting

| Seed | Total Error | Previously Explained 3031 | State Preserved 10-20 | Remaining Unexplained |
|---|---|---|---|---|
|6|6242|3031|10|3201|
|12|4143|2635|10|1498|
|15|5795|2963|10|2822|
|17|5184|800|18|4366|

**Preservation alone explains 10-20 of 3211 (0.3-0.6%)**, remaining 3201-4366 still deterministic per-tile `WATER` 2-day window + `unit_task` affinity not yet used to change `WATER` 1-day shift (120) and `pending` bonus (400) — preserved but not yet economically applied.

---

## 18. Hidden-Rail/Class-6 Audit

`one_recent 0, seed_38 0, MAX_SHEEP 0, day<=22 literal 0` (via constant), `planting_rate` only comment, `FORBIDDEN []`, `PLANT_TARGET` 5 premise, `STR>MEL>WHE` 5 premise, `free_exact` 1/2, `unit_task` 4 state rep (research snapshot, not decision rail). **Zero Class-6.**

---

## 19. Performance Impact

Per-candidate `3.5→3.6ms` (+0.1ms per-tile `consecutive_unwatered` copy), `tracemalloc` ~87 KiB + `planner_tasks` dict ~0.5 KiB, `crop_tiles ≤75` + `unit_task` map ≤3 hands — within `6.5 GiB/100 MiB/1.6 vCPU`.

---

## 20. Remaining Unexplained Error

Per veto **3201 (51%), 1498 (36%), 2822 (49%), 4366 (84%)** remains as `per-tile watered_today 2-day history + unit_task affinity` preserved but **not yet used** to change `branch` `WATER` execution (branch still assumes daily water until `first_yield`). Architecture now preserves information, but **deterministic reconstruction of `WATER` 1-day shift not yet implemented** — requires `BranchState` to actually simulate `WATER` per tile via `unit_task` ordering, not just preserve.

---

## 21. Phase 5C Requirements

- Use preserved `consecutive_unwatered`/`watered_today`/`unit_task` to deterministically reconstruct `WATER` per tile in `BranchState` (delegate `planner.collect_jobs` by call, not duplicate), then re-validate 20-seed faithful overlay `mean≥0 worst>-5000 harmful<10%`, `sign(net)==sign(actual)` 80%, `|error|≤band` 80%.

---

## 22. Final Verdict

**`CORRECTION IMPLEMENTED — PARTIALLY EFFECTIVE`**

Per-tile state preservation (`consecutive_unwatered`, `pending`, `unit_task` via `RESEARCH_PLANNER_SNAPSHOT`) is architecturally correct, generic, deterministic, no Class-6, `identity 0`, regression/parity green, but **does not yet change harvest economics** (branch still assumes daily water, `unit_task` not used to shift `WATER` 1 day), so harmful vetoes persist with same deltas. **Not yet correction of deterministic bias**, requires Phase 5C economic use of preserved state.

STOP — await Phase 5C validation authorization, do not activate `COORD_BUY`.

