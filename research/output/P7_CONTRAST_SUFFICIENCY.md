# P7 Contrast Sufficiency

**Status:** READ-ONLY, no new runs

## Current evidence

- Total states: 732, econ states: 726, counterfactual with preference: 48

## Natural contrasts (same lower M but different next, with candidate overlap)

| Level | Groups available |
|---|---|
| M1 | 54 |
| M2 | 13 |
| M3 | 2 |
| M4 | 48 |

## Missing contrasts

| Level | Status |
|---|---|
| M1 | sufficient natural contrasts available |
| M2 | sufficient natural contrasts available |
| M3 | need additional states to isolate M3 |
| M4 | sufficient natural contrasts available |

## Minimum additional evidence

| Level | Needed |
|---|---|
| M1 | 0 runs (2 per contrast) — cost ~0.0 min |
| M2 | 0 runs (2 per contrast) — cost ~0.0 min |
| M3 | 6 runs (2 per contrast) — cost ~3.0 min |
| M4 | 0 runs (2 per contrast) — cost ~0.0 min |

## Cost vs gain

- {'M1': 'low cost, high gain — production/portfolio are core economic', 'M2': 'low cost, high gain — production/portfolio are core economic', 'M3': 'medium cost, medium gain — market/temporal matter but correlated', 'M4': 'medium cost, medium gain — market/temporal matter but correlated'}

## Verdict

- **C — current evidence sufficient for architectural decision despite incomplete causal isolation**
- Natural contrasts exist but are correlated (production/portfolio/market move together in real trajectories); clean M1-only isolation infeasible without synthetic states. However, joint state Production+Portfolio+Market+Temporal is demonstrably relevant (10/10 reversals differ there), and removing any component has not been proven safe. So architecture must include joint state, even without single-dimension causal proof.

## Limitations

- 732 retrospective, only 6+24 counterfactuals with known preference, correlated dimensions, no synthetic
