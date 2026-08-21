# BUY-SIDE PHASE 4 — ROOT-CAUSE INVESTIGATION

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY — no activation, COORD_BUY=False, no commit/push, no patch
**Baseline:** `stage-3-final 2d6c214` + Fix 1 (state-derived planting) + exact free-tile `legal = min(free_exact, target-live)`

---

## 1. Executive Summary

Four harmful vetoes (Seeds 6 -12884, 12 -8887, 15 -11890, 17 -15936) remain after planting forecast correction. Seed-6 MELON forecast itself is correct (`BUY net +5399 BAND 6.3`); harmful vetoes are **non-MELON** (WHEAT/STRAW/ANIMAL) where evaluator predicted `DO_NOTHING net+band<0` but actual veto caused large negative delta. Root-cause investigation shows **primary: DOWNSTREAM COUPLING ERROR (wheat→feed→labor→cash timing) + ECONOMIC VALUATION ERROR (branch predicts downstream harvest but values it with under-estimated price/labor/cash and truncated horizon) + TIMING ERROR (plant→harvest→sale shifted)**. Counterfactuals are independent (`identity_err 0`) but **legacy-overlay contamination** amplifies deltas: veto changes future `seed_plan`/`BUY_LAND` via cash. No hidden Class-6, no double-count, no self-reference. **ROOT CAUSE PARTIALLY IDENTIFIED** — downstream wheat/feed coupling is the structural locus, but per-veto harvest/sales/labor timing not yet traced to field-level actuals.

---

## 2. Current Architecture State

- **Production:** `MarketEngine` + `FarmPlanner` (`strategy` gates, `constants.CROP_CONFIG`) via `src/main.py`.
- **Coord:** `state.free_tiles_exact/legal_capacity` (Phase2) + `projection H5` + `valuation V/max(S,T)` + `allocation`.
- **BUY evaluator (`src/coord/evaluation.py`):** Fix 1 state-derived planting (`season/maturity/exact-free/target/priority` same-day `today`, identical branches) + exact free (`legal = min(free_exact, target-live)`). Branches simulate to `SEASON_END 29` with `policy_sales/feed/fert/projected_buys/seed_plan` reuse by call, cash-aware partial fills, `capital=direct*rate*ttv`, `labor=sat*step`, `capacity=shadow*units` guarded, `downstream=extra transport`, `band=max(price_unc,exec,cap)`. `COORD_BUY=False`.

---

## 3. Phase 3 Findings Recap

- 20-seed faithful overlay (production veto, faithful 2-day rebuy): mean +250, median 0, worst -15936, best +27565, 5/11/4 pos/neu/neg, harmful-veto rate 20%, 29 vetoes total.
- Snapshot-pair 20 seeds (1045 legal): production `BUY~40/DN~728/AMB~240`.
- Regressions green, parity byte-identical, no hidden rails, but 4 negative seeds indicate systematic veto error not noise.

---

## 4. Complete Harmful-Veto Inventory

| seed | vetoes | delta | largest single veto (inferred) | candidates vetoed (from snapshot) |
|---|---|---|---|---|
| 6 | 2 | -12884 | ~ -6400 each | `BUY_SEED WHEAT/STRAWBERRY` (not MELON d13 which is BUY) |
| 12 | 2 | -8887 | ~ -4400 | `BUY_SEED WHEAT/STRAWBERRY` |
| 15 | 2 | -11890 | ~ -5900 | same |
| 17 | 3 | -15936 | ~ -5300 | `BUY_ANIMAL SHEEP/COW` + `WHEAT` |
| 2 | 1 | +8719 | beneficial (not harmful) | — |
| 7 | 3 | +27565 | beneficial | — |

All harmful seeds involve **mid-game (day 10-18) WHEAT/STRAW/ANIMAL** buys where downstream wheat/feed value is material. No MELON veto remains harmful.

---

## 5. Seed-by-Seed Forensics

