# R1 Root-Cause Investigation Report

**Update (2026-08-19):** the investigation was accepted and the X2b gate was authorized,
implemented, and verified — see `R1_IMPLEMENTATION_REPORT.md` (B4 CLOSED, CRIT 5.46 < 6.00).
The body below remains the evidence base for that implementation.

Investigation of the wheat-arrival extrapolation discrepancy (R1): the projection over-predicts
wheat arrivals on the day+4/day+5 horizon at the d15–d19 cells. Diagnostic-only phase per the
user's mandate: no production code changed, no metric tuned, no commit, no B4/Stage-3 closure.

Date: 2026-08-19. Evidence: 20 seeds (1–20), the same B4 seed set. All experiment code lives in
`C:\Users\muham\AppData\Local\Temp\opencode\` (monkeypatches only); the repository is untouched.

---

## 1. Exact reproduction of R1 (20 seeds)

Bucket-aligned comparison: the projection's flow day `d` lands at h0(d); the registry's
`arrivals_by_day[d]` lands at h0(d+1), so the aligned comparison is `proj_flow(d) vs real(d-1)`.
The projection's wheat schedule for flow day `d` equals the plantings of day `d-3` (one-time
crop, ready day = planted+2, units always 1).

Mean per-cell wheat-arrival error (predicted − real), X0 baseline, aligned buckets:

```
      h1     h2     h3     h4     h5
