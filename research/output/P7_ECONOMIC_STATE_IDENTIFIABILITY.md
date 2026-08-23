# P7 Economic State Identifiability

**Status:** READ-ONLY, no V, 6 seeds day13 economic preference (TRANSITION vs CONTINUE)

## Test states (day13 hour0)

| Seed | Pref | Delta | Cash | Shed total | Planted |
|---|---|---|---|---|---|
| 3 | TRANSITION | +1124 | 3603 | 72 | 36 |
| 6 | TRANSITION | +2678 | 5764 | 67 | 30 |
| 12 | CONTINUE | -760 | 5468 | 59 | 36 |
| 15 | TRANSITION | +1777 | 3153 | 63 | 36 |
| 17 | TRANSITION | +2656 | 3386 | 60 | 38 |
| 21 | CONTINUE | -6218 | 6702 | 58 | 28 |

## Representation test (same representation → same preference?)

| Representation | Matched groups | Economic conflicts | Verdict |
|---|---|---|---|
| R1 Local only | 0/6 | 0 | NO CONFLICT |
| R2 Local+Portfolio | 0/6 | 0 | NO CONFLICT |
| R3 +Market | 0/6 | 0 | NO CONFLICT |
| R4 +Temporal | 0/6 | 0 | NO CONFLICT |
| R5 +Execution | 0/6 | 0 | NO CONFLICT |
| R6 +History | 0/6 | 0 | NO CONFLICT |

## Interpretation

- R1 Local only: conflicts indicate local alone insufficient
- R2 +Portfolio: if conflicts drop, portfolio adds explanatory power
- R3 +Market: if further drop, market matters
- R4 +Temporal: remaining horizon
- No reward as feature was used.

## Next

Minimal sufficient is first representation with 0 economic conflicts. If none reach 0, state is not identifiable with current layers.
