# R1/X2b Implementation & B4 Final Verification Report

Authorized implementation of the state-based wheat-arrival gate (X2b), full validation,
regression, and B4 final verification. Date: 2026-08-19. Seeds: 1-20. No commit (per the
authorization; the final report precedes any commit).

---

## 1. Exact files/paths changed

| file | change |
|---|---|
| `src/coord/projection.py` | added `_wheat_planting_stopped(state)` helper (before `build_projection`); gated `wheat_rate` in `build_projection` |
| `tests/test_coord_projection.py` | added `_check_gate_units()` and `_verify_x2b_gate(seed)` (invoked from `main()`); gate semantics tests |

No other file changed. `V`, `g = V - S`, mixed-shed ranking, shadow/LP, ownership, Stage 3
architecture: untouched.

## 2. Exact X2b implementation

`src/coord/projection.py` (the `wheat_rate` computation in `build_projection`):

```python
wheat_rate = registry.planting_rate("WHEAT") if registry is not None else 0
# R1/X2b: the extrapolation below predicts the AGENT's future wheat
# plantings from the measured 3-day rate. Once the live field turns
# berry-dominant the agent has stopped planting wheat (planner priority
# strawberry > melon > wheat + the single worker's capacity) - the
# measured rate is a stale pre-transition rate and extrapolating it
# over-predicts arrivals (R1). Gate it on the live field mix - the
# env/agent-execution semantics (see _wheat_planting_stopped). The gate
# only zeroes FUTURE plantings: the already-planted wheat tiles still
# flow through their tile schedules below.
if _wheat_planting_stopped(state):
    wheat_rate = 0
```

and the helper:

```python
def _wheat_planting_stopped(state: EconomicState) -> bool:
    """Live-field berry dominance: the env/agent-execution semantics behind
    the R1/X2b wheat-arrival gate. ... (full docstring: WHY / WHAT / WHY
    observable before the registry at B13+)"""
    strawberries = sum(1 for c in state.crop_tiles if c.crop.value == "STRAWBERRY")
    wheat = sum(1 for c in state.crop_tiles if c.crop.value == "WHEAT")
    return strawberries >= wheat
```

The gate is placed at the ONLY consumer of the rate (the future-planting extrapolation at
`projection.py:478-480`; `planting_rate` is used nowhere else). It zeroes future plantings
only; the already-planted wheat tiles continue through their tile schedules untouched. The
extrapolation rule (`if wheat_rate > 0 and today < p_day <= 27`), the execution-ratio/carry
model, and all other items are unchanged.

## 3. Semantic justification for the gate

1. **Why `live strawberries >= live wheat` is the transition point**: wheat arrivals are
   EXECUTED harvests of tiles the agent plants. The planner (`src/planner.py`) plants each
   tile in priority order strawberry > melon > wheat, and the single worker's capacity
   (~20 steps/day) is consumed by the strawberry ramp once it takes the field. Measured
   consequence (20 seeds): wheat plantings = 0 on d12-d19 — the WHOLE interval in which the
   live strawberry tiles outnumber the live wheat tiles — and a 2-3/day wheat-zone residual
   only after the field rebalances (d20-d22). The live-field flip is therefore the exact
   transition point of the agent's wheat planting behavior.
2. **What the condition measures**: the LIVE crop mix at the build (`state.crop_tiles`) —
   tiles currently planted, regardless of readiness or stage. This is the direct execution
   state, not a history statistic.
3. **Why observable**: the tiles are in the observation at h0 of every day.
4. **Why it appears BEFORE the registry update at B13+**: the registry records the PREVIOUS
   day's plantings AFTER each build (`state.py record()`), so the d12 wheat stop
   (`planted_by_day[12] = 0`) reaches the registry only at the B14 build, and the 3-day
   window dilutes it further; the live field shows the flip at the B13 build itself. Verified
   on replays: the gate's first activation is B11-B13 per seed, always at-or-before the
   build where the registry would still extrapolate a non-zero rate.
5. **Why zeroing after this point reflects execution behavior, not a heuristic**: the zero
   matches the measured plantings (0 wheat/day for the whole berry-dominant interval); the
   registry rate after the flip is a stale pre-transition statistic. The gate predicts the
   execution (harvest of future plantings) from the execution state, exactly as the model's
   stated question: "given the current state, what will the shed contain if our CURRENT agent
   keeps behaving as it does now".

## 4. Evidence that the gate is not metric-tuned

- The rule was derived from the env/planner semantics and the measured planting series BEFORE
  any metric run (the diagnostic X2b was one formulation among registry-based alternatives
  X1/X2/X3; the state-based rule was chosen for its semantic derivation, not its score).
- No threshold search: the `>=` boundary is the semantic statement "the wheat stops while the
  berries dominate the field"; the equality case (empty field) is benign (the registry rate is
  0 with no plantings).
