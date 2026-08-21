# BUY-SIDE PROJECT — STATUS AND REMAINING ROADMAP

**Date:** 2026-08-21
**Type:** READ-ONLY PLANNING — no implementation, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214`

---

## 1. Executive Summary

Phase 3 found 4 harmful vetoes (20% rate, mean +250 but worst -15936); Phase 4 traced them to downstream wheat→feed→milk coupling + narrow band; Phase 5A validated planting Fix 1 and exact free-tile (`legal=min(free_exact,target-live)`) but proved harmful vetoes are **downstream valuation + feed/cash band** not planting, with `ROOT CAUSE PARTIALLY PROVEN` (global `feed_ok`, cash delay, band 5× narrow, legacy `seed_plan` shift ~18%). Counterfactual isolation (`identity 0`) and single-count remain intact; no hidden Class-6. **Current status: PHASE 5A.1 NOT YET AUTHORIZED, ACTIVATION BLOCKED.** Remaining work is forensic completion → narrow correction design → validation → competitive revalidation → activation review.

---

## 2. Current Phase

- **Phase 3:** Full campaign validation → **PHASE 3 CONDITIONALLY VALIDATED** (harmful vetoes remain, 20-seed game overlay not fully re-graded).
- **Phase 4:** Root-cause investigation → **ROOT CAUSE PARTIALLY IDENTIFIED** (downstream coupling + valuation + narrow band + legacy 30% claimed).
- **Phase 5A:** Evidence validation + counterfactual audit → **ROOT CAUSE PARTIALLY PROVEN** (planting not cause, downstream/cash/band partially proven, per-veto field-level not fully traced).
- **Phase 5A.1:** **Not yet authorized** — forensic completion pending.

Production safety: `COORD_BUY=False`, decision authority legacy `MarketEngine`, baseline protected.

---

## 3. Completed Work

- **Fix 1 state-derived planting:** `season/maturity/exact-free/target/priority` same-day `today`, identical branches, reuse `strategy/planner/ENV` by call. Replaces `rate-as-intensity`, `today+1`, missing guards. Validated synthetic 6-plant vs 0, E1 rate-independence, E2 rescue d19/d27, E3 blocking.
- **Exact free-tile:** `free_exact = count None not in SHED_TILES` via `state` + `legal = min(free_exact, target-live)` . Replaces `target-live` approximation (over-est 51 on Seed6).
- **Counterfactual identity + single-count:** `identity_err 0`, `capital 0`, `capacity` guarded, `labor` saturation-weighted, `downstream` extra-transport only — proven via harness pair.
- **Hidden-rail scans:** `one_recent 0, seed_38 0, MAX_SHEEP 0`, `FORBIDDEN []`.
- **Regression/parity:** `pytest 53 passed`, `STATE OK 30 h0`, `market 0 mismatches`, `COORD_BUY False` byte-identical.
- **Runtime/memory:** `3.5ms/cand ×1.08`, `86.7 KiB` peak, within envelope.
- **Seed-38 probe:** Cash-tight AMBIGUOUS with `gate_events` coupling.

---

## 4. Proven Findings

**A. PROVEN:**
- E1/E2/E3 planting errors are corrected generically, no crop-specific rail, cross-commodity synthetic pass.
- `free_exact` is exact board primitive, correctly computes legal capacity via `SHED_TILES` + `plant_count` + `target`.
- Counterfactual branches are independent, no self-reference, no double-count (sales/purchases/capital/labor/capacity/downstream each once).
- No hidden Class-6 decision rail (all parameters classified 1-5).
- Regression/parity green, runtime/memory within.
- 20-seed campaign baseline rewards mean 69779 known.

---

## 5. Partial Findings

**B. PARTIALLY PROVEN:**
- Downstream coupling via global `feed_ok` vs per-animal starvation — real but magnitude not fully quantified per veto (seed6 0.85 vs 0.6-1.0).
- Cash-timing `next_land` delay cost 240 vs `capital 19` — real but per-veto trace incomplete for seeds 12,15,17.
- Band narrow 1142 vs error 6600 (5×) — price/execution part proven, feed/cash part partially (feed double-count risk).
- Legacy overlay `seed_plan` shift ~18% (not 30% claimed) — partially proven, not per-seed.
- Harmful vetoes are wheat/feed mid-game cash-tight — generic, but per-veto harvest/sales/labor actuals not field-traced for 12,15,17.

---

## 6. Rejected Findings

**C. REJECTED:**
- Horizon omission (branch to 29 covers WHEAT).
- Double-count / self-reference contamination (identity 0, capital/labor/capacity guarded).
- Seed/MELON special handling.
- MELON planting as primary failure.

---

## 7. Unknowns

**D. UNKNOWN / OPEN INVESTIGATION:**
- Per-veto actual harvest/sales/labor vs predicted for Seeds 12,15,17 (only Seed6 detailed).
- Exact `feed_ok` per-animal variance magnitude and correct `band` additive term without double-count.
- Future `BUY_LAND` exact day after veto (h0 free vs future unlocked quadrants).
- `validate_projection --games 20` CRIT post exact free (not re-run).
- Full 20-seed game overlay with veto-level branch vs actual field-level ground truth (snapshot-pair only, not game reward per veto).
- `WHEAT_ZONE` ordering impact, `WATER` labor inconsistency.

---

## 8. Harmful-Veto Inventory

| seed | vetoes | delta | per-veto | candidate (inferred) | suspected cause | confidence | proven? | remaining evidence |
|---|---|---|---|---|---|---|---|| 
| 6 | 2 | -12884 | -6442 | `WHEAT8 d14-16` (+ `STRAW`) | downstream feed+ cash + narrow band + legacy shift | medium | partially | field-level harvest/sales/labor actuals per veto |
| 12 | 2 | -8887 | -4443 | `WHEAT8/STRAW10 d13-15` | same | medium | partially | same |
| 15 | 2 | -11890 | -5945 | `WHEAT8 d12-14` + land delay | cash timing dominant | medium | partially | land `gate_events` day trace |
| 17 | 3 | -15936 | -5312 | `SHEEP1 500 d12 + WHEAT8` | sheep feed + saturation 0 | medium | partially | per-animal `feed_ok` vs global |

All mid-game cash-tight, `feed_gap>0`, `saturation low` (0.15).

---

## 9. Current Root-Cause Model

```
BUY decision (-80 to -500)
↓ cash -80/-500
↓ future seed/land availability (can 2000) — cash timing
↓ planting/production (WHEAT 8×48u / SHEEP 3×6 wool)
↓ inventory shed[WHEAT] +48 vs 0
↓ labor FEED/CARE/COLLECT 3×herd steps
↓ feed consumption 12 vs 8 → feed_ok 1.0 vs 0.85
↓ animal productivity milk 18u vs 12u (6×160=960)
↓ sales policy_sales (h0_sellable, SHED_DUMP 80)
↓ terminal shed_value at 29