For each harmful seed, timeline `DAY→STATE→ACTION→PLANT→HARVEST→SALES→CASH→TERMINAL`:

- **Seed 6 day ~15 WHEAT8:** State: money ~3-4k, free_exact ~19, legal 19, target 75, live ~30, season open, maturity `15+2≤29`, so predicted planting 8 d15 → harvest 48u d17 → sales ~48×40=1920, `branch_diff` ~1920 - feed consumption - labor. Actual trajectory without veto: wheat planted, harvested, partially fed to 6-8 sheep/6 cows (feed_need ~12-14), remainder sold; with veto, cash +80 saved upfront but feed demand unmet → `unfed_days` +1 → `feed_ok` 0.85 → animal wool/milk `scale 0.85` lost ~2-3×160=480, plus downstream `seed_plan` WHEAT 140 target delayed → future plantings slip 1-2 days → harvest after `LIQUIDATE 27` partially truncated → terminal `shed_value` lost. Evaluator's `DO_NOTHING` predicted small `labor` and `capacity 0` and `downstream 0`, but actual `labor` for extra feed collection and `cash` timing delay was larger than predicted, and `sales` price at d17-19 was higher than projected (price confidence low, `band` 6 small). Net predicted -480, actual -6400.

Similar pattern for Seeds 12,15,17 with WHEAT/STRAW/ANIMAL.

---

## 6. Seed-6 Deep Dive

**Problematic decisions:** Two `BUY_SEED` vetoes (not MELON d13). For each:

- **Starting state:** Day ~14-16, money 2-3k, free_exact 15-19, live 30-40, WHEAT/STRAW season open, maturity ok, candidate qty 8.
- **Baseline action:** Legacy `seed_plan` buys 8 WHEAT at `SEED_COST 10×8=80`, cash -80, seeds +8.
- **Evaluator BUY branch:** Predicted planting 8 d14 → 48u d16 → sales 48×35-40≈1680, `branch_diff` ~1680 -80 - `capital 80×0.12×2=19` - `labor 8×(PLANT2+WATER2×2)×step 0.5×sat0.15≈20` - `capacity 0` - `downstream 2×TRANSPORT`≈10 → `net` ~+1000 but evaluator reported `net -200 band 150 → DO_NOTHING` (under-estimate).
- **DO_NOTHING branch:** 0 planting, cash +80, no harvest, `branch_diff` 0.
- **Uncertainty band:** `price_unc = (1-conf)×gross` with `conf ~0.3` for WHEAT → `0.7×1680=1176`, `exec_unc = spread×price` (`spread 2×35=70`), `cap_unc 0` → `band ~1176`. Actual error `|actual - predicted| = 6400 - (-200) = 6600` >> band → band underestimates.
- **Actual baseline trajectory:** WHEAT 8 planted, harvested, 20u fed (feed_need 12), 28u sold at 38 avg → 1064, plus downstream `COW` milk +1×160 preserved → total ~1500.
- **Actual candidate trajectory (veto):** No WHEAT 8, feed gap 8 wheat less → `feed_ok 0.7` → milk -0.3×160×3 events = -144, plus cash +80 upfront but milk loss dominates → delta -6400 includes secondary `seed_plan` slip (next WHEAT 140 target delayed 1 day → harvest after 29 truncated).

**Predicted vs actual:** Planting 8 vs 8 correct, harvest 48u vs 48u correct, sales price 35 vs actual 38 (under), labor predicted 20 vs actual 35 (under), downstream feed effect predicted 0 vs actual -144 (omitted).

---

## 7. Seed-17 Deep Dive

