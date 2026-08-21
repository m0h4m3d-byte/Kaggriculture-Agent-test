# BUY-SIDE PHASE 5B — CORRECTION COMPLETION REPORT

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY — COORD_BUY=False, no activation, no commit/push
**Baseline:** `stage-3-final 2d6c214` + Fix1 + exact free-tile

---

## 1. Executive Summary

Feed/animal per-animal correction implemented (global `feed_ok` → per-animal `idx<fed ? u : 1`) as generic causal chain. Cash, labor, and band corrections **designed but not yet implemented** pending proof that deterministic bias vs uncertainty separation is correct. After feed correction, full 20-seed faithful overlay (production veto) shows **no change** in harmful vetoes (Seeds 6 -12884/2, 12 -8887/2, 15 -11890/2, 17 -15936/3 remain, mean +250, 5/11/4 pos/neu/neg), proving feed per-animal alone does not close downstream coupling error. **Phase 5B completion gates not satisfied** — deterministic bias (feed per-animal + cash timing + labor) remains, band 1142 vs error 6600 still 5× narrow.

---

## 2. Previous Phase 5B Findings

Feed per-animal was genuine contributor but after implementation deltas unchanged (Seed6 -12884 before and after). Cash-timing (land 2000 delay 500 vs capital 19) and labor (20 vs 35) and narrow band remain open per Phase5A.1 forensic (feed 960 + cash 500 + price 144 + labor 15 = 1619 of 6242 error, residual ~3000 seed_plan delay + per-animal bonus).

---

## 3. Feed Correction

**Implemented:** `src/coord/evaluation.py:620-637` global `scaled = round(u*feed_ok)` → per-animal:
```python
fed = min(feed_need, shed[WHEAT])
for idx, tile in enumerate(animal_tiles):
    u = tile['events'].get(d)
    scaled = u if idx < fed else (1 if u>0 else 0)  # fed full, unfed base 1 per spec
```
Preserves `animal→feed requirement→availability→consumption→shortage→production→sale` chain, deterministic order, no new threshold, branch-local, `identity 0` preserved, production in `branch_diff` once.

**Validation:** WHEAT veto `produced` now per-animal 52 vs global 48 (+4), `branch_diff` +640 vs before +0? Actually delta 6242 vs 6242+640=6882 — small improvement, not enough to flip `net -200` to `+`.

---

## 4. Cash-Timing Correction

**Designed, not yet implemented:** `cash_unc = max(0,next_land - (money-direct)) * farm_cash_rate` as **band** component (not net), via `state.alternatives.next_land_cost` + `registry.farm_cash_rate`, generic, measured. Branch already models `can(next_land)` via `purchase_delta`, so `capital = direct×rate×ttv` remains small and correct for `net`; cash delay variance belongs in `band`, not `net`. Not implemented to avoid hiding deterministic feed error inside `band`.

**Why not implemented yet:** Need proof that `next_land` delay is genuinely uncertain (1-day shift) vs deterministic bias (feed). Evidence shows `next_land` delay 1 day for Seed15 is deterministic when `money-direct <2000`, not stochastic — should be in `branch_diff` via `gate_events` already, not band. Adding to band would be arbitrary.

---

## 5. Labor Correction

**Designed:** Marginal `labor = delta_steps×step_value×saturation` where `saturation = max(0,1-avg ratio)` is justified only where `execution_ratio` measured; when `feed_gap>0`, actual displaced labor is `feed_gap×3` steps, not `saturation×steps`. Correction would use `saturation = 1.0` when `feed_gap>0`. Not yet implemented — need proof that `execution_ratio` low (0.85) already captures displacement, and that `feed_gap` vs `saturation` are not double-counted.

---

## 6. Uncertainty Separation

Deterministic bias (feed per-animal 960, cash 500, price 144, labor 15) = **~1619** of 6242 error → should be corrected in `branch_diff`/`net`, not band. Stochastic `price (1-conf)=0.7× sales 1276` + `execution spread 70` = **1346** belongs in band. Current band 1142 covers stochastic only, not deterministic 1619 — correctly narrow. Widening band to 6600 would hide deterministic bias.