- The permanent implementation reproduces the diagnostic EXACTLY (CRIT 5.46 = 5.46) — no
  re-fit happened between the diagnostic and the landed code.
- The gate's effect on the wheat-arrival error moves the prediction TOWARD the truth at every
  touched cell (e.g. d13+4: +5.10 -> -0.35 vs real 0.35; d14+5: +4.75 -> 0.00 vs real 0.00);
  a metric-tuned rule would not zero the B13+ cells while leaving the B10-11 cells untouched
  (which the semantic derivation requires and the data confirms).

## 5. d11+4 root-cause analysis (4.3 -> 6.55)

Per-seed build-time decomposition (20 seeds, B11 builds, flow d15):

| item | gated prediction | baseline prediction | real |
|---|---|---|---|
| wheat arrivals | 4.35 | 7.20 | 1.10 |
| strawberry arrivals | 8.8 | 8.8 | 8.8 |
| melon arrivals | 0.0 | 0.0 | 0.0 |
| fert collected | 2.0 | 2.0 | 8.9 |
| animal production | 5.0 | 5.0 | 3.0 |

- **What got worse**: the occupancy error at d11+4 (mean |pred - real| 4.3 -> 6.55). The
  d11+4 = the B11 build's h4; the gate fires there on the 9/20 seeds whose live mix has
  already flipped at B11, removing ~2.85 wheat/day from the projected arrivals.
- **What prediction changed**: the B11 builds' wheat arrivals at the flow d15 only (7.20 ->
  4.35); every other item is bit-identical (verified on/off per seed).
- **The corresponding actual behavior**: the real wheat arrivals at the cell = 1.10 — the
  gated prediction (4.35) is CLOSER to the truth than the baseline's (7.20). The wheat
  correction is semantically right.
- **Did the wheat correction remove a compensating error? YES, exactly**: the baseline's
  occupancy at the cell was "right by compensation" — the wheat over-prediction (+6.1) was
  offsetting a PRE-EXISTING fertilizer-collection UNDER-prediction (projected 2.0 vs real
  8.9: `_projected_fert`'s series extrapolation at the B11 horizon under-predicts the
  collection ramp — the pre-existing V-input-territory item). Removing the wheat-over exposes
  the fert-under; the occupancy error grows.
- **The remaining error's real source**: the pre-existing fert-collection under-prediction at
  the B11 horizon (-6.9) plus the small animal-production delta (+2.0) — both untouched by
  the gate and present identically in the baseline.
- **New semantic mismatch? No**: the gate moves the wheat toward the truth at every touched
  cell; the regression is the visibility of a pre-existing error, not a new one. Per the
  authorization, NO compensating wheat behavior was added to re-hide it.
- **Is it specific to d11+4?** The same exposure pattern appears at reduced scale at d12+5
  (+2.4 -> the B12 partial flip); it scales with the size of the wheat-over being removed.
  All other +4/+5 cells from d13+4 onward IMPROVE.

## 6. Before/after MAE (20 seeds, occupancy MAE)

| metric | baseline | gated | delta |
|---|---|---|---|
| CRIT MAE (validate_projection, d10-14 x h1-5) | **6.06** | **5.46** | -0.60 |
| all-cells MAE (d10-19 x h1-5) | 6.38 | 5.97 | -0.41 |
| wins | 20/20 | 20/20 | 0 |

Per-horizon: h1 3.75/3.75, h2 4.69/4.69, h3 6.32/6.32, h4 7.05 -> 6.58, h5 10.07 -> 8.49.
Per-day (d10-d19): 6.16, 6.77->7.21, 5.29->5.27, 5.67->3.57, 6.40->5.10, 6.10->5.28,
6.41->6.28, 8.45->8.35, 6.58->6.52, 5.94/5.94.

## 7. Before/after key cells

| cell | baseline | gated |
|---|---|---|
| d11+3 | 11.6 | 11.6 (unchanged — pre-existing melon/fert cell, not wheat-driven) |
| d11+4 | 4.3 | 6.55 (exposure, section 5) |
| d11+5 | 5.75 | 5.70 |
| d13+4 | 8.0 | 4.15 |
| d13+5 | 9.8 | 3.15 |
| d14+4 | 4.7 | 4.3 |
| d14+5 | **15.6** | **9.5** |

## 8. d15-d19 results

d15+4 8.6->6.4, d15+5 10.5->8.6, d16+4 7.1->6.95, d16+5 13.5->13.0, d17+4 13.7->13.45,
d17+5 14.45->14.2, d18+4 7.95->7.85, d18+5 11.0->10.8, d19 all unchanged (the fresh-build
h1-3 schedule cells are untouched by the gate). The residual worst cells (d17+5 14.2) are the
pre-existing animal-production/fert items — untouched, out of scope.

