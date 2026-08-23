# P9 SELL Timing Test

**Status:** READ-ONLY, 12 SELL states, no src/ changes

## Results

| Seed | Item | Qty | Price | Delta | True | Model A | Model B |
|---|---|---|---|---|---|---|---|
| 17 d6 | WHEAT 1 | 31 | -14160 | HOLD > SELL | SELL > HOLD | UNKNOWN |
| 6 d15 | MILK 6 | 263 | -219 | HOLD > SELL | SELL > HOLD | UNKNOWN |
| 3 d6 | WHEAT 6 | 30 | -5283 | HOLD > SELL | SELL > HOLD | UNKNOWN |
| 21 d16 | MILK 6 | 234 | -98 | HOLD > SELL | SELL > HOLD | UNKNOWN |
| 3 d16 | STRAWBERRY 1 | 203 | -1 | HOLD > SELL | SELL > HOLD | UNKNOWN |
| 21 d9 | WHEAT 28 | 33 | +5986 | SELL > HOLD | SELL > HOLD | HOLD > SELL |
| 6 d11 | WHEAT 23 | 34 | -916 | HOLD > SELL | SELL > HOLD | HOLD > SELL |
| 3 d9 | WHEAT 20 | 32 | +2927 | SELL > HOLD | SELL > HOLD | HOLD > SELL |
| 6 d18 | WHEAT 15 | 41 | -42 | HOLD > SELL | SELL > HOLD | HOLD > SELL |
| 17 d22 | WHEAT 15 | 43 | -152 | HOLD > SELL | SELL > HOLD | HOLD > SELL |
| 12 d16 | WHEAT 6 | 40 | +2600 | SELL > HOLD | SELL > HOLD | UNKNOWN |
| 3 d22 | WHEAT 14 | 41 | +811 | SELL > HOLD | SELL > HOLD | HOLD > SELL |

## Prediction accuracy

- Model A (immediate): 4/12
- Model B (timing-aware): 3/12
- Changed: 12
- B1 cap qty>10: 6/12

## Verdict

- **SELL_TIMING_HYPOTHESIS_NOT_SUPPORTED**
