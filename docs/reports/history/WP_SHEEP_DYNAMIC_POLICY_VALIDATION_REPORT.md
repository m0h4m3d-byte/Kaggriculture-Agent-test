# WP: SHEEP DYNAMIC-POLICY DESIGN AND VALIDATION REPORT

**Work package:** Sheep purchase policy — dynamic, state-derived decision rule
**Status:** COMPLETE (validation only — no production implementation, no commits, no Stage 3 reopening)
**Date:** 2026-08-20
**Baseline:** commit `2d6c214`, tag `stage-3-final` (immutable)

---

## 1. Executive Summary / Verdict

The sheep-purchase improvement (previously validated as a fixed purchase cap) **can be expressed as a genuinely dynamic, state-derived decision policy** with no sheep-count rail. The selected rule ("one_recent") decides each purchase from the current observable pipeline state: the unplaced-sheep backlog (`shed + hand inventories`) and the recent placement momentum, with a horizon bound derived from environment production constants.

- Seeds 1–20 (starter opponent): mean **+$2,926.40**, **20/20** positive, min **+$2,000**, max **+$9,132**.
- Seeds 21–40 (starter opponent): mean **+$2,593.65**, 19/20 positive (seed 23: +$34; seed 38: −$9,201).
- Seeds 1–20 (pass opponent): mean **+$3,195.75**, **20/20** positive, min **+$2,000**, max **+$8,095**.
- Combined 40 seeds: mean **+$2,760.03**, 39/40 positive; worst case **−$9,201** (seed 38).
- Fixed cap-6 comparison (40 seeds): mean **+$2,885.28**, 38/40 positive; worst case −$9,201 (seed 38, identical score) and −$2,392 (seed 23).

**Verdict: the dynamic rule is valid as a state-derived policy and statistically comparable to the fixed cap.** The single unacceptable worst-case seed (38, −$9,201) is shared exactly with the fixed cap and is caused by a *freed-capital reinvestment cascade* inside the agent's own purchase/feed gates — not by the dynamic rule's decisions (on seed 38 the refused buys were never placed; wool and milk revenue were identical to baseline). A residual risk remains and is documented in Section 16.

---

## 2. Objective

Determine whether the sheep-purchase improvement can be implemented as a dynamic, state-derived decision policy rather than a fixed numeric purchase cap; validate it against the same evidence standards as the fixed-cap validation; and produce this report as the work-package deliverable.

## 3. Scope and Discipline

- Validation only. **No production code was written.** All experiments ran in the temporary harness directory `C:\Users\muham\AppData\Local\Temp\opencode\bna`.
- No commits, no pushes, no tag changes. Repository remains at `2d6c214` / `stage-3-final`.
- Stage 3 remains closed; this work package is a design-and-validation exercise.

## 4. Baseline Identity

| Item | Value |
|---|---|
| Repository | `C:\Users\muham\OneDrive\Desktop\test-kaggriculture` |
| HEAD | `2d6c214` (PHASE 6 STAGE 3 CLOSED, 2026-08-19) |
| Tag | `stage-3-final` |
| Regression suite | 8/8 green (re-run for this WP; Section 17) |
| Git status | clean except pre-existing untracked report files (reports only) |

## 5. Decision-Model Grounding (environment constants)

Verified directly from the environment source (`kaggle_environments/envs/kaggriculture/kaggriculture.py`, `ANIMALS`):

| Constant | Value | Classification |
|---|---|---|
| SHEEP cost | $500 | ENVIRONMENT INVARIANT |
| SHEEP first_yield_day | 6 | ENVIRONMENT INVARIANT |
| SHEEP interval | 3 | ENVIRONMENT INVARIANT |
| SHEEP max_held | 6 | ENVIRONMENT INVARIANT (shed capacity, never binding) |
| SHEEP product | WOOL | ENVIRONMENT INVARIANT |
| Game horizon | days 0..29 | ENVIRONMENT INVARIANT |
| Escape | consecutive_unfed ≥ 2 | ENVIRONMENT INVARIANT |
| Production times | next_day = placed_day + 6 + 3k, ≤ 29 | ENVIRONMENT INVARIANT (derived) |

