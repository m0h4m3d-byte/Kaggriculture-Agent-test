# Navigation System Assessment — Batch 6 (pre-P6 gate)

**Date**: 2026-08-24 — **Scope**: read-only probe; no code change to nav.
**Probe**: `tools/nav_probe.py` (wraps `agent_function`, records positions/actions/ms per turn, 719 turns × 5 seeds).
**Seeds**: 1, 8, 13, 25, 27 (regime mix: yarn-early, yarn-late, no-yarn caps).

## 1. Data (from `tools/out/nav_assessment.json`)

| metric | seed 1 | seed 8 | seed 13 | seed 25 | seed 27 |
|---|---|---|---|---|---|
| agent_ms_avg | 0.522 | 0.418 | 0.500 | 0.411 | 0.460 |
| agent_ms_max | 2.277 | 1.233 | 3.527 | 3.074 | **34.314** |
| blocked_moves_total | 2 | 3 | 1 | 3 | 2 |
| oscillations_total | 25 | 16 | 22 | 27 | 29 |
| move_ratio | 0.451 | 0.429 | 0.432 | 0.429 | 0.436 |
| pass_total | 5 | 5 | 6 | 7 | 4 |
| longest_move_run | 8 | 7 | 6 | 6 | 6 |
| shed_convergence_turns | 0 | 0 | 0 | 0 | 0 |

## 2. Answers

- **Is repathing per-turn expensive?** NO. Agent call is **~0.42–0.52 ms avg** (max ~1.2–3.5 ms except one spike 34 ms). Well below any latency budget; not a bottleneck.
- **Congestion (workers → same job)?** negligible for tracked units: **1–3 blocked moves per 719-turn game** (<0.4% of turns). `shed_convergence_turns = 0` → no worker pileup at shed.
- **Unnecessary long travel?** longest consecutive move-run **6–8**; pass_total 4–7 → no loitering, no long empty treks.
- **Workers sent to locked/hidden land?** blocked low; no lane-lock dive evident. (Env surfaces blocked tiles; we don't intentionally path to locked.) LOW RISK.

## 3. Probe limitation (disclosed)

- `workers` is pinned to the **first observation** (farmer + hands present at turn 0). Hired hands join later are
  **not tracked** in per-worker metrics (ms and full-game counts do cover the whole agent).
- Also `blocked` measures "issued a move, position unchanged next turn" — this conflates wall-block vs exit-block
  vs target collision. Absolute numbers are tiny so the conflation doesn't change the verdict.

## 4. Verdict

**Motion system is healthy and cheap.** Not a performance/latency bottleneck. No evidence of congestion,

unneeded travel, or hard-coded-path waste. → **PROBLEMS ARE MINOR**. Per the user's decision rule
("minor → proceed to Batch 6 (V3); big → make P6 a nav rework"), we **proceed with Batch 6 (P4–v3 adaptive floor)**
and do NOT schedule a nav rework (P6 unnecessary now).

## 5. Optional micro-follow-up (if ever)

- 16–29 oscillations/game (~2–4% of moves) are the x-first stepper dithering near "approach" lanes. If desired,
  a later micro-optimization could add a yield-free steady-direction tie-break. Low priority; keep on the shelf.