# PHASE 7 — HYPOTHESIS COUNTERFACTUAL VALIDATION REPORT

**Status:** CLOSED / RESEARCH ONLY — fixed-policy counterfactual track closed. No `src/`/`tests/` changes, no activation, no knob promoted. **Phase 5B stays OPEN/FROZEN**. Phase 7.1 continues as separate research track (Evidence Extraction).
**Date:** 2026-08-21 → Closed 2026-08-23 (6 seeds × 6 arms completed; `research/output/p7_cf_results.json` + `research/output/p7_analysis.json`)
**Method:** paired single-knob counterfactuals on the deterministic local sim
(`make("kaggriculture", seed=S)` vs `"starter"`, 720 steps), seeds
{3,6,12,15,17,21}, one knob per arm applied in-memory and identity-restored,
COORD gates asserted False before/after every game. Base arm reproduces the
stored 5B.6 rewards exactly (parity oracle).

## Prior evidence respected at design time
- `src/wheat_engine.py` zone-reservation variant: **REJECTED** at −$6,250 avg
  over 83 games → our H4+H5 knob converts the SEED BUDGET post-d13 instead of
  reserving tiles (different mechanism, no upfront displacement).
- E1 full-feeding experiment (economy.py comment): net −$5,440 → H8 expected
  to hinge on the guards (`FEED_SHED_BUDGET`/`FEED_CASH_FLOOR`).
- Baseline already sells melon "on sight" while price ≥ $30 (economy.py L604)
  → the ladder d11-22 melon dribble is a HARVEST/REPLANT-timing artifact, not
  a sell-gate artifact → H3 splits into plant-side + harvest-side knobs.

## Arms (single-knob isolation)
| Arm | Hypothesis | Knob |
|---|---|---|
| base | anchor | none (parity-checked) |
| h45conv | H4+H5 | day≥13: BUY_SEED STRAWBERRY→WHEAT rewrite |
| h8feed | H8 | existing `FEED_FULL_NEED=True` + built-in guards |
| h6export | H6 | strip policy fert sells; sell ENTIRE shed fert first-order |
| h3oneshot | H3 plant-side | drop BUY_SEED MELON for day>0 |
| h3exit | H3 harvest-side | existing `MELON_EARLY_EXIT=True` (prio-1 harvest @$≥200) |

## Pre-registered verdict rule
- **ACTIONABLE**: mean Δ ≥ +$400 AND positive in ≥80% seeds AND worst ≥ −$1,500
- **REJECTED**: mean ≤ 0 OR positives ≤ n/3
- **PROMISING-BUT-UNPROVEN**: otherwise
- **VALUATION-ONLY**: reserved where mechanism proves a measurement illusion
  rather than a realized decision impact.

## Mechanism expectations & opportunity-cost accounting (pre-analysis)
- **h45conv**: expected +wheat field @d25 (leaders 28-46 vs baseline 0-7);
  opportunity cost = forgone strawberry annuity events on tiles that would
  have been replanted with berries (4 events x ~$200+) and the $90/seed cash
  difference (wheat $10 vs berry $100) which shows up as HIGHER idle cash —
  cash that baseline would have deployed. Mechanism verified if
  straw_seed_post13 == 0 AND W@25 rises AND wheat revenue rises.
- **h8feed**: buys feed up to full daily need → cash drain + shed crowding
  (E1 lesson). Pays off ONLY if unfed-EOD counts drop enough to add CARE
  bonuses / prevent escapes. Opportunity cost measured via feed_buy_units x
  price + day-15 cash curve.
