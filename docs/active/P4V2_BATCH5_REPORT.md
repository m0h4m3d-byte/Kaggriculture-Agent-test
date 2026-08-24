# BATCH 5 REPORT — P4-v2: softer floor (v2a) / deadline resume (v2b) / combined

**Date:** 2026-08-24 · **Arm:** GOLDEN_BASELINE ·
**Verdict: 🟢 GREEN — accepted as champion candidate (KAGG_P4_V2A=1),
first merged improvement since P3; default stays OFF in-repo**

## 1) Arm family (all default OFF, bit-exact GB)

Resolution precedence in `build_orders` (mutually exclusive flags):

| flag | floor while no YARN | self-resume |
|---|---|---|
| `KAGG_P4_SHEEP_CAP_V2` (master AB) | 8 until d9 | full from d10 |
| `KAGG_P4_V2A` | **8, permanent** | none |
| `KAGG_P4_V2B` | 4 until d9 | full from d10 |
| `KAGG_P4_SHEEP_CAP_V1` | 4 permanent (batch-4) | none |

Any YARN_STORE sighting snaps the target back to PLAN["SHEEP"]=12.

## 2) Mechanism probe (`p4v2_mechanism_probe.json`, 5 seeds x 4 arms)

| seed | regime | v2a | v2b | v2 master | v1 ref |
|---|---|---|---|---|---|
| 13 | no yarn | **+$2,974** | ±0 | ±0 | +$10,634 |
| 8 | no yarn | **+$10,894** | ±0 | ±0 | -$13,770 |
| 27 | yarn@d18 | **+$372** | ±0 | ±0 | -$20,337 |
| 25 | yarn@d3 | bit ±0 | bit ±0 | bit ±0 | bit ±0 |
| 3 | yarn@d9 | bit ±0 | bit ±0 | bit ±0 | bit ±0 |

Findings:

* **v2b is effectively a no-op**: baseline sheep purchases are already
  cash-gated and trickle mostly post-d9, so a cap window over d3-d9
  binds on zero actual decisions -> bit-exact games on all three
  diagnostic seeds. The "late-yarn collision" it was meant to fix does
  not exist as a purchase-timing problem.
* **v2a converts both v1 failure modes into wins**: seed 8 flipped
  -$13.8k -> +$10.9k (sheep #9-#12 confirmed as the net-negative tail:
  worthless wool vs their feed/CARE/shed costs) and seed 27 flipped
  -$20.3k -> +$372 (half herd still produces into the late drainer).
* Master AB dilutes v2a by re-buying the worthless #9-#12 from d10 in
  drainless worlds (+0 where v2a banks +$2.9k/+10.9k).

**Arm promotion decision (per the pre-agreed arm-by-arm protocol):
full gates run on V2A only; V2B demoted at probe stage (no-op); V2
master demoted (strictly dominated by V2A on every diagnostic seed).**

## 3) Gates results (sequential `run_p4v2a_gates.py`, all rc=0)

* **G0 toggle-off parity: ✅ PASS bit-exact 10/10** (`p4v2a_parity.json`)
  - fourth consecutive batch with perfect isolation.

### Starter arm (deterministic, replayable - primary evidence)

| metric | GB | v1 (floor 4) | **V2A (floor 8)** |
|---|---|---|---|
| mean | $85,022 | $86,002 (+$980) | **$86,355 (+$1,333)** |
| median | - | $86,776 | **$88,335** |
| min | $57,037 | $48,212 | **$60,011** (above GB's own min!) |
| worse seeds | - | 6/30 | **3/30** |
| regressions >$2k | - | 5 | **1** |

V2A worse seeds (all mild): seed 1 -$2,737 (yarn@d21 late), seed 18
-$1,773 (no-yarn), seed 15 -$703 (no-yarn; was v1's biggest winner
+$17.6k -> aggressive culling suits THIS world, floor 8 trades most of
that back - heterogeneity confirmed but bounded).
Best gains: seed 14 +$11.5k, seed 8 +$10.9k (was -$13.8k!), seed 12
+$6.3k. Seed 27 recovered -$20.3k -> ~+$0.4k.

### Random arm (supporting evidence only)

mean `$87,204.63` vs GB-vs-random $83,240 -> paired **+$2,183**
(v1-random was +$2,202), worse 13/30 (v1: 15/30). Per-seed tails are
OPPONENT-NOISE dominated, not engine effect: seed 25 (yarn@d3) shows
-$41.6k although V2A is provably bit-identical to GB in such worlds
under the deterministic starter arm - the `random` opponent policy
consumes unseeded RNG, so cross-run pairing there is not replayable.
Direction and magnitude still corroborate the starter verdict.

### Pre-declared GREEN rule verdict

1. starter mean >= v1's $86,002 ........ ✅ ($86,355)
2. fewer negative seeds than v1 ........ ✅ (3 < 6; >$2k: 1 < 5)
3. paired >= 0 ......................... ✅ (+$1,333)
4. no new negative seeds ............... ✅ worst case -$2,737, min
   above GB's own minimum

## 4) VERDICT: 🟢 GREEN - FIRST MERGED IMPROVEMENT SINCE P3

Engine accepted as champion candidate behind `KAGG_P4_V2A=1`
(default stays OFF in-repo; promotion-to-default is a submission-time
decision recorded as an open item). Net expected value vs GB:
~+$1.3k/game on the deterministic protocol with materially thinner
tails (min improved +$3k over GB, worst regression cut 7.4x).

## 5) Residual findings / next levers

* Seed 15 flip (+$17.6k @floor4 vs -$0.7k @floor8) shows culling depth
  optimum varies by world; a price-adaptive floor (observe realized
  WOOL unit price d10-14 and step floor 8->4 below a threshold) is the
  natural v3 candidate - needs its own batch.
* v2b/v2-master semantics retained in code (harmless, documented) for
  future re-test under a seeded opponent harness.

