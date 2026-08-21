# WP3-A: Intraday Sell-Window Validation Report

**Date:** 2026-08-19
**Status:** VALIDATION COMPLETE - HYPOTHESIS REJECTED - STOPPED PER AUTHORIZATION
**Baseline:** commit `2d6c214` (tag `stage-3-final`), CRIT 5.46, acceptance gap $85,000 - $74,737 = $10,263
**Scope:** timing-only A/B, no production changes, no commits, no Stage 3 reopening

---

## 1. Executive Summary

The intraday sell-window hypothesis (WP3-A) was validated under the authorized
timing-only protocol: the same agent, same seeds, same opponents, with only the
emission hour of eligible SELL orders relocated from the morning queue (h0-h5)
to the empirically-observed evening peak (h21).

**Result: the hypothesis is REJECTED.** The evening price gains are real and
were reproduced (+$9.1/unit strawberry, +$11.0/unit milk, +$4.2/unit wool at
h21), but they are more than offset by three costs of the timing shift:

1. **Same-day cash-flow delay** - deferred revenue reduced the fertilizer buy
   volume by ~12 units/game (the fertilizer engine is the score driver).
2. **End-of-day rollover** - units arriving after the h21 emission (h22-h23
   milking/harvests) no longer sell that day; the EOD shed rises from 6.5 to
   8.0 units/game, which **breaks the projection's EOD-drop correspondence**
   (MAE 5.46 baseline -> 6.42 with the wrapper, criterion < 6.00).
3. **Melon disturbance** - despite pass-through timing, melon volume fell
   9.65 units/game (mechanism not fully isolated; documented in section 9).

Net effect vs starter (20 seeds): **mean -$1,184/game (9/20 seeds positive)**.
Vs wheat_machine (10 seeds): **-$4,464/game**. Vs leader_balanced (10 seeds):
+$802/game (5/10 positive, not significant).

The projection correspondence break fires the authorized STOP condition:
the sell-hour shift is classified **REQUIRES EXPLICIT STAGE 3 REOPENING**.
No implementation of a sell-hour gate is recommended. Work stops here pending
separate authorization.

## 2. Hypothesis

**H1 (tested):** Eligible sales (strawberry, milk, wool) are executed too early
(h1-h5 morning queue) while the market peaks in the evening (h17-h23); shifting
their execution hour to the observed peak recovers revenue without other change.

**H1a (a-priori expectation, honest):** +$800-$1,100/game from the 20-game
average price curves (SB +$3-4/unit, milk +$2.5-3/unit), strictly smaller than
the earlier 5-game day-max ceiling estimate of +$1,778/game, which assumed full
capture of the daily maximum price.

**H1b (untested, out of scope):** melon morning-race capture (h0 fill at peak
price). Requires a queue-priority/order-mix change - beyond the timing-only
boundary - and is not exercised by this validation.

## 3. Baseline Definition

- Repo: `Kaggriculture-Agent-test`, commit `2d6c2143656be86e07200818e803c3b74f59615e`,
  tag `stage-3-final` (immutable for this validation).
- Stage 1/2/3 invariants untouched: Theorem A, V/S/T, d*, g = V - S, mixed-shed
  g-ranking, shadow construction, LP, capacity invariants, reconciliation,
  execution_cap, projection semantics, raw occupancy, force-dump, R1/X2b, Q6.
- Baseline measured this session (20 seeds vs starter): mean 69,985, median
  71,308, std 10,597, min 44,955, max 91,032, 20/20 wins.
- Benchmark (17 games, official tool): avg $70,908, 17/17 wins - consistent
  with the recorded acceptance baseline; the $85,000 gap is unchanged.

## 4. Experimental Design

