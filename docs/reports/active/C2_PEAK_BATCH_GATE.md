# C2 — PEAK BATCH SELL — HARD REALITY GATE VERDICT (2026-08-29)

**Flag:** `KAGG_PEAK_BATCH_SELL` (default OFF) · **Tool:** `tools/reality_gate_hard.py --flag KAGG_PEAK_BATCH_SELL`
**Cluster:** hostile {8, 12, 13, 14, 20, 23} · **Arms:** flagoff (shipped v18 path) vs flagon · paired same-seed A/B · 24/24 matches · ~5.5 min · server hinge curves ON · unrelated levers pinned OFF
**Opponents:** KAWASHIGI / Ryo_Hasegawa — scripted fallbacks from `tests/opponents.py` (leader_balanced / wheat_machine) after the leader_behavioral_clones deletion (owner decision, 2026-08-29). Paired same-seed deltas measure the flag's effect on OUR score, so they remain internally valid; absolute ladder realism is weaker than the clone era.

## VERDICT: RED — REJECTED (6th closed line: BOOST -> PLANT_SLOT -> V18_PLUS -> C1 -> C2)

| Arm | mean | median | worst | best |
|---|---|---|---|---|
| KAWASHIGI | **−$820** | −$2,040 | **−$8,910** (s12) | +$10,070 (s14) |
| Ryo_Hasegawa | **−$1,716** | −$925 | **−$6,505** (s14) | +$1,575 (s20) |
| **POOLED (12 pairs)** | **−$1,268** | — | **−$8,910** | +$10,070 |

Documented bars: pooled/mean ≥ **+$500** → **FAIL** (−$1,268). worst ≥ **−$2k** → **FAIL on both opponents** (−$8,910 / −$6,505).

## Per-seed paired deltas (flagon − flagoff, on our final score)

| seed | KAWASHIGI | Ryo_Hasegawa |
|---|---|---|
| 8 | −$2,338 | −$4,975 |
| 12 | **−$8,910** | −$464 |
| 13 | +$6,373 | −$1,386 |
| 14 | +$10,070 | **−$6,505** |
| 20 | −$8,375 | +$1,575 |
| 23 | −$1,743 | +$1,458 |

Raw CSV: `tools/out/reality_peak_batch_sell_hard.csv` (gitignored artifacts dir).

## Reading

- The ≥15%-retreat trigger **by construction** sells after the peak already gave back
  15%; on the hostile cluster the melon curve rarely re-rises, so the batch dumps late
  into decay — the exact "ride MELON down" leak it was meant to fix, now with a lumpier
  exit.
- `C2_MELON_FORCE_DAY=12` force-sell sometimes fires into a local dip: the two wipeout
  seeds (s12 −$8,910, s20 −$8,375) are the s14/s8 BOOST-wipeout family resurfacing.
- Variance is seed-dominated (+$10,070 … −$8,910) with negative central tendency:
  a per-seed coin-flip, not a systematic edge over the proven dribble path.
- Spec bar "reproduce s14-KAWASHIGI no-harm": **PASSED** (+$10,070 — C2 actually fixed
  s14) but it manufactured new s12/s20 losses. Fixing one wipeout seed by exporting the
  loss to others is not promotable.

## DECISION

- `KAGG_PEAK_BATCH_SELL` stays **default-OFF**; implementation retained behind the flag
  (bit-identical shipped v18 path; unit tests in `tests/test_peak_batch_sell.py`).
  DO-NOT-SUBMIT. No Kaggle upload (rule 9).
- The melon sell-timing leak remains REAL (leader forensics D3) but this mechanism is
  not the answer; any successor must beat the pooled bar without importing seed
  variance (candidate idea: day-anchored staged exits, not peak-retreat dumps).
- UPDATE (2026-08-29, owner DOCS-ONLY round): the "only live candidate" note
  above predates the next-round priority ladder — the live menu is now the
  7-line ladder (AI_CONTEXT.md "NEXT-ROUND PRIORITY LADDER" /
  KG_LEADER_FORENSICS.md §7). C3 sits at rung 6 as a CONDITIONAL re-spec
  (tomato d14-19 OR carrot d25-26 only when labor idles); the closest-to-ready
  line is the KAGG_SENTINEL_MELON_FLOOR promotion (rung 1, already implemented
  flag-OFF in src/economy.py).

## Gate-infrastructure note (same day)

First launch of the adapted gate failed 24/24 in ~0.1s: the multi-line clone-fallback
snippet was injected at an indented template slot → compile-time IndentationError in
the generated child, invisible because child stderr was discarded. Fixed in both
`tools/reality_gate_hard.py` and `tools/reality_gate.py`: the clone import now resolves
at module level of the child template, and the parent surfaces the child's returncode +
stderr tail whenever no `@@@` marker arrives. Diagnostic trail: `tools/out/_c2_*.txt`.
