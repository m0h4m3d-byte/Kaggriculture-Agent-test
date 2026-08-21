# B4 Root-Cause Investigation Report

Date: 2026-08-18. Scope: Stage 1 projection-accuracy criterion (MAE < 6.00 on
the CRIT window d10-14, horizons 1-5, 20 seeds), current failing value 7.42.
This is an investigation deliverable only. No production code was changed,
no commits were made, and the Stage 3 Final Gate remains OPEN (verdict B).

## 1. Executive summary

The projection's occupancy error concentrates in a small number of cells:
the +2/+3 horizons of the d10 and d11 builds (d10+3 = 16.90, d11+3 = 16.60,
d10+2 = 10.00, d11+2 = 10.65 MAE). Those cells are explained by a single
dominant mechanism plus three smaller divergences:

1. **Force-dump boundary misfire (dominant).** The projection's h0(12)
   sellable overshoots the real shed by a mean of +10.1 units (max +24; the
   d11 build). The overshoot comes from (a) the first melon burst executed
   at the full 40 units while the real executes 30-40 with labor-limited
   spills (mean +8.9), (b) the fertilizer buy without the economy's cash
   guard (+2.0), and (c) wheat/berry noise (+-3). The real h0(12) sellable
   sits at 74-79 (< the SHED_DUMP_AT = 80 line), the projection at 80-104.
   Crossing the line fires the force-dump the next day: the projection
   sells the whole sellable (melon + strawberry + wheat + fert) and its
   h0(13) collapses to ~43 while the real (no dump) keeps ~67 -- the
   -16 to -24 unit errors at the +2/+3 cells.
2. **Frozen animal ledger.** The real shed gains unplaced animals ~1/day
   during d12-24 (buys land in the shed; placements lag). The projection's
   animal counts are frozen, drifting -1 to -3 units/day (SHEEP diverges in
   20/20 games, gap 2.7 -> 4.0 with horizon).
3. **Fertilizer collection extrapolation lag.** `record()` runs after the
   build, so `_projected_fert` extrapolates a stale 2/day series while the
   real collection ramps to 5-10/day. This is occupancy-neutral in itself
   (the reserve-bound fert sell absorbs the collection -- proven by the X2
   experiment) but interacts with the dump boundary through the buy.
4. **Strawberry/wheat timing.** Minor; the day-13 strawberry sell (~20
   units) and the wheat gate fire at the right days; the residual is small.

The quantified attribution (in-code monkeypatched A/B re-runs, advisory
layer -> actual game stream identical): melon first-burst fallback -0.37,
animal-buys-in-ledger -0.69, combined X1+X4 = 6.24. The residual 0.24 to
the 6.00 criterion is the dump-boundary sensitivity: the seeds whose
sellable overshoot is +10-24 still cross the 80 line under the fixed 0.85
melon fallback, and no fixed ratio fits all seeds (the real first-burst
executes 20-40 units; the per-seed value is unobservable at build time --
the R3 uncertainty band flags exactly this as `threshold_ambiguous`).

## 2. Reproduction

`tests/validate_projection.py` on the working tree: overall MAE 7.42 over
20 seeds, CRIT_DAYS 10-14, `proj.days[h-1].occupancy` vs
`registry.h0_shed[d+h]` totals. Reproduced three independent ways:
(1) the validate script, (2) an offline ledger-walk rebuilt from the
recorded flow components (capture.pkl), (3) the in-code re-run harness
(exp3.py X0). All three give exactly 7.42.

## 3. Baseline comparison

- HEAD 4eb565d (pre-session): 7.31 -- the failure pre-dates this session;
  it is not a session regression.
- Working tree: 7.42 (+0.11 -- Stage 3/B refactor work in progress).
- ON/OFF identity verified: the coord layer does not alter the actual
  game stream (COORD_SELL=False; advisory only).

## 4. Error localization

Per-cell MAE (baseline X0, 20 seeds):

