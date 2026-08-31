# REALITY-HARD GATE 2026-08-31 — the 4 ladder candidates under REAL leader worlds

> Purpose (owner option "أ"): after the canonical p30 starter gate returned RED
> for every new flag, re-test the candidates on the WORST KNOWN conditions with
> the leader-policy opponents and SERVER-HINGE price curves, to see which
> candidate survives where the real leaders actually play.
>
> Producer: `python tools/reality_gate_hard.py --flag <F> --onval <V>` (4 runs,
> 48 paired matches + 2 smoke, ~25 min wall, isolated subprocess per match).

## Method

- Opponents: KAWASHIGI (leader_balanced scripted = leader-1 style) +
  Ryo_Hasegawa (wheat_machine scripted = leader-2 style). These are the
  documented fallbacks in `tests/opponents.py`; `leader_behavioral_clones/` was
  deleted 2026-08-29 (owner decision). They encode the observed LEADER POLICIES,
  not a point-identical copy of the #1 bot.
- Worlds: hostile cluster {8,12,13,14,20,23} — the documented BOOST-wipeout
  family (server hinge curves patched ON via `engine_server_patch`).
- Pairing: every (seed, opponent) plays twice — flag OFF then flag ON — so each
  delta is world-exact and immune to seed luck.

## Results (paired delta ON−OFF, $ per seed)

| seed | MELON_FLOOR=100 | CAPEX_STOP_D8=1 | WHEAT_THROUGHPUT=1 | SHED_FLOW=1 |
|---|---|---|---|---|
| K 8  | 0 | **+5,831** | -550 | -4,028 |
| K 12 | 0 | -4,072 | -550 | **-19,211** |
| K 13 | 0 | -1,872 | -610 | -4,389 |
| K 14 | 0 | **+9,022** | -630 | **+9,427** |
| K 20 | 0 | +864 | -700 | -8,868 |
| K 23 | 0 | +619 | -680 | -16,458 |
| R 8  | 0 | +4,353 | -690 | -10,284 |
| R 12 | 0 | -4,440 | -660 | -1,700 |
| R 13 | 0 | -5,505 | -540 | -5,110 |
| R 14 | 0 | +6,930 | -700 | -5,365 |
| R 20 | 0 | **+17,171** | -660 | **+8,589** |
| R 23 | 0 | +7,137 | -700 | -6,135 |
| **mean** | **$0** | **+$3,003** | **-$639** | **-$5,294** |
| median | $0 | +$2,609 | -$660 | -$5,238 |
| worst | $0 | -$5,505 | -$700 | -$19,211 |
| best | $0 | +$17,171 | -$540 | +$9,427 |
| positive | 0/12 | **8/12** | 0/12 | 2/12 |

## Headline: CAPEX_STOP_D8 is the ONLY candidate that flips on the reality layer

- Canonical p30 (starter, stock curves): mean **+$414**, worst -$17,450 → RED.
- Reality-hard (hostile cluster, server curves): mean **+$3,003**, median +$2,609,
  8/12 positive, best +$17,171 → **the first GREEN-leaning reality reading of
  the whole round.** The leader constant (BUY_LAND=2, capex stops after d8) IS
  rewarded exactly where the real leaders play — the worlds that the starter
  benchmark does not produce.
- Honest boundary: still not a clean GREEN (paired worst -$5,505 vs the -$2k
  advisory bar), so the owner's rule (p30 GREEN + hard GREEN + approval) is NOT
  satisfied. It is the strongest remaining gap-closer and the only one whose
  leader-copying constant the reality layer endorses.

## The other three

- **WHEAT_THROUGHPUT**: RED on both layers (-$639 reality / -$652 starter),
  0/12 positive, tiny consistent -$500..-$700. The full 140-wheat pocket costs
  ~$600 in EVERY world regardless of opponent. Close this line; the wheat-volume
  gap is a design problem, not a knob.
- **SHED_FLOW**: RED hard on both layers (-$5,294 reality, worst -$19,211; s12
  KAWASHIGI is a -$19k wipe). The sticky-detour concept is decisively harmful
  under hostile conditions — matches the local s1 tail. Keep OFF; do not pursue
  the current detour design further.
- **MELON_FLOOR**: inert here (0/12 — the hostile cluster contains no melon-crash
  world, and the floor only fires in crash worlds). Neutral on this layer;
  p30 said RED (3/29 underpowered). Keep OFF.

## Absolute BASE on the hostile worlds (all flags OFF)

- KAWASHIGI seeds: 74,057..90,297 → mean **$81,854**
- Ryo_Hasegawa seeds: 60,415..93,075 → mean **$81,987**
- Combined hostile mean ≈ **$81,920** (vs starter p30 mean $91,357 → hostile
  worlds cost us ~$9.4k on average, and up to ~$30k on seed 20).

## Honest caveat — read the table right

The scripted policy stand-ins score near-zero on the hostile cluster (foe
$0..$969; worst seed 23 KAWASHIGI foe = $8) — they are NOT a solvent proxy for
the real #1 bot. Therefore the "margin vs the clone" is NOT a meaningful
"we beat the leader" number. The trustworthy signal is the **paired delta**
(flag ON − OFF on the SAME world), which is exact and is exactly the number in
the table.

## Recommendation

1. **CAPEX_STOP_D8**: keep the knob OFF in source (rule: no default flip without
   p30 GREEN + hard GREEN + approval), but upgrade its status from "RED, do not
   promote" to "**reality-endorsed conditional** — promotes only if the owner's
   ladder worlds are hostile/mid (the leader worlds), where it is worth +$3k;
   retreats on worlds where Q4 is genuinely farmable." This is the single best
   remaining gap-closer toward the leaders.
2. WHEAT_THROUGHPUT and SHED_FLOW: closed as defaults (RED both layers).
3. MELON_FLOOR: dormant (needs a melon-crash world to ever fire).

## Artifacts

- `tools/out/reality_{sentinel_melon_floor,capex_stop_d8,wheat_throughput,shed_flow}_hard.csv`
- `tools/out/_rhg_{melfloor,capex,wheat,shed}.txt` (full logs + PAIR-SUMMARies)
- This report. AI_CONTEXT §13.7. No src/ flip, no upload (rule 9).
