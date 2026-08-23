# Phase 7.1B.2 — Residual Counterexample Analysis

**Status:** READ-ONLY, no V, 9 residual groups where full abstraction still had different actions

## Per-group analysis (9 groups)

| Group | Actions | Diffs | Deps |
|---|---|---|---|
| 0 | ["['EAST']", "['SOUTH']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |
| 1 | ["['EAST']", "['COLLECT_FERTILIZER']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |
| 2 | ["['SOUTH']", "['FEED']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |
| 3 | ["['COLLECT_FERTILIZER']", "['CARE']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |
| 4 | ["['FEED']", "['WEST']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |
| 5 | ["['WEST']", "['SOUTH']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |
| 6 | ["['SOUTH']", "['COLLECT_FERTILIZER']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |
| 7 | ["['SOUTH']", "['EAST']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |
| 8 | ["['PLACE', 'FERTILIZER', 4]", "['EAST']"] | ['market_inventory', 'worker_position', 'worker_hands', 'geometry'] | ['market_dependency', 'worker_dependency', 'path_dependency', 'geometry_dependency', 'execution_dependency', 'other_dependency'] |

## Clustering

- Dep counts (in 9): {'market_dependency': 9, 'worker_dependency': 9, 'path_dependency': 9, 'geometry_dependency': 9, 'execution_dependency': 9, 'other_dependency': 9}
- Neg controls (in 50 non-residual): {}

## Verdict

- **B/C — Missing dimension market_dependency explains 9/9, but not uniform → hierarchical**

## Interpretation

- If B: add that dimension to abstraction.
- If C: need conditional/hierarchical state (different rules per action type).
- If D: need history/trajectory, not snapshot — strongest discovery.

## Next

No valuation. Verdict determines whether to add dimension, hierarchical model, or trajectory model.