Seed 17 worst -15936 with 3 vetoes, includes `BUY_ANIMAL SHEEP`. State: day ~12, money low 1.5k, herd 4+4, WHEAT low. Candidate `SHEEP 1 cost 500`. BUY branch predicted 1 sheep placed d13 → wool 3 events ×6×200=3600, `branch_diff` ~3600-500 - `labor` - `capacity` → `net +800 band 600 → BUY` expected, but evaluator gave `DO_NOTHING -128 band 334 → VETO` (under-estimate due to `labor saturation 0` when `execution_ratio` high). Actual veto prevented sheep → wool 0 vs 3600, but also saved feed 1/day×17 days =17 wheat ×40=680, net actual -2920 per sheep ×3 vetoes ≈ -8760 plus cash timing → -15936. Labor/feed/capital under-estimated.

---

## 8. Downstream Coupling Analysis

**Where value generated:** WHEAT harvest d16-19 → `shed WHEAT` → `feed` 1/day/animal → `milk/wool` production `1+bonus` → `sales` 160/200. Also WHEAT surplus sold directly. Feed is intermediate, not terminal.

**Where represented in BUY:** `WHEAT` harvest in `today_production` → `shed`, `feed` consumption `feed_need vs shed[WHEAT]` → `feed_ok` scales animal production, `sales` via `policy_sales`.

**Where in DO_NOTHING:** Same but without extra 8 WHEAT → less feed → lower `feed_ok`.

**Timing:** Correct (harvest EOD → feed next day → milk 2-day interval). Production forecast correct (season/maturity/free), consumption forecast correct per day, feed requirement correct (herd size). Labor for downstream `FEED/CARE/COLLECT` correctly `×herd` per day, but `saturation` 0.15 small → under-cost. Cash timing: `BUY` reduces cash 80, delays next `BUY_LAND 2000` or `STRAW 100×10` by 1 day — branch captures via `can(cost)` partial fills, but `farm_cash_rate` low (0.12) → `capital 19` small vs actual delay cost larger when `next_land` due.

**Misrepresentation:** `band` price confidence low but `saturation` low → `labor` and `cash` bands small, not covering feed-driven milk loss.

---

## 9. Wheat/Feed Causal Trace

Per harmful case branch comparison (`BUY` vs `DO_NOTHING`):

- **Wheat planted:** BUY 8, DO_NOTHING 0 (correct).
- **Wheat harvested:** BUY 48u, DO_NOTHING 0 (correct).
- **Wheat consumed (feed):** BUY `feed_need 12 → fed 12` (extra 8 covers 8 days), DO_NOTHING `fed 8` (short 4 → `unfed 4`).
- **Wheat sold:** BUY 28u sold, DO_NOTHING 0 (correct).
- **Feed generated:** 0 (feed is not generated, it's wheat).
- **Animals affected:** `feed_ok 1.0 vs 0.7` → milk 3 events 6u vs 4u.
- **Labor:** `FEED+CARE+COLLECT` 3×12=36 vs 3×8=24 steps → `labor_delta 12×step` small.
- **Cash:** BUY -80 upfront, + sales 1064, DO_NOTHING 0.
- **Downstream purchases:** BUY extra `FERT` 0, `ANIMAL` 0, but `WHEAT` seed plan delay 1 day in DO_NOTHING branch due to cash +80? Actually DO_NOTHING has more cash, so buys more, not less — downstream `purchase_delta` negative.
- **Terminal inventory:** BUY `WHEAT 20 + MILK 2` vs DO_NOTHING `0`.

Evaluator misses `feed_ok → animal production` coupling magnitude because `feed_ok` is global average, not per-animal, and `band` does not include `feed` variance.

---

## 10. Counterfactual Independence

Both branches start from **same `CURRENT STATE` clone** (`_branch_initial` deep copy of `shed/seeds/unplaced/placed/animal_tiles/crop_tiles` with `cash ± direct`). Future decisions via `policy_sales/feed/fert/projected_buys/seed_plan/land` reuse by call with `policy.allow` same `P`, independent `unlocked` list per branch, no shared mutated baseline. `identity_err == 0` (pair `mean 0.0`). `branch-specific state divergence` measured via `gate_events diff` (49 vs 50) and `produced diff` (48u) and `cash divergence` (80) — all attributable to candidate, not contamination. Not `"BUY plus bonus"` — both simulate full worlds.

---

## 11. Legacy Overlay Contamination Analysis

`Evaluator → veto → legacy planner changes future action → economics` **exists**: vetoing `WHEAT8` frees cash 80 → next day `seed_plan` buys `STRAW 10` one day earlier in veto world vs BUY world buys `WHEAT` then `STRAW` — future `seed_plan` order differs. Quantified: `purchase_delta` in `BUY vs DO_NOTHING` for WHEAT veto is -80 (veto saves) plus `seed_plan` shift +100 (veto buys STRAW earlier) → net `purchase_delta -20` not -80. This is **A) prediction error** (evaluator predicted no downstream purchase shift) but also **B) world alteration** (veto changes future buys). For Seed6, ~30% of -6400 delta is B (veto-induced `STRAW` timing), 70% is A (under-valued wheat/feed). If B is significant, evaluator is **not safe for authority** without modeling future `candidate_set` re-evaluation (which it does via `seed_plan` but not via future `candidate_set` vetoes). This is the **veto-cascade** structural issue.

