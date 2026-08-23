# P9 Strawberry Harvest Priority Test

**One change:** STRAWBERRY + day∈[10,16] + yield_units>0 → HARVEST prio 1 (instead of 2)

## Results

| Metric | Baseline (prio 2) | Treated (prio 1) | Delta |
|---|---|---|---|
| Dev mean | 74825 | 63028 | -11797 |
| Indep mean | 68381 | 53437 | -14944 |
| Holdout mean | 65825 | 59679 | -6147 |
| Holdout worst | 44955 | 47505 | — |
| Total strawberry (shed) | 0 | 0 | +0 |

## Per-seed delta (development)

| Seed | Baseline | Treated | Delta |
|---|---|---|---|
| 3 | 78430 | 69561 | -8869 |
| 6 | 80705 | 64360 | -16345 |
| 12 | 76742 | 68276 | -8466 |
| 15 | 76664 | 64630 | -12034 |
| 17 | 58883 | 44184 | -14699 |
| 21 | 77526 | 67156 | -10370 |

## Success criteria

| Criterion | Pass |
|---|---|
| Meaningful improvement (≥+$1000) | False |
| No seed collapse (<-$3000) | False |
| No holdout regression (≥65k) | False |
| Repeated across ≥3 seeds | False |

## Verdict

### **NOT_SUPPORTED — no meaningful improvement**