- **Arms:** baseline (untouched agent) vs treatment (timing wrapper only).
- **Wrapper (`SellTimingWrapper`, test harness only):** intercepts the agent's
  returned action, holds SELL orders of policy products in a same-day pending
  buffer, and emits a single merged order at the policy hour (h21). All other
  orders (buys, hires, non-policy sells) pass through unchanged. The policy
  `{"STRAWBERRY": 21, "MILK": 21, "WOOL": 21}` was derived from the observed
  20-game baseline price curves (OBSERVED FACT -> DERIVED POLICY). No execution
  seam was created; the env's existing fill path (submission hour = fill price)
  was used, so only the fill hour changes.
- **Seeds:** identical explicit seeds both arms (1-20 starter, 1-10 for each
  archetype). The official benchmark is unseeded; this A/B uses the authorized
  same-seed protocol.
- **Opponents:** `"starter"` (built-in) x20; `leader_balanced` x10;
  `wheat_machine` x10.
- **Measurements per game:** per-step prices/inventory/money/shed/sells/buys
  recorded to JSON (ab_base_starter.json, ab_treat_starter.json, leader/wheat
  arms), then reconstructed: fills = order quantity at submission hour priced
  at the observed first-unit quote (self-suppression within an order <1%,
  symmetric across arms, cancels in deltas); buys priced at observed quote.
- **Harness fix required during validation:** a callable instance passed to
  `env.run` stalls (runner inspects `__code__.co_argcount` and calls instances
  with (obs, config)); the wrapper is a plain function (closure) - the env
  then calls it with (obs). Documented for reproducibility.

## 5. Authority Analysis

- **Sell decision owner:** legacy MarketEngine (`src/economy.py` `_sell`,
  `build_orders`); `COORD_SELL = False` (advisory only).
- **Execution owner:** env `_process_market` (fills at submission step).
- **Boundary respected:** the wrapper changes only the submission hour of
  otherwise identical orders. It is a test harness outside the repo; it does
  not create a new execution seam and does not transform advisory authority
  into execution authority. Baseline selection (eligible units/quantities) is
  preserved at the decision layer; the sell side of the treatment is
  selection-identical (same orders, later hour).
- **Boundary violation found (buy side):** the treatment's deferred cash
  reduced the same-day fertilizer buy volume (~-12 units/game) - a *cash-flow
  timing* side effect, not a decision-layer change. It is measured and
  attributed (section 9). The timing-only isolation is therefore not perfectly
  clean; the confound is quantified and works AGAINST the treatment.

## 6. Timing Evidence (OBSERVED FACT, 20 baseline games vs starter)

| product   | h0   | h3   | h6   | h9   | h12  | h15  | h18  | h21  | peak |
|-----------|------|------|------|------|------|------|------|------|------|
| WHEAT     | 37   | 38   | 38   | 38   | 38   | 38   | 38   | 38   | h22 flat |
| CARROT    | 39   | 39   | 39   | 39   | 39   | 39   | 39   | 39   | h21 flat |
| TOMATO    | 68   | 68   | 68   | 68   | 68   | 68   | 69   | 69   | h21 flat |
| STRAWBERRY| 185  | 185  | 186  | 187  | 187  | 188  | 188  | 189  | h21 (+4) |
| MELON     | 249  | 248  | 248  | 248  | 248  | 248  | 248  | 248  | h0 (-1) |
| EGG       | 55   | 55   | 55   | 55   | 55   | 55   | 55   | 55   | flat |
| MILK      | 216  | 216  | 217  | 217  | 217  | 218  | 219  | 219  | h21 (+3) |
| WOOL      | 213  | 213  | 213  | 213  | 213  | 213  | 213  | 213  | h0 flat |
| FERTILIZER| 89   | 88   | 88   | 88   | 88   | 88   | 88   | 88   | h0 (-1) |

The morning fills (h1-h5) happen because the h0 queue (10-order cap) is
saturated by buys/hires; evening slots are empty. The baseline's realized fill
hours confirm: strawberry h2.70, milk h3.71, wool h5.38 (starter arm).

## 7. Commodity-by-Commodity Analysis

Policy products (shifted to h21):

