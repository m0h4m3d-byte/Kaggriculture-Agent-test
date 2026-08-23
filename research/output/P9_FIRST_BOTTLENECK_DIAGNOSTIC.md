# P9 First Bottleneck Diagnostic

**Status:** READ-ONLY, no src changes, 10 holdout seeds

## Baseline comparison

| Seed | Frozen | Ryo | Gap |
|---|---|---|---|
| 0 | 71247 | 54329 | -16918 |
| 1 | 62668 | 52836 | -9832 |
| 2 | 71914 | 45526 | -26388 |
| 4 | 81539 | 60326 | -21213 |
| 5 | 57100 | 59255 | +2155 |
| 7 | 44955 | 49693 | +4738 |
| 8 | 64983 | 50052 | -14931 |
| 9 | 64920 | 45470 | -19450 |
| 10 | 70613 | 41909 | -28704 |
| 11 | 68313 | 46182 | -22131 |

## Bottleneck ranking (by gap)

| Rank | Bottleneck | Gap |
|---|---|---|
| 1 | SELL timing and market realization (B1 mechanics, 10/turn cap, price at execution) | n/a |

## Selection reason

- From 7.1C.6, SELL vs HOLD reversals and 99% shed/sell pressure, but no independent market isolation — need targeted SELL timing test
- Recurring, meaningful, testable, not seed-specific, observable-state

## Recommended single hypothesis

- If SELL timing is bottleneck, hypothesis: SELL_NOW vs HOLD decision should use current price vs expected future price with deterministic B1 cap, not just immediate shed*price

## Limitations

- Holdout 10 seeds, Ryo may not be optimal, SELL vs PLANT still correlated