d10  -1.85  +0.05  -7.20  +2.90  +8.75
d11  -0.65  -0.90  -6.40  +6.10  +7.25
d12  -1.30  +0.10  -1.10  +5.65  +5.80
d13  +0.15  -0.55  -0.40  +5.10  +5.20
d14  +0.05  -0.25  -0.35  +4.20  +4.75
```

Correction of the earlier claim: the freshest build (B = d-1) wheat arrivals are NOT
over-predicted at d15–d19 (errors ≤ +0.75). The over-prediction lives in the B9–B13 builds'
h2–h5 horizons (the "future-part" extrapolation), decaying with build index:

| build | cells | mean over-prediction |
|---|---|---|
| B9  | d13–d14 | +10.1 |
| B10 | d14–d15 | +7.9 |
| B11 | d15–d16 | +6.2 |
| B12 | d16–d17 | +5.5 |
| B13 | d17–d18 | +4.8 |
| B14 | d18–d19 | +2.4 |

Decomposition per cell (exec_gap / future-part / carry): the exec_gap ≈ 0 everywhere (wheat
execution ratio ≈ 1:1 measured/scheduled, including carry); the error is entirely the future
part, i.e. the extrapolated future wheat plantings that never materialize.

Purchases/inventory/labor are reported per build in the pipeline trace below and in
`r1_pipeline.json` (seeds 1–3) and `r1_repro.json` / `r1_decomp.json` (all 20 seeds).

## 2. Complete pipeline trace (observed history → rate → extrapolation → projection)

Per stage: source of truth / input / window / aggregation / decay / assumptions / terminal
boundary / dependencies.

| # | stage | code | source of truth | window | aggregation | notes |
|---|---|---|---|---|---|---|
| 1 | planting observation | `state.py:246-269` `record()` | env obs `crop_tiles` | per day | `planted_by_day[day][crop]` counts | recorded at h0(d) with `pday = day-1` (the PREVIOUS day's plantings) — **recorded AFTER the build** |
| 2 | rate estimation | `state.py:280` `planting_rate(crop, window=3)` | `planted_by_day` | last 3 recorded days | rounded mean | `round(sum/len)`; window = d-4..d-2 in build-time terms |
| 3 | wheat rate | `projection.py:437` `wheat_rate = registry.planting_rate("WHEAT")` | registry | same | same | no dependence on labor, herd, market, or the live field state |
| 4 | extrapolation | `projection.py:478-480` | `wheat_rate` | per p_day | `scheduled["WHEAT"] += wheat_rate` | rule: `if wheat_rate > 0 and today < p_day <= 27` with `p_day = day - 3`; terminal boundary day 27 |
| 5 | execution split | `state.py:343-376` `execution_ratio` | measured/scheduled per crop | last 3 recorded days | rounded ratio, backlog carry | wheat ratio ≈ 1:1 (0.66–1.09 per day); the low real arrivals = low SCHEDULED, not an execution collapse |

Dependence on crop mix: none in the rate (the registry counts wheat plantings only). The
projection's h2–h5 wheat schedule for the B9–B13 builds therefore extrapolates a wheat planting
rate that the agent has already abandoned.

## 3. Actual environment semantics (how wheat arrivals really generate)

- Wheat arrival = an executed HARVEST op by the farmer/hands on a ready wheat tile
  (`kaggriculture.py`: HARVEST op; `yield_units` = 1 for one-time crops). The environment only
  provides readiness; the agent's labor produces the arrival. Deterministic given the agent's
  order list.
- Labor: `hands = []` the whole game on all 20 seeds (hire cost = Fibonacci numbers); the single
  farmer executes ~20 worker-steps/day. Capacity ≈ 1 op per worker per step; plant + water +
  harvest share the same pool.
- Crop priority (planner, per tile): strawberry > melon > wheat. Seasons: strawberry d3–22,
  melon ≤ d13, wheat ≤ d28; `PLANT_TARGET_FULL = 75` (never binding).
- Observed planting waves (means over 20 seeds): wheat d10 6.95, d11 6.65, d12 0.6, d13 0.2,
  d14 0.5, d15+ 0; strawberries d12+ (10.2 / 8.6 / 6.85 / 5.5 ...); melons ~8-9/day until d13.
  Ready-wheat at h0 declines 23 → 20 → 17 → 14 → 6 → 0 (d8 → d14); the melon wave dominates the
  harvest demand at d10–d12 (ready 32–40); strawberry readiness alternates 9/1 (interval 2).
- Why wheat stops: the melon-cash funds the strawberry ramp; the strawberries (higher priority)
  consume the plant capacity and the harvest/water labor; wheat is squeezed out at d11–d12 and
  resumes only at d20–d22 (2–3/day, the reserved wheat-zone tiles) after the strawberry season
  ends (d22). Deterministic, agent-caused, observable in the live field.

## 4. Labor-shift hypothesis — explicit test

Hypothesis: "the wheat arrivals drop because the labor shifted to berries." Tested with
instrumentation (per build: planted wheat/strawberry/melon, ready units, hands, waterings) and
the controlled experiments:

- The shift is real but happens at **d11–d12** (the wheat planting stops), not at d15–d19.
- Wheat execution ratio ≈ 1:1 across d8–d19 (0.66–1.09; the d14–d16 dip is the tail). The
  projected d15–d19 wheat shortfall is a SCHEDULED shortfall (the planting wave ended), not a
  labor-execution collapse.
- The labor-shift IS observable in the state: the live strawberry tiles overtake the live wheat
  tiles at ~B13 (the transition point), i.e. precisely when the registry's 3-day wheat rate
  stops decaying to zero. The registry sees the stop one build late (record-after-build); the
  live field sees it at the build.

## 5. Environment semantics vs agent behavior vs historical extrapolation (A/B/C)

- A (deterministic environment): wheat arrivals = f(agent's HARVEST orders, readiness, labor) —
  the env does not generate arrivals independently.
- B (agent behavior): the wheat-planting stop is a deterministic consequence of the planner's
  crop priority and the strawberry season — an agent-behavior pattern, not an env random event.
- C (historical extrapolation): the projection's wheat rate = 3-day mean of past plantings,
  extrapolated unconditionally (no crop-mix, season, or labor signal).

R1 = C used where the semantics require A/B: the extrapolation continues a rate the agent's own
(observable) field state has already invalidated. This is a semantic/model mismatch, not a
missing correction factor.

## 6. Observability analysis

- Registry-based (the current rate): the plantings of day `d-1` are recorded AFTER the h0(d)
  build → at build B the registry shows plantings through B-2 only.
  - At B10–B12 the d11–d12 stop is not yet in the registry → the extrapolation is
    informationally valid (the transition genuinely has not happened yet at build time).
  - At B13 the stop (d12 = 0) is still invisible to the registry (recorded after the B13 build);
    the rate = 7 (window d9–d11), not 5.
  - At B14+ the stop is visible: the registry 3-day rate = 2, 0, ... but still decays only
    gradually (the 3-day window dilutes the d12=0).
- State-based: the live crop mix at the build (crop_tiles) shows the berry-dominance flip at
  B13 — the transition is observable IN THE STATE one build earlier than in the registry.
- The d11–d12 decisions themselves are never observable at B10–B11 (they are made during those
  days, after the builds) → irreducible 1–2 day uncertainty there.

## 7. Controlled experiments (hypothesis → change → observed effect → conclusion)

No parameter search. All variants patch `CoordRegistry.planting_rate` (WHEAT calls only) or wrap
`build_projection`; the agent, planner, and env are untouched. 20 games each, seeds 1–20.
Metrics: occupancy MAE (all d10–19 cells; CRIT subset = d10–14 × h1–5, the B4 gate).

| variant | rule | all-cells MAE | CRIT MAE | effect vs X0 | conclusion |
|---|---|---|---|---|---|
| X0 | original (3-day mean) | 6.27 | 6.06 | — | baseline |
| X1 | registry gap gate (`B-last_wheat ≥ 2 → 0`, B = max recorded + 1) | 6.23 | — | −0.16 all | gates only B14+ (the registry lag); d14+5 15.6→10.9; worst moves to d17+5 14.2 |
| X1b | same rule with the TRUE build day (state hint) | 6.20 | 6.06 | −0.07 all, 0 CRIT | the record lag reads the stop into the CONTINUING wave at B10–12 (last visible = d8 → gap 2 → 0): over-corrects, d10+4/5 5.65/4.85→9.65/9.5; the d13+4/5 and d14+5 gains cancel it — wash |
| X2 | trailing-1-day rate | 6.23 | — | −0.04 | the trailing rate has the same lag; d11+4/5 2.05/2.6 (registry-late) |
| X3 | registry strawberry-presence gate (any strawberry planting in the last 3 recorded days → 0) | 6.02 | — | −0.25 | the registry strawberry window is empty at B13 (lag) → d13+4/5 unchanged; d14+5 15.6→9.5 |
| X2b | **state-based labor-shift gate: future wheat rate = 0 when live strawberry tiles ≥ live wheat tiles in the current state** | **5.80** | **5.46** | −0.47 all, **−0.60 CRIT** | the only variant below the 6.00 gate; the B10–11 builds correctly KEEP the extrapolation (the mix has not flipped), the B13+ builds gate it (the mix HAS flipped); wheat-arrival errors at all B13+ horizons ≤ |1.2| |

Per-cell occupancy MAE (CRIT), X0 vs X2b:

```
       h1    h2    h3    h4     h5
