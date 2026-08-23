# P7 Targeted Counterfactual Analysis

**Status:** READ-ONLY, 24 states, 48 runs, no V

## Target contrasts

- ['M1', 'M1+M2', 'M1+M2+M3', 'M1+M2+M3+M4']

## Results

| State | Candidates | Raw Δ | Preference |
|---|---|---|---|
| 3 d2 | ['PLANT', 'CONTINUE'] | -2146 | CONTINUE > PLANT |
| 21 d6 | ['CONTINUE', 'PLANT'] | -9548 | PLANT > CONTINUE |
| 3 d4 | ['CONTINUE', 'SELL'] | -4740 | SELL > CONTINUE |
| 17 d6 | ['PLANT', 'CONTINUE'] | -3165 | CONTINUE > PLANT |
| 3 d8 | ['SELL', 'CONTINUE'] | +14716 | SELL > CONTINUE |
| 6 d9 | ['PLANT', 'CONTINUE'] | +10847 | PLANT > CONTINUE |
| 15 d8 | ['PLANT', 'CONTINUE'] | -4372 | CONTINUE > PLANT |
| 3 d9 | ['CONTINUE', 'SELL'] | -2927 | SELL > CONTINUE |
| 3 d13 | ['SELL', 'CONTINUE'] | +1937 | SELL > CONTINUE |
| 3 d13 | ['SELL', 'CONTINUE'] | +954 | SELL > CONTINUE |
| 21 d5 | ['PLANT', 'CONTINUE'] | +889 | PLANT > CONTINUE |
| 12 d5 | ['PLANT', 'CONTINUE'] | -5338 | CONTINUE > PLANT |
| 6 d25 | ['PLANT', 'CONTINUE'] | -171 | CONTINUE > PLANT |
| 3 d25 | ['CONTINUE', 'SELL'] | -485 | SELL > CONTINUE |
| 6 d26 | ['CONTINUE', 'PLANT'] | -708 | PLANT > CONTINUE |
| 3 d26 | ['SELL', 'CONTINUE'] | +500 | SELL > CONTINUE |
| 6 d4 | ['CONTINUE', 'PLANT'] | +970 | CONTINUE > PLANT |
| 12 d4 | ['PLANT', 'CONTINUE'] | -5165 | CONTINUE > PLANT |
| 6 d6 | ['PLANT', 'CONTINUE'] | -2237 | CONTINUE > PLANT |
| 12 d6 | ['PLANT', 'CONTINUE'] | +6577 | PLANT > CONTINUE |
| 6 d2 | ['CONTINUE', 'PLANT'] | +5806 | CONTINUE > PLANT |
| 21 d3 | ['CONTINUE', 'PLANT'] | +1345 | CONTINUE > PLANT |
| 6 d8 | ['PLANT', 'CONTINUE'] | +586 | PLANT > CONTINUE |
| 21 d9 | ['PLANT', 'CONTINUE'] | +3168 | PLANT > CONTINUE |

## Coverage

- {'M1': 10, 'M1+M2': 10, 'M1+M2+M3': 4}

## Verdict

- PARTIALLY_IDENTIFIABLE — need more contrasts to isolate