```
d10+1 2.00   d10+2 10.00   d10+3 16.90   d10+4 9.60   d10+5 4.45
d11+1 9.35   d11+2 10.65   d11+3 16.60   d11+4 5.40   d11+5 7.15
d12+1 5.35   d12+2 8.15    d12+3 11.10   d12+4 7.60   d12+5 5.35
d13+1 4.35   d13+2 5.95    d13+3 7.80    d13+4 4.30   d13+5 3.55
d14+1 3.65   d14+2 5.85    d14+3 6.50    d14+4 3.90   d14+5 9.90
```

The +2/+3 columns dominate; the +1 and +4/+5 columns are mostly 2-8.
First-divergence walk (earliest cell where an item's gap exceeds its
window): MELON gap 11.1 at X=12 in 16/20 games; WHEAT gap 12.0 at X=13 in
20/20; SHEEP 20/20 growing 2.7 -> 4.0; FERT 3.5 -> 9.7.

## 5. The d11+3 anomaly (concrete env traces)

Seed 1, d11 build, X0. Recorded DayFlow (all fields from the live
registry):

```
t1 day=12: crop={MELON:40, WHEAT:7, STRAWBERRY:1} fert=7
           sells={MILK:3, FERT:11, WHEAT:11} buy_w=11 occ=80 force=TRUE
t2 day=13: crop={STRAWBERRY:9, WHEAT:7} fert=7
           sells={FERT:17, MELON:40, STRAWBERRY:10, WHEAT:20} occ=43
```

The t1-end sellable = 80 (wheat 20 + strawberry 10 + fert 10 + melon 40),
so the t2's H0_ACTION force-dump fires and sells the entire sellable;
the projected h0(13) = 43. The real h0(13) = 67 (wheat 32 + strawberry 19
+ fert 11 + milk 3 + sheep 2): the real h0(12) sellable was 77 (< 80, no
dump), the real kept its stocks and sold only the melons (40) on day 12.
Same pattern in every seed: projection sellable 80-104, real 74-79.

## 6. Pipeline stage-by-stage trace

- `main.py` h0 hook: `build_orders` -> planner -> `build_economic_state`
  -> `build_projection` -> `registry.record` (record AFTER build -- the
  one-day lag of Section 9.3).
- `projection.py` build loop (379-646): ledger seeded from the current
  shed; per-day `d_prev = day-1` flows land at `h0(day)`; DAY_SLOTS
  H0_ACTION (force-dump gate on the h0 sellable) -> MID_DAY (fert
  collection deposit, then `_policy_sales` on the post-collection shed)
  -> EOD (feed, wheat buy, fert buy, crop/animal/fert deposits). The
  execution-aware arrivals split the scheduled intent by the measured
  `execution_ratio` with backlog carry (R1); the capacity clamp (100)
  scales the ledger when exceeded.
- `state.py` registry: `current_arrivals` = implied arrivals
  (delta + feed + sells - buys) -- the ground-truth blind spot below.
- `economy.py` sell gates: per-item gates, `SELL_HOLD_DAY` (MILK 8,
  WOOL 6, EGG 16, STRAWBERRY 13), MILK bull/bail (D12=180, HOLD=20,
  BAIL_FROM=16, BAIL_FACTOR=0.85), melon day>=12 or price>=30,
  wheat >= 30 above herd+FEED_RESERVE, fert above the berry reserve,
  force-dump at h0 sellable >= 80.
- env `kaggriculture.py`: SELL executes per unit at any hour against the
  current shed; BUY_PRODUCT/BUY_ANIMAL land in the shed same step; EOD
  `_drop_inventories_to_shed` drops farmer inventories to the shed up to
  capacity 100 with silent overflow discard; inventories reset EOD.

No stage is "wrong" per se: the projection is a faithful model of the
documented gates; the errors come from unmeasured inputs and boundary
sensitivity, not from a mis-modelled rule.

## 7. Metric validation

- The 100-capacity clamp never fires inside the CRIT window: the actual
  h0 sheds at d10-14 peak at 78-89, so `occupancy = raw_occupancy` there
  and the metric is undistorted. (The clamp does distort later cells
  d15+ -- outside the metric.)
