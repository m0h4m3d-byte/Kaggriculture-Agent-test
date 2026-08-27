# V18_PLUS — HARD REALITY GATE (full results, 2026-08-27)

> **STATUS: this page's v1 table below is INVALID** (both arms ran with the
> land-gate OFF-regression bug -> neither arm was the shipped baseline; the
> OFF arm bought zero land). The VALID result is GATE v2 further down.
> v1 artifacts archived as *_v1_INVALID.*

Gate: `tools/reality_gate_hard.py --flag KAGG_V18_PLUS --seeds 8,12,13,14,20,23`
Arms: `flagoff` (KAGG_V18_PLUS=0) vs `flagon` (=1) · server-hinge curves ON ·
KAGG_WOOL_HERD_BOOST=0 & KAGG_ENGINE_MODE=off pinned in both arms.
Opponents: REAL ladder-leader clones (KAWASHIGI, Ryo_Hasegawa) — owner directive "worst conditions,
strongest rivals". 24/24 matches completed, 0 errors, **24/24 wins in both arms**.

## KAWASHIGI (us=our end-bank, foe=clone end-bank)

| seed | ours OFF | ours ON | delta ON−OFF |
|-----:|---------:|--------:|-------------:|
| 8  | 89,742 | 80,692 | **−9,050** |
| 12 | 73,666 | 77,594 | +3,928 |
| 13 | 68,345 | 72,982 | +4,637 |
| 14 | 67,612 | 70,727 | +3,115 |
| 20 | 92,533 | 84,871 | −7,662 |
| 23 | 74,123 | 95,177 | **+21,054** |

mean **+$2,670** | median +$3,522 | worst −$9,050 (s8) | best +$21,054 (s23) | OFF-arm mean $77,670

## Ryo_Hasegawa

| seed | ours OFF | ours ON | delta ON−OFF |
|-----:|---------:|--------:|-------------:|
| 8  | 37,790 | 53,668 | **+15,878** |
| 12 | 72,709 | 69,136 | −3,573 |
| 13 | 48,778 | 54,489 | +5,711 |
| 14 | 74,243 | 81,537 | +7,294 |
| 20 | 55,286 | 44,898 | **−10,388** |
| 23 | 74,352 | 71,984 | −2,368 |

mean **+$2,092** | median +$1,672 | worst −$10,388 (s20) | best +$15,878 (s8) | OFF-arm mean $60,526

## Verdict vs advisory bars

- **mean bar (≥ +$500): GREEN on BOTH opponents** (combined pooled mean **+$2,381**, 12 pairs) — first flag
  ever to pass the mean bar on the hard reality tier (PLANT_SLOT −$1,272; BOOST −$3,681/0 on same tier).
- **worst-pair bar (≥ −$2k): RED** — s20 −$10,388 (Ryo), s8 −$9,050 (KAWASHIGI). Joint bar unmet.
- Consequence: `KAGG_V18_PLUS` stays **default-OFF**; decision escalated to owner (the behavior was
  owner-mandated; the gate is advisory evidence, not a veto). No upload without owner consent (rule 9).
- Damage mechanism on s8/s20 NOT identified — journal forensics needed before any promotion talk.

Evidence: tools/out/_rg_hard_plus_full.txt, tools/out/reality_v18_plus_hard.csv.
Test package (owner-submitted only): submissions/v18_plus_test.tar.gz
SHA256=c279f2800e9cb91ab92e529095c08e2c69b514dd3e5bb46faf9bccb59c099fe6.

---

# GATE v2 — VALID RE-RUN after forensic fixes (2026-08-27)

Code state: land gate restored for OFF (baseline buys at d6/9/12), endgame
allow-list completed (BUILD_PASTURE/COLLECT_FERTILIZER/WATER). Suite 55 passed.
Package SHA256=c90a794a4d2d05ca67912dbc7d408e48444d89b39ec24a1f1dc625dac9d7525f.

## Paired deltas ON−OFF (same seeds/opponents/conditions as v1)

| seed | KAWASHIGI | Ryo_Hasegawa |
|-----:|----------:|-------------:|
| 8  | −4,494 | −243 |
| 12 | −2,196 | +4,953 |
| 13 | +51 | −1,207 |
| 14 | **−13,393** | −391 |
| 20 | −1,233 | **+0 (bit-identical)** |
| 23 | +1,700 | +1,085 |

- KAWASHIGI: mean **−$3,261** | median −$1,714 | worst −$13,393 (s14) | best +$1,700
- Ryo_Hasegawa: mean **+$700** | median −$122 | worst −$1,207 (s13) | best +$4,953
- Pooled 12-pair mean **−$1,281**
- Mean bar (≥ +$500): **FAIL** (KAWA) · Worst-pair bar (≥ −$2k): **FAIL** (KAWA s14 −$13,393, s8 −$4,494)

## Verdict

**RED on both bars → KAGG_V18_PLUS stays default-OFF.** The v1 "green" was an
artifact of the OFF-arm land bug. Valid evidence: Ryo worlds are ~neutral
(+$700 mean, worst within bar); KAWASHIGI bull-worlds carry all the damage
(s14 −$13.4k, s8 −$4.5k) via the req1 peak-gate breaking the MILK_BULL
d12-20 hold (OFF dumps 60 units at the $248 peak; ON dribbles at ~$219),
plus minor endgame leaks (d25-27 wheat plants forgone). The v1 catastrophic
endgame cascade (53 stranded fertilizer units, 12 unplaced animals) is gone.

Evidence: tools/out/_rg_hard_plus_v2_full.txt, tools/out/reality_v18_plus_hard.csv,
tools/out/_forensic_plus.txt (+CSV). Owner options: (a) live ladder probe of the
fixed package (rule-9 approval), (b) re-spec req1 to never break the bull hold.

## FINAL: CLOSED-REJECTED (owner decision, 2026-08-27 — option 1)

The flag is **rejected permanently**. `KAGG_V18_PLUS` stays default-OFF
(bit-identical shipped path; no entrypoint activation path exists). The test
package is archived DO-NOT-SUBMIT (marker in its SHA256SUMS file). Chapter
closed — no further gating unless the owner re-specs req1.