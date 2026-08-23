# P7 Residual Valuation Analysis

**Status:** READ-ONLY, 7 failures of M2.1 (16/23)

## Failures

| Seed | Time | True | Pred | Delta | Class | Evidence |
|---|---|---|---|---|---|---|
| 17 d9 | CONTINUE > PLANT | PLANT > CONTINUE | +9961 | portfolio_constraint | {'portfolio_constraint': 'cash 328 low', 'executio |
| 3 d11 | CONTINUE > SELL | SELL > CONTINUE | +1461 | portfolio_constraint | {'portfolio_constraint': 'cash 147 low', 'market_i |
| 15 d12 | CONTINUE > PLANT | PLANT > CONTINUE | +2076 | portfolio_constraint | {'portfolio_constraint': 'cash 257 low', 'market_i |
| 21 d12 | CONTINUE > PLANT | PLANT > CONTINUE | -4529 | portfolio_constraint | {'portfolio_constraint': 'cash 128 low', 'market_i |
| 15 d13 | CONTINUE > PLANT | PLANT > CONTINUE | -3107 | market_interaction | {'market_interaction': 'straw 186 wheat 38', 'exec |
| 15 d13 | CONTINUE > PLANT | PLANT > CONTINUE | +3107 | market_interaction | {'market_interaction': 'straw 176 wheat 38', 'oppo |
| 6 d16 | CONTINUE > PLANT | PLANT > CONTINUE | +1286 | market_interaction | {'market_interaction': 'straw 157 wheat 39', 'oppo |

## Component frequency

- {'portfolio_constraint': 4, 'market_interaction': 3}

## Common patterns

- ['portfolio_constraint', 'market_interaction']

## Unresolved

- 0/7

## Verdict

- **Component portfolio_constraint explains 4/7 — candidate for single addition, but need semantic justification and not force-fit**

## Complexity justification

- Adding component only if it explains ≥3/7 with game-mechanical support and decision impact