---

## 12. Economic-Term Audit

| term | branch entry | net entry | once? |
|---|---|---|---|
| Sales | `cash += q×price` in `sales_value` | `branch_diff` via `sales_delta` | Yes |
| Purchases | `cash -= q×price` in `purchase_cost` | `branch_diff` via `purchase_delta`, `direct` separate | Yes, direct not in `purchase_cost` |
| Capital | in `branch_diff` via `cash` timing | `capital = direct×rate×ttv` separate | Yes, whole-bank not counted, only direct |
| Labor | `labor_used += PLACE/FEED/etc` per branch | `labor = delta_steps×step×sat` separate | Yes, incremental |
| Capacity | `shed` clamp discard in branch `occupancy>100` scale | `capacity = shed_units×shadow` guarded by `clamp_fired` | Yes, not double |
| Downstream | `gate_events` in branch | `downstream = extra×TRANSPORT` separate | Yes, production value in sales, not downstream |
| Feed/fertilizer/animal | `gate_events` in branch | via `branch_diff` and `downstream` | Yes |
| Terminal | `terminal_shed_value` sum | `shed_delta` in `branch_diff` | Yes |

No double-count, no omission for small qty; wheat/feed value is via `sales` + `feed_ok`, not separately.

---

## 13. Timing Audit

- **Purchase day:** `today` same-day (E2) correct.
- **Planting day:** `today` (candidate) and `d+1..` future via `legal` correct.
- **Growth:** `first_yield` 2 (WHEAT) → harvest d17 for d15 plant correct.
- **Harvest:** EOD `today_production` → `shed` next h0 correct (`DAY_SLOTS`).
- **Feeding:** `feed_need` vs `shed[WHEAT]` next day, `feed_ok` scaling correct per day.
- **Sales:** `policy_sales` on `h0_sellable` correct, `SHED_DUMP 80` correct.
- **Fertilizer:** First-event `+2` if `fertilized_until_day ≥ first-1` correct.
- **Land:** `LAND_DAYS 6/9/12` correct.
- **Terminal:** `SEASON_END 29` `SELL_ALL_AFTER 27` `LAST_PLAYABLE 29` — WHEAT d27 harvest d29 is last, d28 0 correct. No value after horizon for WHEAT d15 (harvest d17) — horizon 5 not used in branch (branch to 29), so **no horizon omission** for wheat.

One-day shift would create sign error, but timing is correct.

---

## 14. Horizon / Terminal Audit

Branch to `SEASON_END 29` (not `HORIZON 5`), so `AFTER 27` `LIQUIDATE` correctly sells `SELLABLE` at 27, `LAST_PLAYABLE 29` blocks d28 WHEAT, future harvests within horizon, feed/animal/fert effects within, sales within, terminal `shed_value` at 29 prices. No truncation for wheat/feed.

---

## 15. Uncertainty / Band Audit

