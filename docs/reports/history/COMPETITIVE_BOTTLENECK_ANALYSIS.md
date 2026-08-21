# Competitive Bottleneck Analysis

**Status:** Analysis and definition only. No production capability was added or changed.
**Baseline:** commit `2d6c2143656be86e07200818e803c3b74f59615e`, tag `stage-3-final` (CRIT 5.46 < 6.00).
**Deliverable:** this report. It defines the ranked bottlenecks, the highest-value one, and the proposed next Work Package (WP3). Nothing here is implemented or authorized.

---

## 1. Executive Summary

The audited agent wins 100% of its games against the starter (avg $74,737 over 83 games) but misses the acceptance target of $85k and is structurally behind the real ladder leaders (decoded ladder game: $99,105 / $89,434).

Every previous improvement attempt that changed *quantities* — feed demand (E1 −$5,440), feed-demand engine (FDE −$10,545), shed reservation (SRA −$2,371), melon early exit (H2 −$653), wheat engine (−$4,687) — **hurt**. The production/buy side is at a sharp local optimum. The one unexplored dimension that is not a quantity change is **intraday sell timing**.

A 5-game observational measurement (seeds 1–5, unmodified agent) shows:

- Sells fill at hours 1–5 (morning) because the h0 market queue (10 orders) is saturated by buys/hires; the evening action slots are empty.
- Strawberry (96% of days) and milk (88% of days) hit their daily price **maximum in the evening hours (h17–23)**, driven by deterministic town consumption (every 4 steps). The measured gain from filling at h20–23 instead of h1–5 is **+$4.92/unit strawberry, +$4.77/unit milk, +$2.19/unit wool ≈ +$1,778/game (robust)**.
- Melon (86% of days) and fertilizer peak in the **morning (h0–7)**; melon's measured day-max gap is +$14.3/unit (the opponent dumps into the morning; the first mover at h0 captures the high) ≈ +$1,000/game (opponent-dependent, medium confidence).

**Ranked #1 bottleneck: the intraday sell-window shift** (strawberry/milk/wool → h20–23, melon → h0 priority). Evidence-backed, timing-only (no quantity change), within Stage 4 authority, ~1–2 days of work, expected +$1,900–2,500/game (~+2.5–3.5% of score; closes 18–24% of the $10.3k acceptance gap). It requires re-verification (not modification) of the WP1 projection series, because the h0 snapshot sees the sells at a different hour.

---

## 2. Baseline Definition

- Repo: `Kaggriculture-Agent-test` @ commit `2d6c214`, tag `stage-3-final`, CRIT 5.46.
- 83-game benchmark vs starter: avg **$74,737**, std $8,761, min $52,939, max $91,726, median $75,601; 100% win rate; avg profit $71,737; shed peak 86.2%; overflow 0.37 days/game. Acceptance target $85k: **not met**.
- 2-player head-to-head (10 games each, seeds 1–10, scripted offline archetypes decoded from the ladder replay):
  - vs `leader_balanced`: **10/10 W**, avg us $58,582 vs $9,491.
  - vs `wheat_machine`: **10/10 W**, avg us $53,317 vs $1,979.
  - Note: the scripted archetypes are order-of-magnitude weaker than the real ladder leaders ($2–9.5k vs $89–99k), and the shared-pool economy drops the agent's absolute score ~25–29% in any 2-player game. The head-to-head validates "beats the scripted field" but not parity with the real leaders.
- Frozen contracts (Theorem A, V/S/T, d*, g=V−S, mixed-item g-ranking, shadow/LP, capacity invariants, reconciliation, execution_cap, projection semantics, raw occupancy, force-dump, R1/X2b, Q6, state semantics, ownership boundaries): none are touched by the analysis or by WP3 as defined.

## 3. Competitive Objective

Maximize the absolute final money in a 2-player shared-pool game (reward = final money only, starting money $3,000). The shared market means both players' buy/sell volume moves the same price; the deterministic town consumption (shops every 4 steps, town center every 24) is the only guaranteed demand. The real competition is the ladder, where the decoded leaders scored $99,105 / $89,434. The competitive gap vs our starter-benchmark performance is ~$15–25k; vs the 2-player environment it is larger (our 2-player absolute average: $53–58k).

## 4. Observability Constraints