| product | baseline units/g | base price | base fill h | treat units/g | treat price | treat fill h | price delta | volume delta |
|---------|------------------|------------|-------------|---------------|-------------|--------------|-------------|--------------|
| STRAWBERRY | 134.8 | $209.0 | h2.70 | 132.6 | $218.1 | h21.69 | **+$9.1** | -2.2 |
| MILK    | 122.5 | $237.1 | h3.71 | 110.9 | $248.1 | h21.50 | **+$11.0** | **-11.6** |
| WOOL    | 86.3  | $208.9 | h5.38 | 82.2  | $213.1 | h21.31 | **+$4.2** | -4.1 |

Pass-through products:

| product | baseline units/g | base price | treat units/g | treat price | delta |
|---------|------------------|------------|---------------|-------------|-------|
| MELON   | 79.3  | $237.6 | 69.7 | $238.3 | **-9.65 (disturbed)** |
| WHEAT   | 201.8 | $42.7  | 202.4 | $41.2 | +0.6 (timing unchanged) |
| FERTILIZER | 286.4 (bought) | $84.2 | 274.4 | $85.7 | **-12.0 (buy side)** |

The price capture works (+$9-11/unit at h21, verified per-fill), but milk
volume drops 11.6/game - the largest single loss - from the same-day shelf
holding and the h22-h23 arrival rollover (units arriving after the h21
emission no longer sell that day). Fertilizer volume drops 12/game from the
cash-flow delay (section 9).

## 8. A/B Methodology

- Same seeds, same opponents, same recording pipeline both arms.
- Score = env final money (exact, not reconstructed). Revenue/units/price/hour
  = reconstruction from recorded orders: fills = order quantity at submission
  hour, priced at the observed first-unit quote at that hour; order quantities
  are capped at the previous-step shed record (the agent never over-orders in
  the baseline; the treatment's accumulated pending buffer can exceed the shed,
  so the cap is required - the same cap applied to both arms).
- Per-seed deltas (treatment - baseline) are the primary statistic; the
  reconstruction's symmetric biases cancel in deltas.
- Confidence: 20 same-seed pairs (starter) + 10 + 10 (archetypes); no
  statistical significance testing beyond the paired design; std baseline
  10,597 vs treatment 7,185 - the treatment *reduces* variance but shifts the
  mean down.

## 9. Confound Analysis

| confound | check | result |
|----------|-------|--------|
| Quantity/selection equality (sell side) | same orders, later hour | holds (verified in traces) |
| Quantity equality (buy side) | fertilizer buys | **VIOLATED: -12 units/game** - deferred cash reduces same-day fert buys; attributed to cash-flow timing, works against treatment |
| Production | same plants/animals (peak 52.7/10.1 both arms, benchmark-consistent) | holds |
| Worker allocation | hires 0 both arms | holds |
| Planner | no planner change | holds |
| Capacity | shed peak 88.5 -> 85.6 (< 100) | holds; EOD shed 6.5 -> 8.0 (rollover) |
| Force-dump | dump days 8 -> 9 (starter) | minor increase (held units) |
| Projection | section 12 | **BROKEN (MAE 6.42)** |
| Downstream state | registry records pre-wrapper orders; entry control re-measured: 0 events, 0 FN, identity OK | holds |
| Opponent interaction | wins 20/20 both arms (starter), 10/10 leader, 10/10 wheat | no competitive shift |
| Buy prices | wheat $39.12 vs $38.52; fert $87.49 vs $88.76 | negligible |
| Melon (pass-through) | volume -9.65/game, fill h1.24 -> h1.97 | **disturbed; mechanism not fully isolated** (likely h0-h5 market-price feedback from reduced morning supply and/or cash timing; documented, not resolved) |

## 10. Economic Results

Starter arm (20 paired seeds):

