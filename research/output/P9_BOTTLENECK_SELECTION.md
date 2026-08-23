# P9 Bottleneck Selection

**Status:** Evidence-based selection from existing artifacts, no implementation

## Current Baseline

| Metric | Value |
|---|---|
| Frozen dev (3,6,12) | 78430 / 80705 / 76742 |
| Holdout avg (10 seeds) | **65825** |
| Fallback rate | **86%** |
| Action distribution | PLANT ~23, SELL 3, HOLD 2 per day |
| M2.1 accuracy | **16/23** counterfactuals |
| Leader reference | 99105 / 89434 |

## Candidate Bottlenecks Ranked

### #1 — Dead Decision Layer (confidence threshold too conservative)

| Dimension | Assessment |
|---|---|
| Evidence | **Frozen rewards IDENTICAL to baseline on all dev seeds.** Fallback rate 86% means DecisionEngine overrides baseline only ~3 times/day — effectively zero economic influence. The entire Phase 7 brain never speaks. |
| Frequency | Every day, every seed |
| Economic impact | Zero gain AND zero loss — dead weight with untapped potential |
| Confidence | **HIGH** — deterministic, directly observed |
| Confounders | None |
| Actionability | **HIGH** — single parameter change (`threshold 500`) |
| Complexity | **LOW** |
| Regression risk | **LOW-MEDIUM** |

### #2 — M2.1 HOLD vs PLANT valuation errors (6/17)

- Market/portfolio correlated, both independence tests failed
- Actionability **LOW**, complexity **MEDIUM-HIGH**

### #3 — SELL timing

- **REJECTED by two independent experiments** (P9 timing 3/12, capacity 0/6+0/6)

---

## Selected: #1 — Dead Decision Layer

### Why best target now?

> We built a complete economic brain (EconomicState → Candidates → Valuation → Feasibility) that produces **ZERO behavioral difference from v11** because `confidence=low` triggers fallback 86% of the time. This is the largest measurable weakness — not because it loses money, but because it **never gets to try**.

### One Testable Hypothesis

> If threshold=500 is the bottleneck blocking valuable PLANT/HARVEST overrides, then lowering it to a semantically-justified level should produce measurable reward differences from baseline without systematic holdout regression.

### Test Design (ONE controlled test)

```
Step 1: Derive semantic thresholds from game mechanics
         T=$100 (≈ wheat cycle value)
         T=$400 (≈ strawberry harvest value)

Step 2: Development test (seeds 3,6,12,15,17,21)
         Record: override count, reward delta vs v11 baseline

Step 3: Independent validation (5 unseen seeds, NOT holdout)
         Best threshold from step 2

Step 4: Holdout confirmation (10-seed frozen set)
         Compare to P8 baseline avg 65825

Measurable outcome:
  Override rate >25% (from ~14%)
  AND mean reward ≥ baseline -2000
  AND no seed <40k
```

### Supported If

- ≥1 seed improves ≥+$2000 over baseline
- No seed regresses ≥-$3000
- Holdout avg ≥65000

### Not Supported If

- Systematic collapse OR override↑ correlates with reward↓ OR seed-inconsistent

### Revert If

- Independent validation fails after development success

---

## Stop Conditions

| Outcome | Action |
|---|---|
| SUPPORTED | Implement threshold as config in decision_engine.py, re-freeze, validate |
| NOT_SUPPORTED | Keep threshold=500, declare layer dormant, move to bottleneck #2 |
| INCONCLUSIVE | Escalate — valuation may need improvement before decision layer can help |
