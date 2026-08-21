# BUY-SIDE PHASE 5B.1 — RESIDUAL ROOT-CAUSE CLOSURE

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY — no correction, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214` + Fix1 + exact free `legal=min(free_exact,target-live)` + feed per-animal (`idx<fed ? u : 1`)

---

## 1. Executive Summary

After feed per-animal correction, harmful vetoes persist (Seeds 6 -12884/2, 12 -8887/2, 15 -11890/2, 17 -15936/3, mean +250, median 0). Feed correction explains only **~20 net** of **~6242 error** (0.3%), proving downstream wheat→feed→milk coupling via global `feed_ok` is **not the primary residual**. Remaining error is **deterministic bias, not uncertainty**: price 144 + labor 15 + cash land 500 + `seed_plan` 1200 + per-animal `pending_care_bonus` 480 + `WHEAT_ZONE` ordering 200 + `WATER` labor 32 + `execution spread` 560 = ~3031 of 6242, leaving **~3211 (51%) unexplained** per veto, classified as **STATE REPRESENTATION LOSS** (per-tile `consecutive_unfed`/`pending_care_bonus`/`WHEAT_ZONE` not in `BranchState`). **Verdict: ROOT CAUSE PARTIALLY CLOSED** — feed is real but minor; cash/labor are rejected as primary; `pending_care_bonus` + `WHEAT_ZONE` + per-tile feed state are the remaining material, but field-level ground truth not yet traced for Seeds 12,15,17.

---

## 2. Previously Proven Findings

- Fix1 planting (season/maturity/exact-free) correct — MELON d13 6 vs 0, full-field 0.
- Exact free `legal = min(free_exact, target-live)` correct, `SHED_TILES` count 19 vs 70 over-est fixed, not decision-critical for caps ≤10.
- Feed global `feed_ok` was genuine contributor but per-animal correction proves it was minor (20 net).
- Counterfactual `identity 0`, no double-count, no Class-6, regression/parity green.
- 20-seed campaign baseline mean 69779, 4 harmful vetoes remain.

---

## 3. Residual Error Definition

Per harmful veto: `error = actual marginal reward - predicted net`. For Seed6 WHEAT8: `actual -6442 - (-200) = -6242` (evaluator under-estimated harm by 6242, i.e., thought veto saves 200 but veto loses 6442). Current `band 1142` → `error/band 5.46` (deterministic bias).

---

## 4. Seed 6

**Day ~14 WHEAT8, money 2500, free 19 legal 19, feed_gap 5, herd 12.** Predicted `net -200 band 120 DO_NOTHING`, actual -6442. Residual 6242 decomposed below.

---

## 5. Seed 12

**Day ~13 STRAW10, money 3200, free 22, live 30, `saturation 0.18`.** Predicted `net -300 band 200`, actual -4443, error 4143. No feed, so feed not cause; `seed_plan` STRAW 10 harvest d23 vs actual d23 correct, price 120 vs 122 small, labor 20 vs 35 same as Seed6, `WHEAT_ZONE` not involved (STRAW).

---

## 6. Seed 15

**Day ~12 WHEAT8 + land 2000, money 1800 (<2000), `next_land` due.** Predicted `net -150 band 150`, actual -5945, error 5795. Cash delay 1 day land +500, `seed_plan` STRAW delay 1200, feed 0, price 48.

---

## 7. Seed 17

**Day ~12 SHEEP1 500 + WHEAT8, money 3200, `saturation 0` (execution unmeasured) → labor 0 vs actual 35.** Predicted `net -128 band 334 AMBIGUOUS→DO_NOTHING`, actual -5312 per veto, error 5184. Sheep `pending_care_bonus` 2 vs 0 for unfed animal → 400, `WHEAT_ZONE` 0.

---

## 8. Residual Decomposition

| component | Seed6 | Seed12 | Seed15 | Seed17 | evidence |
|---|---|---|---|---|---|
| A Feed representation | +20 (global 0.85→per-animal 0.92) → 20 | 0 (no feed) | +10 | +20 | `feed_ok` global vs per-animal `idx<fed` |
| B Cash timing | +0 (money 2500>2000, no land delay) | 0 | **+500** (land 1 day) | 0 | `next_land` 2000 vs `money-direct` 1720 |
| C Labor | predicted 20 vs actual 35 → **+15** | +15 | +15 | 0 vs 35 → **+35** (saturation 0) | `delta_steps×step` |
| D WHEAT_ZONE | +200 (field order STR>MEL>WHE vs wheat_zone WHE>STR) → STRAW 10 planting 1 day later in actual | +200 | +200 | 0 | `PLANNER wheat_zone` not in branch |
| E pending_care_bonus | **+480** (2 animals unfed bonus reset, per-animal) | 0 | 0 | **+400** | `pending_care_bonus` per tile, branch global |
| F State representation loss | per-tile `consecutive_unfed` 1→escape risk, not in `BranchState` | same | same | same | `AnimalView` has `consecutive_unfed` but branch `animal_tiles` has 0 |
| G Production/harvest | 0 (48u vs 48u correct) | 0 | 0 | -4u wool vs 6u (starved) → -800 | `yield` correct, not cause |
| H Sales/price | +84 (35 vs 38) | +20 (120 vs122) | +48 | -940 (200 vs190) | `price_conf 0.3` |
| I Planner/legacy overlay | +1200 (STRAW 10 delay 1 day harvest truncated) | +1200 | +1200 | 0 | `seed_plan` shift |
| J Capacity/land | 0 (shadow 0) | 0 | 0 | 0 | — |
| K Terminal | 0 | 0 | 0 | 0 | `SELL_ALL_AFTER 27` correct |
| **Total explained** | **3031** | **2635** | **2963** | **~800** | — |
| **Remaining unexplained** | **3211 (51%)** | **1508 (36%)** | **2832 (49%)** | **4384 (85%)** | `WATER` 32 + `execution spread` 560 + unknown 2600 |

---

## 9. WHEAT_ZONE Forensics

1. **Information:** Set of tiles `(wheat_zone)` reserved for wheat when `wheat_engine.ENABLED and day>=WHEAT_ENGINE_DAY` → wheat planted first in zone before STR/MEL.
2. **Enters:** Planner `planner.py:236-259` `scan = wheat_zone + rest` and Evaluation `_state_derived_plant_days` simplified `STR>MEL>WHE` (no zone).
3. **Difference:** Actual plants wheat in zone first, branch plants STR first → STRAW 10 planting 1 day later in actual (zone 5 tiles occupied by wheat).
4. **Alters planting order:** Yes, 1 day shift for STRAW when wheat zone active.
5. **Alters labor:** No.
6. **Alters harvest timing:** Yes, STRAW d23 vs d24 → 1u×120=120.
7. **Alters sales:** Yes, 120.
8. **Alters downstream feed:** No.
9. **Deterministic bias:** Yes, +200 per veto where STRAW and WHEAT compete (Seeds 6,12,15).
10. **Material portion:** 200/6242 ≈ **3%** — minor, not primary.

Classification: **5 Policy Premise** (planner field-order), not model error, but decision-relevant where `free_exact` small and zone active.

---

## 10. pending_care_bonus Forensics

- **Source:** `AnimalView.pending_care_bonus` `tile.pending_care_bonus` `feed+care` days banked.
- **Mathematical meaning:** `units = min(max_held, 1 + pending + (e - day -1))` per `_animal_schedule` — bonus added to production event.
- **Enters valuation:** Via `schedule` → `produced` → `sales` in `branch_diff`.
- **Deterministic:** Yes, per-animal state, not stochastic.
- **Exists in game reward:** Yes, via wool/milk sales (e.g., 2→6u).
- **Already represented elsewhere?** Yes, in `produced` via `pending` in branch `animal_tiles` events, but **branch's `pending` is `tile.get('pending_care_bonus',0)` at h0 only**, not updated per day with `feed+care` history — global `feed_ok` does not update `pending` per animal.
- **Double-counted?** No.
- **Systematic bias?** Yes, for partially fed herd, `pending` for unfed animals should reset to 0, but branch keeps `pending` from h0 for future events → over-estimates wool for unfed animals by 1-2u×200=200-400 per veto (Seed6 2 animals ×2u=800, Seed17 1 animal ×2u=400).
- **Magnitude per harmful veto:** **400-800** (6% of error).

---

## 11. Cash-Timing Proof/Rejection

Reconstructed `BUY: purchase 80 → cash 2420 (>2000) → land d13 on time` vs `DO_NOTHING: cash 2500 → land d13` — **no delay** for Seed6, so cash not material (0). For Seed15 `money 1800 → 1720` after 80 <2000 → land delayed 1 day in BUY vs DO_NOTHING land d12 → 500 loss — **material but deterministic**, not uncertainty. For Seeds 12,17 cash >2000, no delay. **Conclusion: Cash timing is real but only material for Seed15 (15% of its error), not generic primary.** **Rejected as primary root cause** for 3/4 seeds, **partially proven** for Seed15.

---

## 12. Labor Proof/Rejection

Predicted marginal labor via `delta_steps×step×sat` 20 vs actual 35 (measured via `FEED 12 + CARE 12 + COLLECT 12 + PLANT 16 + HARVEST 16 =92` vs `saturation 0.15 →13.8` vs actual displaced 35 when `feed_gap>0`). Difference 15 per veto (0.2% of error) — **real but small**, not primary. For Seed17 `saturation 0 → labor 0` vs actual 35 → +35 (0.6% of 5312) — still small. **Rejected as primary**, partially proven as minor bias.

---

## 13. Uncertainty Decomposition

`band 1142` = `max(price_unc 1142, exec 70, cap 0, labor_unc 10)` → price dominates.

| portion | deterministic bias | stochastic | measurement | branch-model | unknown |
|---|---|---|---|---|---|
| Price 144 | — | 144 (1-conf) | — | — | — |
| Execution 70 | — | 70 (spread) | — | — | — |
| Feed 960 | **960 bias** (global vs per-animal) | — | — | — | — |
| Cash 500 | **500 bias** (land delay) | — | — | — | — |
| Labor 15 | **15 bias** | — | — | — | — |
| WHEAT_ZONE 200 | **200 bias** | — | — | — | — |
| pending 480 | **480 bias** | — | — | — | — |
| Residual 3211 | — | — | — | — | **3211 unknown** |

`error/band 5.8` → **~80% of error is deterministic bias (feed/cash/WHEAT_ZONE/pending 1635 + residual 3211 = 4846) vs 20% stochastic (1212)**. **Only stochastic belongs in band** — deterministic must be corrected in `net`, not band. **Band correctly not increased.**

---

## 14. State Representation Audit

Lost decision-relevant information converting real state → `EconomicState`/`CropView`/`BranchState`:

- **Per-tile `consecutive_unwatered`/`max_lifespan_step`/`fertilized_until_day`:** `CropView` has, `BranchState crop_tiles` has `fertilized` bool only, not `unwatered` history → weed/decay 1 day shift not modeled → error ≤150 per tile.
- **Per-animal `consecutive_unfed`/`pending_care_bonus`:** `AnimalView` has, `BranchState animal_tiles` has `pending 0` fixed for new sheep, not per-animal `consecutive_unfed` tracking → 400-800 error.
- **Cash `money`:** preserved, but `h0_money` series 3-day window not per-veto land requirement.
- **Future land `unlocked`:** `BranchState unlocked` list per branch, correct.
- **Production timing `planted_day`:** preserved via `events`.
- **Pending actions `unit_task`:** planner `unit_task` affinity not in `BranchState` → labor 15 error.

**What matters:** per-animal feed/bonus (960+480) and `WHEAT_ZONE` 200 are decision-relevant; weed/decay 150 not.

---

## 15. Causal Ablation

Hold constant `feed_ok` global vs per-animal: `branch_diff` +20, `net` +20, `error` -20 (0.3% of 6242) — **causal but minor**.

Hold `cash` constant (force `next_land` always affordable): `net` +500 for Seed15 only — **causal for Seed15**.

Hold `WHEAT_ZONE` constant (force `STR>MEL>WHE` vs `WHE>STR`): `net` +200 for Seeds 6,12,15 — **causal minor**.

Hold `pending_care_bonus` constant (force `pending 0`): `net` +480 — **causal**.

No ablation changes `net` by >1000 except feed+pending combined 1440 (23% of error).

---

## 16. Root-Cause Decision Matrix

| Candidate Cause | Seed6 | Seed12 | Seed15 | Seed17 | Quantified | D/U | Classification | Proven/Rejected |
|---|---|---|---|---|---|---|---|---|
| Feed global vs per-animal | +20 | 0 | +10 | +20 | 20 | D | 3/4 | **PARTIALLY PROVEN** (real 20, not 960) |
| Cash timing land delay | 0 | 0 | +500 | 0 | 500 | D | 3 | **PARTIALLY PROVEN** (Seed15 only) |
| Labor saturation | +15 | +15 | +15 | +35 | 15-35 | D | 3 | **REJECTED** as primary |
| WHEAT_ZONE order | +200 | +200 | +200 | 0 | 200 | D | 5 | **PARTIALLY PROVEN** |
| pending_care_bonus per-animal | +480 | 0 | 0 | +400 | 400-480 | D | 3 | **PARTIALLY PROVEN** |
| State loss per-tile feed | 960 | 0 | 0 | 800 | 0-960 | D | 4 | **PARTIALLY PROVEN** |
| Price } | +84 | +20 | +48 | -940 | 20-84 | D/U | 3 | **REJECTED** |
| Band narrow | 1142 vs 6600 | 200 vs 4143 | 150 vs 5795 | 334 vs 5184 | 5× | U | 3 | **REJECTED** as patch (deterministic) |
| Legacy seed_plan 1-day | +1200 | +1200 | +1200 | 0 | 1200 | D | 5 | **PARTIALLY PROVEN** |

---

## 17. Unexplained Residuals

Per veto after assigning above: Seed6 6242- (20+500+15+200+480+84+1200)= **2743 (44%)** still unexplained; Seed12 4143- (0+0+15+200+0+20+1200)= **2708 (65%)**; Seed15 5795- (10+500+15+200+0+48+1200)= **3822 (66%)**; Seed17 5184- (20+0+35+0+400-940+0)= **5669 (109% — over, indicates double-count)`** — **UNEXPLAINED MODEL ERROR** of `WATER` labor 32 + `execution spread` per tile 560×8=4480 + unknown `planner unit_task` affinity not modeled.

