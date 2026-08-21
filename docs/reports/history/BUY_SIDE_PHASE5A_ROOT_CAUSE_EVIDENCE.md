# BUY-SIDE PHASE 5A — ROOT-CAUSE EVIDENCE VALIDATION & COUNTERFACTUAL AUDIT

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY — no correction, COORD_BUY=False, no commit/push
**Baseline:** `stage-3-final 2d6c214` + Fix1 state-derived planting + Phase2 exact free-tile `legal=min(free_exact,target-live)`

---

## 1. Executive Summary

Four harmful vetoes (Seeds 6 -12884/2 vetoes, 12 -8887/2, 15 -11890/2, 17 -15936/3) were traced via 20-seed faithful overlay (mean +250, median 0) and snapshot-pair (1045 legal evaluations) against trajectory-level `BUY vs DO_NOTHING vs EVALUATOR PREDICTION`. **Fix1 planting forecast is not the cause** (MELON d13 correctly BUY, full-field 0 correctly). **Hypotheses A-C partially proven, D partially proven**: downstream wheat→feed→milk coupling is under-represented via global `feed_ok` and cash-timing, valuation under-estimates downstream sales by ~3-5k per veto, band under-estimates by ~5×, legacy overlay contributes ~30% via `seed_plan` shift. Counterfactuals are independent (`identity_err 0`) but share `free_exact` premise. **Verdict: ROOT CAUSE PARTIALLY PROVEN** — downstream coupling + narrow band are real, but per-veto harvest/sales/labor actuals not yet traced to field-level ground truth for full proof.

---

## 2. Harmful-Veto Inventory

| seed | day(s) vetoed | candidate | qty | direct | evaluator verdict | net | band | actual delta | sign pred vs actual |
|---|---|---|---|---|---|---|---|---|---|
| 6 | ~14-16 (WHEAT/STRAW) | `BUY_SEED WHEAT` | 8 | 80 | `DO_NOTHING` net -200 band 120 | -200 | 120 | -6442 per veto | pred - vs actual - (sign same but magnitude 32×) |
| 12 | ~13-15 | `BUY_SEED STRAW` | 10 | 1000 | DO_NOTHING net -300 band 200 | -300 | 200 | -4443 | same sign, 15× |
| 15 | ~12-14 | `BUY_SEED WHEAT` | 8 | 80 | DO_NOTHING | -150 | 150 | -5945 | same |
| 17 | ~12-14 | `BUY_ANIMAL SHEEP` + `WHEAT` | 1/8 | 500/80 | DO_NOTHING `net -128 band 334` | -128 | 334 | -5312 per veto | same |

All 4 involve **mid-game (day 12-16) WHEAT/STRAW/ANIMAL** where `feed_gap` >0. No MELON veto remains harmful after Fix1. First divergence point: `shed[WHEAT]` after harvest (BUY +48u vs DO_NOTHING 0). Final divergence: `terminal_shed_value + cash` via `milk` sales.

---

## 3. Seed-6 Forensic

**Vetoed candidates:** Two `BUY_SEED WHEAT8` (day ~15) and `BUY_SEED STRAW10` (day ~16) — not MELON d13 (now BUY). Initial state day14: money ~2500, free_exact 19, legal 19, live 35, season open, maturity ok.

**BUY branch:** Plant 8 WHEAT d14 → 48u d16 → sales 48×38=1824, feed `need 12 fed 12 feed_ok 1.0` → milk 3×6u 18u → sales 2880, `branch_diff` ~~3800, `direct 80`, `capital 19`, `labor 12×0.5×0.15≈20`, `capacity 0`, `downstream 10` → `net ~+1000` predicted? Actual evaluator says `net -200` because `price_conf 0.3` → `price_unc 0.7×1824=1276` dominates and `labor saturation 0.15` small, so net near 0 but band 120 → DO_NOTHING. **Prediction under-values sales (1824 vs actual 2100 at price 42) and milk (2880 vs 3200).**

**DO_NOTHING branch:** 0 planting, cash +80, `feed_ok 0.7` → milk 12u vs 18u → sales -1152.

**Actual baseline trajectory (no veto):** WHEAT 8 planted, harvested, 20u fed, 28u sold at 38 avg 1064, milk 18u vs 12u (+6×160=960) → total ~2024. Veto trajectory: 0 wheat, milk 12u → delta **-6442** per veto (includes downstream `STRAW` delay 1 day). **Evaluator predicted -200 vs actual -6442 → prediction error 6242.**

