# P7 Economic Valuation Discovery

**Status:** READ-ONLY, no src/, 24 states

## Candidate components

- ['Immediate', 'Future production', 'Portfolio opportunity cost', 'Temporal/horizon', 'Market realization', 'SELL vs HOLD', 'Interactions']

## Model sequence vs counterfactual

| Model | Correct | Total |
|---|---|---|
| M1_Immediate | 9 | 23 |
| M2_Future | 10 | 23 |
| M3_Portfolio | 10 | 23 |
| M4_Temporal | 10 | 23 |
| M5_Market | 10 | 23 |
| M6_SELL | 10 | 23 |

## Supported

- ['Future production']

## Unsupported

- ['Portfolio, Temporal, Market did not improve over M2 in this sample']

## SELL

- SELL immediate value dominates; HOLD has overflow risk but not enough to flip in sample (7 SELL>CONTINUE all predicted correctly by M1)

## Verdict

- **M2_Future production is minimal sufficient; additional components not supported by current evidence (but not proven unnecessary)**

## Limitations

- 24 states, small sample, future production heuristic, no interaction testing
