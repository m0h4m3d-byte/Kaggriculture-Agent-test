# Phase 7.1B.3 — Snapshot vs History Disambiguation

**Status:** READ-ONLY, no V, 732 states, 688 snapshot groups

## Coverage

- Total states: 732
- Total snapshot groups: 688
- Matched groups (≥2 states same snapshot): 21
- Matched pairs: 92
- Groups with action conflict: 4
- Groups without conflict: 17
- Snapshot explainable: 0.81
- History explainable (among conflicts): 0.00
- Unresolved: 0.19

## Verdict

- **C — Hierarchical snapshot (different action types need different partitions) — history helps but not dominant**

## Sample conflicts

| Group size | Actions | Hist sigs differ? | Snap sig |
|---|---|---|---|
| 2 | ["['SOUTH']", "['EAST']"] | False | ((('MELON', 5), ('STRAWBERRY', 44)), 1, 8, 'NW', 12, 2, 1, 7, (5, 3, 4), 3, ('EA |
| 2 | ["['SOUTH']", "['WEST']"] | False | ((('MELON', 21), ('STRAWBERRY', 29)), 5, 1, 'NW', 12, 0, 0, 6, (4, 4, 4), 2, ('D |
| 2 | ["['SOUTH']", "['EAST']"] | False | ((('MELON', 21), ('STRAWBERRY', 31)), 4, 9, 'NW', 12, 0, 1, 7, (4, 4, 4), 3, ('E |
| 2 | ["['SOUTH']", "['WEST']"] | False | ((('MELON', 21), ('STRAWBERRY', 32)), 5, 1, 'NW', 12, 1, 1, 9, (4, 4, 4), 3, ('D |

## Next

No valuation. Snapshot vs history disambiguated.
