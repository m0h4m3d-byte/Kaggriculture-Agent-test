# Phase 6 — Leader Replay Reverse Engineering (Research Only)

**Status:** `CLOSED 2026-08-22 — EVIDENCE BANK COMPLETE (H1-H9 CLASSIFIED). RESEARCH ONLY, NO IMPLEMENTATION.`
**Mode:** READ-ONLY. Zero src/tests changes. Zero corrections. No gates touched.
**Corpus:** 9 full replays (720 steps each):
LEADER: KAWASHIGI x3 (67.4k / 118.5k / 43.3k), Arman Tuganbaev (94.1k),
Ryo Hasegawa x2 (80.0k / 95.5k), tetsuya (72.8k).
OURS: 0M0h4m3d-Byte (74.8k; opp 98.1k), 1M0h4m3d-Byte (22.7k; opp 73.2k).
**Prior art reused:** leader_behavioral_clone (KAWASHIGI decision clone with
MEASURED/INFERRED/UNKNOWN provenance) — its measured parameters were treated
as HYPOTHESES and re-tested against the OTHER leaders, not assumed.

## Sub-phases executed
- 6A Recon: corpus inventory, schema decode (farms/tiles rows, private shed,
  market orders, action farmer/hands/market lists), prior art survey.
- 6B Quantization: research/analyze_leader_replays.py -> per-day per-seat
  timelines (money, hires/hands, market orders, field ops, portfolio, herd,
  shed, submitted-sell quantities, prices) -> p6_metrics.json + p6_digest.log.
- 6C Hypothesis quantification: research/p6_hypothesis_quant.py ->
  p6_hypotheses.log (timing losses, fert revenue, idle-cash days, labor ramp,
  land, engine conversion, feed coverage, melon price curve).
- 6D Synthesis: this report.

**Measurement honesty notes:**
- SELL quantities are SUBMITTED orders; the market executes at most 10
  orders/turn and rejects oversupply (documented in the clone README).
  Revenue figures are therefore UPPER BOUNDS on executed revenue; cross-agent
  COMPARISONS remain valid (same bias for everyone), absolute levels are not.
- "Counterfactual at peak" assumes the price holds at the peak value; the
  price function is inventory-dependent, so for very large volumes it is an
  upper bound (flagged where it matters).
- rewards column in p6_hypotheses.log shows max(rewards); for OURS files our
  seat is 0: OURS#0 reward 74,762 (opp 98,080), OURS#1 reward 22,687.
- "unlocked>=3" means NW+NE+SW (SE is the 4th quadrant). No leader ever
  unlocks SE. OURS#0 bought SE (~$4k) on d12; OURS#1 on d18.

## Cross-leader measured table (key scalars)

| metric | KAWA#0 | KAWA#1 | KAWA#2 | ARMAN | RYO#a | RYO#b | TETSU | OURS#0 | OURS#1 |
|---|---|---|---|---|---|---|---|---|---|
| reward | 67.4k | 118.5k | 43.3k | 94.1k | 80.0k | 95.5k | 72.8k | 74.8k | 22.7k |
| money max d0-9 ($) | 304 | 316 | 2085 | 296 | 2121 | 2456 | 3259 | 199 | 4451 |
| first day hands>=12 | d9 | d9 | d24 | d11 | d10 | d10 | d10 | d11 | NEVER (8) |
| hands on d29 | 8 | 8 | 9 | 12* | 8 | 8 | 8 | 12 | 8 |
| land unlocks (days) | 6,11 | 6,11 | 6,10 | 5,8 | 5,10 | 6,10 | 5,10 | 7,9,12+SE | 7,10,18+SE |
| melon sell days | 10-11 | 10-11 | 10-11 | 10,16,17 | 10 | 10 | 10 | 11-22 dribble | 17+ late |
| seed order mix W/C/S/M | 76/9/7/1 | 70/9/6/1 | 25/2/10/1 | 69/0/14/3 | 101/17/11/1 | 81/5/9/1 | 69/7/8/1 | 26/0/14/7 | 1/7/0/5 |
| fertilizer units sold (submitted) | 1776 | 1547 | 238 | 136 | 232 | 268 | 229 | 265 | 45 |
| herd @d19 | 14 | 14 | 13 | 15 | 12 | 15 | 14 | 11 | 2 (escaped) |
| wheat vs strawberry @d25 | 32/21 | 28/22 | 46/13 | 32/14 | 40/6 | 42/9 | 45/4 | 0/30 | 0/0 |
| standing plants @d29 | ~3 | ~2 | 11 | 12 | 7 | 6 | 6 | 8 | 0 |