d10   2.1   8.4   9.8  5.65   4.85
d11  6.75  5.45  11.6  6.55   5.70
d12  4.35  4.75   7.5  3.00   6.75
d13   3.2   3.2  4.15  4.15   3.15
d14  2.95  4.45   4.3  4.30   9.50
```

(unchanged cells d10+1..+3, d11+1..+3, d12+1..+3, d13 all, d14+1..+3; changed: d10+4 −4.0,
d10+5 −4.7, d11+4 +2.25, d11+5 −1.8, d12+4 −3.3, d12+5 +2.4, d13+4 −3.85, d13+5 −6.65,
d14+4 −0.4, d14+5 −6.1.)

## 8. Downstream consequences (X2b vs X0)

- Wheat-arrival MAE: the B13+ future-part cells go from +4.2..+8.75 to ≤ |1.2|; the residual =
  the d20–22 wheat-zone late wave (2–3/day) + per-seed noise.
- Overall occupancy MAE: all-cells 6.27 → 5.80; CRIT 6.06 → 5.46.
- d14+5..d19+5 cells: d14+5 15.6→9.5, d15+4 8.6→6.4, d15+5 10.5→8.6, d16+4/5 7.1/13.5→6.95/13.0,
  d17+4/5 13.7/14.45→13.45/14.2, d18+4/5 7.95/11.0→7.85/10.8; h1–h3 unchanged (fresh-build
  schedule untouched).
- Compensating-error check: ONE exposure — d11+4 (4.3→6.55): at that cell the baseline's
  wheat-over-prediction was offsetting an under-prediction of the other items (fert/animals);
  removing the wheat-over exposes the pre-existing other-item gap. No NEW compensating errors
  elsewhere; the d12+5 (+2.4) is the same pattern at reduced scale. The pre-existing
  other-item cells (d10+3 9.8, d11+3 11.6, d17+5 14.2) are untouched — they are out of scope
  (separate root causes, V-input territory, not authorized).
- Wheat inventory / discard behavior / V & CPS inputs: the gate only changes the projected
  future wheat arrivals of the B13+ builds; the flows' ledger/occupancy identities are
  maintained by the projection itself; V inputs (flows) receive the corrected wheat arrivals.
  Win rate unchanged (20/20 on all variants; starter opponents).

## 9. Do-not-land statement

Nothing was changed in the repository: no production/model code, no V change, no `g = V - S`
change, no allocator/shadow/contracts, no opponent-specific logic, no win-rate optimization,
no parameter sweep, no MAE tuning. All experiments are monkeypatches in temp scripts;
`git status` shows only the pre-existing B4-era working tree. No commit. B4 and Stage 3 remain
NOT CLOSED.

## 10. Root cause classification (A/B/C)

R1's wheat over-prediction = **Case B (valid-but-uncertain) at the B10–B11 builds** and
**Case A (semantic mismatch, deterministically correctable) at the B13+ builds**:

- B10–B11: the d11–d12 stop is not yet observable in any signal at build time; the extrapolation
  is semantically valid; the ±(3–5) error there is irreducible via the state.
- B13+: the stop is observable in the live field state (the berry-dominance flip) but the model
  extrapolates the registry 3-day rate regardless — a semantic mismatch between the model
  (unconditional historical extrapolation) and the env semantics (the wheat rate is a
  deterministic function of the field's crop mix + the planner's priority).
- Required change (Case A specification): compute the future wheat rate from the state's live
  crop mix instead of the unconditional 3-day planting mean — specifically, gate the
  extrapolation on the berry-dominance flip (wheat_rate = 0 while live strawberries ≥ live
  wheat), with the wheat-zone residual (2–4/day) as the documented refinement for the d20–22
  late wave. Evidence: X2b (5.46 CRIT; all B13+ wheat cells ≤ |1.2|; downstream monotone
  improvement from d14+5 onward; the single d11+4 exposure is a pre-existing other-item gap).
- No upstream dependency is required (the state is already passed into `build_projection`).

## 11. Regression / contract protection status

- V1–V9, `g = V - S`, mixed-shed ranking, shadow/LP (allocation.py): untouched (no repo change;
  the experimental flows never fed the valuation in production paths).
- Theorem A / cap invariants / raw-occupancy identity / force-dump semantics / Q6: the
  projection's internal ledger was not modified; the experiments only changed the wheat_rate
  input, preserving the ledger identities.
- Byte-faithfulness / parity / model↔implementation: intact (no repo change; parity was
  certified at the last commit and remains).

## 12. Evidence files (all in `C:\Users\muham\AppData\Local\Temp\opencode\`)

- `r1_repro.py` + `r1_repro.json` — 20-seed reproduction, per-build flow tables.
- `r1_decomp.py` + `r1_decomp.json` — per-cell error decomposition (exec_gap/future/carry).
- `r1_exec.py` — per-crop execution ratios per day.
- `r1_pipeline.py` + `r1_pipeline.json` — per-build rate inputs/outputs, ratios, obs labor
  (hands = 0), ready/plants/watered per crop, seeds 1–3.
- `r1_experiments.py` + `r1_experiments_20260819_023438.json` — X0/X1/X2/X3 (20 seeds each).
- `r1_experiments2.py` + `r1_experiments_20260819_024027.json` — X1b/X2b (20 seeds each).
- `r1_downstream.py`, `r1_show.py`, `r1_env_grep*.py`, `r1_analyze*.py` — analysis scripts.

## 13. Proposed fix candidates (documented only — not implemented)

1. **State-based wheat-rate gate (recommended, Case A)**: in `projection.py`, derive the future
   wheat rate from the state's live crop mix (strawberry-tile count ≥ wheat-tile count → 0,
   else the current registry rate), replacing the unconditional extrapolation at 478–480.
   Expected: CRIT 6.06 → 5.46; d14+5 15.6 → 9.5; the worst remaining cell = the pre-existing
   d17+5 14.2 (other items, out of scope).
2. Wheat-zone residual refinement (optional): add the reserved wheat-zone capacity (2–4/day)
   during the berry-dominant interval to capture the d20–22 late wave. Not yet run — would be a
   follow-up experiment under separate authorization.
3. Rejected variants: X1/X1b (registry gap — either ineffective due to the record lag or
   over-correcting), X2 (trailing rate — same lag), X3 (registry strawberry gate — the B13
   build is missed by the registry lag).

## 14. Metric vs semantics (the critical rule)

The X2b result (5.46) is NOT the truth criterion. The semantic facts are: (a) wheat arrivals
are executed HARVEST ops, labor-limited and agent-determined; (b) the wheat planting wave stops
when the berry dominance flips the field — verified in the raw planting series (wheat ≈ 0 for
the whole d12–d19 berry-dominant interval) and in the ready/labor trace; (c) the current model
extrapolates an unconditional historical rate that contradicts the observable field state. The
CRIT improvement is downstream confirmation of the semantic fix, not a tuned score.

## 15. Recommendation & required authorization

Recommendation: authorize the state-based wheat-rate gate (item 13.1) as the R1 fix — it is the
deterministic, semantically-derived formulation (Case A), with a single documented residual
(the d11+4 other-item exposure, pre-existing) and one documented refinement path (the
wheat-zone late wave). B4 and Stage 3 remain NOT CLOSED: the B4 gate (6.00) is within reach
(5.46 with the gate), but B4's own verdict (feed ledger base, compensating errors) is
independent of R1 and was not re-litigated here. No implementation happens without the user's
separate authorization.