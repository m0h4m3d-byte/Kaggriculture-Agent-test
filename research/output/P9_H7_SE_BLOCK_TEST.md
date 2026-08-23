# P9 H7 SE-Block Test

**Hypothesis:** Blocking SE quadrant purchase ($4k) improves performance.
**Evidence basis:** 7/7 leaders stop at 3 quadrants (NE+SW), never buy SE.

## Development Seeds

| Seed | Baseline | SE-Blocked | Delta |
|---|---|---|---|
| 3 | 78430 | 88297 | +9867 |
| 6 | 80705 | 74868 | -5837 |
| 12 | 76742 | 71299 | -5443 |
| 15 | 76664 | 77095 | +431 |
| 17 | 58883 | 65715 | +6832 |
| 21 | 77526 | 78311 | +785 |
| **Mean** | **74825** | **75930** | **+1106** |

## Independent Seeds

| Seed | Reward |
|---|---|
| 30 | 71694 |
| 31 | 61315 |
| 32 | 76864 |
| 33 | 68840 |
| 34 | 51740 |
| **Mean** | **66091** |

## Holdout Seeds

| Seed | Reward |
|---|---|
| 0 | 69467 |
| 1 | 77133 |
| 2 | 72341 |
| 4 | 85292 |
| 5 | 58973 |
| 7 | 48442 |
| 8 | 71436 |
| 9 | 61506 |
| 10 | 69803 |
| 11 | 68036 |
| **Mean** | **68243** |
| **Worst** | **48442** |

## Success Criteria

| Criterion | Pass |
|---|---|
| No collapse (<-$3000) | False |
| Holdout ≥65k | True |
| Improved seeds | 3/6 |

## Verdict

### **NOT_SUPPORTED — regression detected**

**Note:** Even if reward delta is neutral, saving $4k means more capital available for seeds/animals throughout the game. The indirect benefit may not show in terminal reward but improves financial resilience.
