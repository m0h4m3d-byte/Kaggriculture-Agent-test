# P7 Economic Model Discovery

**Status:** READ-ONLY, no src/, 6 seeds day 13 economic decision (WHEAT vs STRAWBERRY)

## H45conv critical test (s17 positive vs s21 negative)

| Seed | Delta | Observed pref |
|---|---|---|
| 3 | +1124 | TRANSITION |
| 6 | +2678 | TRANSITION |
| 12 | -760 | CONTINUE |
| 15 | +1777 | TRANSITION |
| 17 | +2656 | TRANSITION |
| 21 | -6218 | CONTINUE |

## Model comparison (counterfactual consistency)

| Model | Correct | Details |
|---|---|---|
| A_Independent | 2/6 correct (pred vs observed h45conv) | A_Independent |
|  seed 3: pred CONTINUE vs obs PLANT_WHEAT (+1124) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 6: pred CONTINUE vs obs PLANT_WHEAT (+2678) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 12: pred CONTINUE vs obs CONTINUE (-760) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 15: pred CONTINUE vs obs PLANT_WHEAT (+1777) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 17: pred CONTINUE vs obs PLANT_WHEAT (+2656) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 21: pred CONTINUE vs obs CONTINUE (-6218) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
| B_Portfolio | 2/6 correct (pred vs observed h45conv) | B_Portfolio |
|  seed 3: pred CONTINUE vs obs PLANT_WHEAT (+1124) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 6: pred CONTINUE vs obs PLANT_WHEAT (+2678) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 12: pred CONTINUE vs obs CONTINUE (-760) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 15: pred CONTINUE vs obs PLANT_WHEAT (+1777) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 17: pred CONTINUE vs obs PLANT_WHEAT (+2656) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
|  seed 21: pred CONTINUE vs obs CONTINUE (-6218) vals {'CONTINUE': 480, 'PLANT_WHEAT': 140} |
| C_Portfolio_temporal | 2/6 correct (pred vs observed h45conv) | C_Portfolio_temporal |
|  seed 3: pred CONTINUE vs obs PLANT_WHEAT (+1124) vals {'CONTINUE': 960, 'PLANT_WHEAT': 140} |
|  seed 6: pred CONTINUE vs obs PLANT_WHEAT (+2678) vals {'CONTINUE': 960, 'PLANT_WHEAT': 140} |
|  seed 12: pred CONTINUE vs obs CONTINUE (-760) vals {'CONTINUE': 960, 'PLANT_WHEAT': 140} |
|  seed 15: pred CONTINUE vs obs PLANT_WHEAT (+1777) vals {'CONTINUE': 960, 'PLANT_WHEAT': 140} |
|  seed 17: pred CONTINUE vs obs PLANT_WHEAT (+2656) vals {'CONTINUE': 960, 'PLANT_WHEAT': 140} |
|  seed 21: pred CONTINUE vs obs CONTINUE (-6218) vals {'CONTINUE': 960, 'PLANT_WHEAT': 140} |
| D_Portfolio_temporal_shadow | 2/6 correct (pred vs observed h45conv) | D_Portfolio_temporal_shadow |
|  seed 3: pred CONTINUE vs obs PLANT_WHEAT (+1124) vals {'CONTINUE': 960, 'PLANT_WHEAT': 120} |
|  seed 6: pred CONTINUE vs obs PLANT_WHEAT (+2678) vals {'CONTINUE': 960, 'PLANT_WHEAT': 120} |
|  seed 12: pred CONTINUE vs obs CONTINUE (-760) vals {'CONTINUE': 960, 'PLANT_WHEAT': 120} |
|  seed 15: pred CONTINUE vs obs PLANT_WHEAT (+1777) vals {'CONTINUE': 960, 'PLANT_WHEAT': 120} |
|  seed 17: pred CONTINUE vs obs PLANT_WHEAT (+2656) vals {'CONTINUE': 960, 'PLANT_WHEAT': 120} |
|  seed 21: pred CONTINUE vs obs CONTINUE (-6218) vals {'CONTINUE': 960, 'PLANT_WHEAT': 120} |

## SELL

- SELL_NOW vs HOLD deterministic per B1 (cap 10, order matters, price at execution). No probability model.

## Verdict

- Best counterfactual: A_Independent — but must check if simpler model also explains. If A and C both 4/6 correct, choose A (simpler).
- Minimal sufficient: check if simplest model that explains s17/s21 flip is sufficient — complexity penalty applied.

## Next

Stage 0 design → Stage 1 frozen evaluation on 732 retrospective → Stage 2 freeze → Stage 3 unseen