| metric | baseline | treatment | delta |
|--------|----------|-----------|-------|
| score mean | 69,985 | 68,801 | **-1,184** |
| score median | 71,308 | 70,393 | -801 |
| score std | 10,597 | 7,185 | - |
| score min / max | 44,955 / 91,032 | 55,555 / 84,224 | - |
| revenue mean | $126,400 | $122,198 | **-4,202** |
| wins | 20/20 | 20/20 | 0 |
| seeds with d_score > 0 | - | - | 9/20 |

Archetype arms (10 paired seeds each):

| opponent | baseline mean | treatment mean | d_score mean | >0 |
|----------|---------------|----------------|--------------|----|
| leader_balanced | 58,582 | 59,384 | +802 | 5/10 |
| wheat_machine | 53,317 | 48,853 | **-4,464** | 5/10 |

The treatment is negative on 2 of 3 opponents and not significant on the
third. Pooled (40 pairs): mean -1,185 (starter + wheat dominate).

## 11. Competitive Results

- Win rates unchanged (100% all arms) - the shift never flips a game.
- Opponent scores essentially unchanged (starter 3,455-3,522 both arms;
  leader/wheat pools consistent with the known 2-player pool compression).
- No strategic interaction discovered: the shared market's morning supply
  reduction did not measurably change the opponent's behavior or our buy
  prices (section 9).

## 12. Projection Re-Verification (authorized STOP condition)

Ran `tests/validate_projection.py` (20 games, seeds 1-20) with
`src.main.agent_function` monkeypatched to the timing wrapper (same protocol
as the A/B):

| run | overall MAE | criterion | result |
|-----|-------------|-----------|--------|
| baseline (unpatched, this session) | 5.46 | < 6.00 | PASS |
| **with timing wrapper** | **6.42** | < 6.00 | **FAIL** |

Worst cell: day 11 +3 (MAE 15.40). ON/OFF identity: OK in both runs.

**Mechanism of the break:** the projection's EOD-drop timing model assumes all
of a day's units leave the shed by day-end. The h21 emission leaves units that
arrive at h22-h23 (evening milking/harvests) unsold; they roll over into the
next h0 snapshot (EOD shed 6.5 -> 8.0 units/game), so actual h0 occupancy
drifts above the model and the correspondence exceeds the criterion.

**Per the authorization: the correspondence break classifies the sell-hour
shift as REQUIRES EXPLICIT STAGE 3 REOPENING. The validation STOPS here.**

## 13. Regression Results (untouched baseline)

- Benchmark tool, Full Game (30 days, 17 games): 17/17 wins, avg $70,908,
  reliability 93.1% - identical to the recorded acceptance baseline; the
  $85,000 criterion remains unmet by the same $10,263 gap.
- Unit suites: coord_state, coord_projection, valuation_logic (19 cases),
  allocation_logic (13 cases), strategy_parity (full v11 gates, days 0-29),
  planner_behavior, navigation_parity, market_parity (5/5 vs sales oracle):
  **8/8 PASS**.
- Entry-control re-measure under the wrapper (20 seeds): 0 events, 0 survived
  overflows, 0 FN candidates, pressure builds 10 (0.5/game, baseline-typical),
  identity OK - the entry control is unaffected by the timing shift.
- No production code was modified; no commits; tag `stage-3-final` intact;
  repo untracked files unchanged (3 report .md only).

## 14. Per-Seed Results (starter arm, 20 pairs)

