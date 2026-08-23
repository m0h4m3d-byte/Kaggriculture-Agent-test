# P7 HOLD vs PLANT Diagnosis

**Status:** READ-ONLY, 6 failures where M2.1 HOLD but PLANT>CONTINUE

## Failures

| Seed | Time | True | M2.1 | Delta | Empty | Cash | Shed | Hypotheses |
|---|---|---|---|---|---|---|---|---|
| 17 d9 | CONTINUE > PLANT | PLANT > CONTINUE | +9961 | 2 | 328 | 27 | ['H4_portfolio', 'H5_market'] |
| 15 d12 | CONTINUE > PLANT | PLANT > CONTINUE | +2076 | 3 | 257 | 67 | ['H4_portfolio', 'H5_market'] |
| 21 d12 | CONTINUE > PLANT | PLANT > CONTINUE | -4529 | 3 | 128 | 79 | ['H4_portfolio', 'H5_market'] |
| 15 d13 | CONTINUE > PLANT | PLANT > CONTINUE | -3107 | 11 | 3153 | 63 | ['H1_field', 'H5_market'] |
| 15 d13 | CONTINUE > PLANT | PLANT > CONTINUE | +3107 | 11 | 7051 | 20 | ['H1_field', 'H5_market'] |
| 6 d16 | CONTINUE > PLANT | PLANT > CONTINUE | +1286 | 12 | 1545 | 40 | ['H1_field', 'H5_market'] |

## Hypothesis results

- {'H4_portfolio': 3, 'H5_market': 6, 'H1_field': 3}

## Verdict

- **REFINEMENT_SUPPORTED — H5_market explains 6/6 — candidate for single addition**