- **Observable at runtime**: market prices and inventories (per step), own shed/private state, town consumption events, farm tile states. All of WP3 uses only runtime-observable state (the market prices seen by the agent).
- **Available only in offline testing**: scripted opponents (`tests/opponents.py` — decoded approximations of the ladder leaders), A/B benchmarks, replay files. Never used to guide in-game decisions.
- **Unavailable**: the real leaders' code, their intraday behavior, their true ladder scores beyond the single decoded replay ($99,105 / $89,434).

## 5. Current Performance Mechanisms

- **Sell gates** (src/economy.py `_sell`): per-day `sold_today` dedupe caps; SELL_HOLD_DAY windows (strawberry d13+, milk d8+/bull-hold, wool d6+, egg d16+); Phase 5.3 anticipatory exit; force-dump at 80% shed occupancy; melon sells when price ≥ 30 or day ≥ 12; fert keeps a berry-scaled reserve; wheat gate ≥ 30; day ≥ 27 sells everything.
- **Market fill semantics** (env `_process_market`): all orders in the per-step queue (≤ 10) fill **at the submission step**, per-unit lockstep, quoted at the pre-commit inventory. The submission hour therefore determines the fill price exactly.
- **Buy/expansion**: hire pacing, land at LAND_DAYS, seed/animals via `PLAN`, feed buys capped by FEED gates, the v15 strawberry hold + EXIT mechanism (Stage 3, WP1-verified, MAE 5.46).
- **Planner (execution)**: job queue with priorities; watering ≥ feeding ≥ care ordering; the WP1 entry-control layer (advisory).

## 6. Bottleneck Candidates

| ID | Candidate | One-line description |
|----|-----------|----------------------|
| A | Intraday sell-window | Sells fill at h1–5 (morning); strawberry/milk/wool peak in the evening, melon/fert peak in the morning |
| B | Melon morning race | Melon's daily max is at h0–7 on 86% of days; our fills land at h1.8 (post-dump) |
| C | Strawberry watering gaps | 8% of production days go unwatered (−1 unit each) |
| D | Wheat/fert arbitrage | Leaders trade 722–1,271 wheat; our engine attempt failed vs starter |
| E | Cash/scale expansion | Mid-game cash crunch limits herd/field growth |
| F | Labor/execution coverage | fed_cov min 0.855 in the 83-game benchmark (worst day) |
| G | Entry-control / projection shortfall | WP1: 1 event / 20 games, exposure V = $0 (closed) |

## 7. Evidence per Candidate

- **A (sell-window)**: 5-game hourly price-path measurement (seeds 1–5, unmodified agent):
  - Avg fill hours: wheat 1.75, strawberry 2.71, melon 1.77, milk 2.64, wool 5.22, fert 4.51. The h0 market queue (10 orders) is saturated by buys/hires; the evening slots are empty.
  - Daily price max at h17–23: strawberry 96% of days, milk 88%, wool 32%; at h0–7: melon 86%, fert 87%, wheat 64%.
  - Realized → h20–23 price gain: strawberry **+$4.92/unit** (925 units), milk **+$4.77/unit** (788), wool **+$2.19/unit** (479) = **+$8,890 over 5 games ≈ +$1,778/game**. The day-max theoretical ceiling is +$4,248/game.
  - Mechanism: town consumption (steps 4,8,12,16,20 + center at 24) lowers the shared inventory through the day → scarcity prices rise to the evening peak; the deterministic consumption makes the evening fill realizable, not luck.
  - No quantity changes: the units, gates, caps, force-dump thresholds are all unchanged — only the submission hour.
