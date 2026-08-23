# P7 Per-Tile Valuation Reconstruction

**Status:** READ-ONLY, no ranking, 23 states

## Comparison

| Model | Correct |
|---|---|
| M1 immediate | 11/23 |
| M2 generic future | 11/23 |
| M2.1 per-tile future | 16/23 |

## Changed predictions (M2 -> M2.1): 17 states

| Seed | Time | True | M2 | M2.1 | Cont future | Plant future | Delta |
|---|---|---|---|---|---|---|---|
| 17 d7 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 11425 | 11565 | +3081 |
| 17 d9 | CONTINUE > PLANT | CONTINUE > PLANT | PLANT > CONTINUE | 12200 | 12340 | +9961 |
| 21 d9 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 12025 | 12165 | +3168 |
| 21 d11 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 16320 | 16460 | +7120 |
| 15 d12 | CONTINUE > PLANT | CONTINUE > PLANT | PLANT > CONTINUE | 9675 | 9815 | +2076 |
| 21 d12 | CONTINUE > PLANT | CONTINUE > PLANT | PLANT > CONTINUE | 4475 | 4615 | -4529 |
| 21 d14 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 11520 | 11660 | -1601 |
| 15 d13 | CONTINUE > PLANT | CONTINUE > PLANT | PLANT > CONTINUE | 18620 | 18760 | -3107 |
| 21 d13 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 7290 | 7430 | +4786 |
| 12 d13 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 11620 | 11760 | +129 |
| 6 d13 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 10890 | 11030 | +3537 |
| 15 d13 | CONTINUE > PLANT | CONTINUE > PLANT | PLANT > CONTINUE | 18620 | 18760 | +3107 |
| 21 d13 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 7290 | 7430 | -4786 |
| 17 d13 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 12305 | 12445 | -7785 |
| 6 d15 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 26490 | 26630 | +1677 |
| 6 d16 | CONTINUE > PLANT | CONTINUE > PLANT | PLANT > CONTINUE | 26340 | 26480 | +1286 |
| 6 d17 | PLANT > CONTINUE | CONTINUE > PLANT | PLANT > CONTINUE | 25500 | 25640 | +508 |

## Improved: 11 (M2 wrong -> M2.1 correct), Worsened: 6

## Unchanged failures: 7/23

## Evidence

- per-tile future uses crop, maturity, yield_units, fertilization, deadlines from tiles_sparse hour 0

## Uncertainty

- assumes optimal watering, no price evolution, no fertilizer beyond current

## Verdict

- **M2.1 16/23 vs M2 11/23 — improved; per-tile granularity helps**

## Limitations

- 23 states, small sample, future production heuristic still simplified, no market/temporal interaction
