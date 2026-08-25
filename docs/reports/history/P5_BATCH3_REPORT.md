# BATCH 3 REPORT — P5: regime-adaptive wool release gate

**Date:** 2026-08-24 · **Arm:** GOLDEN_BASELINE ·
**Verdict: 🔴 RED — NOT MERGED (toggle stays default OFF)**

## 1) The discovery (observational sweep, OFF-mode, seeds 1-30)

`tools/p5_obs_sweep.py` -> `tools/out/p5_obs_sweep.json`,
analysis `tools/p5_sweep_analysis.py`:

WOOL has exactly ONE consumer shop type (**YARN_STORE**, drawn with
replacement, cap 8 instances, one draw every 3 days). Shop composition
splits the seed pool almost deterministically:

| group | n | score avg | wool end | wool min d20+ |
|---|---|---|---|---|
| no YARN ever | 9 | **$74,050** | $5 | $1-5 |
| YARN >= 1 | 21 | **$89,724** | ~$243 | $187-250 |

Gap ≈ **$15.7k/game** - the bottom four seeds (13/30/8/20) are all
yarn-less. Referee `market_price` is linear above I0 with slope -$0.40
per unit for wool: in yarn-less worlds OUR ~500-unit production floods
the market to the floor by itself (seed 13 path: 218@d6 -> 129@d18 ->
$1@d22), while any YARN copy drains inventory and lifts wool to ~243.
The old Phase-7 lesson "holding wool loses" was polluted by yarn-less
worlds; in yarn worlds holding pays.

## 2) Engine iterations behind KAGG_P5_RELEASE_V1 (default OFF)

Signal wiring: `main.py` passes `obs.town.unlocked_shops` into
`build_orders(..., unlocked_shops=)` -> `_sell`. None/absent = OFF path.

* **v1.0 full hold to d22 when YARN present** (+25%-off-max bail):
  seed 13 identical to OFF ($57,037, sell-for-sell) - isolation proven;
  seed 3 (yarn d9): held correctly but score **-$2,904** (shed crowding).
* **v1.1 tranche hold (keep 25 units, flow the rest)**:
  seed 13 still identical; seed 3 still **-$2,154**. The retention gain
  (~+$40 x 25u) is smaller than the side-effects of displacing shed
  slots / delaying sales (Phase-8 shed lesson repeats at small scale).

## 3) Gates results (sequential chain `run_p5_gates.py`, all rc=0)

Pre-declared GREEN rule: mean >= $76,520 floor AND paired mean-delta
>= 0 vs golden refs AND no new negative-tail seeds.

* **G0 toggle-off parity: ✅ PASS bit-exact 10/10** (`p5_parity.json`
  vs pristine `g0_parity_golden.json`). OFF path proven inert.
* **A/B starter ON (`p5_ab_starter.json`): 🔴 FAIL the paired rule.**
  mean **$82,152.20** vs GB $85,022.03 (**-$2,870**); paired 14 worse /
  6 better / 10 unchanged; worst seed 5 at -$26,299, best seed 10 at
  +$13,966 - high variance, no reliable edge. min $57,037 = seed 13,
  identical to OFF (isolation held in its regime).
* **A/B random ON (`p5_ab_random.json`): mean $84,347.93** vs
  GB-vs-random $83,240 (+$1,108) but paired 16 worse / 14 better with
  wild tails (-$45,648 seed 16, +$38,108 seed 30) - pure noise around
  zero, not a signal.

GREEN requires BOTH paired deltas >= 0; starter fails decisively.
The two probe iterations had already forecast this sign on seed 3.

## 4) Verdict

**P5 release gate v1.1: RED — NOT MERGED** (toggle stays default-OFF as
a documented dead experiment; repo convention). Sell-timing levers
cannot harvest the yarn-composition gap: under linear price elasticity
the loss is created by production volume meeting a drainless market,
and any retention of wool collides with the 100-slot shed (Phase-8
lesson repeating at tranche scale).

**Strategic hand-off to P4:** the $15.7k/game structural gap is a
PRODUCTION-side lever. The conditional sheep cap planned as P4 should
gate on **YARN_STORE presence in obs.town.unlocked_shops** (visible
from day 3, deterministic predictor of the wool collapse) rather than
the previously discussed wool-price gate. Suggested v1 for P4: cap
PLAN["SHEEP"] to ~4 while no YARN copy is unlocked by day ~9, freeing
~$4k cash, FEED/CARE labor, pasture tiles and shed space; revisit if a
YARN unlocks later (animals can be topped up then).

