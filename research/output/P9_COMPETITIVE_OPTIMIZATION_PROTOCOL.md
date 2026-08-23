# P9 Competitive Optimization Protocol

**Status:** Design Only, no implementation, no optimization

## Baselines

- **Production baseline:** v11 monolith (MarketEngine+FarmPlanner) — 70k-80k
- **Frozen Phase-8:** EconomicState 17-field + M2.1 per-tile + confidence 500 + HOLD no-op — avg 65825 holdout, 86% fallback
- **Research benchmarks:** Ryo/KAWASHIGI clones — for bottleneck diagnosis only, not copying

## Evaluation Sets

- **Development/Diagnostic:** seeds 3,6,12,15,17,21 + 24 targeted — for discovery, frozen now
- **Holdout:** seeds 0,1,2,4,5,7,8,9,10,11 — validated, frozen, not for tuning
- **Final unseen:** seeds 13,14,16,18,19,20,22,23,24,25 — reserved

## Primary Metrics

- mean, median, worst-case, variance, win rate vs benchmark, regression rate vs baseline

## Bottleneck-driven Optimization

```
Benchmark → bottleneck → ONE hypothesis → ONE change → test → independent validation → holdout → keep/revert
```

- One economic mechanism per iteration

## Evidence Hierarchy

1. Game mechanics / deterministic rules
2. Counterfactual evidence
3. Frozen economic model
4. Multi-seed performance
5. Leader replays as behavioral evidence only

## Overfitting Protection

- Development → Independent → Holdout
- No seed-specific, no holdout tuning
- Single-seed improvement ignored

## First Optimization Target

- **Not assumed** — diagnostic first: frozen vs baseline on holdout, split by action class (ECONOMIC/RESOURCE/MOVEMENT) and temporal (early/mid/late), economic vs execution
- Pick **largest recurring bottleneck** with evidence

## Reversion Rule

- Development improves but independent regresses → **revert immediately**

## Scope Control

- No EconomicState rebuild, no V from scratch, no broad rewrite, no seed/day hacks, no replay playback

## Stop Conditions

- No recurring bottleneck → stop
- Revert on regression → stop
- Holdout confirms → next bottleneck

## Next

- After approval, run diagnostic to select first bottleneck, then **one iteration only**