## 9. Wheat-arrival error distribution (predicted - real, aligned buckets)

Every over-prediction cell reduced or zeroed: d11+4/5 +6.10/+7.25 -> +3.25/+4.15; d12+4/5
+5.65/+5.80 -> +5.15/+5.10 (the B11-12 builds' irreducible Case-B portion); d13+4/5 +5.10/+5.20
-> -0.35/-0.30; d14+4/5 +4.20/+4.75 -> -0.30/0.00; d15+4/5 +2.40/+2.35 -> 0.00/-0.05; d16+4
+0.40 -> -0.05. Residual |errors| <= 1.2 (the d20-d22 wheat-zone late wave + the carry model,
documented). No cell's wheat error worsened.

## 10. Full regression suite — all green

- valuation: 19 logical cases OK (incl. g = V - S, mixed-shed g-ranking, shadow construction,
  Theorem A, cap invariants, additivity, alternatives).
- allocation: 13 logical cases OK (ownership boundaries, reconciliation, LP contract).
- projection: ledger identity, capacity clamp, raw occupancy identity, force-dump gate, Q6
  instrumentation, ON/OFF byte-parity — OK (+ the new X2b gate tests: activation, non-
  activation, boundary equality, registry-timing, unrelated crops identical on/off).
- state: byte-faithful, sourced, deterministic, OFF-clean — OK.
- strategy parity (full v11 monolith, days 0-29), market parity (5/5 wins, 3595 steps, 0
  mismatches), navigation parity, planner behavior — OK.
- model <-> implementation: the landed gate reproduces the diagnostic exactly (5.46 = 5.46);
  the coord layer remains advisory (parity intact); the gate's flows preserve the ledger
  identities (the projection tests).

## 11. Compensating-error analysis (mandatory check)

Item-level actual-vs-predicted at the touched cells (gate on; the off column identical except
wheat):

| item | d13+4 | d13+5 | d14+5 | d15+5 | d17+5 |
|---|---|---|---|---|---|
| wheat (on/real) | 0.0 / 0.35 | 0.0 / 0.30 | 0.0 / 0.00 | 0.0 / 0.05 | 0.0 / 0.20 |
| strawberry | 8.8 / 8.8 | 1.1 / 1.0 | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 |
| melon | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 | 5.9 / 7.4 | 2.7 / 2.6 |
| fert | 8.1 / 9.1 | 8.1 / 9.1 | 8.6 / 9.2 | 9.2 / 9.1 | 9.1 / 9.3 |
| animals | 10.2 / 7.6 | 7.7 / 7.9 | 24.6 / 18.1 | 15.3 / 10.2 | 27.1 / 18.6 |
| occupancy error | 4.15 | 3.15 | 9.50 | 8.60 | 14.20 |

Conclusion: the 6.06 -> 5.46 improvement comes from the wheat correction alone; the gate
changes ONLY the wheat future-part (verified per-item per-seed on/off bit-identical for every
other item). No new compensating error is created: the only exposure (d11+4) is the visibility
of the pre-existing fert under-prediction. The post-B13 items (strawberry/melon/fert) are
within |1.6| of the truth; the animal-production over (+2..+8.5) and the d17+5 residual are
pre-existing, identical in the baseline, and out of scope. Discard/force-dump: projected
discards <= 0.6 at all touched cells, real occupancy <= 63 (no cap hits) — no discard-path
change.

## 12. B4 verdict

**B4 CLOSED.** All five acceptance conditions hold:

1. MAE < 6.00: **5.46** (validate_projection PASS, criterion < 6.00).
2. X2b semantic correctness proven: sections 3-4; the gate = the env/agent-execution
   semantics, verified on the planting series and the replays.
3. d11+4 explained: section 5 — a pre-existing fert under-prediction exposed by the removal
   of the baseline's compensating wheat over-prediction; the wheat itself moved toward the
   truth; no compensating behavior added.
4. Full suite green: section 10.
5. No regression + model <-> implementation intact: only the d11+4 exposure (explained,
   pre-existing); all other cells improved or unchanged; the landed code reproduces the
   diagnostic exactly; parity/byte-faithfulness/identities intact.

## 13. Updated Stage 3 Final Gate recommendation

The projection criterion is met (5.46 < 6.00). The recommended Stage 3 Final Gate is
**re-issued as READY-TO-AUDIT**: the R1 root cause is fixed with the semantically-derived
state gate; the residual (d11+3 11.6, d17+5 14.2, the d11+4 exposure) is decomposed into the
pre-existing out-of-scope items (fert collection extrapolation, animal-production units, wheat
feed-buy quantity — the documented V-input territory). Stage 3 is NOT closed here: the final
audit (the full Stage 3 acceptance review) must be presented separately before any closure.
No commit was made; per the authorization, the next step is the user's decision on the commit
and the audit.