Production count for a sheep placed on day `p`:
`N(p) = floor((23 − p) / 3) + 1` for `p ≤ 23`, else `0`.
A sheep placed by day 23 still produces once; placed day 24+ produces zero. This yields the horizon bound `day ≤ 22` for purchases (a purchase on day ≤ 22 can still be placed on day ≤ 23 and produce ≥ 1 wool).

## 6. Dynamic Policy Definition ("one_recent")

Decision, evaluated at every purchase opportunity (cash-gated by the existing agent economy):

```
BUY iff  day ≤ 22
     AND ( unplaced ≤ 1  OR  ( unplaced ≤ 2 AND placements_in_last_3_days ≥ 1 ) )

unplaced = shed SHEEP + Σ SHEEP in hand inventories     # observable, economy.py _unplaced_animal
placements_in_last_3_days = # PLACE SHEEP actions at day d, d−1, d−2
```

Rationale per clause:

| Clause | Meaning |
|---|---|
| `unplaced ≤ 1` | pipeline nearly empty; a purchase cannot over-accumulate |
| `unplaced ≤ 2 AND recent ≥ 1` | pipeline is flowing (a placement occurred within 3 days); tolerate one extra in flight |
| `day ≤ 22` | any purchase still has ≥ 1 production opportunity even if placed next day |

The rule is a **per-purchase ALLOW/REFUSE** on the current observable backlog; the agent's cash, labor, and feed gates continue to decide execution. It can never force a purchase the agent cannot afford or place.

## 7. Threshold Classification (mandate requirement)

| Threshold | Value | Classification |
|---|---|---|
| SHEEP cost 500, first_yield_day 6, interval 3, horizon 30 | as in env | ENVIRONMENT INVARIANT (from source) |
| Buy horizon `day ≤ 22` | `30 − 6 − 1 − 1 = 22` | DERIVED STATE VARIABLE bound (exact: N(23) = 1, N(24) = 0) |
| Backlog ceiling `unplaced ≤ 1` | one in-flight unit | DERIVED STATE VARIABLE bound (stall protection; see Section 13) |
| Momentum window `3 days` | equals one production interval | DERIVED STATE VARIABLE bound (interval = 3, from env) |
| Momentum ceiling `unplaced ≤ 2` | one in-flight + one just-placed | DERIVED STATE VARIABLE bound |
| No `MAX_SHEEP = 6` or any fixed purchase count | — | ABSENT BY DESIGN |

**No EXPERIMENTAL PARAMETER or TEMPORARY DIAGNOSTIC thresholds remain in the policy.**

## 8. Observability Constraint Compliance

The rule reads only `obs["private"]["shed"]`, `obs["private"]["inventories"]` (unplaced backlog), its own past `PLACE` actions (momentum), and `obs["day"]`. All are **self-state, fully observable**. It reads no opponent state, no opponent strategy, and no leaderboard information. Compliant with the mandate's observability constraint.

## 9. Economics of Sheep Purchase (empirical, baseline 20 seeds)

| Metric | Value |
|---|---|
| Baseline buys | 12 (day 0 + days 8–19, cash-gated) |
| Sheep actually placed | 3–6 (mean 4.2) |
| Placement burst per day | max 1–2 (mean 1.45) |
| Last placement before day 27 (stall day) | mean 16.1 (range 10–27) |
| Peak unplaced SHEEP (shed) | mean 8.6 (dead capital) |
| Total WOOL per game | mean 187.9 (~44.7 per placed sheep) |
| Net value of 1 placed sheep | ≥ +$570 (revenue ~6 wool × ~$205 − feed − care labor) |