*ARMAN alone keeps 12 hands on d29 and is the only leader selling melon in
volume after d10. TETSUYA additionally used TOMATO (10 orders, 137 sold) —
the only tomato user; treated as niche, not consensus.

## Hypotheses H1-H4

### H1 — Cash-recycling: pre-saturation idle cash is treated as waste
- Evidence: every leader ends d0-9 with <$500 except the loose games
  (KAWA#2 $2.1k; RYO/TETSU $2-3k around their d6-8 expansion). Money curves
  show near-total reinvestment until the d10 liquidity event (+$8-17k).
- Counter-evidence: leaders are not zero-cash maximalists mid-game — after
  the dump they hold $10-15k while capacity saturates; idle cash post-d11 is
  normal because cash IS the score. Principle is scoped: BEFORE production
  engines saturate, idle dollars are waste.
- Generalizable: YES across 7/7. OURS#0 complies ($199 max early);
  OURS#1 violates it ($726-4451 idle d9-16 at 8 hands).
- Offline test: "invest-or-explain" rule in sim — morning cash above
  threshold must map to a queued purchase or a saturated-capacity flag;
  measure reward delta on seeds 6/12/15/17.
- Confidence: HIGH for the pattern, MEDIUM for the threshold.

### H2 — Labor ramp speed ~= growth rate
- Evidence: first-day-hands>=12 vs reward is nearly monotone over all 9:
  d9->118.5k, d10->80.0k/95.5k/72.8k, d11->94.1k/74.8k, d24->43.3k,
  never->22.7k. All leaders drop to 8 hires on d29 (ARMAN alone keeps 12).
- Counter-evidence: KAWA#0/#1 dip to 8-11 on some mid-days (d14=8) and still
  win big -> temporary dips are fine; never reaching the cap is the sin.
- Generalizable: YES (strongest single correlate in the corpus).
- Offline test: sweep hire-target {8,10,12} x ramp-day {5,8,11}; measure
  marginal reward per extra hand-day under our planner.
- Confidence: HIGH.

### H3 — Melon is a timed one-shot option: plant once on d0, dump at peak
- Evidence: shared-market MELON price $270-271 on d9-10, collapse to
  $104-178 on d11, $76-150 after (p6_hypotheses.log curve). All 7 leaders
  buy melon seeds exactly once (d0 batch of 11-12) and sell on d10(+11).
  RYO#a/b, TETSUYA: $0 timing loss; KAWA: $558-2338; ARMAN: $4944.
- Counter-evidence: none among leaders. OURS#0 sold 128 units scattered over
  d11-22 ($21.9k submitted) vs $34.8k at-peak counterfactual -> ~-$12.9k
  (~17% of reward) from window miss alone. OURS#1's 395-unit late dump is
  directionally worse (its counterfactual is volume-inflated; flagged).
- Generalizable: YES — a market-clock rule, not a playstyle trait.
- Offline test: re-time melon SELLs in recorded wh_seed traces to the d10
  window using recorded prices (pure accounting, no re-sim); then a full
  sim variant with melon-planted-once + window dump.
- Confidence: HIGH.

### H4 — Engine conversion: the strawberry annuity is wound down into a wheat sprint
- Evidence: @d25 every leader holds MORE wheat than strawberry (28-46 vs
  4-22); @d29 standing plants ~0-12. Wheat's 2-day cycle is the endgame
  sprint; berries are harvested-and-replaced, then retired.
- Counter-evidence: KAWA#0/#1 still hold 21-22 berries at d25 alongside
  wheat -> conversion is partial (parallel engines), not total replacement.
- Generalizable: YES as "engines have EXIT dates"; NO as "wheat replaces all".
- Offline test: planner variant with a berry->wheat portfolio switch at
  d20/d22; measure d25-29 revenue share from wheat vs baseline.
- Confidence: MEDIUM-HIGH.

### H5 — Wheat is the industrial backbone: a feed self-sufficiency trajectory
- Evidence: wheat dominates seed orders (69-101 events vs <=17 any other
  crop) with CONTINUOUS replant buys d15-27; feed purchases taper as the
  field ramps (RYO#a stops BUY_PRODUCT WHEAT after d15); clone MEASURED
  field target 7->19->25->33. Leaders also bulk-sell wheat (344-1202
  submitted units): wheat = cash crop AND herd feed AND endgame sprint fuel.
- Counter-evidence: KAWA still make late feed spikes (d17-28) ->
  self-sufficiency is partial; feed coverage @d19 ranges 0-1.07 among
  winners -> not a tight constraint; numeric targets vary.
- Generalizable: YES (direction); thresholds vary per leader.
- Offline test: compare our wheat-field ramp vs the 33-target; sim a
  feed-buy stop when own field >= 2.5x herd; count starvation events.
- Confidence: HIGH for direction, LOW for numeric targets.

### H6 — Fertilizer loop monetization: collect from d1, fertilize high-value crops, EXPORT the surplus
- Evidence: COLLECT from d1 in ALL 9 games. Leaders export 136-1776
  submitted units (KAWA extreme: 1547-1776 — a real secondary business);
  OURS exported only 265/45. FERTILIZE-own-crops start varies widely
  (d6-24) -> fertilizing own fields is optional; COLLECTING and SELLING
  is consensus.
- Counter-evidence: revenue magnitudes are submission-inflated (shed cap
  100 forces flow-selling; many orders reject) — directional only.
- Generalizable: YES (collect+sell universal), magnitude uncertain.
- Offline test: sim continuous COLLECT + shed-pressure SELL; measure
  incremental revenue vs labor opportunity cost of the ops.
- Confidence: MEDIUM-HIGH.

### H7 — Land: unlock exactly NE+SW early; NEVER SE
- Evidence: 7/7 leaders stop at 3 quadrants (NE d5-6, SW d8-11). SE ($4k)
  was bought by NO leader, even in the weak KAWA#2 game. OURS bought SE in
  BOTH games (d12, d18) — a purchase class with zero leader support.
- Counter-evidence: absence-of-evidence caveat; SE might pay vs weaker
  opponents — untested here (one opponent pool per file).
- Generalizable: YES within this pool.
- Offline test: ablation forbidding SE in sim; measure reward delta on
  fixed seeds (expect >=0 if the $4k is redeployed into flowing assets).
- Confidence: MEDIUM-HIGH.

### H8 — Animals: staged small annuity, capped by feed logistics, price-mixed
- Evidence: leaders stage herds in 2-4 batches ending by d11 (13-16 animals)
  then STOP (ARMAN d18 +4 the only exception). KAWA's d11 cow-vs-sheep choice
  tracked the MILK/WOOL price ratio (clone MEASURED both games). OURS#0
  drifted to 14 via daily single buys (same end state, no batching); OURS#1
  let the herd escape (2 @d19 -> 0 @d25) — unfed animals destroy capital AND
  the fertilizer loop that depends on them.
- Counter-evidence: TETSUYA ran COW:12/SHEEP:2 skew profitably (72.8k);
  GOOSE appears in 3 leader games in tiny numbers -> mix is flexible.
- Generalizable: YES for staged growth + never-starve invariant.
- Offline test: sim invariant "feed coverage >= 1 herd-day OR same-day
  BUY_PRODUCT WHEAT queued"; count escapes across seeds.
- Confidence: HIGH for the invariant, MEDIUM for sizing rules.

### H9 (meta) — Leader variability is informative, not noise
- Evidence: KAWA#2 played the SAME strategy family with a slow labor ramp
  (hands>=12 only at d24) and scored HALF of KAWA#1 (43.3k vs 118.5k).
  Within-agent variance (RYO#a 80.0k vs RYO#b 95.5k) tracks execution
  details, not different strategies.
- Implication: consensus patterns are robust precisely because observed
  deviations cost measurable points -> supports policy-level rules, not
  per-move imitation.

## Answer to the core question

**What principles do leaders use to run the farm as ONE economic system,
rather than treating BUY/WATER/HARVEST/PLANT as separate decisions?**

1. **A time-phased portfolio, not a bag of actions.** Every asset class has
   an ENTRY window and an EXIT date: melon = d0 plant + d10 dump (H3);
   strawberry = annuity from d5, wound down ~d20-25 (H4); wheat = ramping
   backbone that takes over the endgame (H5); animals = staged batches to a
   feed-capped plateau (H8); carrot = gap filler; SE land = never (H7).
   The hourly "decision" mostly EXECUTES the current phase of a schedule;
   phase transitions are driven by the market clock and capacity saturation,
   not by local tile-by-tile evaluations.

2. **One cash-recycling loop with a bottleneck hierarchy.** Cash is
   continuously converted into the current binding bottleneck (labor first,
   then land-to-3-quadrants, then herd-to-feed-capacity, then field area),
   and every produced unit — crops, milk, wool, AND the fertilizer byproduct
   (H6) — is re-exported for cash. Idle cash pre-saturation and idle shed
   stock are both treated as bugs (H1). WATER/HARVEST/FEED are maintenance
   floors inside this loop, not profit centers — which is why leaders never
   optimize them in isolation (and why Phase 5D found zero recoverable value
   in fixing the evaluator's wheat-yield bug for decision purposes).

3. **Capacity-matched labor.** Hands hit the 12-cap as fast as cash allows
   (d8-11) because movement (~48% of all ops) makes labor the global
   bottleneck; every engine is sized to what 12 hands can actually serve
   (H2). The d29 downshift to 8 ends even the labor engine deliberately.

4. **Market-clock alpha over per-decision alpha.** The largest measured edge
   is selling INTO the d10 price window and never after a collapse (H3),
   plus the final-week wheat sprint (H4). Leaders differ from our baseline
   less in how they plant or water and more in WHEN they monetize:
   OURS#0 lost ~$12.9k to melon-window miss; OURS#1 was late on everything.

**Leader vs baseline in one line:** leaders run a *schedule of engines under
a labor-and-feed budget with a market clock*; our baseline prices each
candidate purchase against a self-referential projection (Phase 5D), so
OURS#1 could make locally-defensible moves (8 hands, 58-tile melon field,
late carrot pivot) and still score 22.7k against a 73.2k opponent.

## 6E — Baseline trace cross-validation (controlled seeds 6/12/15/17)

Re-measured the SAME metrics on OUR baseline using the existing Phase 5B.6
'trace'-arm recordings (instrumented production path, ZERO behavior change;
research/output/p6_baseline_traces.log):

| game | reward | hands12@ | W@19 | S@19 | W@25 | S@25 | maxWheat@day | herd19 | cov19 | melMaxTiles | melon-last-tile-day | price there | peak |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| seed6 | 80,705 | d10 | 0 | 43 | 0 | 34 | 22@d7 | 14 | 0.00 | 16 | d23 | $234 | $272 |
| seed12 | 76,742 | d12 | 0 | 39 | 0 | 35 | 23@d8 | 15 | 0.00 | 8 | d22 | $247 | $272 |
| seed15 | 76,664 | d12 | 0 | 26 | 7 | 22 | 24@d8 | 13 | 0.00 | 22 | d23 | $183 | $272 |
| seed17 | 58,883 | d11 | 0 | 39 | 0 | 37 | 24@d8 | 14 | 0.00 | 8 | d22 | $249 | $272 |

**What survives cross-validation on our own controlled data:**
- H4 + H5 CONFIRMED as structural gaps: the baseline NEVER converts the
  strawberry annuity into a wheat endgame (W@25 = 0-7 vs leaders 28-46), and
  its wheat field PEAKS EARLY (22-24 tiles @d7-8) then shrinks, while leaders
  ramp monotonically to ~33 by d22. The endgame sprint engine is absent.
- H8 feed-buffer invariant violated in 4/4 games (shed wheat = 0 @d19 while
  feeding herds of 13-15): hand-to-mouth feeding is systemic, matching the
  OURS#1 escape disaster observed on the ladder.
- H3 NUANCED: the baseline RE-PLANTS melons and completes harvests as late
  as d22-23, realizing $183-249/unit vs the $272 peak. Post-collapse prices
  partially recover, so the loss per unit is smaller than the raw window gap,
  but leaders still monetize the SAME crop class at peak with zero replant.
  Exact SELL timing is not recorded in traces (market orders absent) —
  evidence stays replay-side with bounded sim support.
- H1 / H2: the CURRENT baseline is largely COMPLIANT in sim (reaches 12 hands
  by d10-12; <=1 idle-cash day pre-saturation). The violations seen in the
  OURS#1 ladder replay are therefore game/opponent-specific failures, not
  properties of today's code — deprioritize relative to H4/H5/H8.

**Implementation-value ranking (for later, after review):**
1. H4+H5 engine conversion + wheat endgame ramp (structural, both corpora).
2. H8 feed-buffer invariant (cheap guard, prevents capital destruction).
3. H6 fertilizer export loop (universal leader behavior, we under-export).
4. H3 melon window discipline (large replay-side loss; sim evidence bounded).

## Non-goals honored & research artifacts
- No move-cloning; no seed/replay overfitting: all hypotheses are
  cross-leader consensuses with named counter-evidence and offline tests.
- Phase 5B remains OPEN/FROZEN; src/ and tests/ untouched; no gate changes.
- Artifacts: research/analyze_leader_replays.py,
  research/p6_hypothesis_quant.py, research/p6_baseline_trace_quant.py,
  research/probe_replay_schema.py, research/p6_probe_trace.py,
  research/p6_trace_one.py, research/output/p6_{digest.log,metrics.json,
  hypotheses.log,baseline_traces.log,schema*.log}.

## PHASE 6 CLOSURE REVIEW — 2026-08-22 (FORMAL)

**Method:** desk review of ALL existing Phase 6 evidence (9-replay corpus quantification,
p6_hypotheses.log, p6_metrics.json, 6E controlled-trace cross-validation) INTEGRATED with the
Phase 5B Gap-2 EXECUTED-SELL telemetry baseline (parity-proven 4/4 seeds {6,12,15,17};
0 money-reconciliation mismatches across 2,233 turns; research/output/sell_telemetry_summary.json).
Standing rule applied: submitted SELL != executed SELL — every reward-relevant judgment below uses
EXECUTED figures wherever they exist.
**No new experiments were run.** The one question 6E could not resolve (our exact SELL execution
timing/magnitude) was already answered by the 5B telemetry artifact. Remaining unknowns require
production-behavior interventions — out of scope by definition.

### Label definitions (mutually exclusive)
- **CONFIRMED** — pattern/principle verified on BOTH corpora (leader replays AND our controlled
  traces) or by measured mechanics; boundary documented; NOT necessarily causal.
- **REFUTED** — contradicted by evidence.
- **VALUATION-ONLY** — measurable in accounting terms but NO demonstrated decision/reward
  recovery (same standard as M1 in Phase 5D).
- **UNPROVEN** — insufficient or absent evidence.

### Final classification table (H1-H9)

| H | Class | Generalization boundary | Causal status | Reward relevance (executed basis) |
|---|---|---|---|---|
| H1 cash-recycling | CONFIRMED (scoped) | Pre-saturation window only; pool-bounded | Correlational | ~Zero residual — baseline compliant 4/4 controlled seeds |
| H2 labor ramp | CONFIRMED (correlational) | Corpus-wide correlate; not an isolated lever | Correlational | ~Zero residual — baseline reaches cap d10-12 in 4/4 |
| H3 melon market-clock | CONFIRMED (principle) | Window discipline generalizes; "plant-once-only" does NOT | Pattern + counterfactual accounting (UB) | Real, bounded: 8.1-17.8% of melon line (~$1.3k-$6.0k/game UB) |
| H4 engine conversion | CONFIRMED (structural gap) | "Engines have EXIT dates" yes; "wheat replaces all" NO | Structural divergence measured; delta unmeasured | HIGH potential, magnitude UNQUANTIFIED |
| H5 wheat backbone | CONFIRMED (directional) | Direction yes; numeric targets no | Correlational + structural | Coupled to H4; standalone delta unquantified |
| H6 fertilizer export | VALUATION-ONLY | Behavior universal; magnitudes do NOT transfer from submitted data | Behavioral | Already captured: ~$23.5k-$25.4k executed/game banked by current baseline |
| H7 land (never SE) | UNPROVEN | Single opponent pool; absence-of-evidence | Purely observational | UNKNOWN (+/- $4k allocation question, never tested) |
| H8 feed never-starve | CONFIRMED (invariant gap) | Invariant generalizes; staging/sizing specifics do NOT | Violation measured 4/4; escape mechanism observed | HIGH tail-risk (capital + fertilizer-loop destruction) |
| H9 meta variability | CONFIRMED (meta) | Methodological, corpus-scoped | Meta-observation | Justifies policy-rules over move-cloning |

### Per-hypothesis judgments (evidence FOR / AGAINST / verdict)

**H1 — Cash-recycling (pre-saturation idle cash = waste).**
FOR: 7/7 leaders end d0-9 <$500 (except loose games); near-total reinvestment until the d10
liquidity event; 6E: <=1 idle-cash day pre-saturation in 4/4 controlled seeds.
AGAINST: post-dump $10-15k holdings are normal (cash IS the score) — principle is scoped
pre-saturation only; threshold never calibrated.
GENERALIZES: yes, within pool and window. CAUSAL: no — behavioral consensus only.
REWARD: ~zero residual today; OURS#1 ladder violations were opponent/game-specific.
VERDICT: CONFIRMED (scoped), deprioritized — current code complies in sim.

**H2 — Labor ramp speed ~= growth rate.**
FOR: first-day hands>=12 nearly monotone vs reward across all 9 (d9 -> 118.5k ... never -> 22.7k);
temporary mid-game dips harmless (KAWA#0/#1 d14=8 still win big).
AGAINST: heavily confounded — early cash speed drives every engine at once; ramp speed was never
isolated as an independent lever.
GENERALIZES: as a corpus correlate, yes. CAUSAL: no.
REWARD: no open gap — baseline reaches 12 hands by d10-12 in all controlled games.
VERDICT: CONFIRMED (correlational, compliant). Upgrade path if reopened: hire-target x ramp-day sweep.

**H3 — Melon is a timed one-shot option (market clock).**
FOR (leaders): shared-market MELON $270-271 on d9-10 collapses to $76-178 on d11+; all 7 plant once
(d0 batch) and monetize d10(+11); leader timing losses $0 (RYO/TETSU) to $4,944 (ARMAN).
FOR (ours, EXECUTED): melon SELLs execute rejection-free (107/107, 64/64, 125/125, 60/60) yet realize
82.2%-91.9% of the $272 peak => 8.1%-17.8% of the melon line left on the table vs the peak-window
counterfactual, ~$1.3k-$6.0k/game UPPER BOUND (inventory-dependent price function). This REPLACES the
replay-side submitted-order estimate (~-$12.9k for OURS#0), which overstated the gap.
AGAINST (strong form): baseline RE-PLANTS into collapse and completes harvests d22-23 realizing
$183-$249/unit (6E); post-collapse prices partially recover, so "plant-once-only" is leader BEHAVIOR,
not proven optimality — never tested head-to-head.
VERDICT: CONFIRMED as a market-clock principle with revised (smaller) executed magnitude;
the replant-policy sub-question stays UNPROVEN.

**H4 — Engine conversion: berry annuity wound down into wheat sprint.**
FOR: @d25 every leader holds MORE wheat than berries (28-46 vs 4-22); our controlled traces show
W@25 = 0-7 vs S@25 = 22-37 and a field that PEAKS at 22-24 tiles @d7-8 then SHRINKS, while leaders
ramp monotonically to ~33 by d22. The endgame sprint engine is structurally ABSENT in our agent —
both corpora agree.
AGAINST (strong form REFUTED): KAWA#0/#1 retain 21-22 berries @d25 alongside wheat => conversion is
PARTIAL (parallel engines with exit dates), not wholesale replacement.
CAUSAL: structural divergence measured; the reward DELTA of converting is UNMEASURED (requires a
planner intervention — out of scope this phase).
VERDICT: CONFIRMED as structural gap ("engines have EXIT dates"); conversion parameters UNPROVEN.

**H5 — Wheat industrial backbone / feed self-sufficiency trajectory.**
FOR: wheat dominates seed orders (69-101 events) with CONTINUOUS replant buys d15-27 in every leader
game; feed purchases taper as own field ramps; bulk-sell wheat 344-1202 submitted units.
AGAINST: feed coverage @d19 spans 0-1.07 among winners (not binding); late feed spikes persist
(KAWA d17-28) — self-sufficiency partial; numeric targets vary per leader.
OURS: maxWheat 22-24 tiles @d7-8 then shrink vs monotone ramp to ~33 — divergence structural.
VERDICT: CONFIRMED (directional principle); numeric targets (33-tile ramp, feed-stop rules) UNPROVEN.

**H6 — Fertilizer loop monetization / export surplus.**
FOR (behavior): COLLECT from d1 in ALL 9 games — universal; fertilize-own-crops optional (starts
vary d6-24).
DECISIVE EXECUTED-ACCOUNTING UPDATE (this closure's main correction): leader "export" figures were
SUBMITTED (136-1776 units) and submission-inflated (shed-cap forces flow-selling; many orders reject).
EXECUTED on our side: ~280-312 fert units/game at avg $81-84 => $23.5k-$25.4k executed revenue per
game (seeds 6/12/15/17), rejection rate <=1%. Against executed numbers, our fertilizer business is
ALREADY leader-class (ARMAN 136, TETSU 229, RYO 232-268, KAWA#2 238 submitted; only KAWA#0/#1's
1547-1776 exceed it — themselves inflated).
AGAINST: opportunity cost of collect ops never priced; case for EXPANDING export beyond the current
level never demonstrated.
REWARD: the ~$24k/game fert line is already banked by the current baseline; NO demonstrated
unrecovered opportunity.
VERDICT: VALUATION-ONLY — real and measurable, largely captured already; expansion economics unproven.
(Do NOT cite "we under-export" without executed figures.)

**H7 — Land: unlock NE+SW early; NEVER SE.**
FOR: 7/7 leaders stop at 3 quadrants; SE ($4k) bought by none, even in weak games; ours bought SE in
both LADDER games only.
AGAINST: absence-of-evidence caveat; single opponent pool; SE payoff vs weaker opponents untested;
no ablation ever run.
VERDICT: UNPROVEN — a candidate rule with zero leader support but no measurement either way.
Leader behavior here must NOT be promoted to fact.

**H8 — Animals: staged annuity capped by feed logistics.**
FOR: staged batches ending by d11 to herds of 13-16 then STOP (universal); cow-vs-sheep choice
tracked the MILK/WOOL ratio (clone MEASURED, re-checked both KAWA games); 6E: shed-wheat buffer = 0
@d19 while feeding herds of 13-15 in 4/4 CONTROLLED games — hand-to-mouth feeding is systemic in our
agent; the OURS#1 escape (herd -> 2 @d19 -> 0 @d25) demonstrates the destruction mechanism end-to-end.
AGAINST: TETSUYA ran COW:12/SHEEP:2 skew profitably (72.8k); GOOSE appears in tiny numbers; batching
itself not required (OURS#0 drifted via daily single buys to a similar end state) — staging/sizing
details flexible.
VERDICT: CONFIRMED (never-starve invariant violated systemically = structural gap); sizing/staging
rules UNPROVEN.

**H9 (meta) — Leader variability is informative, not noise.**
FOR: KAWA#2 played the same strategy family with a slow labor ramp and scored HALF of KAWA#1
(43.3k vs 118.5k); RYO#a/b variance (80.0k/95.5k) tracks execution details, not different strategies.
VERDICT: CONFIRMED (meta-principle): consensus patterns are robust because observed deviations cost
measurable points => policy-level rules, NOT per-move imitation.

### Closure criterion chain — SATISFIED

Evidence (9-replay corpus + 6E controlled traces + parity-proven executed-SELL telemetry)
-> Classification (table above, exactly one label per H)
-> Generalization boundary (per-H, explicit)
-> Reward relevance (executed-accounting basis)
-> Final judgment (verdict per H).
All five links present for H1-H9 => **PHASE 6 CLOSED as EVIDENCE BANK (no implementation).**

### What Phase 6 deliberately does NOT claim
- NO causal proof that implementing any H-lever raises reward — that requires production
  interventions plus gated validation (a future phase; explicit user authorization required first).
- NO use of any Phase 7 materials (excluded from this closure by scope directive).
- Leader behavior is treated as EVIDENCE OF PATTERNS WITH PRICES — never as truth by itself.

### Residual open items (recorded; blocking nothing)
1. Replant-after-collapse melon policy head-to-head (UNPROVEN sub-question of H3).
2. SE-land ablation (H7).
3. Feed-buffer guard + berry-to-wheat switch reward deltas (H8/H4) — implementation belongs to a
   future gated phase, not this one.

## STOP — PHASE 6 CLOSED (evidence bank). Awaiting explicit user authorization before ANY further phase.
