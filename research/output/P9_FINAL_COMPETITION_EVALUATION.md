# FINAL — Competition Evaluation & Research Closure

**Date:** 2026-08-23
**Status:** Phase 9 CLOSED — NO_ACTIONABLE_BOTTLENECK

---

## Production Candidate: Frozen Phase-8 Agent

```
EconomicState (17-field defensible joint state)
+ M2.1 Per-Tile Future Production (ADVISORY SIGNAL ONLY)
+ Conservative confidence gate (threshold=500)
+ Baseline-safe fallback on low confidence
+ Existing MarketEngine / FarmPlanner execution
```

### Performance

| Set | Mean | Worst | Fallback |
|---|---|---|---|
| Development (3,6,12,15,17,21) | **78632** | 58883 | ~86% |
| Independent (30-34) | **68381** | 58630 | ~86% |
| Holdout (10 seeds) | **65825** | 44955 | ~86% |

**No systematic regression on unseen data.** ✅

---

## Engineering Principles (Validated)

> **"A plausible economic priority must never override an established dependency without counterfactual evidence."**

> **"Plausible ≠ Proven"**

Both validated by the Strawberry Harvest Priority experiment: raising harvest priority seemed logical but displaced WATER, causing -12k to -15k systematic regression.

---

## Rejected Hypotheses (8 total)

| # | Hypothesis | Result |
|---|---|---|
| P1 | Future-price SELL timing | REJECTED |
| P2 | Inventory-as-capital | Design principle / not causally validated |
| P3 | Shed capacity opportunity cost drives SELL | UNVALIDATED |
| P4 | SELL frees capacity for production | UNVALIDATED |
| P5 | Exact SELL policy | UNVALIDATED |
| B1 | Confidence gate reduction improves decisions | NOT_SUPPORTED (-45%) |
| B2 | M2.1 comparison error (not valuation) | REJECTED (valuation error 6/6) |
| B3 | Strawberry harvest priority improvement | NOT_SUPPORTED (-12k/-15k) |

---

## Closed Research Paths

- M2.1 as production valuation
- SELL timing (price prediction AND capacity opportunity)
- Portfolio independence
- Market dimension isolation
- Confidence gate tuning
- Harvest priority adjustment

---

## What We Validated vs What We Didn't

### ✅ Validated
- EconomicState abstraction is defensible architecture
- M2.1 useful as advisory/research signal (16/23)
- Conservative fallback protects production
- No regression on unseen holdout
- Multiple hypotheses tested and rejected with evidence
- B1 SELL mechanics fully documented

### ❌ Not Validated
- M2.1 as production valuation oracle
- Exact SELL policy
- Individual causal contribution of dimensions
- Superiority over baseline policy
- Inventory-as-capital as causal mechanism

---

## Competition Readiness

**Submission ready:** YES

**Expected performance:** ~65-80k depending on seed/market conditions.

**Risk profile:** Conservative — fallback protects against bad economic decisions.

**If resumed later:** Build M3.0 from first principles using per-tile execution-aware simulation. Do not incrementally patch M2.1.

---

## Artifacts Preserved

All research artifacts in `research/output/` — 29 JSON files + corresponding MD reports covering the full evidence chain from initial hypothesis through final rejection.
