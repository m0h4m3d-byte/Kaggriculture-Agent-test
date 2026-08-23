# P9 M2.1 Action Comparison Diagnostic

**Question:** Valuation error or comparison error?

## Results: 6 failures decomposed

| Type | Count |
|---|---|
| A — Valuation Error | 6 |
| B — Action-Comparison Error | 0 |

## Failure Details

| Seed | Day | True | Pred | Cont Future | Plant Future | Wheat Δ | CF Delta | Class |
|---|---|---|---|---|---|---|---|---|
| 17 | 9 | CONTINUE > PLANT | PLANT > CONTINUE | 12200 | 12340 | 140 | 9961 | A_valuation_error |
| 15 | 12 | CONTINUE > PLANT | PLANT > CONTINUE | 9675 | 9815 | 140 | 2076 | A_valuation_error |
| 21 | 12 | CONTINUE > PLANT | PLANT > CONTINUE | 4475 | 4615 | 140 | -4529 | A_valuation_error |
| 15 | 13 | CONTINUE > PLANT | PLANT > CONTINUE | 18620 | 18760 | 140 | -3107 | A_valuation_error |
| 15 | 13 | CONTINUE > PLANT | PLANT > CONTINUE | 18620 | 18760 | 140 | 3107 | A_valuation_error |
| 6 | 16 | CONTINUE > PLANT | PLANT > CONTINUE | 26340 | 26480 | 140 | 1286 | A_valuation_error |

## Key Insight

DOMINANT: Valuation error. Per-tile future production estimates don't match what actually materializes. Existing crop survival, watering compliance, or harvest timing assumptions may be wrong.

## Structural Issue

**Observation:** `V(PLANT) = V(CONTINUE) + Δwheat means the comparison reduces to 'is wheat profitable?'`

**Implication:** The comparison cannot capture execution-dependent outcomes (worker availability, timing, competition for resources between old and new crops)

**Evidence:** Confidence gate test: forcing M2.1 → **-45% regression**, confirming comparison misses execution context.

## Verdict

### A_VALUATION_DOMINANT

If A dominant: M2.1 per-tile estimates need calibration against actual survival rates. This requires targeted investigation beyond this diagnostic.