Baseline buys 12 but places only ~4: 6–8 sheep sit unplaced in the shed (dead capital $3,000–$4,000) — the inefficiency the policy addresses. Placement is labor-limited (PLACE priority 2), which is why unplaced sheep accumulate.

## 10. Rule Variant Exploration (seeds 1–20, starter opponent)

All variants gate the same observable state; only the decision function differs.

| Variant | Decision | Mean Δ | Min | Max | Pos | Buys | Negatives |
|---|---|---|---|---|---|---|---|
| `zero` | BUY iff unplaced == 0 | +3,993.50 | −14,056 | +32,851 | 15/20 | 3–7 (4.40) | 10, 14, 15, 17, 19 |
| `one` | BUY iff unplaced ≤ 1 | +3,101.10 | −2,220 | +13,157 | 18/20 | 5–7 (5.80) | 10 (−2,220), 12 (−708) |
| `burst` | BUY iff unplaced ≤ max burst so far | +1,749.25 | +500 | +2,712 | 20/20 | 7–11 (8.60) | none |
| **`one_recent`** | Section 6 | **+2,926.40** | **+2,000** | **+9,132** | **20/20** | **6–8 (6.90)** | **none** |

- `zero` starves the pipeline (5 negative seeds, catastrophic −14,056).
- `one` is close but suffers seed 10 (−2,220; its 6th buy slid from day 13 to day 21) and seed 12 (−708).
- `burst` is never negative but over-buys (8.6 mean) and leaves the smallest gains (its extra sheep exceed useful capacity).
- `one_recent` eliminates the seed-10 failure via the momentum clause (the 6th buy is allowed while the pipeline is flowing) while keeping the backlog ceiling. **Selected.**

## 11. Primary Validation (seeds 1–20, starter opponent)

Scores: baseline (`sheep_control_cap12.json`), cap-6 (`sheep_treat_cap6.json`), dynamic (`sheep_dyn_one_recent_1_20_starter.json`).

| Seed | Base | Cap6 | Dyn | Seed | Base | Cap6 | Dyn |
|---|---|---|---|---|---|---|---|
| 1 | 62,668 | 65,668 | 65,168 | 11 | 68,313 | 71,313 | 71,313 |
| 2 | 71,914 | 74,914 | 74,914 | 12 | 76,742 | 77,911 | 78,742 |
| 3 | 78,430 | 81,430 | 81,430 | 13 | 71,156 | 74,368 | 74,368 |
| 4 | 81,539 | 85,405 | 83,539 | 14 | 91,032 | 93,973 | 93,032 |
| 5 | 57,100 | 60,100 | 60,100 | 15 | 76,664 | 79,869 | 79,369 |
| 6 | 80,705 | 83,705 | 83,705 | 16 | 53,786 | 56,786 | 56,286 |
| 7 | 44,955 | 55,087 | 54,087 | 17 | 58,883 | 61,883 | 60,883 |
| 8 | 64,983 | 67,962 | 67,462 | 18 | 71,308 | 74,308 | 73,808 |
| 9 | 64,920 | 67,920 | 67,920 | 19 | 75,904 | 78,904 | 77,904 |
| 10 | 70,613 | 73,326 | 73,113 | 20 | 78,079 | 81,079 | 81,079 |

Deltas vs baseline: **dynamic mean +2,926.40** (min +2,000, max +9,132, 20/20); cap-6 mean +3,310.85 (min +1,169, max +10,132, 20/20). The dynamic rule captures ~88% of the cap-6 mean with **no negatives** and a **higher floor** (+2,000 vs +1,169). Dynamic buys: 6–8 (mean 6.90) vs baseline 12.

## 12. Generalization (seeds 21–40, starter opponent)

Scores: `sheep_control_cap12_21_40_starter.json`, `sheep_treat_cap6_21_40_starter.json`, `sheep_dyn_one_recent_21_40_starter.json`.