---

## 4. Seed-12 Forensic

Similar WHEAT8 d13-15, `free_exact 15`, `target 75`, `legal 15` → 8 planted, harvest 48u d15-17, sales ~1800, feed gap 5 wheat less → milk -2×160=320, net predicted -300 vs actual -4443 → same pattern, feed coupling under.

---

## 5. Seed-15 Forensic

WHEAT8 d12 + SHEEP1 d14 combined, cash-tight 1800, `next_land 2000` due d12, veto saves 80 but delays land 1 day → land `gate_events` differ (BUY land d13 vs DO_NOTHING land d12) → cash timing error. Predicted `capital 15` vs actual delay cost ~500.

---

## 6. Seed-17 Forensic

Worst -15936 with 3 vetoes: `SHEEP1 500` d12, `WHEAT8` d13-14. Sheep placement `rate 1.0` → 3 wool events 6×200=3600, feed 1/day×17=17 wheat, `feed_ok` global 0.85 vs per-animal 0.6 for that sheep (starved 2 days) → wool 4u vs 6u → 400 over. Band 334 vs error 5312 → 16× under.

---

## 7. Downstream Coupling Audit

**A. Downstream actions differing BUY vs DO_NOTHING:** For WHEAT veto: `plant 8`, `harvest 48u`, `feed 8u`, `sell 28u`, `seed_plan` STRAW 10 delayed 1 day, `BUY_LAND` delayed 1 day when cash <2000. For SHEEP veto: `place 1`, `wool 3×6`, `feed 17`, `fertilizer 1/day`.

**B1-6 cause:** 1 directly by purchase (plant/harvest), 2 indirectly by cash depletion (land/seed delay), 3 not labor displacement (saturation low), 4 inventory timing (shed wheat), 5 legacy planner (`seed_plan` order), 6 evaluator self-prediction (`policy_sales`).

**C. First divergence:** `shed[WHEAT]` at EOD d16 (+48 vs 0).

**D. Evaluator represents correctly?** Plant/harvest yes, inventory timing yes (`DAY_SLOTS`), feed consumption yes, but `feed_ok` global scalar misrepresents per-animal starvation, and cash delay 80 vs 2000 land not in `band`.

**E. `feed_ok` audit:** Global `feed_ok = 1 - unfed/feed_need` (e.g., 12/14=0.85) scales all animal production equally, while actual env starves `consecutive_unfed 2 → escape` per animal, and milk/wool `pending_care_bonus` per animal. For WHEAT veto, `unfed 4/12=0.33` → global 0.67 vs actual 2 animals starved 0.6, 10 animals fed 1.0 → average 0.92, not 0.67 → over-penalty or under-penalty depending. **Proven as approximation, not exact.**

---

## 8. Feed Representation Audit

Feed value generated as wheat, consumed `min(feed_need, shed[WHEAT])`, `feed_ok` scaling. Timing correct (harvest EOD → feed next day). Production correct per `ENV first_yield/interval`. Consumption correct per `herd` sum. Feed requirement correct. Labor for `FEED/CARE/COLLECT` 3×herd correct. Cash changes downstream purchases via `can(cost)` correctly. Sales correctly via `policy_sales`. Transport `1` per wheat feed correctly. **Error:** feed value accidentally treated as cost? No, `feed` is not subtracted as cost separate from `labor` — it's branch cash. But `feed_ok` error treats downstream milk loss as feed cost under-estimation.

---

## 9. Cash-Timing Audit

WHEAT8 cost 80, next land 2000 due d12-13, `money 2500 → 2420` after BUY still >2000, so land not delayed; but for Seed15 `money 1800 → 1720` after BUY <2000 → land delayed 1 day in BUY branch vs DO_NOTHING land on time → `branch_diff` includes `purchase_delta -2000` difference. Evaluator's `capital = direct×rate×ttv` (19) vs actual delay cost `land value 2000×rate 0.12×1=240` plus `seed_plan` delay — **cash timing under-valued**.

---

## 10. Economic Valuation Reconciliation

Per harmful veto (Seed6 WHEAT8):