- Ground-truth blind spot: the implied arrivals (delta + feed + sells -
  buys) miss the EOD-discarded overflow (discarded units never enter the
  shed), biasing the measured execution ratio low during bursts. The
  melon burst at h0(12)-h0(13) is affected.
- The first-melon-burst execution is unobservable at build time (no
  melon history before day 11) -- any forecast of it is a fallback; the
  R3 `uncertainty_band`/`threshold_ambiguous` machinery exists precisely
  for this and flags the boundary days.

## 8. Hypotheses and experiments

All A/B re-runs are in-code monkeypatches of the advisory projection
(exp3.py); the actual game stream is byte-identical to the baseline.

| variant | change | overall MAE | vs X0 |
|---|---|---|---|
| X0   | baseline (patch off)                     | 7.42 | -- |
| X1   | melon first-burst fallback 0.85          | 7.05 | -0.37 |
| X1B  | melon fallback 0.5                       | 7.77 | +0.35 |
| X2   | fert collection from the live day-1      | 7.42 | 0 |
| X3   | X1 + X2                                  | 7.42 | +0.37 (vs X1) |
| X4   | X1 + X2 + animal-buys in the ledger      | 6.73 | -0.69 (vs X3) |
| X6   | melon 0.5 + fert-buy OFF                 | 13.03 | +5.61 |
| X1X4 | X1 + X4 (no X2)                          | 6.24 | -1.18 |

Interpretation:

- X1 (-0.37): the 0.85 fallback is right for the near-boundary seeds
  (seed 1: sellable 80 -> 74, no dump) but insufficient for the big-spill
  seeds (+10-24 margins still cross the line). 0.5 (X1B) overshoots the
  real first burst (real executes 30-40, not 20) and costs more at the
  +1 cells than it saves at +2/+3.
- X2 (0): the fert sell absorbs the extra collected fert (the reserve
  sell), so the occupancy is neutral. Worse, in X3 it pushes the X1
  boundary seeds back over the 80 line and reverses the X1 gain -- the
  "live" fert is a bias in the wrong direction (the projection's fert
  already overshoots via the buy).
- X6 (13.03): the fert-buy is needed; removing it lowers the projected
  fert 4-7 units below the real and hurts the +1/+2 cells. The
  over-prediction is a quantity (+2-4 at h0(12), from the missing cash
  guard), not a presence.
- X4/X1X4 (-0.69/-1.18): the animal-buys deposit matches the real shed
  behavior (buys land in the shed, placements lag) and removes the
  -1-3/day drift.

The naive offline re-sims (experiments.py/experiments2.py) were
confounded (herd/berry proxies, replayed recorded sells instead of
recomputed ones) and were superseded by exp3.py.

## 9. Confirmed root causes

1. Force-dump boundary misfire (dominant, the +2/+3 cells): the
   projection's h0(12) sellable overshoots the real by mean +10.1 (max
   +24); the +8.9 melon burst (unmeasured first burst executed 100% vs
   real 30-40 with spill) plus +2.0 fert (un-guarded buy) plus wheat/
   berry +-3 push the sellable across SHED_DUMP_AT=80; the force-dump
   sells the whole sellable at the next day and collapses the projected
   h0(13) to ~43 vs the real 67 (the -16 to -24 errors at d10+3/d11+3,
   and the aftermath at d11+4). Evidence: decompose.py per-seed margins
   (d11 build: 20/20 seeds over the real, mean +10.1); seed-1 flow dump
   above; 16/20 MELON first-divergence.
2. Frozen animal ledger (-1-3/day drift at the +4/+5 cells of d12-24):
   the env BUY_ANIMAL lands the bought animals in the shed the same step
   while placements lag; the projection's herd is frozen. SHEEP diverges
   in 20/20 games. Fixed by the X4 patch (measured -0.69).