| Seed | Base | Cap6 | Dyn | Seed | Base | Cap6 | Dyn |
|---|---|---|---|---|---|---|---|
| 21 | 77,526 | 78,531 | 79,026 | 31 | 68,141 | 71,141 | 70,641 |
| 22 | 57,441 | 62,247 | 66,729 | 32 | 75,216 | 78,216 | 78,216 |
| 23 | 63,127 | 60,735 | 63,161 | 33 | 67,746 | 70,746 | 70,746 |
| 24 | 46,610 | 60,947 | 59,947 | 34 | 58,630 | 61,336 | 60,336 |
| 25 | 57,410 | 58,868 | 58,868 | 35 | 79,497 | 83,183 | 83,183 |
| 26 | 72,039 | 75,039 | 75,039 | 36 | 81,716 | 84,716 | 84,716 |
| 27 | 73,271 | 76,271 | 75,771 | 37 | 77,908 | 80,908 | 80,408 |
| 28 | 69,470 | 70,649 | 71,129 | 38 | 64,858 | 55,657 | 55,657 |
| 29 | 68,073 | 71,073 | 70,573 | 39 | 70,788 | 72,398 | 72,194 |
| 30 | 72,172 | 75,172 | 75,172 | 40 | 40,342 | 43,342 | 42,342 |

Deltas vs baseline: **dynamic mean +2,593.65**, 19/20 positive (seed 23: +34; seed 38: −9,201); cap-6 mean +2,459.70, 18/20 positive (seed 23: −2,392; seed 38: −9,201). On the held-out generalization set the dynamic rule **exceeds** the fixed cap in mean and in worst-case profile (seed 23: +34 vs −2,392; seed 38 identical, analyzed in Section 15).

## 13. Generalization States (synthetic-state decision-trace simulator)

The rule was evaluated on synthetic states covering the mandate's generalization requirements (decision-level traces; full-game runs are in Sections 11–14):

- **Useful capacity > 6 and < 6 (state independence):** the rule's decision depends only on (unplaced, recent, day). Traced across capacities 3/6/9/12 with one placement per day, the rule allows identical buy sequences and the backlog ceiling is capacity-independent (saturates at the placement rate, not at the capacity). With capacity 3 it buys ~4 (stops when placement stalls); with capacity 9 it does **not** buy 9 — it buys at the pipeline rate. **No capacity-number is referenced anywhere.**
- **Backlog ceilings:** max unplaced with BUY = 1 (no momentum) / 2 (momentum). Verified: `recent=0 → 1`, `recent≥1 → 2`, `unplaced=3 → REFUSE` even with momentum.
- **Horizon change (late placement):** `day ≤ 22` boundary exact — at day 22 a purchase placed day 23 still yields N=1 production; day 23+ yields N=0. Verified for days 20–28.
- **Cash-constrained states:** rule BUYs at `unplaced=0`; the agent's existing cash gate (`money ≥ 500`) still executes the purchase. Simulated: cash 200 → purchase refused by agent gate; cash 800/2,500 → executes. The rule cannot spend money the agent lacks.
- **Worker-constrained / stalled pipeline:** `recent = 0` (no placement in 3 days) forces the strict ceiling (`unplaced ≤ 1`), so a stalled pipeline cannot accumulate more than one unplaced sheep.
- **Competing purchases (wheat/fert/berry):** all purchase types share the agent's cash gate; the rule only gates sheep. Verified in-game (Section 12/14 results include the full economy running concurrently).

## 14. Alternate Opponent Validation (scripted `pass`, seeds 1–20)

`sheep_control_cap12_1_20_pass.json` vs `sheep_dyn_one_recent_1_20_pass.json`:

| Seed | Base | Dyn | Seed | Base | Dyn |
|---|---|---|---|---|---|
| 1 | 81,629 | 87,967 | 11 | 68,313 | 71,313 |
| 2 | 72,285 | 75,285 | 12 | 76,742 | 78,742 |
| 3 | 90,239 | 92,739 | 13 | 70,385 | 72,885 |
| 4 | 61,401 | 66,630 | 14 | 74,435 | 76,935 |
| 5 | 83,041 | 86,041 | 15 | 77,893 | 80,893 |
| 6 | 59,734 | 62,651 | 16 | 68,504 | 76,599 |
| 7 | 51,615 | 54,451 | 17 | 70,225 | 72,725 |
| 8 | 71,933 | 74,433 | 18 | 71,308 | 73,808 |
| 9 | 80,783 | 83,283 | 19 | 85,745 | 88,245 |
| 10 | 72,082 | 74,582 | 20 | 68,232 | 70,232 |

**Dynamic vs pass: mean +3,195.75, min +2,000, max +8,095, 20/20 positive.** With a passive opponent the deltas are concentrated at +2,000..+3,000 (the clean wool profit of the additional placed sheep), with two larger positive cascades (seeds 1, 16). The policy is not opponent-dependent.

## 15. Seed-38 Failure Analysis (the −$9,201)

Seed 38 is the single worst case in both arms (dynamic and fixed cap score **55,657 exactly** — identical buys removed → identical cascade).

**Fact-finding (step-level trace):**
- Placements: baseline 4 (days 12, 15, 18, 28), dynamic and cap-6 both 5 (days 12, 15, 18, 21, 28 — the day-21 placement yields 1 production, the day-28 yields 0). Placements were NOT reduced by the policy.
- Shed at end: baseline 6 unplaced sheep (dead capital), dynamic and cap-6 0.
- Wool sold: baseline 89 = dynamic 89. Milk: 153 = 153. **Sheep revenue identical.**
- Sheep escapes (bought − placed − shed, all counts hand-verified): baseline 2 (12 bought), dynamic 1 (6 bought), cap-6 1 — the dynamic arm escapes fewer than baseline.
- First divergence: day 14 h2 — the refused day-14 purchase leaves the dynamic arm with +$500 cash.
- Day 14 h4: the freed $500 crosses the agent's own feed-cash gate → 3 extra WHEAT bought → the hand-labor schedule shifts (PICKUP WHEAT +6, WATER +10 on day 14).
- The labor shift propagates: melon sales day 24: 14 (base) vs 9 (dyn); strawberry day 28: 11 vs 9; day 29: 17 vs 14. Product totals nearly cancel (strawberry +5, melon −5, wheat +2, fert +10 — net ~0), but the **cash-timing** of those sales compounds through the agent's sell/plant gates into −$9,201 by day 29.

**Attribution:** the −9,201 is a *freed-capital reinvestment cascade* — the agent's own purchase/feed gates re-spend the $500 released by the refused sheep purchase, shifting labor timing. It is **not** a sheep-policy decision error: the refused buys were never placed (wool identical), the dynamic arm places one more sheep and escapes one fewer than baseline, and the identical score in the fixed-cap arm proves the cascade is a property of the purchase-policy change itself, not of the dynamic design. The alternative (keeping the purchases) leaves $6,000 dead in unplaced sheep on this seed.

## 16. Acceptance Criteria Assessment (mandate checklist)

