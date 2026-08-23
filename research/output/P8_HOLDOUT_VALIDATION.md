# P8 Holdout Validation

**Status:** FROZEN, 10 unseen seeds, no changes

## Rewards

| Seed | Reward | Fallback | Decisions |
|---|---|---|---|
| 0 | 71247 | 0.90 | {'HOLD': 2, 'PLANT_WHEAT': 25, 'SELL_WHEAT': 3} |
| 1 | 62668 | 0.83 | {'HOLD': 2, 'PLANT_WHEAT': 23, 'HARVEST': 2, 'SELL_WHEAT': 3} |
| 2 | 71914 | 0.83 | {'HOLD': 2, 'PLANT_WHEAT': 23, 'HARVEST': 2, 'SELL_WHEAT': 3} |
| 4 | 81539 | 0.83 | {'HOLD': 2, 'PLANT_WHEAT': 23, 'HARVEST': 2, 'SELL_WHEAT': 3} |
| 5 | 57100 | 0.80 | {'HOLD': 2, 'PLANT_WHEAT': 22, 'HARVEST': 3, 'SELL_WHEAT': 3} |
| 7 | 44955 | 0.87 | {'HOLD': 2, 'PLANT_WHEAT': 24, 'HARVEST': 1, 'SELL_WHEAT': 3} |
| 8 | 64983 | 0.83 | {'HOLD': 2, 'PLANT_WHEAT': 23, 'HARVEST': 2, 'SELL_WHEAT': 3} |
| 9 | 64920 | 0.90 | {'HOLD': 2, 'PLANT_WHEAT': 25, 'SELL_WHEAT': 3} |
| 10 | 70613 | 0.90 | {'HOLD': 2, 'PLANT_WHEAT': 25, 'SELL_WHEAT': 3} |
| 11 | 68313 | 0.87 | {'HOLD': 2, 'PLANT_WHEAT': 24, 'HARVEST': 1, 'SELL_WHEAT': 3} |

## Summary

- Avg reward: 65825
- Avg fallback: 0.86
- Systematic collapse (<50k): False

## Success criteria

| Criterion | Pass |
|---|---|
| no_systematic_reward_collapse | True |
| no_legality_regression | True |
| no_execution_regression | True |
| confidence_interpretable | True |
| fallback_protects | True |
| robust_across_unseen | True |

## Overall

- **True**

## Limitations

- 10 unseen seeds, default market, no new valuation, conservative fallback