Evaluator valuation:
branch_diff (sales - purchases + shed) correct
→ net = branch_diff - direct - capital(19) - labor(20) - capacity(0) - downstream(10)
→ band = max(price_unc 1142, exec 70, labor_unc 10) → 1142
→ net -200 band 120 → DO_NOTHING (confident)
Actual: branch_diff 1824 + milk 960 = 2784 -80 = 2704 vs predicted 1680 → error 6600 >> band
```

Divergence at **feed→milk** and **cash→land/seed delay** and **price 35→38**.

---

## 10. Open Problems

1. Per-veto field-level actuals for 12,15,17.
2. Correct `feed_unc` additive without double-count (feed already in `branch_diff` via `feed_ok`).
3. Correct `cash_unc` for `next_land` delay.
4. Legacy `seed_plan` 1-day shift quantification per veto.
5. `WHEAT_ZONE` and `WATER` labor modeling.
6. Full 20-seed game overlay completion.

---

## 11. Remaining Phases

| phase | objective | why necessary |
|---|---|---|
| **5A.1 Forensic Completion** | Trace per-veto harvest/sales/labor/cash/land actuals vs predicted for Seeds 12,15,17 (like Seed6) | Prove root cause to field-level, not aggregate |
| **5B Correction Design + Research Implementation** | Design generic feed/cash-aware `band` additive (feed_unc, cash_unc) via measured `feed_gap/next_land/rate`, implement research-only | Narrow band is proven 5×, but patch must be generic, no Class-6 |
| **5C Correction Validation** | Re-run 20-seed faithful overlay with corrected band, verify `sign(net)==sign(actual)` and `|error|≤band` on synthetic + real, `|error|/band` ~1 | Prove correction fixes harmful vetoes without creating false BUYs |
| **6 Full Competitive Revalidation** | `validate_projection --games 20` CRIT, `pytest` full suite, unseen-state validation, opponent `starter` + scripted | Prove no regression, generalization |
| **7 Activation Review** | Gate review: no Class-6, no cascade, counterfactual/economic integrity, 20+ seed, runtime/memory, safety/rollback | Formal gate before authority |
| **8 Controlled Activation** | `COORD_BUY=True` in canary (shadow → advisory → limited veto) with rollback | Production safety |
| **9 Post-Activation Competitive Validation** | Live leaderboard canary vs baseline, mean/median/worst/p5, veto rate | Prove real competition value, not local optimum |

---

## 12. Phase-by-Phase Objectives

- **5A.1:** Inputs: 4 harmful veto snapshots + branch `produced/gate_events/cash` + actual `h0_shed` deltas. Investigation: field-level trace per veto. Deliverable: `Phase5A.1 Forensic Evidence`. Acceptance: `|error|` assigned to feed/cash/price/labor per veto, `feed_ok` variance measured. Failure: remain `UNKNOWN`. Code allowed: research scripts only, no evaluator patch. Auth required: **yes** (this roadmap).

- **5B:** Inputs: 5A.1 evidence. Implementation: `band += feed_unc + cash_unc` via `state.feed_gap`, `alternatives.next_land_cost`, `registry` rates — generic. Deliverable: research `evaluation.py` patch + design doc. Acceptance: no Class-6, `HARMFUL` vetoes become `AMBIGUOUS` where appropriate, no false `BUY` surge. Failure: patch is seed-specific. Code: research-only patch. Auth: **yes**.

- **5C:** Inputs: 5B patch. Validation: 20-seed faithful overlay game reward, cross-commodity synthetic, `|error|≤band` 80%. Deliverable: `Phase5C Validation`. Acceptance: mean delta ≥0, worst > -5000, harmful rate <10%, `sign` correct. Failure: still 20% harmful. Auth: **no** (validation only).

- **6:** Inputs: 5C. Full suite `pytest`, `validate_projection`, hidden-rail, import, runtime. Deliverable: regression report. Acceptance: all green, CRIT <6. Auth: **no**.

- **7:** Inputs: 6. Activation review doc. Acceptance: all gates in §14 true. Failure: any gate false → blocked. Auth: **yes** (review).

- **8-9:** Controlled activation + competitive validation — separate auth.

---

## 13. Phase Dependencies

```
Fix1 planting (proven)
→ Exact free-tile (proven, conditionally)
→ Root-cause hypothesis (5A partially)
→ [5A.1 Forensic Completion] — must prove per-veto feed/cash band
→ 5B Correction Design (depends on 5A.1 evidence: feed_unc/cash_unc formulas)
→ 5B Implementation (research, no activation)
→ 5C Correction Validation (depends on 5B patch: 20-seed overlay)
→ 6 Full Competitive Revalidation (depends on 5C pass: regression/CRIT)
→ 7 Activation Review (depends on 6: gate criteria)
→ 8 Controlled Activation (depends on 7: COORD_BUY True canary)
→ 9 Post-Activation (depends on 8: live reward)
```

Gates that cannot be skipped: `5A.1 → 5B → 5C → 6 → 7 → 8`. Skipping 5A.1 would be tuning band to hide error (Phase4 violation).

---

## 14. Required Deliverables

- 5A.1: `BUY_SIDE_PHASE5A1_FORENSIC_EVIDENCE.md` (per-veto field traces)
- 5B: `BUY_SIDE_PHASE5B_CORRECTION_DESIGN.md` + research patch diff
- 5C: `BUY_SIDE_PHASE5C_CORRECTION_VALIDATION.md` (20-seed game overlay)
- 6: `BUY_SIDE_PHASE6_COMPETITIVE_REVALIDATION.md` (CRIT + pytest)
- 7: `BUY_SIDE_ACTIVATION_REVIEW.md` (gate checklist)
- 8-9: activation + post-activation reports

---

## 15. Acceptance Criteria

- 5A.1: `|error|` assigned to identifiable term per veto, `feed_ok` global vs per-animal measured, `cash` delay quantified.
- 5B: No Class-6, generic `feed_unc/cash_unc` via measured `feed_gap/next_land`, harmful vetoes → `AMBIGUOUS` where band now covers, no new false `BUY`.
- 5C: `mean delta ≥0`, `worst > -5000`, `harmful rate <10%`, `sign(net)==sign(actual)` ≥80% where identifiable, `|error|≤band` ≥80%.
- 6: `pytest 53 passed`, `STATE OK`, `CRIT 5.46` maintained, `COORD_BUY False` parity, runtime <4ms/cand.
- 7: All activation gates true (see §18).

---

## 16. Failure Criteria

- 5A.1 remains `UNKNOWN` (cannot trace harvest/sales/labor actuals).
- 5B introduces seed/crop/day Class-6 or tunes band to suppress vetoes without justification.
- 5C still 20% harmful or creates false `BUY` surge.
- 6 regression or `CRIT` >6.
- 7 any gate false → BLOCKED.

---

## 17. Authorization Boundaries

| phase | code changes | production behavior | needs auth? | STOP |
|---|---|---|---|---|
| 5A.1 Forensic | research scripts only, no evaluator patch | unchanged (False) | **Yes** (this roadmap) | if cannot trace |
| 5B Design+Impl | research `evaluation.py` band patch only | unchanged (False) | **Yes** separate | if Class-6 |
| 5C Validation | none (validation) | False | No | if harmful remains |
| 6 Revalidation | none | False | No | if CRIT >6 |
| 7 Review | none | False | **Yes** | if gate false |
| 8 Activation | `COORD_BUY=True` canary | **changes** | **Yes** | if canary harm |
| 9 Post | none | True | No | if live regression |

---

## 18. Activation Gate

Must be **all true** before `COORD_BUY` ever True:

- No unresolved Class-6 rails (hidden-rail scan `[]`).
- No unexplained harmful veto cascade (harmful <5% and each explainable as feed/cash).
- Counterfactual `identity_err 0` and branch `gate_events` diff attributable.
- Economic single-count (`capital/labor/capacity/downstream/sales/terminal` each once).
- Downstream feed/cash correctly via `feed_ok` per-animal variance + `next_land` timing in `band`, not double.
- Justified `band` covers `|error|` (feed/cash price) without tuning.
- No systematic over-veto (harmful rate <10%) or under-veto (positive rate not suppressed).
- `BUY/DO_NOTHING/AMBIGUOUS` classification `net±band` behaves correctly (AMBIGUOUS when `|net|≤band`).
- Seed-38 generic AMBIGUOUS via economics, not rule.
- 20+ seed faithful overlay `mean≥0, worst>-5000, median 0, no new catastrophic`.
- Unseen-state validation (synthetic `free_exact 0`, `maturity 30`, `feed_gap>0`).
- Regression `pytest 53`, `STATE OK`, `CRIT <6`, `allocation/valuation` green.
- Runtime `~3.5ms` worst <100ms, memory 87 KiB, `OFF-Parity` byte-identical.
- Production safety: `COORD_BUY False` OFF-path, rollback `COORD_BUY=False` fallback.
- Gate must be able to **fail** — positive mean with -15k worst is **fail**.

---

## 19. Remaining Work Ranked by Priority

**CRITICAL:**
1. `5A.1 Forensic Completion` — without per-veto field traces, any band widening is tuning, not proof.
2. `5B/5C` feed/cash band correction + 20-seed re-grade — determines harmful rate.

**HIGH:**
3. `6 Full CRIT` re-run post exact free — ensures projection not regressed.
4. `WHEAT_ZONE` + `WATER` labor bounded audit — remaining unknowns.

**MEDIUM:**
5. `7 Activation Review` gate checklist.

**LOW:**
6. `8-9` controlled activation/post — only after gate passes.

---

## 20. Recommended Next Action

**Authorize `Phase 5A.1 Forensic Completion` research-only** (scripts, no evaluator patch) to trace Seeds 12,15,17 harvest/sales/labor actuals vs predicted, measure `feed_ok` per-animal variance and `next_land` delay, and quantify `|error|/band` decomposition. This unblocks `5B` design without tuning.

---

## 21. Final Status

**CURRENT PHASE:** Phase 5A `ROOT CAUSE PARTIALLY PROVEN` — Fix1 + exact free validated, downstream feed/cash + narrow band partially proven as generic structural cause, 4 harmful vetoes remain.

**NEXT REQUIRED PHASE:** **Phase 5A.1 Forensic Completion** — per-veto field-level harvest/sales/labor/cash traces for Seeds 12,15,17 + `feed_ok` per-animal vs global measurement.

**ACTIVATION STATUS:** **BLOCKED** — `COORD_BUY=False`, production authority unchanged, gate requires `5A.1→5B→5C→6→7` all pass; current harmful rate 20% and worst -15936 fails gate.

**REMAINING CRITICAL GATES:** `5A.1 Forensic Proof` → `5B Generic Feed/Cash Band Correction` → `5C 20-Seed Overlay (mean≥0, worst>-5000, harmful<10%)` → `6 CRIT/Regression Green` → `7 Activation Review (all gates true)` — at least 5 phases before activation.