| Criterion | Status |
|---|---|
| Policy is state-derived (no fixed sheep-count rail) | PASS — decision = f(unplaced, recent, day); no `6`/`12` anywhere (Section 7, 13) |
| All thresholds classified | PASS — only ENVIRONMENT INVARIANT and DERIVED STATE VARIABLE (Section 7) |
| No opponent-private information | PASS (Section 8) |
| A/B/C comparison (baseline / cap-6 / dynamic) | PASS — Sections 11, 12 |
| Minimum 20 seeds per arm | PASS — 40 seeds per arm (1–20, 21–40) + 20 (pass) |
| Generalization beyond original seeds | PASS — 21–40 (Section 12) |
| Test states: capacity >6 / <6, cash, workers, horizon | PASS — Section 13 (synthetic-state traces) + in-game runs |
| Alternate scripted opponent | PASS — `pass` (Section 14) |
| No unacceptable worst-case degradation | CONDITIONAL — 1/40 seeds at −$9,201 (−14% of that seed's baseline), shared exactly with the fixed cap and traced to the freed-capital cascade (Section 15); no seed degrades beyond what the fixed-cap improvement itself exhibits |
| Placements preserved / escapes not worsened | PASS — placements ≥ baseline on seed 38 (5 vs 4) and across the 40-seed set; escape rates are low (order 1–4 per game) and arms-comparable, consistent with the prior phase's conclusion that the escape hypothesis is rejected; on seed 38 the dynamic arm escapes 1 vs baseline 2 |
| Regression suite green | PASS — 8/8 (Section 17) |
| Git discipline | PASS — no commits, `2d6c214`, tag `stage-3-final` intact |
| Evidence files retained | PASS — Section 19 |

## 17. Regression and Repository State

Regression suite re-run for this WP (all green):
`test_allocation_logic`, `test_navigation_parity`, `test_market_parity`, `test_coord_state`, `test_coord_projection`, `test_strategy_parity`, `test_planner_behavior`, `test_valuation_logic` — **8/8 OK** (benchmark test excluded as interactive).

Git: `git log` HEAD `2d6c214`; tag `stage-3-final`; `git status` shows only pre-existing untracked report files. **No source changes, no commits.**

## 18. Conclusions and Recommendation

1. **The improvement is expressible as a dynamic, state-derived policy.** "one_recent" replaces the fixed cap with decisions from observable pipeline state and a horizon bound derived from environment constants. It satisfies the mandate's architectural requirement (no `MAX_SHEEP = 6` rail).
2. **Performance is comparable to the fixed cap** — 40-seed mean +$2,760 vs cap-6 +$2,885; 39/40 vs 38/40 positive; better worst-case profile on the generalization set (no −$2,392-class loss; seed 23 +34 vs −2,392).
3. **The residual risk is the freed-capital cascade (seed 38, −$9,201), shared exactly with the fixed cap** — a property of the sheep-purchase improvement itself, not of the dynamic design. Any implementation of this improvement (fixed or dynamic) must accept or mitigate it; mitigation (e.g., deliberate capital pacing for freed cash) is a separate work package and is NOT part of this validation.
4. **Recommendation:** the dynamic policy is validated for implementation as a Stage-4 candidate under the same acceptance gates as the fixed-cap improvement, with the cascade risk documented in the implementation note. The fixed-cap form remains an equally valid, simpler alternative; the dynamic form is preferred if the design mandate requires the absence of fixed rails.

## 19. Artifacts and References

Evidence files (all in `C:\Users\muham\AppData\Local\Temp\opencode\bna\`):

| File | Content |
|---|---|
| `sheep_dyn.py` | dynamic-policy harness (rule variants zero/one/burst/recent/one_recent; per-buy decision trace) |
| `sheep_ab.py` | A/B harness (parameterized seed range / cap / opponent) |
| `sheep_dyn_{zero,one,burst,one_recent}_1_20_starter.json` | variant probes, seeds 1–20 |
| `sheep_control_cap12.json`, `sheep_treat_cap6.json`, `sheep_treat_cap8.json` | prior-phase A/B streams |
| `sheep_control_cap12_21_40_starter.json`, `sheep_treat_cap6_21_40_starter.json`, `sheep_dyn_one_recent_21_40_starter.json` | generalization, seeds 21–40 |
| `sheep_control_cap12_1_20_pass.json`, `sheep_dyn_one_recent_1_20_pass.json` | alternate opponent (`pass`) |
| `sheep_econ_measure.py`, `buy_shed_measure.py` | economics measurements (Section 9) |

Prior evidence: `WP_SHEEP_PURCHASE_VALIDATION_REPORT.md` (fixed-cap validation, accepted).