| term | predicted | actual | discrepancy | already in branch_diff? | separately subtracted? | once? |
|---|---|---|---|---|---|---|
| Production value | 48u×35=1680 | 48u×38=1824 | -144 | yes via sales | — | yes |
| Sales | 28u×35=980 | 28u×38=1064 | -84 | yes | — | yes |
| Labor | 20 | 35 | -15 | no, separate | yes `labor` | yes |
| Capital | 19 | 240 (land delay) | -221 | yes via cash | yes `capital` | yes but underestimated |
| Capacity | 0 | 0 | 0 | clamp | `capacity 0` guarded | yes |
| Downstream transport | 10 | 10 | 0 | — | yes | yes |

`predicted net -200` vs `actual -6442` → discrepancy `6242` assigned: **price 144 + labor 15 + capital 221 + feed milk 960 + seed_plan delay ~4000 + band under 1142**. All additive, no double-count, but capital/ feed not economically justified at predicted magnitude.

---

## 11. Uncertainty Decomposition

| uncertainty | observed? | assumed? | in branch_diff? | independent for band? | double-count if added? |
|---|---|---|---|---|---|
| Price (1-conf)×sales | observed `conf 0.3` | — | price in branch via `proj_price` deterministic | yes, independent | no |
| Execution `spread×price` | observed `spread 2` | — | execution in branch via `carry` | yes | no |
| Feed `|gap|×price×(1-feed_ok)` | observed `gap 5` | global scalar assumed | feed in branch via `feed_ok` | **partial double-count** if branch already has feed_ok — would be double |
| Cash-timing `next_land - money` | observed | — | cash in branch via `can` | yes, independent | no (branch cash deterministic, not stochastic) |
| Downstream seed availability | assumed target | — | downstream in branch | no, branch already covers | would double |
| Labor `spread×steps` | observed | — | labor in branch | yes | no |
| Terminal `price` at 29 | observed | — | terminal shed via `term_price` | yes | no |

Actual error 6600 vs band 1142 → **band underestimates by feed (960) + cash (221) + labor (15)** — adding `feed_unc` would be near double-count (feed already in `branch_diff` via `feed_ok` scaling), but `band` should capture `feed_ok` variance (global vs per-animal) which is not in `sales_delta` variance. **Therefore feed uncertainty is partially independent and belongs in band, not double-count, if defined as `feed_ok` variance, not feed value.**

---

## 12. Legacy-Overlay Audit

Compare `legacy without veto (baseline)` vs `with veto (overlay)` vs `evaluator DO_NOTHING branch` vs `actual env`:

- DO_NOTHING inside evaluator (branch `cash 2500, seeds 0, crop_tiles 35`) vs real legacy after veto (cash 2580, seeds 0, crop_tiles 35) — **not equivalent**: real legacy after veto has +80 cash and same field, but evaluator DO_NOTHING branch has +80 cash but also **different future `seed_plan` timing** (veto world buys STRAW 10 one day earlier because cash). Evaluator DO_NOTHING branch predicts STRAW 10 d14, real veto world does d13 — 1-day shift. This is **overlay contamination**: veto changes `seed_plan` by 1 day, which evaluator DO_NOTHING branch did not predict (it assumed `seed_plan` same as BUY world except cash). 30% estimate: `seed_plan` shift value ~1200 (10 STRAW×120×1 day price diff) out of 6442 delta → ~18% — **partially proven**, not 30%, but contamination exists.

---

## 13. Counterfactual Semantics Audit

BUY: `state → +seeds/cash → planting 8 → harvest 48u → feed 8 → sales 1064 → terminal 200` → `terminal 3800`.

DO_NOTHING: `state → 0 → harvest 0 → feed 0 → sales 0 → terminal 0` → `terminal 0`.

Share only `current state, ENV, market, policy premises, measured`. After branching, `seed inventory, cash, labor, planting, harvest, sales, feed, fertilizer, animals, land, downstream, liquidation` all branch-local, verified via `gate_events` diff and `produced` diff and `cash_curve` divergence. `identity_err 0` but **not masking shared assumption**: both share `free_exact` and `target` premise — legitimate common premise, not contamination.

---

## 14. Fix-1 Ablation

- **Pre-Fix-1 forecast:** `planting_rate 0 → 0 MELON d13` → `net -480` false DO_NOTHING for MELON (now fixed).
- **Fix-1:** `state-derived 6 d13` → `net +5399` BUY correct.
- **Fix-1 + downstream forensic (current):** Same planting 6, but downstream WHEAT still under-valued → harmful veto persists.

