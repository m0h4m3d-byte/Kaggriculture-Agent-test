# P7 Matched Economic State Analysis

**Status:** READ-ONLY, no V, 732 states, 6 with counterfactual (day13 h45conv)

## Per-level results

| Level | Matched groups | Economic conflicts | Execution only | Counterfactual coverage |
|---|---|---|---|---|
| M1_Production | 65/497 | 0 | 6/732 |
| M2_Portfolio | 68/605 | 0 | 6/732 |
| M3_Market | 66/617 | 0 | 6/732 |
| M4_Temporal | 66/617 | 0 | 6/732 |
| M5_Execution | 31/678 | 0 | 6/732 |
| M6_History | 31/678 | 0 | 6/732 |

## s3 vs s21 decomposition (day13)

| Seed | Pref | Cash | Shed | Crops | M1 | M2 |
|---|---|---|---|---|---|---|
| 12 | CONTINUE | 5468 | 59 | {'WHEAT': 11, 'STRAWBERRY': 20, 'MELON': 5} | ((('MELON', 0, False, 0), 5),  | (10, 2, 7, 3) |
| 15 | TRANSITION | 3153 | 63 | {'WHEAT': 1, 'STRAWBERRY': 20, 'MELON': 15} | ((('MELON', 0, False, 0), 15), | (6, 3, 7, 3) |
| 17 | TRANSITION | 3386 | 60 | {'WHEAT': 13, 'STRAWBERRY': 19, 'MELON': 6} | ((('MELON', 0, False, 0), 6),  | (6, 3, 4, 3) |
| 21 | CONTINUE | 6702 | 58 | {'WHEAT': 9, 'STRAWBERRY': 19, 'MELON': 0} | ((('STRAWBERRY', 0, False, 0), | (13, 2, 7, 3) |
| 3 | TRANSITION | 3603 | 72 | {'WHEAT': 6, 'STRAWBERRY': 20, 'MELON': 10} | ((('MELON', 0, False, 0), 5),  | (7, 3, 7, 3) |
| 6 | TRANSITION | 5764 | 67 | {'WHEAT': 6, 'STRAWBERRY': 19, 'MELON': 5} | ((('MELON', 1, False, 0), 5),  | (11, 3, 7, 3) |

## Verdict

- **INSUFFICIENT_COUNTERFACTUAL_COVERAGE**

## Limitations

- Only 6/732 states have counterfactual preference (day13 h45conv); other 726 are UNKNOWN — cannot test economic preference identifiability without more counterfactuals. Candidate set intersection filters out many states.
- Need more counterfactuals or synthetic economic preference to test identifiability.

## Next

C.2 discovers equivalence classes; C.3 will freeze matching and validate on unseen if identifiable.
