# BATCH 4 REPORT — P4: YARN-gated conditional sheep cap

**Date:** 2026-08-24 · **Arm:** GOLDEN_BASELINE ·
**Verdict: 🟡 RED-by-rule / first POSITIVE-mean candidate — v1 not merged,
refined v2 recommended (see §5)**

## 1) Rationale (inherited from the P5 discovery)

WOOL has exactly one consumer shop type (`YARN_STORE`). In yarn-less
worlds our own ~500-unit production floods the market to the $1 floor
no matter the sell timing, so sheep #5..#12 produce near-zero-value
wool while costing $500 each plus daily FEED/CARE labor, shed slots,
feed-wheat and manure-pen tiles. The P5 sweep quantified the regime
split: no-YARN worlds avg **$74,050** vs YARN worlds **$89,724**.

## 2) Engine v1 behind KAGG_P4_SHEEP_CAP_V1 (default OFF)

Progressive per-morning gate inside `build_orders` (signal plumbing
reused from P5 - zero new wires):

* day 0-2 waves (2+1+1 = exactly 4 sheep) run BEFORE any shop draw -
  nothing changes pre-d3 in ANY world.
* day >= 3 with no YARN copy unlocked -> sheep target floors at 4.
* any YARN_STORE seen (d3..d24) -> target snaps back to PLAN["SHEEP"]=12;
  the 1-sheep/day stream resumes (baseline itself is cash-gated and
  trickles past d10, so late resumption still lands animals).
* pens are JIT-built from actual `animals_ordered`+buffer, so capped
  worlds automatically free ~6 pasture tiles toward crops; FEED/CARE
  labor and feed-wheat purchases shrink; manure income shrinks.

## 3) Mechanism probe (`p4_mechanism_probe.json`, ON vs OFF)

| seed | regime | score OFF | score ON | delta | sheep |
|---|---|---|---|---|---|
| 13 | no yarn | $57,037 | **$67,671** | **+$10,634** | 13->5 |
| 25 | yarn@d3 | $94,093 | $94,093 | ±0 bit-exact | 12=12 |
| 3 | yarn@d9 | $100,710 | $100,710 | ±0 bit-exact | 12=12 |
| 2 | yarn@d18 | $88,785 | $84,277 | -$4,508 | 12->4 |

Isolation perfect for early-yarn worlds; big win on the worst no-yarn
seed; cost concentrated in LATE-yarn worlds (yarn d15+: seeds
22/4/2/27/1/14) where post-resume purchases collide with end-season
cash/order pressure and mostly never land.

## 4) Gates results (sequential `run_p4_gates.py`, all rc=0)

* **G0 toggle-off parity: ✅ PASS bit-exact 10/10** (`p4_parity.json`).
  Third consecutive batch with perfect toggle-off isolation.
* **A/B starter ON (`p4_ab_starter.json`): mean `$86,001.93`**
  vs GB `$85,022.03` -> paired delta **+$980**, 6 worse / 10 better /
  14 identical. Median up ($86,776).
* **A/B random ON (`p4_ab_random.json`): mean `$87,223.97`** vs
  GB-vs-random $83,240 -> paired **+$2,202**, but 15 worse / 15 better
  with extreme interaction tails (opponent shares our market, so
  random-arm pairs are noisy: -$36.8k seed 25 vs +$32.9k seed 8).

Pre-declared GREEN rule verdict:
1. starter mean >= $85,022 ............ ✅ ($86,002)
2. paired mean-delta >= 0 ............. ✅ (+$980)
3. no new negative-tail seeds ......... ❌ FAIL

Starter-arm regressions >$2k: seed 27 **-$20,337** (yarn@d18), seed 8
**-$13,770** (NO yarn - breaks the regime story!), seed 1 -$9,953
(yarn@d21), seed 2 -$4,508 (yarn@d18), seed 22 -$4,490 (yarn@d15).

## 5) Why v1 fails and what v2 must fix

The cap's wins are real (no-yarn worlds 13:+$10.6k, 15:+$17.6k) but:

a) **Late-yarn worlds (d15-d24; seeds 27/1/2/22/14/9)** - we stay
   capped through the cash-rich mid-game, then the post-resume stream
   collides with end-season order/cash pressure and mostly never lands.
b) **No-yarn heterogeneity** - seed 8 LOST -$13.8k with zero yarn while
   seeds 13/15 won big. The missing variable is most plausibly the
   manure->FERTILIZER line plus labor re-absorption: in some worlds the
   8 dropped sheep were worth more as manure/workers than their wool.

v2 candidates (need one decision before any new batch):
- **v2a softer floor**: floor at 7-8 sheep instead of 4 - halves the
  savings AND the tail losses; keeps the manure line alive.
- **v2b resume deadline**: if still no YARN by d10, resume toward ~8
  anyway (bounds both regimes' exposure).
- **v2c reinvest pairing**: explicitly replant freed pen tiles with
  strawberry using the saved cash (planner change - heavier risk class,
  own batch).
- **v2d price escape hatch**: resume buying whenever observed WOOL price
  stays above a floor for k days (drainer evidence without needing the
  shop name yet).

Recommendation: **v2a+b combined** (single engine, minimal delta from
v1, directly targets both failure modes) behind the same toggle family.

