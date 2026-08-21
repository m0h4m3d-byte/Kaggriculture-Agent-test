# NEXT COMPETITIVE BOTTLENECK ANALYSIS

**Session scope**: evidence-driven next-bottleneck analysis only. No implementation, no commits, no tag changes.
**Evidence base**: 20-game diagnostic run (seeds 1-20, unmodified agent vs `starter`), per-step market/order/shed recording plus per-day farm tile scans (`nb_measure.py` -> `nb_diag_20.json`, `nb_analyze.py`). Scores match the established baseline arm exactly (mean 69,985, min 62,668, max 91,032; opponent 3,455-3,514), so the recording is verified clean.
**Classification tags**: every finding is labeled exactly one of OBSERVED FACT / DIRECT MEASUREMENT / DERIVED MECHANISM / HYPOTHESIS / SPECULATION.

---

## 1. Executive summary

Two bottlenecks dominate the evidence, in opposite directions:

1. **The strawberry fertilizer-application engine never fires (the largest ceiling).** The engine buys 99.5 units of fertilizer per game (~$8.5k, days 12-24, 8/day cap) but **0% of it is ever applied** to the field (DIRECT MEASUREMENT: `fertilized_until_day = -1` on every strawberry and melon tile in all 20 games). The environment's rule (env source `kaggriculture.py:785-787`) is: a strawberry production event yields **+2 units only if the plant was watered the previous day AND fertilized**; otherwise +1. With zero application, every strawberry event in the game produces +1, so the entire +2 uplift - roughly **+315 units/game, ~$30-40k/game at strawberry prices - is left on the table**. The catch is well-documented: the Phase-14 attempt to raise the fertilize priority crashed the score ($68,219 -> $51,791, queue flood starving watering/planting). The naive fix is proven-fatal; a safe design is the open question. Highest leverage, highest risk.

2. **The melon fill-hour gap (the most defensible realized dollar gap).** 95% of melon volume (1,513 of 1,586 units across 20 games) is sold at hour 1 at an average realized $231.8, while the same day's opening quote averages $249.5. On melon-sell days the price drops ~$15 at h1 and stays flat all day (supply shock), resetting only the next morning. The realized gap is **+$17.7/unit on 75.6 units/game ~ +$1,340/game** (DIRECT MEASUREMENT). The only escape is selling the next morning (overnight hold), which is exactly the sell-timing category the WP3-A validation rejected for other commodities; net value after the cash-flow cost is uncertain (HYPOTHESIS) and would need its own validation.

Everything else measured is small or already closed: watering coverage is 93.1% (6.9% of strawberry tile-days unwatered-yesterday) and is worth ~$0 standalone (the +2 needs the fertilizer); the h0-5 queue is 50% hires with only 6/game saturation steps; the cash curve re-confirms the mid-game cash/score correlation previously demoted.

## 2. Immutable baseline

