# P7 Counterfactual Identifiability

**Status:** READ-ONLY, no V, 24 states with known preference

## Reversal matrix

| Pair | Reversals | Example |
|---|---|---|
| ('CONTINUE', 'SELL') | 3 d3 SELL > CONTINUE vs 3 d11 CONTINUE > SELL | diffs ['m1', 'm2', 'm3', 'm4'] |
| ('CONTINUE', 'PLANT') | 17 d7 PLANT > CONTINUE vs 17 d9 CONTINUE > PLANT | diffs ['m1', 'm2', 'm4'] |

## M1-M6 analysis (economic conflicts where same signature but different preference)

| Level | Matched | Economic conflicts |
|---|---|---|
| M1_Production | 2/21 | 0 |
| M2_Portfolio | 0/23 | 0 |
| M3_Market | 0/23 | 0 |
| M4_Temporal | 0/23 | 0 |
| M5_Execution | 0/23 | 0 |

## Dep counts in reversals

- {'m1': 2, 'm2': 2, 'm3': 1, 'm4': 2}

## Verdict

- **PARTIALLY_IDENTIFIABLE — production dimension differs in all reversals, but not sufficient alone**

## Limitations

- 24 states, only 2 candidate pairs (PLANT/CONTINUE, SELL/CONTINUE), small sample, no history yet
