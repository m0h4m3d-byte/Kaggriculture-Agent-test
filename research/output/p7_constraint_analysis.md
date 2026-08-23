# Phase 7.1B — Constraint & Abstraction Validation

**Status:** READ-ONLY, no V, no ranking, 732 states (122/seed)

## Pressure summary (states where resource is required by a legal candidate)

| Resource | Pressured states | Fraction |
|---|---|---|
| cash_pressure | 732 | 1.00 |
| shed_pressure | 726 | 0.99 |
| sell_cap_pressure | 726 | 0.99 |
| worker_pressure | 698 | 0.95 |
| seed_pressure | 530 | 0.72 |
| field_pressure | 530 | 0.72 |
| feed_pressure | 296 | 0.40 |
| time_pressure | 30 | 0.04 |

## Abstraction sufficiency (heuristic)

- Tile groups: 41, insufficient: 14
- Portfolio groups: 229, insufficient: 0
- Tile insufficient in 14 groups where same tile but different portfolio → different action. Portfolio insufficient in 0 groups where same portfolio but different time → different action. Suggests Tile alone insufficient; Portfolio+temporal may be needed.

## Dependency matrix

See JSON `dependency_matrix` — 12 actions × 8 resources, reversible/deadline annotated from kaggriculture.py.

## Integrity

- legal_farm/market derived from game rules (tiles, seeds, cash, shed, money, hands) — not from planner filtering. Verified: PLANT requires tile None + seeds>0 (kaggriculture.py:404), WATER requires PLANT + not watered_today, HARVEST requires yield>0 + age>=first_yield_day, etc. This is GAME_LEGAL, not planner's job queue.
- Can reconstruct legal set without outcome? YES — all inputs are state_before hour 0, no future reward/shed used
- Leakage: PASS — no B outcome in pressure/conflicts; all from state_before

## Verdict

ACTION → RESOURCE IMPACT extracted. No single resource dominates; shared conflicts present. Tile alone insufficient in 14 groups. Next: enumerate candidates per state and test which abstraction can distinguish choices (still no V).