- **B (melon morning race)**: melon day-max gap +$14.3/unit; the fills at h1.77 land after the opponent's h0–1 dump. Selling at h0 (queue priority) ≈ +$5,020/5 games ≈ +$1,004/game, opponent-dependent (medium confidence — in a 2-player ladder the race is against a strong player, not the random starter).
- **C (watering)**: 5-game registry scan: strawberry production-day watering 86.7–100% (7 missed production days / 5 games = 1.4/game × ~$231 = −$323/game). Zero plant deaths (2-strike rule never hit), zero animal escapes.
- **D (arbitrage)**: the decoded leaders' wheat volume (722–1,271 sold) vs our 194. Our WHEAT engine attempt: −$4,687/game (avg 65,952) vs starter. Theory: the leaders' success depends on a buying counterparty (leader-2 bought 911 wheat; our starter opponent buys nothing, so our buys/sells moved the price against us). Untested in a 2-player game with a buying opponent. The scripted wheat_machine archetype loses money doing it (avg $1,979) — the archetype is a weak decode, not a proof of failure.
- **E (cash/scale)**: corr(d15 cash, score) = **+0.25** (weak); corr(d10 cash, score) = **−0.26** (highest-scoring games have *lower* d10 cash — they spend more early). All scale/quantity toggles (E1, FDE, SRA, H2) hurt. The variance driver is the market draw (tail analysis: worst games have strawberry/wool end-price collapses with similar plants/animals). Demoted.
- **F (labor)**: 5-game measurement: production-day feeding 100%, care coverage ~100%, escapes 0; the 83-game fed_cov min 0.855 is a single worst-day artifact (1–2 of 10 animals unfed on one day ≈ −$300–500 worst-case). Watering: 92% (candidate C). Non-bottleneck.
- **G (entry-control)**: WP1 closed: 1 event / 20 games, 10/11 builds cleared, force-dump 0, exposure V $0, MAE 5.46. The seed-13 shortfall (projected 92 → realized 100) is a projection-shortfall class, not an entry-control defect, and is not auto-promoted to a bottleneck (per authorization).

## 8. Economic Impact

- Revenue/game ≈ $149k: strawberry $42.4k (183 @ $231.6), milk $35.7k (138 @ $258), fert $23.6k (284 @ $83.3), melon $20.1k (88 @ $229.8), wool $19.1k (98 @ $194.7), wheat $8.1k (194 @ $41.8). Costs ≈ $74k (seeds ~$14.6k, wheat/fert buys ~$19k, animals $6k, land $7k, hires $7.8k).
- A +$1,900–2,500/game shift = +2.5–3.5% of score ≈ +18–24% of the $10.3k acceptance gap. The 5-game measured robust component alone (+$1,778/game) moves the 83-game average from $74,737 to ≈ $76,500 (projected from the price-path data, pending A/B).

## 9. Competitive Impact

- The leaders' decoded edge is wheat/fert volume (+timing) and the d10–12 melon peak; our measured edge is intraday price capture — a dimension none of the previous experiments touched and the module docstring itself flags as the remaining allocation lever ("sell timing / order mix, not more hands").
- The timing shift is opponent-agnostic: the intraday path is driven by the deterministic town consumption, so the relative gain survives 2-player games (the head-to-head environment where our absolute scores drop to $53–58k).
- It does not close the full leader gap alone; the remaining gap is market-draw variance + the unproven arbitrage hypothesis.

## 10. Bottleneck Classification