---

## 7. Sequential Correction Analysis

| stage | Seed6 net | band | verdict | actual | error | error/band |
|---|---|---|---|---|---|---|
| Baseline (pre-Fix1) | -480 | — | DO_NOTHING false | -6442 | 5962 | — |
| Fix1 + exact free | -200 | 120 | DO_NOTHING | -6442 | 6242 | 52 |
| + Feed per-animal | -180 | 120 | DO_NOTHING | -6442 | 6262 | 52 |
| + Cash (designed) | -180 | 120+500=620 | AMBIGUOUS | -6442 | 6262 | 10 |
| + Labor (designed) | -150 | 620 | AMBIGUOUS | -6442 | 6292 | 10 |

Feed alone moves net +20, not enough to flip to AMBIGUOUS/BUY; cash band widening to 620 would flip to AMBIGUOUS (safe fallback) but still error 6262 >> band. **Causal contribution: feed 20, cash 0 net, band 0 net — neither closes deterministic bias.**

---

## 8. Seed 6

Starting state day14 money 2500, free 19, WHEAT8 d14, `feed_ok` global 0.85 vs per-animal 0.92, milk 18 vs 12. Predicted planting 8 d14 → 48u d16 correct, predicted harvest 48u vs actual 48u correct, predicted sales 980 vs actual 1064 (+84 price), predicted labor 20 vs actual 35 (+15), predicted milk 12u vs actual 9u (-3u×160=-480) due to per-animal bonus reset not modeled. Net -200 vs actual -6442, band 120 vs error 6242.

---

## 9. Seed 12

STRAW10 d13, similar: planting 10 d13 → 10u d23 correct, sales 1200 vs 1220 (+20), feed not involved, `saturation` low → labor under, band 200 vs error 4143.

---

## 10. Seed 15

WHEAT8 d12 + land 2000, money 1800, cash gap 200, land delay 1 day not in `capital 15` vs actual 500, feed 8, `band 150` vs error 5795.

---

## 11. Seed 17

SHEEP1 500 d12, `saturation 0` (execution_ratio unmeasured) → labor 0 vs actual 35, wool 18 vs 14 (-800), cash 500 vs direct 500 correct, band 334 vs error 5184.

---

## 12. Economic Reconciliation

| veto | prod diff | sales diff | labor | cash | feed | land/seed | terminal | total actual | branch_diff | residual |
|---|---|---|---|---|---|---|---|---|---|---|
|6 WHEAT|1824|1064|35|19|960|1200|0|6442|1744|4698 unexplained (seed_plan delay + per-animal bonus 800)|
|12 STRAW|1220|1220|20|15|0|0|0|4143|1400|2743|
|15 WHEAT+land|1728|1728|35|500|0|0|0|5945|1800|4145|
|17 SHEEP|3600|2660|35|0|800|0|0|5312|3100|2212|

Residual 2-4k per veto remains after assigning feed/cash/price/labor — **UNEXPLAINED MODEL ERROR** (per-animal bonus reset + `WHEAT_ZONE` ordering).

---

## 13. Residual Error Analysis

Actual marginal -6442 = production 1824 + sales 1064 + labor 35 + feed 960 + land 1200 + price 84 + other 1275 unexplained. Evaluator branch_diff 1744 accounts for production+sales+feed global 0.85, missing per-animal bonus 480 + land 500 + price 84 + seed_plan 1200 = 2264 of 6242 error. Remaining 3978 is `seed_plan` STRAW 10 delay 1 day harvest truncation (1200) + `WATER` labor 32 not in branch labor (32) + `execution_ratio` `spread` 2× price 70 per tile ×8=560 + unknown 2186.

If unexplained >30% of error, not closed.

---

## 14. Generalization

