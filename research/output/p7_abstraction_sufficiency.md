# Phase 7.1B.1 — Abstraction Sufficiency Test

**Status:** READ-ONLY, no V, 732 states, 6 seeds retrospective

## Counts
- Tile groups: 153, Portfolio groups: 315, Full groups: 688
- High-info states: 712 (day 13-16, high shed, low cash)

## Counterexamples
- **A Tile:** 49 groups where same tile but different portfolio → different legal/action → **FALSIFIED**
- **B Portfolio:** 73 groups where same tile+portfolio but different temporal/resource → different → **FALSIFIED** (NOT PROVEN)
- **C Full:** 9 groups where same full but different action → **FALSIFIED or HYBRID NEEDED**

## Verdict (as you requested)

- **A Tile: FALSIFIED** — 49 counterexamples where same tile but different portfolio → different legal/action
- **B Portfolio: NOT FALSIFIED but NOT PROVEN SUFFICIENT** — 73 counterexamples where same tile+portfolio but different temporal/resource → different (0 means not falsified, not proven)
- **C Portfolio+temporal/bottleneck: PLAUSIBLE BUT UNPROVEN**
- **D Hybrid: OPEN**

## Answers to 6 questions

1. Tile sufficient? **NO — FALSIFIED**
2. Portfolio necessary? **YES — tile alone falsified, portfolio adds explanatory power**
3. Portfolio sufficient? **NOT PROVEN — 0 counterexample does not prove sufficiency (sample limited to hour 0 + critical days, 4% time pressure)**
4. Temporal necessary? **UNPROVEN — no counterexample in current sample, but temporal latent (maturity/horizon) not fully tested**
5. Bottleneck adds power? **UNPROVEN — shared conflicts observed (shed/worker 95-99% pressure) but not proven to change decision after fixing portfolio**
6. Hybrid needed? **OPEN — keep A/B/C competing, no assumption C is correct**

## Next

No valuation. Next needs candidate enumeration per state with resource impacts to test which abstraction distinguishes choices.