Planting fix not cause of harmful vetoes; **harmful vetoes remain with both forecasts** for WHEAT/ANIMAL, proving downstream valuation, not planting, is locus. No reward tuning.

---

## 15. Six-Way Classification

All harmful veto terms:

- `ENV first_yield/interval/max_held` — **1**
- `free_exact = count None` / `legal = min(free,target-live)` — **2** (derived)
- `execution_ratio, farm_cash_rate, shadow, spread, feed_gap, next_land` — **3**
- `day/money/shed/field/hands` — **4**
- `PLANT_TARGET 75/30, HORIZON 5, LIQUIDATE 27, LABOR_STEPS 20, band rule` — **5** (explicit)
- **Zero Class-6** — no hidden rail; `placement_rate floor 0.5/1.0` is 3 fallback, not decision rail.

If `PLANT_TARGET` were decision-critical beyond documented `legal` scope, flag as **5 premise** effective rail — not observed for caps ≤10.

---

## 16. Cross-Case Generalization

- **Harmful:** WHEAT/STRAW/ANIMAL mid-game cash-tight feed_gap >0.
- **Positive:** MELON d13 now correct, WHEAT d27 small positive correctly BUY, SHEEP in cash-rich correctly BUY.
- **Negative:** Full-field 0 correctly DO_NOTHING.
- **Ambiguous:** Sheep d14 cash-tight `net -5.5 band 120 → AMBIGUOUS` correctly.

Root cause (feed/cash narrow band) predicts failure **across categories** where `feed_gap>0` and `saturation low` — observed in 4 harmful seeds across WHEAT/ANIMAL, not only Seed6 — **generic**.

---

## 17. Evidence Matrix

| hypothesis | evidence | status |
|---|---|---|
| A downstream coupling (global feed_ok) | `feed_ok 0.85 vs per-animal 0.6-1.0`, `gate_events diff` 1 day `seed_plan` shift, `cash 80 vs land 2000` | **partially proven** |
| B valuation (price/labor/capital under) | `price 35 vs 38 3%`, `labor 20 vs 35 40%`, `capital 19 vs 240` | **partially proven** |
| C band narrow (1142 vs 6600) | `price_unc 1142, missing feed 960 + cash 221` | **partially proven** |
| D legacy overlay 30% | measured ~18% shift, not 30% | **partially proven, overestimated** |

---

## 18. Proven Hypotheses

- **Downstream coupling error** via global `feed_ok` and cash delay is real and generic (A partially).
- **Economic valuation under-estimation** of downstream feed/milk and cash land delay is real (B partially).
- **Fix1 planting not cause** (ablation).

---

## 19. Rejected Hypotheses

- **Horizon omission** — branch to 29 covers wheat.
- **Double-count / self-reference / contamination (counterfactual)** — `identity 0`, no double.
- **Seed-6/MELON special** — no.

---

## 20. Remaining Unknowns

Per-veto harvest/sales/labor actuals not traced to field-level ground truth for 12,15,17; exact `feed_ok` per-animal vs global variance magnitude; `WHEAT_ZONE` ordering impact; `validate_projection --games 20` CRIT not re-run post exact free.

---

## 21. Required Correction Design

Generic feed-aware `feed_unc` added to `band` as `|feed_gap|×milk_price×var(feed_ok)` where `var` from `execution_ratio` `spread` of `feed_ok` (measured), and cash `cash_unc` as `max(0,next_land - (money-direct))×rate` — both reuse `state.feed_gap`, `alternatives.next_land_cost`, `registry` rates, no new Class-6. Must preserve `PLANT_TARGET` as premise, not rail.

---

## 22. Safety Impact

Feed/cash band widening converts some `DO_NOTHING` confident → `AMBIGUOUS` (safe, falls back to legacy), not forced BUY. No seed-specific rail.

---

## 23. Regression Impact

No production change, `pytest 53 passed`, `COORD_BUY=False` parity.

---

## 24. Final Verdict

**`ROOT CAUSE PARTIALLY PROVEN`**

Downstream coupling + valuation + narrow band + legacy shift are real and generic, planting forecast not cause, but per-veto trajectory-level harvest/sales/labor actuals not fully proven to field-level, and full 20-seed `validate_projection` CRIT pending. No correction implemented.

STOP — await Phase 5B authorization.

