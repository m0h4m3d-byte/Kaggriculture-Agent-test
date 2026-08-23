# P9 Bottleneck Selection — Round 2

**Context:** M2.1 CLOSED, SELL timing REJECTED, confidence gate NOT_SUPPORTED

## Candidates Evaluated & Eliminated

| Candidate | Why eliminated |
|---|---|
| Crop composition / market-responsive planting | Requires valuation (M2.1 closed) |
| Animal management | Phase 5 experiments reverted with losses |
| Land expansion timing | Already handled by v11 cash gates |
| Labor allocation / hiring | v11 hiring law tested against alternatives; alternatives crashed |
| SELL timing / capacity | Two experiments rejected |

---

## Selected: Strawberry Harvest Completion (d10-16 window)

### Evidence

- **Strawberry = 30% of leader revenue** ($34,651 from Phase 6)
- `planner.py:139-145` — HARVEST prio=2 same as WATER/PLANT
- Nearest-tie dispatcher means harvests compete equally with maintenance
- During d10-16, workers must: water ~50 plants + harvest mature strawberries + feed animals
- Missing a strawberry harvest delays revenue and risks decay at max_lifespan

### One Hypothesis

> Prioritizing HARVEST of ready strawberry tiles above WATER/PLANT during the finite harvest window (d10-16) will increase captured yield without harming baseline, because deferred watering/planting can catch up but missed harvest windows cannot be recovered.

### Test Design — ONE change

```
Change: STRAWBERRY + day∈[10,16] + yield_units>0 → prio = 1 (instead of 2)
Scope: ONE condition in existing job queue
```

| Stage | Seeds | Compare Against |
|---|---|---|
| Development | 3,6,12,15,17,21 | [78430, 80705, 76742, 76664, 58883, 77526] |
| Independent | 30-34 | Frozen Phase-8 results |
| Holdout | 0,1,2,4,5,7,8,9,10,11 | P8 avg 65825 |

### Success Criteria

| Criterion | Threshold |
|---|---|
| Dev mean improvement | ≥ +$1000 |
| No seed collapse | No seed drops >$3000 below own baseline |
| Holdout non-regression | Avg ≥ 65000 |
| Mechanism verification | Strawberry sell units increase |

### Revert If

Any development seed regresses >$3000 OR independent validation shows regression.

---

## Strict Stop Rule

If this ALSO fails → `NO_ACTIONABLE_BOTTLENECK` within current architecture. We accept frozen performance and move to submission.