- Repo: `C:\Users\muham\OneDrive\Desktop\test-kaggriculture`, commit `2d6c2143656be86e07200818e803c3b74f59615e`, tag `stage-3-final`, CRIT 5.46 (projection MAE).
- Stage 3 contracts frozen: Theorem A, V/S/T, d*, g = V - S, mixed-item g-ranking, shadow/LP, capacity invariants, reconciliation, execution_cap, projection semantics, raw occupancy, force-dump, R1/X2b wheat gate, Q6, state semantics, ownership boundaries. No reopening authorized.
- 20-game starter baseline (this session's run): mean 69,985, median 71,308, min 44,955, max 91,032, 20/20 wins.
- Official benchmark: 17-game avg $70,908; acceptance gap = $85,000 - $74,737 = $10,263.
- No production code was changed during this analysis; only isolated temp instrumentation was used.

## 3. Consolidated previous findings (evidence carried forward)

| Finding | Evidence | Status |
|---|---|---|
| Watering gaps ~1.4/game (5-game) | OBSERVED FACT | Superseded by this session's corrected 20-game measurement (6.9% of tile-days; see section 6) |
| Melon morning race +$14.3/unit (5-game) | DIRECT MEASUREMENT | Confirmed and refined: +$17.7/unit realized gap, 20 games |
| Acceptance gap $10,263 | OBSERVED FACT | Stands |
| Entry control closed | OBSERVED FACT | V=$0, closed |
| Labor coverage (100% production-day feeding) | OBSERVED FACT | Stands |
| Hire lever closed (economy.py:73-74) | OBSERVED FACT | Stands - future capacity gains must come from allocation |
| Hires 305.5/game, ~$7,740, ~11% of profit | OBSERVED FACT | Stands |
| Peak plants 52.7 / animals 10.1 / quadrants 4.0 / hands 12.0 | OBSERVED FACT | Stands |
| Money trajectory d0 $123 -> d29 $70,908 | OBSERVED FACT | Re-measured this session (section 6) |
| Cash/scale demoted (weak d15-cash corr) | OBSERVED FACT | Re-checked this session (section 6), remains demoted |

## 4. Rejected hypotheses (do not reopen without new evidence)

- **E1 full-feeding** -$5,440/game. Rejected.
- **FDE feed-demand engine** -$10,545/game. Rejected.
- **SRA shed reservation** -$2,371/game. Rejected.
- **H2 melon early exit** -$653/game. Rejected.
- **Wheat engine** -$4,687/game. Rejected.
- **WP3-A intraday sell-window shift** (SB/milk/wool held to h21-22): -$1,184/game on starter, -$4,464 on wheat, +$802 (n.s.) on leader; projection re-verification FAILED (wrapper MAE 6.42 > baseline 5.46; worst cell d11+3 = 15.40) -> STOP condition fired; classification REQUIRES EXPLICIT STAGE 3 REOPENING. **User decision: rejected; no sell-timing policy may be implemented.**
- **Fertilize at priority 2** (Phase 14): 83-game avg $68,219 -> $51,791. Rejected (queue flood starves watering/planting).

The WP3-A rejection is scoped to SB/milk/wool/egg timing and does NOT prejudge the melon's next-morning hold, but the melon's candidate sits in the same architectural category and must be treated as requiring the same explicit authorization.

## 5. Remaining candidate bottlenecks

1. **C1 - Strawberry fertilizer application engine** (0% application; +2 joint production never fires).
2. **C2 - Melon fill-hour price gap** (h1 dump; day-long supply shock; next-morning reset).
3. **C3 - h0-5 order-queue composition** (hires 50% of orders; 10-cap saturation 6 steps/game).
4. **C4 - Early-game cash throttle** (d5-10 cash ~$82-111; mid-game cash correlates with score).
5. **C5 - Strawberry end-dump timing** (d27-29 ~97 units/game dumped; WP3-A-adjacent domain).
6. **C6 - Melon plan marginal** (last units fill at $150-200; plan-size question).

## 6. Evidence for each candidate

### C1 - Strawberry fertilizer application engine

- **DIRECT MEASUREMENT (fert buys)**: 99.5 units/game bought (median 102, min 78, max 103), days 12-24, ~8/day (the engine's cap), at prices ~67-92. Engine code verified in `src/economy.py:542-557`: `fert_target = min(40, max(4, berry_plants))`, shed-only stock gate, `FERT_BUY_FROM_DAY=10`, `FERT_BUY_TO_DAY=24`, `FERT_BUY_MAX_PRICE=99`. Buys start on d12 in practice (d10-11 cash ~$82-111 cannot clear the engine's floor).
- **DIRECT MEASUREMENT (application = 0%)**: `fertilized_until_day = -1` on **every** strawberry tile (829 tile-days, seed 1; 3,205 producing strawberry plant-days across 20 games) and every melon tile (110 tile-days, seed 1). `0 of 3,205` producing strawberry plant-days were fertilized through the next day. The FERTILIZE job exists at priority 5 (`src/planner.py:148-167`, "field otherwise idle") but never dispatches because the field is never idle; the wheat_engine comment states this explicitly.
- **OBSERVED FACT (env rule)**: `kaggriculture.py:785-787`: production event = +2 units iff watered the previous day AND `fertilized_until_day >= current_day`; else +1. The fertilizer's value is strictly joint with watering.
- **OBSERVED FACT (production level)**: strawberry events are all +1; production ~315-330 units/game (sold 183/game at $130-160 + ~160 end-state yield), revenue ~$26k/game.
- **DERIVED MECHANISM**: the bought fert flows: buy (99.5) + animal collection (~180) - sold (286) - reserve (min(20, 2+berries//4) ~13) - applied (0). The entire application path is dead; the fert stock is eventually re-sold at ~$84, i.e., the engine's ~$8.5k is working capital that produces nothing.
- **HYPOTHESIS (ceiling)**: if every strawberry event were watered-yesterday + fertilized, events would yield +2: ~+315 units/game at strawberry prices ~$130-160 -> **~+$30-40k/game**. Absorption is feasible (production would rise to ~600-660 over the season; daily sell_capped capacity is 80/day and the end-dump clears the rest). **The Phase-14 precedent (fert@2, $68,219 -> $51,791) proves the naive fix is fatal; the ceiling is real only if a queue-safe scheduling design is found.**

### C2 - Melon fill-hour price gap

- **DIRECT MEASUREMENT (raw fills by hour, all 20 games)**:
  - h0: 48 units @ $252.9 avg (range 229-268)
  - h1: **1,513 units @ $231.8 avg (range 150-250)** - 95% of all melon volume
  - h14: 10 @ $245.0; h21: 5 @ $268.0; h23: 10 @ $256.5
- **DIRECT MEASUREMENT (sell-day price structure)**: on the 77 game-days with a melon sell, the recorded melon price is h0 $249.5, then h1-23 flat $234.8 (n=77 each). The day's max is at h0-7 in 77/77 sell days. On non-sell days the price is flat ~$248 all day.
- **DIRECT MEASUREMENT (realized gap)**: fills realize $231.8-234.8 vs the day-wide max: **+$1,591/game total, +$20.1/unit; vs the h0 open specifically +$17.7/unit on 75.6 units/game ~ +$1,340/game**.
- **DERIVED MECHANISM**: the day's entire melon harvest arrives overnight/h0 and is dumped in one h1 order (the melon gate in `src/economy.py:603-605` is effectively always-true at prices >= 30). The ~76-unit supply shock depresses the price ~$15 for the rest of that day; demand absorbs it overnight and the h0 resets to ~$250. Within-order self-suppression is only ~$2-3/unit (first-quote $236.8 -> next-step $235.0); the day-level effect dominates.
- **HYPOTHESIS (realizability)**: the only higher-price window is the next morning's h0. An overnight hold of the day's melons (~76 units; shed capacity 100, end-of-day melon shed 6.5-8.0, so headroom is adequate) would realize ~+$15-18/unit, but delays the melon revenue by one day - the same cash-flow mechanism that sank WP3-A. Net value uncertain, plausibly **+$450-1,300/game**, and its hour-0 arrival would land inside the same-day projection window (no h22-23 rollover violation), but this is HYPOTHESIS pending validation.
- **OBSERVED FACT (sale schedule)**: melon sells concentrate at d12 (642 units/20 games = first harvest wave), d20 (158), d23-24 (345+256); sells occur d11-25 only.

### C3 - h0-5 order-queue composition

- **DIRECT MEASUREMENT**: h0-5 orders across 20 games: sells 2,499, buys 2,657, hires 5,178 (50% of all h0-5 orders). 10-cap saturation: 123 steps (6/game). Sells are appended first in `build_orders` (economy.py:465), so sells are never cut by the cap; the cap trims buys/hires tails.
- **DERIVED MECHANISM**: the queue is dominated by hire orders (the hire ramp, 10.2 hands/day); the 6/game saturation steps defer a small tail of buys into later hours each day. The cash-flow effect is second-order (buys are already cash-gated) - not a primary bottleneck.

### C4 - Early-game cash throttle

- **DIRECT MEASUREMENT** (h0 cash by day + score correlation, 20 games):
  - d0 $3,000 (corr +0.00); d5 $111; d10 $82 (corr -0.10); d14 $2,825 (corr +0.52); d18 $4,676 (+0.39); d22 $16,154 (+0.72); d26 $44,054 (+0.92); d29 $63,788 (+0.98).
- **DERIVED MECHANISM**: d5-10 is expansion-cash-constrained (the seed/animal purchases outrun revenue); the d10 negative correlation means the early spenders (lowest d10 cash) score highest. This is the previously-demoted cash/scale finding re-measured; the correlation at d14-22 (+0.52/+0.72) is consistent with "mid-game cash enables the late-game expansion" but was previously demoted as non-actionable (no clean lever survives the planner's constraints).

### C5 - Strawberry end-dump timing

- **DIRECT MEASUREMENT**: strawberry sells: d13 390 (post-hold release), then steady d14-26 (~86/game), then d27 647, d28 600, d29 690 across 20 games (~97/game end-dump at the day>=27 sell-all).
- **HYPOTHESIS**: the d27-29 dump rides the late-game strawberry price path; any timing change is inside the WP3-A-rejected sell-timing category. No new evidence in this session. Kept only as a residual reference.

### C6 - Melon plan marginal

- **DIRECT MEASUREMENT**: melon fills range down to $150 (hour-1 range floor); the last units of the day's order fill at the depressed tail.
- **SPECULATION**: the 12-melon plan's marginal units may earn ~$150-200/unit while the average is $231.8. Whether the marginal melon beats the marginal strawberry/wheat allocation is not measurable from price data alone (the price level is ~flat across days at ~$248 outside sell days). No action recommended without a valuation-based analysis; listed for completeness.

## 7. Quantified opportunity

| Candidate | Measured/estimated opportunity per game | Confidence | Class |
|---|---|---|---|
| C1 fert application engine | +$30-40k ceiling (event uplift ~315 units) | Ceiling: DERIVED; realizability: HYPOTHESIS (Phase-14 crash) | HIGH ceiling, HIGH risk |
| C2 melon fill-hour gap | +$1,340 realized gap; +$450-1,300 net if next-morning hold works | Gap: DIRECT; net: HYPOTHESIS | MEDIUM |
| C3 queue composition | ~$0-200 (deferred buy tails) | DIRECT (small) | LOW |
| C4 cash throttle | previously demoted; no clean lever | DERIVED (weak) | LOW |
| C5 end-dump timing | unknown; inside rejected category | HYPOTHESIS | LOW |
| C6 melon marginal | unknown | SPECULATION | LOW |

## 8. Per-seed / distribution analysis

- **Melon (20 games)**: units 50-125/game (mean 79.3); realized gap vs day-wide max $0-885 per the sell-step-daymax metric, but the true day-wide gap is $17.7/unit on every unit sold at h1 - i.e., the opportunity scales with melon volume and is present in every game with a h1 sell (all 20). No game shows fills at the h0 open in volume; the h0 only ever carries 2.4 units/game.
- **Watering (20 games)**: 897 of 12,908 strawberry tile-days (6.9%) unwatered-yesterday; per-day share rises in the late game: d14-16 5-12%, d18-22 5-9%, d24 12%, d26 10%, d28 11%. Distribution is all `consecutive_unwatered = 1` (no observed 2-day deaths).
- **Fert buys (20 games)**: 78-103/game (near the 8/day cap every game; engine is deterministic and cash-gated).
- **Cash**: d10 cash ranges widely across seeds (spenders vs savers); the d22+ correlation with score is +0.72 to +0.98 - cash at d22-26 is nearly collinear with the final score (revenue-driven, not causal).

## 9. Architectural ownership

- **C1**: `src/planner.py:148-167` (FERTILIZE priority-5 idle-fill that never dispatches) + the job dispatcher's ordering + `src/economy.py:542-557` (buy engine that stocks but cannot apply). Owned by the **planner/field-execution layer** - Stage 4's planner scope.
- **C2**: `src/economy.py:603-605` (melon sell gate: immediate sell on arrival) within `MarketEngine._sell`; the sell-first order construction (economy.py:465). Owned by the **execution-policy layer** (MarketEngine) - Stage 4's execution-policy scope.
- **C3**: `src/economy.py:465-469` (order construction order + hire ramp). Execution-policy layer.
- **C4/C5/C6**: planner/valuation/execution-policy cross-cutting; previously demoted or inside rejected categories.

## 10. Stage 3 boundary analysis

- Neither C1 nor C2 violates any Stage 3 contract: no theorem, valuation rule, projection semantic, or capacity invariant is touched by either hypothesis. The projection's h0-snapshot semantics would be exercised by C2's next-morning arrival (same-day, no h22-23 rollover) - the WP3-A failure mode does not apply mechanically, but the WP3-A report's classification ("REQUIRES EXPLICIT STAGE 3 REOPENING") was triggered by a projection violation; C2's validation must re-verify the projection the same way before any implementation.
- C1's change is confined to the job queue (planner), not the projection inputs; the yield uplift is a production-side change the projection models through the measured watering/yield path (config constants `first_yield`/`interval`/`max_yield` unchanged).
- Neither candidate requires reopening any frozen Stage 3 contract; both are Stage 4 scoped.

## 11. Stage 4 relevance

- C1 is the flagship Stage 4 planner question: the scheduler's priority design that safely enables the joint +2 production without the Phase-14 queue flood. It is the largest single defensible performance pool in the codebase.
- C2 is the Stage 4 execution-policy question (MarketEngine sell timing), explicitly conditional on a WP3-B-style validation because of the WP3-A precedent.

## 12. Opponent-information availability analysis

- Both candidates depend only on public market data (prices) and private own-farm state - both available to the agent. No opponent inventory, purchases, planner state, or hidden economic state is required by either mechanism.
- The scripted starter is an evaluation environment only; neither candidate's decision logic would reference opponent state at runtime. **Complies with the no-opponent-private-information constraint.**

## 13. Risk analysis

- **C1 (HIGH)**: the Phase-14 precedent ($68,219 -> $51,791) proves priority-raising floods the queue and starves watering/planting; the fix must keep application at idle capacity without stealing field actions. Validation must reproduce the full 20-30 game A/B, not a spot check. Cash-flow risk: fertilizer bought (d12-24) already exists; application consumes stock that otherwise re-sells - the accounting shift is small but the queue interaction is the danger.
- **C2 (MEDIUM)**: the next-morning hold delays revenue by one day (the WP3-A failure mechanism); shed-capacity headroom is adequate (76 held + ~8 existing < 100) but force-dump (SHED_DUMP_AT) could pre-empt the hold on high-volume days; projection re-verification is mandatory before any implementation (WP3-A's STOP condition precedent).
- **C3/C4/C5/C6 (LOW)**: no action proposed.

## 14. Ranked bottlenecks (#1 = highest leverage)

1. **C1 - Strawberry fertilizer application engine** - evidence: DIRECT (0% application, 3,205 plant-days; env +2 rule); expected: **+$30-40k ceiling**; risk: HIGH (Phase-14 crash); fit: Stage 4 planner; validation cost: HIGH (queue-safe design needed first); confidence: ceiling HIGH, realizability LOW-until-designed.
2. **C2 - Melon fill-hour price gap** - evidence: DIRECT (+$17.7/unit, 75.6 units/game); expected: **+$1,340 realized, +$450-1,300 net plausible**; risk: MEDIUM (cash-flow, WP3-A category); fit: Stage 4 execution-policy; validation cost: MEDIUM (20-game A/B + projection re-verify); confidence: MEDIUM.
3. **C3 - Queue/hire composition** - expected: ~$0-200; LOW.
4. **C4 - Cash throttle** - previously demoted; LOW.
5. **C5 - Strawberry end-dump timing** - inside rejected category; LOW.
6. **C6 - Melon plan marginal** - SPECULATION; LOW.

## 15. Recommended next investigation

C2 first, because it is the only candidate with a fully-quantified realized gap and a tractable validation path, and its result is decision-relevant regardless of sign (the WP3-B-style A/B would close the last open sell-timing question and free the C2 question for good). C1's design work (a queue-safe application scheduler) should proceed in parallel as a design-only exercise, with the validation gated on the design review, because its ceiling dwarfs everything else but its failure mode is known and fatal.

## 16. Candidates explicitly rejected (this session)

- **C5 strawberry end-dump timing**: inside the WP3-A-rejected sell-timing category; no new evidence; rejected as an action, kept as reference.
- **C4 cash throttle**: re-measured, re-demoted (correlation is revenue-collinear at d22+; no clean lever).
- **C6 melon plan marginal**: SPECULATION only; no action without a valuation-grounded analysis.
- **C3 queue composition**: measured small; no action.

## 17. Proposed validation work package (for separate authorization)

- **WP-NB1 (melon next-morning hold)**: A/B vs the unmodified agent, 20 seeds each arm (seeds 1-20): variant = melon sells held to the next day's h0 (within-shed cap and force-dump guards), everything else identical. Metrics: d_score, price deltas, volume deltas, cash-curve deltas, entry-control counters, projection MAE re-verification (baseline 5.46 vs variant), benchmark 17-game check. STOP conditions: projection MAE > baseline + 0.5, or d_score < 0 with a wide interval, or entry-control regressions.
- **WP-NB2 (fert application scheduler design)**: design-only first: a scheduler that places FERTILIZE strictly at idle hands (never displacing WATER/HARVEST/PLANT), e.g., per-field refill budgeting with the phase-14 lesson; then the same A/B as WP-NB1 plus a queue-composition audit (no priority-2 flooding).
- Both packages are analysis/validation only until authorized; neither touches the frozen Stage 3 contracts.

## 18. Required authorization

- WP-NB1: **sell-timing authorization** (explicitly NOT granted by the WP3-A decision - the WP3-A rejection covered SB/milk/wool/egg; the melon hold is a distinct mechanism but the same category, so a separate explicit authorization is required).
- WP-NB2: **planner job-queue authorization** (the Phase-14 precedent makes any FERTILIZE priority change a prohibited experiment without explicit sign-off).
- No Stage 3 reopening is requested; if the WP-NB1 projection re-verification fails, STOP and escalate (the WP3-A classification applies).

## 19. Final recommendation

Run WP-NB1 (melon next-morning hold) first: it is the only candidate with a measured, defensible per-unit gap (+$17.7/unit on 75.6 units/game) and a bounded validation cost; a clean positive would be the first sell-side win, a clean negative would finally close the sell-timing question. In parallel, fund WP-NB2's design phase for the fertilizer application scheduler - the 0% application rate against the env's +2 joint rule is the single largest untouched performance pool in the game, and only a queue-safe design (the Phase-14 lesson) stands between the current state and ~2x strawberry production.