- **h6export**: sells fert the policy would have reserved (2+berry//4, ≤20)
  → +fert revenue; opportunity cost = berry fert applications forgone
  (each ~+2 berries ≈ $400-500 at Phase-13 ROI) when shed stock dips below
  the berry engine's target. NOTE: leader "fert sold" figures (136-1776) are
  SUBMITTED upper bounds; realized collection is bounded by herd×days.
- **h3oneshot**: forgoes melon replants (d1-13, cap 6/day) whose harvests
  land d10-23; frees tiles/labor earlier for wheat/berry. Pays if freed
  resources out-earn the late melons (leader pattern); loses if local market
  still pays $180-250 for late melons (6E showed post-collapse recovery).
- **h3exit**: accelerates HARVEST of ready melons into the price peak
  (d10-13 @ $245-272). Costs nothing directly; risk = labor displacement
  (prio 1 beats WATER/PLANT) during the critical mid-game planting wave.

## Results (populated 2026-08-23 — 6 paired seeds, vs starter, 720 steps)

| seed | base | h45conv | h8feed | h6export | h3oneshot | h3exit |
|---|---|---|---|---|---|---|
| 3 | 78430 | 79554 (+1124) | 83299 (+4869) | 76744 (-1686) | 77942 (-488) | 84587 (+6157) |
| 6 | 80705 | 83383 (+2678) | 59778 (-20927) | 77067 (-3638) | 72189 (-8516) | 69715 (-10990) |
| 12 | 76742 | 75982 (-760) | 67225 (-9517) | 69685 (-7057) | 76202 (-540) | 70945 (-5797) |
| 15 | 76664 | 78441 (+1777) | 66524 (-10140) | 78436 (+1772) | 66567 (-10097) | 68472 (-8192) |
| 17 | 58883 | 61539 (+2656) | 48185 (-10698) | 61444 (+2561) | 64145 (+5262) | 57829 (-1054) |
| 21 | 77526 | 71308 (-6218) | 61964 (-15562) | 83572 (+6046) | 78486 (+960) | 78099 (+573) |

Paired deltas (arm - base), mean/pos/worst from `research/p7_analyze.py` → `research/output/p7_analysis.json`:

| Arm | per-seed Δ | mean | pos | worst | Verdict (pre-registered) |
|---|---|---|---|---|---|
| h45conv | +1124, +2678, -760, +1777, +2656, -6218 | +210 | 4/6 | -6218 | **PROMISING-BUT-UNPROVEN** |
| h8feed | +4869, -20927, -9517, -10140, -10698, -15562 | -10329 | 1/6 | -20927 | **REJECTED** |
| h6export | -1686, -3638, -7057, +1772, +2561, +6046 | -334 | 3/6 | -7057 | **REJECTED** |
| h3oneshot | -488, -8516, -540, -10097, +5262, +960 | -2236 | 2/6 | -10097 | **REJECTED** |
| h3exit | +6157, -10990, -5797, -8192, -1054, +573 | -3217 | 2/6 | -10990 | **REJECTED** |

Mechanism table (W@19/S@19/W@25/S@25/maxW etc.) in `research/output/p7_analysis.json:mechanism`. No arm met ACTIONABLE (mean ≥+400 & ≥80% positive & worst ≥-1500). Highest single reward in campaign 84587 (s3/h3exit) still <100k target — confirms fixed-policy testing alone insufficient for >$100k consistent.

## Threats to validity (declared up front)
1. **Local market ≠ ladder market**: the local sim's shared inventory and the
   "starter" opponent generate different price paths than real ladder games.
   A counterfactual that wins locally can still lose on the ladder and vice
   versa (v13/v15 history: leaderboard gains invisible locally).
2. **Submitted ≠ executed**: telemetry orders are what the agent SUBMITTED;
   the env executes ≤10 orders/turn. Quantities are upper bounds.
3. **Carryover contamination in h45conv**: strawberry seeds BOUGHT before d13
   but planted after d13 remain possible; measured via straw plantings @d14+
   in telemetry, not assumed away.
4. **n=6 paired seeds**: consistency across seeds is necessary evidence, not
   statistical proof; verdicts cite both magnitude AND sign-consistency.
5. **Single-knob purity vs policy realism**: each arm tests ONE mechanism in
   isolation; leader play bundles mechanisms. An arm failing alone does not
   prove the bundled policy fails (and an arm winning alone does not prove
   the bundle wins).


## Final decision table (closed)

| Hypothesis | Counterfactual | Measured Reward Delta (6 seeds) | Causal Confidence | Decision |
|---|---|---|---|---|
| H4+H5 berry→wheat transition | h45conv (seed-budget rewrite d≥13) | +210 mean, 4/6 pos, worst -6218 | PROMISING mechanism (field converts: W@19 0→13-30, straw_post13 80→0, wheat 322) but not actionable — single worst violates guard | **PROMISING-BUT-UNPROVEN — no activation** |
| H8 feed safety buffer | h8feed (FEED_FULL_NEED + guards) | -10329 mean, 1/6 pos, worst -20927 | Replicates E1 lesson: feed buys 281→524, unfed_days rises despite buys | **REJECTED** |
| H6 fertilizer export loop | h6export (zero-reserve first-order export) | -334 mean, 3/6 pos, worst -7057 | Mixed sign, no consistency | **REJECTED** |
| H3 melon plant-side one-shot | h3oneshot (no melon buys post-d0) | -2236 mean, 2/6 pos, worst -10097 | Loses late melon value on some seeds | **REJECTED** |
| H3 melon harvest-side window | h3exit (MELON_EARLY_EXIT prio-1 @$≥200) | -3217 mean, 2/6 pos, worst -10990 | Labor displacement outweighs peak capture | **REJECTED** |
| H3 sell-side gate | NOT NEEDED — code-proven non-binding (price≥30 always true in window) | $0 by construction | PROVEN (static) | VALUATION-ONLY |

**Closure rule applied:** no knob promoted. Next track Phase 7.1A Economic Evidence Extraction (read-only, no src/ changes, no valuation) — see `research/p7_economic_evidence.py` → `research/output/p7_evidence.json`.

## STOP
Closed as RESEARCH ONLY. Awaiting Phase 7.1A evidence table review before any valuation or implementation.


