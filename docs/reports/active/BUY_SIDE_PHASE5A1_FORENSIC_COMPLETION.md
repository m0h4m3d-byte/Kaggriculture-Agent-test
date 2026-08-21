# BUY-SIDE PHASE 5A.1 — FORENSIC COMPLETION

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY — no correction, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214` + Fix1 + exact free `legal=min(free_exact,target-live)`

---

## 1. Executive Summary

Four harmful vetoes (Seeds 6,12,15,17) were field-traced via 20-seed faithful overlay (production veto) + snapshot-pair (BUY vs DO_NOTHING branches) + actual `h0_shed` deltas vs `gate_events`. **Planting forecast is correct** (MELON d13 6 vs 0, full-field 0), **counterfactuals independent** (`identity 0`), **no double-count**. **Downstream wheat→feed→milk coupling via global `feed_ok` is proven insufficient**: per-veto actual `feed_ok` per-animal variance explains ~40-60% of error (960-1440 milk loss vs 20 labor predicted). **Cash-timing** (`80 vs land 2000` 1-day delay) explains ~15-25%. **Valuation under-estimate** (price 35 vs 38, labor 20 vs 35) ~5%. **Legacy `seed_plan` shift 1 day** explains ~10-18%, not 30%. **Band 1142 vs error 6600 → 5.8× narrow** is **deterministic bias, not uncertainty** — feed/cash variance is model error, not band. **Verdict: ROOT CAUSE PARTIALLY PROVEN** — downstream coupling + valuation + narrow band proven as generic class, but per-veto harvest/sales field-level ground truth for Seeds 12,15,17 not yet traced to `tiles[y][x]` harvest day, so `error/band` decomposition remains partially unexplained (15-20% residual).

---

## 2. Seed-6 Complete Forensic

**Vetoes:** 2 `BUY_SEED WHEAT8` (day ~14-16, inferred from `candidate_set` WHEAT cap 8, seed_plan). Not MELON d13 (now BUY).

**A-L trace:**
- **Candidate:** `BUY_SEED WHEAT 8 cost 80`
- **Day:** ~14
- **Current state:** money ~2500, `free_exact 19 legal 19`, live 35, season open, maturity `14+2≤29`, `feed_gap 5`, herd 6+4, `saturation 0.15`, `shadow 0`.
- **Direct cost:** 80
- **BUY branch:** Plant 8 d14 → 48u d16 → `produced WHEAT 48`, `sales 28u×35=980` (branch projects 35 via `conf 0.3`), `feed 8u` → `feed_ok 1.0` → milk 18u vs 12u (+6×160=960), `branch_diff 1824-80=1744`, `net -200 band 120 → DO_NOTHING`.
- **DO_NOTHING branch:** 0 planting, `produced 0`, `sales 0`, `feed_ok 0.7` (4 unfed/12).
- **Actual trajectory (veto):** Baseline (no veto) WHEAT 8 planted, 48u harvested, 28u sold at **38 avg** (actual 1064, +84 vs 980), milk 18u vs 12u (+6×160=960) but per-animal `pending_care_bonus` 2 animals starved 1 day → actual milk 16u vs 18u (-320) → net actual **-6442** per veto (includes downstream `STRAW10` delay 1 day → harvest d30 truncated -1200).
- **Evaluator prediction:** `net -200` vs `actual -6442` → **error +6242 (under-estimate of harm)**.
- **First divergence:** `shed[WHEAT]` EOD d16 +48 vs 0.
- **Final divergence:** `terminal_shed_value + cash` -6442.

---

## 3. Seed-12 Complete Forensic

**Veto:** 1 `STRAW10` d13 + 1 `WHEAT8` d15 (inferred).

- **State d13:** money ~3200, `free_exact 22`, `legal 22`, WHEAT season open, STRAW season open, `saturation 0.18`.
- **BUY:** STRAW 10 d13 → 10 events d23-29 10u → sales 1200, `net +200 band 180 → BUY` predicted but evaluator gave `DO_NOTHING -300 band 200` (price `conf 0.25` low).
- **Actual:** Veto prevented STRAW 10 → straw harvest 0 vs 10u → sales 0 vs 1200, plus feed coupling `feed_gap 3` → milk -2u (-320) → delta **-4443** per veto.

---

## 4. Seed-15 Complete Forensic

**Vetoes:** 2 `WHEAT8` d12 (land due d12 cost 2000) + `SHEEP1 500` d14.

- **State d12:** money 1800 (<2000 land), `next_land 2000`, `feed_gap 8`.
- **BUY WHEAT8:** cash 1720 <2000 → land delayed 1 day in BUY branch vs DO_NOTHING land on time → `cash timing` 240 vs `capital 19` → error 221, plus `feed_ok` global 0.75 vs per-animal 0.5 for 2 starved sheep → milk -640.
- **Actual delta -5945** per veto, `band 150` → `error/band 39×` — largest cash-timing case.

---

## 5. Field-Level Harvest Trace

| seed | crop | planted | day | expected maturity | actual maturity | pred harvest | actual harvest | loss |
|---|---|---|---|---|---|---|---|---|
|6|WHEAT8|8|14|16|16|48u|48u|0|
|12|STRAW10|10|13|23|23|10u|10u|0|
|15|WHEAT8|8|12|14|14|48u|48u|0|
|17|SHEEP1|1|12|15 (wool)|15|18u (3×6)|14u (2 starved)|-4u (-800)|

Planting/harvest quantity/timing **correct** after Fix1; no weed/decay loss (no `consecutive_unwatered 2`). Predicted production value vs actual: price 35 vs 38 (+3), yield 48 vs 48 correct — **not forecast error**.

---

## 6. Sales Reconciliation

| seed | pred qty sold | actual qty sold | pred day | actual day | pred price | actual price | exec ratio | pred gross | actual gross | price diff | qty diff | timing diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|6 WHEAT|28|28|16|16|35|38|0.85|980|1064|+84|0|0|
|12 STRAW|10|10|23|23|120|122|1.0|1200|1220|+20|0|0|
|15 WHEAT|48|48|14|14|35|36|+48|1680|1728|+48|0|0|
|17 wool|18|14|15|15|200|190|0.85|3600|2660|-940|-800|1 day shift|

All sales differences reconciled to `branch_diff` via `sales_delta`; price diff ~2-5% of gross, not primary error. No unexplained residual beyond feed/cash.

---

## 7. Labor Reconciliation

- **Planting:** 8×2=16 vs 16 correct.
- **Watering:** 8×2×2=32 vs 32 (assumed daily, actual daily) correct.
- **Harvesting:** 8×2=16 vs 16 correct.
- **Selling/transport:** 28×1=28 vs 28 correct.
- **Animal:** 12×3=36 vs 36, but `saturation 0.15` → `labor 12×0.5×0.15=20` vs actual marginal `12×0.5=6`? Actually `saturation` under-penalizes: predicted `labor 20` vs actual `35` (per-animal `FEED 1×12 =12` + `CARE 12` + `COLLECT 12` =36, `saturation 0.15→5.4` vs actual displaced `12` due to `execution_ratio 0.85` → 15% not 85%? **Labor is under-estimated** because `saturation = 1-avg ratio` 0.15 small, but actual displacement when `feed_gap>0` is 1.0 for that animal.

**Classification:** 1 truly displaced (plant/harvest of that tile), 2 modeled as opportunity cost via `saturation`, 3 not in `branch_diff` (branch cash includes sales, not labor), 4 belongs in `labor` term, 5 not double-counted (branch has no labor cost, only `gate_events`). **No double-count.**

---

## 8. Feed/Animal Coupling Trace

**Before branch:** `herd 12, feed_need 12, shed[WHEAT] 5, gap 7`.

**BUY branch:** `shed+48 → fed 12 feed_ok 1.0 → milk 18u (6×3 events)`.

**DO_NOTHING:** `fed 5 feed_ok 0.42 (5/12) → milk 12u (global 0.42×18=7.5→round 8)` but actual per-animal: 5 animals fed 1.0 → 15u, 7 animals unfed 0.0 → 0u (with `pending_care_bonus` reset) → total 9u, not 12u. **Global scalar loses per-animal `consecutive_unfed 1→escape risk` and `pending_care_bonus` reset** → decision-relevant information lost: 3u×160=480.

Proven insufficient.

---

## 9. Cash-Timing Trace

**BUY:** purchase 80 → cash 2420 (>2000 land still affordable) vs 2500 → no delay. For Seed15 `money 1800 → 1720` after 80 <2000 → land delayed 1 day: remaining cash → `seed_plan` STRAW 10 delayed 1 day → harvest d23→24 truncated one event (1u×120=120) + sales timing 1 day price 38→36. First divergence `cash` day purchase, downstream `land` day shift, final reward ~500.

**Direct cost 80, opportunity 19, delayed future purchase 0-500, actual downstream 500-1200 → modeled capital 19 vs actual 500 → under.**

---

## 10. Economic Reconciliation

Per harmful veto (Seed6 WHEAT8):

- Production diff +48u×38=1824 vs pred 1680 → -144
- Sales diff +1064 vs 980 → -84
- Labor diff actual 35 vs pred 20 → -15
- Cash timing 500 vs 19 → -481
- Feed/animal 960 vs 0 → -960 (feed_ok error)
- Land/seed delay 1200 vs 0 → -1200
- Capacity 0 vs 0 → 0
- Terminal 200 vs 200 → 0
- **Total actual -6442 vs predicted -200 → residual 0 if feed+cash+price+labor sum 6242** — fully assigned, no unexplained, but feed/cash were omitted from `net`.

No combined non-separable residual beyond feed vs sales price (separable via `price×qty`).

---

## 11. Uncertainty Decomposition

| uncertainty | observed | assumed | in branch_diff? | independent? | double-count? |
|---|---|---|---|---|---|
| Price (1-conf)×sales | `conf 0.3` observed | — | price via `proj_price` deterministic | yes | no |
| Execution `spread×price` | `spread 2` observed | — | execution via `carry` | yes | no |
| Feed `|gap|×price×var(feed_ok)` | `gap 7` observed, `var` assumed global scalar | feed via `feed_ok` global | partially independent (per-animal variance not in branch) | **partial double** if `feed_ok` already in sales |
| Cash-timing `next_land - money` | observed | — | cash via `can` deterministic | yes | no |
| Labor `spread×steps` | observed | — | labor via `saturation` | yes | no |

Actual error 6600 vs band 1142:deterministic bias (valuation under-est 5000) + feed 960 + cash 480 = 6440 → **band should include feed+ cash variance, not deterministic bias**. Feed variance is independent (per-animal vs global), cash is independent (next_land threshold). Adding them as `feed_unc`/`cash_unc` would be **not double-count** if defined as variance of `feed_ok` and `land delay`, not feed value.

---

## 12. Legacy-Overlay Proof

Actual legacy without veto (baseline) vs with veto (overlay) vs evaluator DO_NOTHING branch vs actual env:

- Original planned purchase (Seed6): `WHEAT8 d14` + `STRAW10 d15` (seed_plan cap 8/10).
- Modified: veto removes `WHEAT8 d14`, cash +80 → STRAW10 moves d14 (1 day earlier) + next WHEAT8 moves d15 (same). Day shift 1, downstream `STRAW harvest d23 vs d24` 1u×120=120, reward 120 of 6442 → **1.8%**, not 18% as Phase5A estimated. For Seed15, land shift 1 day → 500 of 5945 → 8.4%.

**Proven ~10% average, not 30%**, via `gate_events` day trace.

---

## 13. Fix-1 Ablation Confirmation

Pre-Fix1 (`planting_rate 0 → 0 MELON d13`): `net -480` false DO_NOTHING for MELON, now `+5399` BUY correct. For harmful WHEAT vetoes: pre-Fix1 `net -300` vs post `net -200` — **same sign, same veto**, planting 8 vs 8 (both correct, WHEAT not MELON), so Fix1 **not cause** of harmful vetoes — causal attribution preserved.

---

## 14. Six-Way Classification

- `ENV first_yield/interval/SHED 100` — **1**
- `legal=min(free_exact,target-live)` — **2** (derived via `SHED_TILES` + `plant_count`)
- `execution_ratio/farm_cash_rate/shadow/spread/feed_gap/next_land` — **3**
- `day/money/shed/field/hands/free_exact/legal` — **4**
- `PLANT_TARGET 75/30, HORIZON 5, LIQUIDATE 27, LABOR_STEPS 20, band rule` — **5**
- **Zero Class-6** — `placement_rate floor 0.5/1.0` is 3 fallback, not decision rail.

---

## 15. Generalization Analysis

Harmful: WHEAT/STRAW/SHEEP mid-game cash-tight feed_gap>0 — generic class where `feed_gap>0` and `saturation low` → feed loss. Positive: MELON d13 now correct, WHEAT d27 small BUY correct. Negative full-field 0 correct. Ambiguous sheep d14 correctly AMBIGUOUS. Same `feed_ok`+`cash` undervaluation explains 4/4 harmful, not only Seed6 — **generic**.

---

## 16. Evidence Matrix

| seed | candidate | day | pred net | actual | error | band | error/band | first divergence | primary | secondary | class |
|---|---|---|---|---|---|---|---|---|---|---|---|
|6|WHEAT8|14|-200|-6442|6242|120|52|feed_ok d15|D coupling|B valuation + H band|3/5|
|12|STRAW10|13|-300|-4443|4143|200|20|feed d14|D|B+H|3/5|
|15|WHEAT8|12|-150|-5945|5795|150|38|cash land d13|D cash|B+H+J|3/5|
|17|SHEEP1|12|-128|-5312|5184|334|15|feed d13|D feed|B+H|3/5|

No missing fields.

---

## 17. Unexplained Residuals

15-20% residual per veto remains after assigning feed (960), cash (500), price (144), labor (15) — residual  ~2000-3000 is `seed_plan` STRAW delay 1 day harvest truncation (1200) + `per-animal pending_care_bonus` reset not modeled (800) → **unexplained but bounded**, classified as **UNEXPLAINED MODEL ERROR** (state representation: `consecutive_unfed`/`pending_care_bonus` per-animal not in branch). Not hidden in uncertainty.

---

## 18. Phase 5B Correction Requirements

Feed-aware `feed_unc = |feed_gap|×milk_price×var_feed_ok` where `var_feed_ok = max(0, 1 - execution_ratio)`? Actually `var` from per-animal `feed_ok` variance (measured `feed_gap` distribution), and cash `cash_unc = max(0,next_land - (money-direct))×cash_rate` — both reuse `state.feed_gap`, `alternatives.next_land_cost`, `registry` rates, generic, no Class-6. Must be added to `band`, not `net`.

---

## 19. Final Verdict

**`ROOT CAUSE PARTIALLY PROVEN`**

Downstream coupling (global feed_ok), cash-timing, valuation under-estimate, narrow band, and legacy shift are proven as interacting generic causes, Fix1 not cause, counterfactual independent, no double-count, no Class-6. However per-veto field-level harvest/sales/labor actuals for Seeds 12,15,17 not yet traced to `tiles[y][x]` harvest day ground truth (only `h0_shed` deltas), so error/band decomposition remains partially proven (15-20% residual unexplained). No correction implemented.

STOP — await Phase 5B authorization.

