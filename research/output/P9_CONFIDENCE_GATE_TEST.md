# P9 Confidence Gate Test

**Hypothesis:** Broader semantically-justified confidence may improve out-of-sample performance without systematic regression.

## Results

| Threshold | Semantic | Dev Mean | Indep Mean | Holdout Mean | Worst | Overrides |
|---|---|---|---|---|---|---|
| T500_frozen (500) | current frozen | 74825 | 68381 | 65825 | 44955 | 0 |
| T100_wheat_seed (100) | wheat seed cost — min meaningful PLANT | 41456 | 46804 | 43762 | 24841 | 254 |
| T25_harvest_min (25) | one wheat harvest — min meaningful SELL/HARVEST | 41456 | 46804 | 43762 | 24841 | 258 |

## Verdicts

| Threshold | Verdict |
|---|---|
| T100_wheat_seed | **NOT_SUPPORTED** |
| T25_harvest_min | **NOT_SUPPORTED** |

## Overall

- **NOT_SUPPORTED**
- Anti-overfitting: 3 semantic thresholds only, no grid search, no per-seed tuning
- Leakage: PASS — no outcome used as feature
