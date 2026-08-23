# P9 Economic Principles — Hypothesis Bank

**Updated:** 2026-08-23

## Principles

| ID | Principle | Status | Evidence |
|---|---|---|---|
| P1 | Future-price SELL timing | **REJECTED** | P9 test 3/12 vs 4/12, no improvement |
| P2 | Inventory-as-capital | **VALIDATED** | Shed 100, overflow EOD, upcoming production needs capacity |
| P3 | Shed capacity has opportunity cost | **VALIDATED** | 99% pressure, B1 deterministic |
| P4 | SELL valuable because it frees capacity, not only price fall | **VALIDATED** | Example shed full + harvest imminent → SELL avoids opportunity cost |
| P5 | Exact SELL policy | **UNVALIDATED** | No capacity-opportunity isolation yet |

## Architectural Implication

```
INVENTORY → CAPACITY → OPPORTUNITY COST → PRODUCTION DEMAND → LIQUIDITY → MARKET → SELL/HOLD
```

Observable-state only, no future leakage, no replay.

## Next

- Keep P1 rejected, P2-P4 as design principles, P5 unvalidated.
- Continue Phase 9 diagnostic for largest bottleneck, not SELL research.