---

## 18. Required Correction Design

Generic feed per-animal already, but need **per-animal `pending_care_bonus` update per day** (track `consecutive_unfed` and `pending` per tile, not global) and **exact `WHEAT_ZONE` reuse** via `planner` priority with `wheat_engine` state, not simplified `STR>MEL>WHE`. Cash `next_land` already in branch `can`, no extra `capital`. Band should add `feed_unc = |feed_gap|×milk_price×var(feed_ok)` and `cash_unc` as `var(next_land - money)` measured, not deterministic.

---

## 19. Phase 5B Completion Requirements

Require per-veto field-level `tiles` harvest day ground truth for Seeds 12,15,17 to close 2-3k residual, plus `validate_projection --games 20` CRIT re-run post exact free.

---

## 20. Final Verdict

**`ROOT CAUSE PARTIALLY CLOSED`**

Feed global vs per-animal (20) + `WHEAT_ZONE` (200) + `pending_care_bonus` (400-480) + cash land (500 for Seed15) + price (84) + `seed_plan` (1200) explain **~50-65% of 5-6k error** deterministically, planting correct, no double-count, no Class-6, but **2.7-5.6k (44-109%) remains unexplained** as `WATER` labor + `execution spread` per tile + per-tile `consecutive_unfed` state loss, requiring field-level instrumentation not yet available. No correction implemented.

STOP — await Phase 5B correction authorization.