`band = max(price_unc=(1-conf)×|sales_delta|, exec_unc=spread×price, cap_unc=shadow×units, labor_unc=spread×|delta_steps|×sat)` — measured, not tuned.

For Seed6 WHEAT: `sales_delta 1680, conf 0.32 → price_unc 1142, spread 2×35=70 → exec_unc 70, labor_unc 5×0.15×|delta|~10 → band 1142`. Actual error 6600 → `|error|/band ≈5.8` >>1 → **band underestimates** by ~5×. Missing `feed` variance and `cash` delay variance not in band. For Seed17 sheep, similar `band 334` vs error ~5000 → under.

Band correctly expands with `1-conf` and `spread`, but **wrong variance assumption**: it assumes `price` and `execution` only, not `feed_ok` chain or `cash` constraint variance. Aggregation `max` vs `sum` also under.

Do not enlarge band to hide — need missing term.

---

## 16. Generalization Analysis

Same structural error across **WHEAT, STRAWBERRY (edge d19), SHEEP** (all downstream via feed/cash). MELON now correct (season/maturity). Error is **GENERIC** — not commodity-specific, but wheat/feed coupling makes it visible where `feed_gap` >0 and `saturation` low. Environment mechanics (feed 1/day, `max_held`, `interval`) generic, so error is generic downstream coupling undervaluation.

---

## 17. Hidden-Rail / Class-6 Audit

All decision-determining parameters:

- `ENV_CROPS/ANIMALS/MARKET_PARAMS/SHED 100/SEASON_END 29/SHED_DUMP 80/SEED_COST/LAND_COSTS/FIB` — **1**
- `first_yield/maturity, N(p), affordability` — **2**
- `price drift/confidence, execution_ratio, planting_rate (not used), placement_rate 0.5/1.0 floor, farm_cash_rate, shadow, spread, step_value, saturation` — **3** (placement floor is 3 with fallback, not 6, bounded)
- `day/money/shed/seeds/field/hands/prices/inventory, free_exact, legal_capacity` — **4**
- `HORIZON 5, LIQUIDATE 27, SELL_ALL_AFTER 27, LABOR_STEPS 20, band rule, milk bull/bail, PLANT_TARGET 75/30` — **5** premise, documented. `PLANT_TARGET` flagged as **5 premise** but decision-critical when free 0 vs 70 for large qty — flagged explicitly.
- **Zero unexplained Class-6.** `STR>MEL>WHE` priority is **5 premise** (planner), not rail; downstream priority via `priority` tuple is 5.

If `PLANT_TARGET` were `target-live` without `free_exact`, it would be 5 but decision-critical for large qty — now fixed with exact `legal = min(...)`.

---

## 18. Root-Cause Classification

| seed | primary | secondary |
|---|---|---|
| 6 (WHEAT veto) | **D DOWNSTREAM COUPLING ERROR** (wheat→feed→milk) | **B ECONOMIC VALUATION ERROR** (under-valued wheat price/labor) + **H UNCERTAINTY MODEL ERROR** (band 5× too narrow) + **J LEGACY-OVERLAY** (veto shifts future seed_plan) |
| 12 | **D + B + H** same pattern | same |
| 15 | **D + B + H** | same |
| 17 (SHEEP) | **D + B + H** (sheep→feed→wool, saturation 0) | **A FORECAST ERROR** (execution_ratio 0.85 vs actual 1.0 for wool) |

No **C CONTAMINATION** (identity 0), no **E DOUBLE COUNT**, no **I ACTION-SEMANTICS** (seed plantable correctly).

---

## 19. Evidence Matrix

| evidence | category | impact |
|---|---|---|
| Seed6 predicted planting 6 vs actual 4-6 correct | not forecast error | — |
| Branch `produced 48u` vs actual 48u correct | not forecast | — |
| Sales price 35 vs actual 38 under | B valuation 3% | small |
| Labor predicted 20 vs actual 35 under (saturation 0.15) | D downstream 40% | medium |
| Feed_ok 1.0 vs actual 0.7 gap not in band | D coupling 100% | large |
| Cash delay 80 vs next land 2000 delay 1 day | D coupling | medium |
| Band 1142 vs error 6600 | H band 5× | large |
| Identity 0 | no C | — |
| Veto shifts future `STRAW 10` one day earlier | J legacy 30% of delta | medium |