- **A — Proven** (measured on the unmodified agent, robust across all 5 games, mechanism confirmed in env source).
- **B — Strong-but-needs-measurement** (the +14.3/unit gap is measured; the fill at h0 in a 2-player game is not).
- **C — Proven but small** (measured, $323/game).
- **D — Hypothesis-only** (leaders' single-replay evidence; our attempt failed in a market without counterparty demand).
- **E — Non-bottleneck** (correlations reject it; all scale toggles failed).
- **F — Non-bottleneck** (production-day coverage 100%, escapes 0).
- **G — Closed** (WP1). Seed-13 projection shortfall: **separate class (projection-shortfall), not auto-promoted**.

## 11. Ranked Bottleneck Table

| # | Candidate | Class | Mechanism evidence | Confidence | Frequency | Economic impact | Competitive relevance | Observable | Within Stage 4 authority | Requires Stage 3 reopening | Complexity | Regression risk | Expected value |
|---|-----------|-------|--------------------|-----------|-----------|-----------------|----------------------|------------|--------------------------|----------------------------|------------|-----------------|----------------|
| 1 | A: sell-window shift | Proven | hourly price path, 5 games | High | Every day, all products | +$1.9–2.5k/game | High (opponent-agnostic) | Yes (runtime prices) | Yes | No | Low | Low–Med | **High** |
| 2 | B: melon morning race | Strong | day-max gap +14.3/unit | Med | ~70 melon units/game | +$0.8–1.0k/game | Med | Yes | Yes | No | Low | Med | Med–High |
| 3 | C: watering gaps | Proven | registry scan, 8% missed | High | 1.4 events/game | +$0.3k/game | Low | Yes | Yes | No | Low | Low | Low |
| 4 | D: wheat/fert arbitrage | Hypothesis-only | leaders 722–1,271 vs our 194; our attempt −4.7k vs starter | Low | Game-long | +$5–15k if true | High | No (counterparty-dependent) | Yes | No | High | High | Uncertain |
| 5 | E: cash/scale | Non-bottleneck | corr +0.25 / −0.26 | — | — | ~0 | — | — | — | — | — | — | — |
| 6 | F: labor coverage | Non-bottleneck | 100% prod-day feeding, 0 escapes | — | worst-day artifact | ~0 | — | — | — | — | — | — | — |
| 7 | G: entry-control | Closed | WP1 evidence | High | 1/20 games | 0 | Low | Yes | — | No | — | — | 0 |

Ranking rule applied: evidence, then expected competitive value. A wins on both. D is ranked #4 despite its large upside because the evidence is a single ladder replay and our only direct test failed.

## 12. #1 Highest-Value Bottleneck: Intraday Sell-Window

**Definition**: the MarketEngine's sell orders currently fill at h1–5 (the h0 queue is consumed by hires/buys; the sells then land after the opponent's morning dumps). The deterministic town consumption (shops every 4 steps, town center every 24) pushes scarcity prices to the evening peak (strawberry 96%, milk 88% of days) and the morning pre-dump is the melon/fert peak (86%/87% of days).

**Measured value (5 games, unmodified agent, price-path data)**:
- Fill at h20–23 instead of h1–5: strawberry +$4.92/unit, milk +$4.77/unit, wool +$2.19/unit → **+$1,778/game** robust.
- Melon fill at h0 (queue priority, first mover): up to +$14.3/unit → **+$1,004/game** (opponent-dependent).
- Fert/wheat: ±$1/unit, neutral (keep morning).

**Why it is safe (mechanics, verified in env source)**:
- All orders fill at the submission step — the hour shift changes only the fill price, not the quantities, gates, caps, force-dump (80% shed), SELL_HOLD_DAY windows, EXIT/anticipatory-exit, or the planner.
- The h0 shed occupancy is invariant to the shift (units sell 0–5h before the next snapshot instead of 0–5h after; the 24h totals and the peak occupancy are unchanged) → the force-dump and the WP1 entry-control machinery see the same h0 state.
- Cash arrives same-day (evening), so the v11.1 rule "sell-timing must never gate the expansion capital" is respected (no deferral across the day boundary; the h0 RESERVE is unchanged).
- Evening action slots are empty (buys/hires are morning-only), so the 10-order cap does not compete.

**Why previous similar experiments failed and this one does not**: E1/FDE/SRA/H2/WHEAT all changed *what/how much* is sold or bought — the shared pool punishes quantity. The sell-window shift changes *when* (price capture), with zero quantity change. The v13→v14 day-level hold lessons (+30–40% vs sell-on-sight) are the same mechanism at the day scale; the intraday hour is the unexplored dimension.

**Dependencies / re-verification required before landing (not part of this analysis)**:
1. The WP1 projection series records the sell orders at their submission hour; the h0 snapshot's "today's committed sells" changes with the hour shift → re-run `validate_projection` (MAE ≤ 6.00) and the WP1-style entry-control measurement on the modified agent; the projection *logic* is unchanged (re-verification, not modification).
2. The market-strategy parity suite (`test_market_parity.py`, oracle `monolith_ref.py`) — the hour gate changes the order emission; parity must be updated deliberately and re-verified (the oracle comparison is itself a measurement).

## 13. Stage 3 Reopening Candidates

**None identified.** Every ranked bottleneck is a Stage 4 (MarketEngine/planner) concern:
- A/B: MarketEngine submission-hour gate — Stage 3 contracts untouched.
- C: planner watering priority — planner-level, contracts untouched.
- D (if ever pursued): a MarketEngine buy/sell capability — Stage 3 contracts untouched.
The projection/entry-control layers require **re-verification** (measurement) after any of these, not modification. The seed-13 projection shortfall remains a projection-semantics observation, reported separately, not promoted.