3. One-day registry lag (record() after build): the projected fert/wheat
   extrapolations use stale series. Occupancy-neutral by itself (the
   reserve sell absorbs the collection), but it mis-states the fert
   level at the boundary day (the X2's "fix" makes it worse).
4. Fert buy without the cash guard: `_fert_buy_qty` has no
   `_reserve_qty` analogue; the real buys are day-dynamic cash-limited
   (h0 cash mean 83 at d11 vs 437 at d12; intra-day sales fund the
   buys), the projection buys the full cap.

## 10. Stage 3 impact

No production code changed; the experiments are instrumentation-only in
the advisory layer (COORD_SELL=False), so the actual game stream and the
Stage 3 seams/parity are untouched. The proposed fix bundle (Section 11)
touches only the projection's self-prediction inputs (execution fallback,
animal-buys ledger, fert-buy guard): none of the Stage 3 contracts is
affected -- V=max(S,T,0), d*=max(27, available_day), g=V-S, arrivals>29->0,
g-ranking exit, shadow=highest-g exited, raw_occupancy/peak_occupancy
feeds, Q6 h0_shed_totals/projected_discards. The clamp semantics are
unchanged (and the clamp never fires in the metric window). The Final
Gate stays B OPEN pending this report.

## 11. Proposed fix (report-only; requires authorization)

1. `Registry.execution_ratio`: for an item with no measured arrivals, fall
   back to the measured farm-wide execution (or the calibrated 0.85 for
   the first melon burst) instead of 100%. Measured: -0.37 (0.85) alone,
   -1.18 combined with (2). Note: the per-seed first burst is genuinely
   unobservable (20-40 units); the fixed ratio is a point estimate -- the
   R3 band already flags the boundary as ambiguous.
2. Deposit the bought animals into the projected ledger at EOD (the env
   BUY_ANIMAL lands them in the shed same step; placements lag).
   Measured: -0.69.
3. Cap `_fert_buy_qty` by a cash proxy. The real guard is day-dynamic
   (funded by intra-day sales) and cannot be calibrated from the h0
   snapshot (h0 cash mean 83 at d11 vs 437 at d12); a conservative cap
   (e.g. min(q, money_delta_proxy // price)) removes the +2-4 overshoot
   at the boundary day. Do NOT adopt the X2 "live fert" variant (it is
   occupancy-neutral at best, boundary-negative in combination).
4. Expected effect: the measured bundle (1)+(2) reaches 6.24; (3) removes
   the remaining +2-4 in the near-boundary seeds. The projected final
   value sits at ~6.0-6.2 -- i.e. the criterion boundary. The residual
   beyond that is the dump-threshold sensitivity: the 80-line flips
   within a +-2-6 unit forecast noise band on a 77-79 real sellable, and
   the R3 machinery flags exactly those days (`threshold_ambiguous`).
   Whether the criterion can be met deterministically depends on
   accepting the boundary-sensitivity residual.

## 12. Evidence, recommendation, and artifacts

Artifacts (temp probe, `C:\Users\muham\AppData\Local\Temp\opencode\b4_probe\`):
capture.pkl (20 games, full registry + projections), analyze.py (per-cell
tables, divergence walk, deposit/sell/discard sections), decompose.py
(force-dump boundary margins, per-item), dump_flows.py (seed 1-3 flows),
debug_buys.py (real buy orders), exp3.py (A/B harness), result_X0/X1/X1B/
X2/X3/X4/X6/X1X4.txt. Source references: projection.py (execution_ratio
call site 479, `_policy_sales` 313-378, force flag 614-617, `_fert_buy_qty`
272-281, `_projected_fert` 229-249, build loop 379-646), state.py
(record/current_arrivals, implied arrivals), economy.py (sell gates
561-640, SELL_HOLD_DAY 221, MILK constants 222-225), main.py (h0 hook),
env kaggriculture.py (SELL 640-660, BUY 652-657, EOD drop 830-844).

Recommendation: the B4 gap is fully explained by the four divergences
above; the two measured fixes (melon fallback + animal-buys) recover
1.18 of the 1.42 gap, and the remaining 0.24 is boundary sensitivity,
not model error. I recommend either (a) authorize the fix bundle (1)+(2)
and optionally (3) and re-run the gate, or (b) accept the documented
residual and close the gate with the criterion interpreted at the
boundary. No decision is taken here; awaiting authorization.

-- End of report --