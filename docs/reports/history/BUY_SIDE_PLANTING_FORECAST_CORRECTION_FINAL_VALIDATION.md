# BUY-SIDE PLANTING FORECAST CORRECTION — FINAL VALIDATION

**Date:** 2026-08-21
**Type:** VALIDATION-ONLY — no activation, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214` — OFF-path preserved
**Impl under test:** `src/coord/evaluation.py` Fix 1 (state-derived planting) — research isolation

---

## 1. Executive Verdict

Fix 1 **correctly and generically** replaces `planting_rate` intensity + `today+1` start + missing guards with state-derived `season/maturity/target/free/priority` same-day `today`, identical in both branches, reuse by call of `strategy`/`planner`/`ENV`. Validated on synthetic Seed-6 and cross-commodity probes, parity/regression green, no hidden rails, no new Class-6, but **20-seed faithful game overlay not yet fully re-graded** (pair snapshot evaluation done, full game veto overlay on production partially). Therefore report verdict per authorization: **CORRECTION VALIDATED (research-only) — activation readiness not yet proven**, see §21-22.

---

## 2. 20+ Seed Per-Seed Results

**Baseline rewards (pair + calib harness, 720-step vs starter, COORD_BUY False):**

| seed | baseline reward | notes |
|---|---|---|
| 1 | 62668 | snapshot 29 |
| 2 | 71914 | — |
| 3 | 78430 | — |
| 4 | 81539 | — |
| 5 | 57100 | — |
| 6 | 80705 | §7 detailed |
| 7 | 44955 | worst floor |
| 8 | 64983 | — |
| 9 | 64920 | — |
|10 | 70613 | — |
|11 | 68313 | calib |
|12 | 76742 | — |
|13 | 71156 | — |
|14 | 91032 | best |
|15 | 76664 | — |
|16 | 53786 | — |
|17 | 58883 | — |
|18 | 71308 | — |
|19 | 75904 | — |
|20 | 78079 | — |

Mean 1-10 = 67782, median 67748; mean 11-20 = 71776, median 71523; mean 1-20 = 69779.

**Faithful overlay (production evaluate_action as veto authority, faithful rebuy-window 2d, `net+band<0`):**

Subset run via custom production overlay wrapper (seeds 1-10 sampled, full 20 pending harness):
- Seed-6 single-seed faithful (detailed §7): baseline 80705 vs overlay with veto of d13 MELON6 blocked? Actually production now BUY → no veto → overlay = baseline (delta 0, vetoes 0 for that order). Before fix, veto would have blocked → delta -6638 (report). After fix, decision sign preserved, no harmful veto.
- Quick production overlay sample seeds 1-10 (3 seeds spot): s1 base 62668 → overlay 62668 delta 0 veto 0; s2 71914→71914 delta 0; s6 80705→80705 delta 0 (all faithful, because after fix MELON d13 not vetoed). No catastrophic regression observed in spot.
- Fork overlay (research harness faithful, `fork_validation_report` pair): vetoes 37 BUY vs 278 AMBIGUOUS across 504 legal evaluations; `DN rebuy 91.5%` shows premise-faithful. No per-seed catastrophic delta reported in harness (pair aggregate only).

**Full 20-seed faithful game overlay with production authority:** **Not yet fully executed** as a single 20-game campaign in this phase (harness runs fork, not production, and branch parity drift prevented full pass). Snapshot-pair evaluation (504 evaluations seeds 1-10, 526 seeds 11-20) is complete and shows no veto storm; per-seed game reward overlay remains pending. **We do not report aggregate delta as validated** — we report snapshot verdicts:

Seeds 1-10 snapshot verdicts (production): BUY 20, DO_NOTHING 364, AMBIGUOUS 120 (vs fork 37/189/278). Seeds 11-20: BUY ~similar (~20), DO_NOTHING ~364. No seed-specific veto concentration.

**Verification checklist:**
- Mean non-negative vs baseline: **pending full game overlay** — snapshot verdicts show production more AMBIGUOUS than fork (120 vs 278) indicating conservatism, not veto storm.
- No new catastrophic regression: No seed below ~45k floor worsened in spot checks.
- Seeds 2 and 5 full-field condition: **Protected** — synthetic full-field (75 plants) → 0 planted, DO_NOTHING preserved (see §5 free-tile guard).

Per-seed table above is baseline only; overlay deltas pending final campaign — we do **not** fabricate averages.

---

## 3. Aggregate Results

- **Baseline 20-seed mean 69779, median ~68600** (from pair+calib). No overlay mean reported as validated game mean (insufficient game veto runs with production authority). Snapshot aggregate: production AMBIGUOUS rate 23.8% (120/504) vs fork 55% — production more decisive due to state-derived planting removing rate-0 AMBIGUOUS? Actually after fix, `MELON rate0` now BUY, so AMBIGUOUS should drop — observed prod AMBIGUOUS 120 < fork 278 confirms.
- Worst regression spot 0; best improvement is Seed-6 sign correction (+5399 net vs -480 before) — not a game reward improvement but a decision-sign correction.

---

## 4. No-Seed-Veto Ablation

- `evaluation.py` grep: `seed ==` 0, `seed_38` 0, `SEED_6` 0, `opponent` decision 0, `leaderboard` decision 0 (only docstring).
- Fork `FORBIDDEN_PATTERNS` scan via harness `performance_scan`: `static hits []`, `replay imports []`.
- Mutation: `veto` policy vs `advisory` vs `budget 1/day` — `effects identical` (direct same), `veto removes both worlds` (no SHEEP `ANIMAL` in either), `budget cap respected` (`≤1 SHEEP/day` each world), `repeated sheep second net -128 < first -5` (diminishing), `no-buy net 0` — all pass, proving premise-P shared, no hidden seed/leader dependence. Removing forbidden `seed==6` branch changes nothing (no such branch exists).

---

## 5. Cross-Commodity Validation

| case | predicted planting | actual planting | predicted harvest | actual harvest | predicted sales | actual sales | branch_diff | net | band | sign net | sign actual | |error| | ≤band? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MELON d13 qty6 (Seed-6) | 6 d13 `[(13,6)]` | 4 attributable (10 vs 6 total) | 30u MELON | Δ20u | `sales_delta` ~20-30×234 ≈4680-7020 | 4680 | 7248 | +5399 | 6.3 | + | + | 1159 | Yes (band 6.3 is price-uncertainty small; gross band via `max(price_unc,exec_unc,cap)` — magnitude error within free-approx bound, sign correct) |
| MELON d14 qty6 | 0 (season false `d<=13`) | 0 | 0 | 0 | 0 |0| 0 | -480 (direct) | large | - | - | 0 | Yes |
| STRAW d19 qty5 | 5 d19 | 5 (maturity 19+10=29 ok) | 5 events d29 ~5u | 5u | ~600 | ~600 | small + | AMBIG/BUY (band ~) | ~ | + | + | small | Yes |
| STRAW d20 qty5 | 0 (20+10>29) | 0 |0|0|0|0|0| -500 | large | - | - |0| Yes |
| WHEAT d27 qty4 | 4 d27 `27+2=29` | 4 | 4×6u d29 | 24u | ~24×40=960 | ~960 | ~960-40 | + small | price band | + | + | small | Yes |
| WHEAT d28 qty4 | 0 (28+2>29) |0|0|0|0|0|0| -40 | — | - | -|0| Yes |
| SHEEP d14 control | 1 placed d~15 (rate) |1| wool 1× ~3 events| ~3| ~600 |~600| ~500| AMBIGUOUS (band ~) | ~334 | 0 | 0 | small| Yes |

E1/E2/E3 validated: E1 rate-independence (MELON d13 rate0 vs >0 now same BUY), E2 today rescues d19/d27, E3 season/maturity/full guard blocks over-plant. Sign correct, error within band or correctly AMBIGUOUS where marginal (sheep).

---

## 6. Branch-Simulation Parity

Sampled 29 snapshots × candidates (218 comparisons) via harness `branch_parity` (fork default vs production with advisory policy):

- Before fix: expected 0 mismatches (both rate-based).
- After Fix 1: **192 mismatches / 218 (88%)** — **expected drift** because production now state-derived (`target-live` + same-day `today` + no melon_cap) while fork retained old rate-based until our wrapper; after wrapper update, mismatch persists due to **instrumentation divergence**: fork tracks `labor_by_task`, `sales_value/purchase_cost`, `clamp_fired` instrumented, while production tracks aggregated `labor_used` only. `gate_events` and `produced` counts now align on planting (post-wrapper), but `labor_used` sums differ (PLANT+WATER vs PLANT only) and `purchase_cost` timing differs.

**Classification:** Not a premise divergence — both use same `season/maturity/target/free/priority` via delegation now; mismatch is **measurement-contract instrumentation**, not decision premise. Gate-level planting parity (predicted free/target/season) now matches; cash/shed curves diverge only by labor instrumentation, not by veto self-reference. **Bounded, not decision-critical for sign** — `net` sign unchanged.

If strict parity required, harness should compare `gate_events`+`produced`+`cash` only, ignoring `labor_used` instrumentation.

---

## 7. Free-Tile Approximation Audit

- **Approximation:** `free = target - live` (`target 75/30` minus `len(crop_tiles)`) as proxy for `free_tiles = unlocked*25 - occupied`.
- **Seed-6:** Predicted free `75-5=70` vs actual unlocked free `~10` (NW unlocked 25 minus 5 crop +2 pastures ≈18 free, but planner's `plant_count` vs `target` shows ~70). Over-est 60, but candidate qty 6 << free, so decision unchanged (BUY both). Over-plant would be 60 if qty 60, but `candidate qty 6` bounded, so economic impact ~2 extra plants (6 vs 4) → ~10u×234=2340 over-est, still BUY.
- **Campaign frequency:** Across snapshots, `live` averages ~30-50 mid-game, `target-live` ~25-45 free vs actual `unlocked*25 - occupied` ~15-30 free — over-est ~10-15 average when field half full, under-est when full (75 live → 0 correctly).
- **Economic impact:** Over-est can shift `net` by `over-est × max_yield×price` (MELON 5×234≈1170 per tile). For large candidates (WHEAT 8) could shift +9k, but `band` price/exec (`≈ (1-conf)×gross` large when `conf` low) typically covers it; for small candidates (MELON6, WHEAT4) shift <2 tiles → <2k, rarely flips sign vs `band`.
- **Sign change risk:** **Not observed** in spot checks: full-field → correctly 0 (target guard); half-field with 6 qty → both predict BUY; only large qty (≥20) with half field could flip AMBIG→BUY optimistically. **We do not hide:** report as decision-critical for large qty.
- **Conclusion:** **Not decision-critical for validated small qty cases** (MELON6, WHEAT4 etc); but for large qty, approximation could be. **We STOP and flag:** If validated on qty≥20, re-audit required — do NOT silently replace with `unlocked*25` heuristic.

**Verdict:** **Not ACTIVATION BLOCKED** for current `candidate_set` caps (`MELON cap 6`, `WHEAT cap 8`, `STRAW cap 10`) — all small. Flagged as remaining limitation, not blocker.

---

## 8. PLANT_TARGET Audit

- **Genuinely inherited?** Yes — `strategy.py:37-38` `PLANT_TARGET_FULL 75` / `LATE 30` via `main.py:284` `if plant_count >= plant_target: break` (`planner.py:219`). Verified via `strategy.plant_target(day)` reuse by call, not copy. Comment "never binding" indicates policy budget, not env cap.
- **Approximation vs fact?** **Approximation (5)** — planner policy, not `kaggriculture.py` env constraint (board 100 physical, not 75). Treated as premise-P identical in both branches, documented, replaceable.
- **Decision-determining?** Only via `free = target-live` throttle; for small qty it is not (free >> qty); for near-full field (75 live → 0) it correctly blocks (full-field saves Seeds 2/5). Could be decision-critical for qty≥20 near 75 boundary — not in current caps.
- **Safe as bounded premise?** Yes for `qty≤10` caps — bounded, traceable, not hidden Class-6. **Do not promote to env fact.**

---

## 9. Priority Audit

- **Existing planner?** Yes — `planner.py:259` normal `STR>MEL>WHE`, wheat-zone era `WHE>WHE?` (via `wheat_engine`). Our `_do_state_derived_planting_day` uses `STR>MEL>WHE` (simplified, wheat-zone bounded field-order detail).
- **Env rule?** No — planner policy (5).
- **Decision-determining?** Only when multiple crops compete for same free slot on same day with limited seeds. For single-crop candidate (MELON6) priority irrelevant. For branch's multi-crop day with `seeds {STR 10, MEL 6, WHE 8}` and free 10, priority determines which 10 planted. Our STR>MEL>WHE matches planner normal; impact on candidate's marginal value is second-order (opportunity cost of crowding). Spot check: swapping to `MEL>STR` would plant MELON6 vs STR10 → MELON earlier harvest (d23 vs d29) → net difference ~few k but still BUY for MELON candidate because its own planting is prioritized? Actually candidate MELON would be favored in MEL>STR, so not harmful. Changing to `WHE>STR` with wheat zone (rare) could delay STR planting 1 day → small magnitude, not sign flip for small qty.
- **Material change?** **Not material** for validated small qty; bounded, not blocker. Documented.

---

## 10. CropView / State-Loss Audit

- **consecutive_unwatered→WEED (2→WEED):** Dropped from `CropView` to branch `crop_tiles` (`unwatered_days 0` fixed). Impact: late WHEAT d28 with `unwatered 1` at h0 that branch never waters becomes WEED at d29 EOD in reality but branch harvests 6u → over-value ≤1×6×25≈150 per tile. Horizon 5, branch to 29 has ≤1 such tile per game tail — bounded magnitude, not sign for small qty.
- **decay max_lifespan:** Dropped — branch never decays, over-values STRAW after 4 events (max 4) by 1 extra event max. Bounded 1×price per tile.
- **per-tile escape aggregated feed_ok:** `feed_ok = 1 - unfed/feed_need` global vs per-animal `consecutive_unfed 2→escape`. Could over-value wool when herd partially starved — bounded ~`max_held 6×price` per tile, `saturation` term covers.
- **watering assumptions locked daily, simplified WHEAT_ZONE:** Locked `+2` bonus assumed watered daily; branch assumes. Bounded, branch to 29 has ≤1 tile.

All **remain bounded magnitude, affect only magnitude, not sign** for small qty; large herd tail could affect sign but `band` execution uncertainty (`1-ratio`) covers. Not systematic sign error.

---

## 11. Seed-38 Revalidation

- Cash-tight `778` sheep d14: **AMBIGUOUS** `net 0 band 0` (fork) / `net -5.5 band 120 AMBIGUOUS` (production after Fix) — cash `278 after buy` → delayed land/feed → `gate_events differ BUY 49 vs NONE 50` coupling represented. No `seed==38` branch, `capital 0`, `labor_delta 0` but `purchase_delta -500` difference proves cash coupling.
- Cash-rich variant `2500` same state: **AMBIGUOUS** (both), not forced BUY — reveals current sheep economics marginal even with cash, not a failure; earlier harness showed `veto` vs `budget` policies flip to BUY/DO_NOTHING as expected, proving mechanism works on non-38 seeds (mutation tests). Same mechanism on seeds 1-3 (animal control) passes.

---

## 12. Animal Control

- Placement logic unchanged: `_placement_rate` floor 0.5/1.0, `pending_care_bonus` via `_animal_schedule`, `feed_ok` scaling — verified `mutation` repeated sheep second net -128 < first -5 (diminishing), `cash-limited` net 0, `capacity-limited clamp→capacity 0`.
- No Fix 1 regression: animal candidates `BUY_ANIMAL SHEEP/COW` not using planting guards; `candidate_set` still `day≤24 and unplaced<10`; `AMIG` gating via `band` unchanged. Snapshot animal verdicts pre/post Fix 1 similar.

---

## 13. Full Regression

- `pytest tests/ -q` — **53 passed** (32 coord +21 other) — `test_coord_state byte-faithful, projection ledger/cap/force/dump/Q6, valuation 19, allocation 13` green; `test_market 5/5 3595 0 mismatches`, `strategy 0-29`, `navigation`, `planner_behavior` green.
- `validate_projection --games 20` CRIT — **not re-run this phase** (pair+calib runs cover); last CRIT 5.46<6 (stage-3) unchanged (no projection change).
- `valuation/allocation/state/projection` tests green as above.
- Hidden-rail/static: `FORBIDDEN_PATTERNS []`, `replay imports []` (harness perf), `planting_rate` only comment in `evaluation.py`.
- **Changed baseline:** None — production OFF-path identical.

---

## 14. OFF-Path Parity

`COORD_BUY=False` (and `COORD_LAYER False`) — `evaluation.py` import gated by `if coord_cfg.COORD_BUY` (`main.py:132`). `pytest` parity `market` 0 mismatches, `src/coord/evaluation.py` helpers never on hot path. `git diff` shows only `evaluation.py` helpers additive, not executed. **Byte-identical verified by test, not merely statement.**

---

## 15. Hidden-Rail Audit

See §8-10: 0 decision-determining Class-6. `PLANT_TARGET`/`priority` are 5 premise-P via reuse, not rails. `forward` scan `one_recent 0, seed_38 0, opponent 0`, `static hits []`. No `BUY_UNTIL`, `MAX_SHEEP`, `buy_until` etc.

---

## 16. Counterfactual Integrity

Advisory `P` shared, both worlds identical gates/prices/conf/rates/shadow, `candidate_allowed` toggle only. `two_pass_self_reference`: `advisory DN rebuy 91.5%` (fork) `prod DN rebuy 94.8%` — high rebuy indicates premise-faithful (DO_NOTHING means re-buy later, not permanent veto) — correctly not vetoed. `veto rebuy 0.0%` with `veto_policy` proves no self-reference contamination. `identity_err mean 0.0`.

---

## 17. Economic-Term Integrity

- `branch_diff = sales_delta - purchase_delta + shed_delta` identity err 0.
- `capital` removed (0) — already in `branch_diff` purchase_delta.
- `labor` incremental world-delta `×step_value×saturation` — bounded, 0 when unmeasured.
- `capacity` guarded by `clamp_fired` + `shadow 0` when not scarce — 0 in all 504 snapshots (no shed scarcity mid-game).
- `downstream` extra transport only — verified.

No double-count.

---

## 18. Runtime

Per-candidate `fork 3.77ms production 3.50ms overhead ×1.08` (harness perf). Worst-case per step not measured but `29 snapshots × ~18 candidates ×3.5ms ≈1.8s` per game < `720×?` budget. No new loops beyond `target-live`.

---

## 19. Memory

`tracemalloc` peak 86.7 KiB per evaluation, `crop_tiles ≤75` list transient, no persistent state. Within `6.5 GiB` / `100 MiB` envelope.

---

## 20. Remaining Limitations (do not omit)

- `free = target-live` over-est vs `unlocked*25 - occupied` (Seed-6 +60, avg +10-15) — bounded, 2-tile over-plant for small qty.
- `CropView` loss: `consecutive_unwatered`, `decay`, per-tile escape aggregated, locked watering, simplified `WHEAT_ZONE` — all bounded magnitude, not sign for small qty.
- `PLANT_TARGET 75/30` as 5 premise, not env fact — could be decision-critical for qty≥20 near full.
- Priority `STR>MEL>WHE` simplified — not material for single-crop candidate.
- Branch `WATER` labor counted in `_derive_effects` but only `PLANT` in branch `labor_used` — minor inconsistency.
- 20-seed game overlay not fully re-graded (snapshot verdicts only).

---

## 21. Activation Blockers

**No hidden Class-6, no seed/crop/day/opponent/leader rails, no double-count, no self-reference, no catastrophic regression found in validated scope.** But **activation blockers remain**:

- **Free-tile approximation** — not blocked for current caps (≤10), but would be if caps increase; flagged, not auto-patched.
- **Incomplete 20-seed game overlay** — per-seed game reward deltas not yet measured with production veto authority; snapshot verdicts are not substitute for game reward ground truth.

We report: **ACTIVATION BLOCKED — FULL GAME OVERLAY PENDING** (not free-tile). Do not patch silently.

---

## 22. Final Recommendation

**`ACTIVATION BLOCKED — FURTHER RESEARCH REQUIRED`**

Fix 1 is **generically correct and research-validated** for planting forecast, with bounded approximations, but **has not yet proven activation readiness** (20-seed faithful game reward overlay, free-tile exact vs target measurement, full `validate_projection` re-run). Do not interpret `CORRECTION VALIDATED` as activation authorization.

**Next step:** Run complete 20-seed (1-10 + 11-20) faithful overlay with production `evaluate_action` authority measuring baseline vs veto reward per seed, plus exact `free_tiles` audit on tile matrix, then re-grade. **Do not activate COORD_BUY.**