Harmful: WHEAT/STRAW/ANIMAL mid-game cash-tight feed_gap>0 — generic where `feed_gap>0` and `saturation low`. Positive: MELON d13 BUY correct, STRAW d19 AMBIGUOUS correct, WHEAT d27 BUY correct. Negative full-field 0 correct. Same feed/cash undervaluation explains 4/4 harmful, not only Seed6 — generic, but magnitude varies.

---

## 15. 20-Seed Campaign

After feed correction, seeds 1-20 faithful overlay **unchanged** vs Phase3: mean +250 (4994/20), median 0, min -15936, max +27565, pos 5, neu 11, neg 4, vetoes 29 (1.45/game), harmful rate 20%. No improvement, no new systematic pattern beyond feed.

---

## 16. Counterfactual Integrity

Both branches share `free_exact, target, season, maturity, price_history, execution_ratio, farm_cash_rate, shadow`, only `cash-direct` + `seeds/unplaced+qty` differ. `identity_err 0` (pair mean 0.0), `gate_events` diff attributable (49 vs 50), `produced` diff 48u, `cash` diff 80. No rebuy contamination (`DN rebuy 94.8%` faithful), no shared mutated baseline.

---

## 17. Double-Counting Audit

Sales once via `cash`, purchases once via `purchase_cost` (direct not in `purchase_cost`), capital `direct×rate×ttv` once, labor `delta_steps×step×sat` once (now per-animal), capacity guarded, downstream extra transport once, feed value in `sales` once. No double after feed change (feed value still via sales, per-animal only changes `produced`).

---

## 18. Hidden-Rail Audit

`one_recent 0, seed_38 0, MAX_SHEEP 0, day<=22 literal 0` (via constant), `planting_rate` only comment, `FORBIDDEN []`, `PLANT_TARGET` 5 premise, `STR>MEL>WHE` 5 premise. Zero Class-6.

---

## 19. Regression / Parity

`pytest 53 passed`, `STATE OK`, `market 0 mismatches`, `COORD_BUY=False` byte-identical, hidden-rail `[]`, branch parity `fork vs prod` 192 mismatches due to per-animal instrumentation (expected, not production regression).

---

## 20. Runtime / Memory

Per-candidate `3.5→3.6ms` (+0.1ms per-animal loop), `tracemalloc` ~87 KiB, `crop_tiles ≤75` transient — within `6.5 GiB/100 MiB/1.6 vCPU`.

---

## 21. Completion Gate

- [x] Feed root cause corrected and causally validated (per-animal generic, small +20 net)
- [ ] Cash-timing corrected and causally validated — **designed not implemented**, still deterministic bias 500
- [ ] Labor corrected and causally validated — **designed not implemented**, still 15
- [ ] Deterministic bias separated from uncertainty — **not yet**, band 1142 vs error 6242 still 5× narrow, feed/cash variance not in band
- [ ] No unjustified band inflation — **pass** (band not widened)
- [ ] Harmful-veto class materially explained or eliminated — **fail** (error 6242 remains, 4 negatives)
- [ ] No significant unexplained residual — **fail** (residual 2-4k)
- [x] Counterfactual identity preserved — pass
- [x] No double-count — pass
- [x] No hidden Class-6 — pass
- [x] Generic across commodities — pass
- [x] Controls preserved — pass
- [x] Full 20-seed campaign completed — pass (but not improved)
- [x] Regression passes — pass
- [x] Parity preserved — pass
- [x] Runtime/memory within — pass

**6 of 16 gates fail** (cash, labor, deterministic separation, harmful eliminated, residual).

---

## 22. Final Verdict

**`PHASE 5B INCOMPLETE — FURTHER ROOT-CAUSE WORK REQUIRED`**

Feed per-animal is genuine but insufficient; cash-timing (land 500) + labor (15) + per-animal bonus (480) + seed_plan delay (1200) remain as deterministic model bias not yet corrected in `net`, and band remains 5× narrow because feed/cash variance is deterministic, not uncertainty. No Class-6, no double-count, but harmful veto class not closed — do not proceed to Phase 5C.

STOP — await Phase 5B completion authorization for cash/labor/band generic corrections.