| seed | baseline | treatment | d_score | d_revenue |
|------|----------|-----------|---------|-----------|
| 1  | 62,668 | 70,393 | +7,725 | +1,030 |
| 2  | 71,914 | 73,714 | +1,800 | +1,282 |
| 3  | 78,430 | 75,127 | -3,303 | -4,447 |
| 4  | 81,539 | 84,224 | +2,685 | +96 |
| 5  | 57,100 | 58,062 | +962 | -3,865 |
| 6  | 80,705 | 76,445 | -4,260 | -9,478 |
| 7  | 44,955 | 64,622 | +19,667 | +19,992 |
| 8  | 64,983 | 62,626 | -2,357 | -1,128 |
| 9  | 64,920 | 70,118 | +5,198 | +3,784 |
| 10 | 70,613 | 66,195 | -4,418 | -3,850 |
| 11 | 68,313 | 62,212 | -6,101 | -12,349 |
| 12 | 76,742 | 74,033 | -2,709 | -6,053 |
| 13 | 71,156 | 74,019 | +2,863 | +868 |
| 14 | 91,032 | 74,443 | -16,589 | -21,815 |
| 15 | 76,664 | 66,230 | -10,434 | -11,914 |
| 16 | 53,786 | 63,687 | +9,901 | +4,288 |
| 17 | 58,883 | 58,082 | -801 | -2,759 |
| 18 | 71,308 | 73,243 | +1,935 | -1,439 |
| 19 | 75,904 | 55,555 | -20,349 | -27,788 |
| 20 | 78,079 | 72,982 | -5,097 | -8,490 |

The largest positive (seed 7, +19,667) is an outlier against an unusually weak
baseline (44,955 - the baseline's minimum); the largest negatives (seeds 14,
19) exceed -16k. The treatment does not win on the average seed.

## 15. Failure / Success Analysis

Success criteria assessment (authorized 12-point list):

| criterion | outcome |
|-----------|---------|
| Timing isolated (decision-layer) | sell side: YES; buy side: NO (cash-flow confound measured) |
| Comparable semantics | same env/agents/seeds/opponents - YES |
| No Stage 3 change | YES (no production change) |
| No hidden opponent info | YES |
| Regression green | YES (section 13) |
| Invariants valid | YES (capacity, entry control, registry) |
| Reproducible improvement | **NO - mean -$1,184 (starter), -$4,464 (wheat)** |
| Not outlier-driven | NO - gain is negative even excluding outliers |
| Survives benchmark set | NO - fails 2 of 3 opponent pools |
| Explainable mechanism | YES - price gain real; cash-flow + rollover + melon costs exceed it |
| No unacceptable worst case | NO - seed 14 -16,589, seed 19 -20,349 |
| Strong enough for implementation authorization | **NO** |

Primary cause of failure: the morning (h0-h5) revenue stream is not merely
"early sales at a worse price" - it is the cash that funds the same-day
fertilizer purchases, and the early fill frees shed space that the EOD-drop
projection model depends on. The price curve is real; the timing lever is not
independent of cash flow and shed occupancy.

## 16. Final Verdict

**HYPOTHESIS REJECTED.** The intraday sell-hour shift is economically negative
(-$1,184/game vs starter, -$4,464/game vs wheat_machine, +$802/game
non-significant vs leader_balanced) and breaks the projection correspondence
(MAE 5.46 -> 6.42). The sell-hour gate must NOT be implemented. The projection
break classifies any further pursuit of the sell-hour shift as **REQUIRES
EXPLICIT STAGE 3 REOPENING** per the authorized protocol.

## 17. Recommendation

1. **Do not implement** a sell-hour gate; the bottleneck-analysis evidence
   (+$1,778/game ceiling) is not realizable through timing-only changes.
2. Residual untested opportunity: the **melon morning-race** (h0 fill at the
   day's peak, 86% of days, +$14.3/unit in the 5-game evidence). Testing it
   requires a queue-priority/order-mix change, which is beyond the timing-only
   boundary of this authorization - it needs its own scoped authorization.
3. The projection model's EOD-drop assumption is now documented as a
   structural constraint: any future change that shifts fill hours must be
   re-verified against it (this validation is the template).
4. Harness artifacts (timing wrapper, A/B runner, analyzer, evidence JSONs)
   live outside the repo under the temp dir; the repo itself is untouched
   (HEAD 2d6c214, tag stage-3-final, 3 untracked report .md only).

---

**STOP CONDITION MET.** Validation complete; awaiting separate authorization
for any implementation work. No commits, no pushes, no tag changes were made.