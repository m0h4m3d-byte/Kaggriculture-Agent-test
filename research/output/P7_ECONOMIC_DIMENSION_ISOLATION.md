# P7 Economic Dimension Isolation

**Status:** READ-ONLY, 17 PLANT vs CONTINUE (10 vs 7), no V

## Reversals

- 10 reversal pairs analyzed (CONTINUE>PLANT vs PLANT>CONTINUE)

| Pair | Diffs |
|---|---|
| 3 d2 vs 21 d6 | ['portfolio', 'market', 'temporal'] |
| 3 d2 vs 6 d9 | ['production', 'portfolio', 'market', 'temporal'] |
| 3 d2 vs 21 d5 | ['production', 'portfolio', 'market', 'temporal'] |
| 3 d2 vs 6 d26 | ['production', 'portfolio', 'market', 'temporal'] |
| 3 d2 vs 12 d6 | ['production', 'portfolio', 'market', 'temporal'] |
| 3 d2 vs 6 d8 | ['production', 'portfolio', 'market', 'temporal'] |
| 3 d2 vs 21 d9 | ['production', 'portfolio', 'market', 'temporal'] |
| 17 d6 vs 21 d6 | ['production', 'portfolio', 'market'] |
| 17 d6 vs 6 d9 | ['production', 'portfolio', 'market', 'temporal'] |
| 17 d6 vs 21 d5 | ['portfolio', 'market', 'temporal'] |

## Dimension differences in reversals

- {'portfolio': 10, 'market': 10, 'temporal': 9, 'production': 8}

## Isolated evidence

- No pair with same M1 but different M2 and opposite preference — all reversals differ in multiple dims (production+portfolio+temporal correlated)

## Correlated dimensions

- ['production x temporal (7/10)', 'portfolio x temporal (9/10)', 'market x temporal (9/10)']

## Interaction candidates

- ['production x temporal', 'portfolio x market']

## SELL

- 7 SELL vs CONTINUE, all {'SELL > CONTINUE': 7} — no reversal, not informative for dimension isolation — no reversal, artifact of selection (all had inventory)

## Negative controls (same preference pairs)

- {'production': 11, 'portfolio': 12, 'market': 12} — production differs also in non-reversals, so not unique to reversals

## Verdict

- **PARTIALLY_IDENTIFIABLE — production differs in all reversals but also in non-reversals, not causal alone; need portfolio+temporal interaction**

## Limitations

- 17 states, small sample, dimensions correlated, cannot isolate single causal dim