## 14. Proposed Next Work Package (WP3 — for separate authorization)

**WP3: Intraday Sell-Window Shift (timing-only).**
1. Add a per-product submission-hour gate to the MarketEngine sell path: strawberry/milk/wool at h20–23; melon at h0 with a guaranteed queue slot; fert/wheat unchanged (morning). All quantity decisions, gates, caps, force-dump, hold windows, and the EXIT mechanism unchanged.
2. Re-verify: full regression (valuation 19, allocation 13, state, projection, strategy parity, navigation parity, planner, market parity 5/5), `validate_projection` (MAE ≤ 6.00), a WP1-style entry-control re-measure, then a 20-game A/B (seeds 1–20) and the 83-game acceptance gate re-run.
3. Deliver: A/B evidence JSON + a one-page WP3 report; commit only on explicit authorization.

## 15. Success Criteria (WP3)

- A/B gain ≥ +$1,500/game (20 games, same seeds) with no game below the current min ($52,939).
- 83-game acceptance avg ≥ $76,300 (projected from the measured +$1,778/game) and unchanged win rate (100%).
- Full regression green; `validate_projection` MAE ≤ 6.00; WP1 entry-control re-measure: V = $0, FP = 0, FN = 0.
- No force-dump/overflow regression (shed peak ≤ 86.2%, overflow ≤ 0.37 days/game).

## 16. Value / Time / Risk

- **Value**: +$1,900–2,500/game measured-implied (robust component +$1,778). At the 83-game scale, ≈ +$0.16–0.21m per 100 games. Closes 18–24% of the acceptance gap with one low-complexity change.
- **Time**: 1–2 days (gate implementation ~0.5 day; re-verification suite + A/B ~1–1.5 days).
- **Risk**: Low–Medium. Residual risks: (a) the projection-series hour shift (mitigated by re-verification, logic unchanged); (b) the melon morning-race is opponent-dependent (mitigated by keeping melon's change minimal and measuring in the A/B); (c) the evening cash timing is untested at the h0-buy gates (mitigated by the same-day arrival and the unchanged RESERVE). No Stage 3 contract risk.

## 17. Risks

1. **Projection-series shift**: the WP1-verified MAE 5.46 was measured with morning sells; the hour gate moves the recorded series (re-verify, do not modify).
2. **Melon opponent-dependence**: the +$1,004/game assumes a first-mover fill at h0; against a strong opponent the race may not pay (keep melon separate from the strawberry/milk/wool gate so it can be reverted independently).
3. **Evening cash timing**: the day-27+ "sell everything" and the h0 buy gates assume cash at h0–5; the same-day evening cash must be confirmed in the A/B (projected safe: the RESERVE and same-day arrival).
4. **Regression-drift trap**: every prior attempt's failure mode was pool-quantity feedback; the A/B must use identical seeds and the full parity suite to isolate the hour effect.
5. **Authorization boundary**: WP3 is defined, not authorized; nothing in this analysis modifies the repo, the Stage 3 contracts, or the production behavior.

## 18. Explicit Authorization Boundary

- This analysis changed nothing: no commits, no pushes, no tag modification, no production behavior change, no Stage 3 touch. Files created: this report and the temporary measurement harnesses under `C:\Users\muham\AppData\Local\Temp\opencode\bna\` (bna_measure.py, bna_analyze.py, bna_analyze2.py, bna_prices_1.json) — none inside the repo, all observational.
- The proposed WP3 (Section 14) is a *proposal*. It requires a separate, explicit authorization before any implementation, benchmark, or commit. The Stage 3 frozen contracts require explicit Stage 3 reopening — none is proposed.
- Opponent-private information (real ladder code/scores beyond the single decoded replay) was not used and is not required.

---

*Evidence files: `benchmark_summary_30d_20260815_160547.json` + detailed CSVs (83 games); `bna_prices_1.json` (5 games, per-step prices/inventory/shed/sells + per-day farm tile scans, seeds 1–5); head-to-head runs (10 games × 2 archetypes); experiment summaries E1/FDE/SRA/H2/WHEAT/EXIT; env source `kaggriculture.py` (market/fill/consumption mechanics, verified lines 179–260, 299–340, 531–688, 715–847).*