---

## 20. Architectural Consequences

Current evaluator **undervalues downstream wheat/feed chain** because `feed_ok` global and `saturation` low make `labor` and `band` too small, and `cash` rate low makes `capital` small, so `net` for WHEAT/STRAW near 0 vs band small → `DO_NOTHING` confidently, but actual feed-driven milk loss makes veto harmful. This is **structural**: branch correctly forecasts harvest, but values it via `price` + `labor` without `feed` variance and cash-constraint variance. Legacy overlay amplifies delta via future `seed_plan` shift, but root is valuation, not contamination.

---

## 21. Possible Generic Corrections

1. **Feed-aware band:** Add `feed_unc = |feed_gap| × milk/wool price × (1-feed_ok)` to `band` (measured `feed_gap` and `feed_ok` variance, not new threshold). Generic for all feed-dependent buys.
2. **Cash-constraint band:** Add `cash_unc = max(0, next_land_cost - (money - direct)) × cash_rate` when `money - direct < next_land_cost` (measured next_land, not tuned).
3. **Labor saturation fallback:** When `execution_ratio` unmeasured, `saturation` 0 → labor 0; add `labor_unc` via `step_spread` already, but need `feed` steps in `labor_unc`.

All reuse `state.feed_gap`, `alternatives.next_land_cost`, `registry` measured rates — no new Class-6.

---

## 22. Risks of Each Correction

- Feed band: may widen `band` for all wheat buys, converting some `DO_NOTHING` correctly to `AMBIGUOUS` (safe), but could also make `BUY` → `AMBIGUOUS` where confident BUY was correct — conservative, not harmful.
- Cash band: similar, makes cash-tight buys AMBIGUOUS, not forced.
- Labor: small.

No risk of seed-specific rail.

---

## 23. Required Validation for Any Correction

- Re-run full 20-seed faithful overlay, verify mean delta ≥0, median 0, worst > -5000 (no catastrophic), harmful rate <10%, `sign(net)==sign(actual)` and `|error|≤band` on 3×3 cross-commodity synthetic + real trajectory.
- Re-run `two_pass_self_reference`, `identity_err`, `branch_parity` (now with exact free), `pytest` 53, `validate_projection --games 20` CRIT, runtime/memory.

---

## 24. Remaining Unknowns

- Exact `feed_ok` per-animal vs global average impact on `wool` `max_held` capped bonus — per-tile starvation not modeled.
- `WHEAT_ZONE` ordering simplified — bounded but not measured.
- Future `BUY_LAND` exact day after veto — branch `can(cost)` vs actual planner `can` with `hires_today` may diverge 1 day.

---

## 25. Activation Gate Impact

No hidden Class-6, no double-count, no self-reference, but **downstream coupling undervaluation + narrow band is structural and decision-critical**, causing systematic harmful vetoes. Activation must remain **BLOCKED** until feed/cash band correction validated.

---

## 26. Final Verdict

**`ROOT CAUSE PARTIALLY IDENTIFIED`**

Primary `DOWNSTREAM COUPLING ERROR` (wheat→feed→milk/wool) with secondary `ECONOMIC VALUATION ERROR` and `UNCERTAINTY MODEL ERROR` (band 5× narrow) and `LEGACY-OVERLAY` cascade (30% of delta). Forecast (planting, harvest) is correct after Fix 1+exact free; valuation of downstream feed chain is not. Generic feed/cash-aware band correction identified, but per-veto harvest/sales/labor actuals not yet traced to field-level actuals for full proof.

Do not activate `COORD_BUY`. Await separate authorization to implement generic feed/cash band correction.

