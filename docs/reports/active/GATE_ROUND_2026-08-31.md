# GATE ROUND 2026-08-31 — CLOSING THE ELITE GAPS (verdicts + tools)

> Read-only harness round per Rule #5/#7. NO src/ flip without a GREEN pair;
> no Kaggle upload per rule 9. All candidates default-OFF except the already
> promoted D29_LIQUIDATE (see §13.2). Producers:
> `tools/gate_ab_p30.py --flag <F> --onval <V> --csv tools/out/_g_*_p30.csv`.

## What was implemented this round

| flag | file | mechanism | rationale (leader constant) |
|---|---|---|---|
| `KAGG_CAPEX_STOP_D8` | economy.py BUY_LAND | forbid the 3rd (Q4 $4k) land purchase | const 1: BUY_LAND=2, capex stops |
| `KAGG_WHEAT_THROUGHPUT` | economy.py seed_plan | restore the full 140 wheat pocket target (exempt WHEAT from the T5C 0.5 squeeze) | const 2: 187-192 seed buys vs our 96 |
| `KAGG_SHED_FLOW` v2 | planner.py _shed_flow_detour | sticky detour commitment for EVERY op | movement gap 0.64 vs ~0.95 ops/move |
| `KAGG_FERT_BUY_V1` | (existing) | fertilizer working-stock buyer -> field FERTILIZE executes | elite apply 40-161 units |
| `KAGG_SENTINEL_MELON_FLOOR` / `KAGG_T1_MELON_D0` | (existing) | melon buy discipline | melon batch consensus |

## Gate results (canonical p30 paired, stock engine, starter)

| gate | mean | median | worst | seeds moved | BASE wins | BOOST wins | verdict |
|---|---|---|---|---|---|---|---|
| MELON_FLOOR=100 | +$1,838 | $0 | $0 | 3/29 | 29/30 | 30/30 | **RED** (3-seed effect underpowered; base lost one) |
| T1_MELON_D0=1 | **-$9,188** | -$8,714 | **-$37,483** | 30/30 | 30/30 | 30/30 | **RED** (day-0-only starves cash) |
| FERT_BUY_V1=1 | **-$31,132** | -$32,321 | **-$55,365** | 30/30 | 30/30 | 30/30 | **RED** (buy-side fert starves the seed/animal engine) |
| CAPEX_STOP_D8=1 | +$414 | +$858 | **-$17,450** | 30/30 | 30/30 | 30/30 | **RED** (mean under +$500, worst under -$2k) |
| WHEAT_THROUGHPUT=1 | -$652 | -$600 | -$2,153 | 30/30 | 30/30 | 30/30 | **RED** (full wheat pocket starves cash; mean < +$500) |

## Movement measurement (SHED_FLOW v2, 3 seeds, tools/out/_wa_v2_*.txt)

| seed | OFF | ON v2 | delta | pingpong OFF→ON | idle_pass OFF→ON |
|---|---|---|---|---|---|
| 1 | $99,479 | $86,329 | **-$13,150** | 290→93 | 292→584 |
| 8 | $76,924 | $82,106 | **+$5,182** | 328→108 | 336→577 |
| 13 | $63,407 | $82,631 | **+$19,224** | 312→112 | 330→488 |

Sticky-detour fix flipped s8 (was -$18,591 in v1) and +$19.2k on s13, but the
s1 tail (-$13,150, tile_ops 2542→2308) breaks the worst-seed bar. The dedup is
directionally validated; the serialized wheat-run starves the FEED pipeline in
dense-shed worlds → next lever = concurrent claimants (floor stock/per_pickup).

## Promotion summary

Nothing new promoted this round. All candidates stay default-OFF pending a
GREEN pair (mean >= +$500 AND worst >= -$2k AND 30/30 base wins AND 30/30 boost
wins AND 0 errors). T1 is the only absolution: the single-batch melon idea is
unambiguously RED at full scale and is CLOSED as a default.

> Follow-up (owner option "أ"): the same four candidates were re-gated on the
> REALITY layer (hostile cluster + server-hinge curves + leader-policy
> opponents, `tools/reality_gate_hard.py`) — see
> `REALITY_HARD_GATE_2026-08-31.md`. Net: WHEAT_THROUGHPUT and SHED_FLOW are RED
> on BOTH layers (closed); MELON_FLOOR is inert (dormant); **CAPEX_STOP_D8 flips
> to reality-endorsed (mean +$3,003, 8/12)** — the strongest remaining
> gap-closer, kept OFF only by the strict GREEN rule (paired worst -$5,505).