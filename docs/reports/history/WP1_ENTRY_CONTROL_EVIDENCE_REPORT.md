# WP1 - Entry-Control Evidence Report (Stage 4, Phase 1)

- Date: 2026-08-19
- Baseline under measurement: `2d6c2143656be86e07200818e803c3b74f59615e` (tag `stage-3-final`, immovable)
- Status: MEASUREMENT COMPLETE - evidence gathered, suites green, no repo file modified, no commit made
- Companion evidence (raw, per-seed): `C:\Users\muham\AppData\Local\Temp\opencode\wp1\wp1_evidence_20260819_165411.json`

## 1. Objective

Measure, over the established 20-seed protocol and with measurement-only instrumentation,
the Stage 4 entry-control opportunity: future-arrival units whose binding-day occupancy
saturates the 100-unit shed, such that realized discards become unavoidable ("at-risk
arrivals"). The measurement answers three questions for the WP2 decision:

1. How often does the at-risk window occur (opportunity frequency)?
2. How large is it (magnitude and economic exposure)?
3. How accurately does the existing mechanism already see and resolve it (realization
   accuracy, false-positive/negative rates)?

No code in the repository was changed, no behavior was altered, no frozen contract was
touched, and no opponent-private information was used (Stage 4 architectural constraint).

## 2. Baseline revision under measurement

- Commit `2d6c2143656be86e07200818e803c3b74f59615e`, tag `stage-3-final` (annotated,
  pushed), remote `main` at `2d6c214`. Baseline is immutable; WP1 is observation-only.
- The working tree contained, before this measurement, exactly one untracked file
  (`STAGE_4_DEFINITION_AND_AUTHORIZATION_REPORT.md`, kept untracked by explicit user
  instruction). This report is added as the second untracked file. No tracked file was
  modified by the measurement; the harness lived entirely outside the repository
  (`C:\Users\muham\AppData\Local\Temp\opencode\wp1\`).
- No commit, no push, no tag operation was performed for WP1.

## 3. Experimental protocol

Identical to the established Stage 3 acceptance protocol (`tests/validate_projection.py`):

- 20 games, seeds 1..20, one fresh environment per game.
- Opponent: `"starter"` (the only scripted opponent class available locally; no opponent-
  private information is used at runtime or in measurement).
- Configuration: `{"episodeSteps": 720, "seed": seed}`; agent hooks `COORD_LAYER=True`,
  `COORD_SELL=False`.
- Identity check: seeds 1-2 replayed with `COORD_LAYER=False`; final scores and step
  counts byte-identical to the `True` runs (`identity_on_off: True`). `validate_projection`
  additionally verified identity on seeds 1-3.
- All evidence is read from the registry (`EconomicState`) after each game ends. Nothing
  is captured mid-step; no hook, patch, or configuration change is applied.

## 4. Instrumentation and observability

Post-game, read-only extraction from the registry:

- `h0_allocations` - final post-clearing allocation per build day (binding day, final
  peak occupancy, vacated-by-exit count, shadow price, notes, directives).
- `h0_valuations` - the build-day valuation pool (arrival units, `UnitValuation` fields:
  `k`, `available_day`, `sell_price`, `value`, `discard_risk`).
- `h0_projections` - projected raw peaks, recomputed with the validation formula
  (identical to `validate_projection`, MAE 5.46 class).
- `h0_shed_totals` - realized h0 occupancy series.
- `sell_orders_by_day` - force-dump signature (pre-gate sells: MILK 8, WOOL 6, EGG 16,
  STRAWBERRY 13).
- `price_at(item, day)` - realized market prices for the exposure basis.

## 5. Measurement definitions

- **Pressure build**: a build day whose projected raw peak (pre-clearing) exceeds the
  100-unit shed capacity at some future day b (the raw-peak day).
- **Cleared build**: the Stage 3 exit clearing reduced the final peak to <= 100
  (`vacated_by_exit > 0`, binding day kept, final peak <= 100).
- **Survived overflow**: final binding day b with final peak occupancy > 100.
  `overflow = final_peak - 100`; `residual = overflow - vacated_by_exit`.
- **Arrival wave at b**: valuation-pool units with `build_day < available_day <= b`
  (units that enter the shed inside the at-risk window). Note the ownership semantics:
  the pool excludes the owner's same-day sell intent (`_pool_chunks`), so the wave
  measures arrivals that the owner's own sells do not absorb.
- **At-risk units**: `min(residual, |arrivals|)` arrivals, chosen as the model itself
  selects marginal units (sorted by `(value, k)`); the units the model would treat as
  discard candidates under binding saturation.
- **Materialized**: the binding day's realized h0 total >= 95 (saturated) or a
  force-dump fired at b. Proxy only: the realized discard quantity itself is not
  observable (Q6 blind spot; see Section 6).
- **False positive**: an event whose binding day did not saturate (h0 < 95, no dump).
- **False negative (entry-control class)**: an h0 day at exactly 100 with no pressure or
  survived flag in the preceding 5-day window.
- **Exposure (V basis)**: sum of the at-risk units' `value` - the model's own marginal
  valuation of the units.
- **Exposure (price basis)**: sum of the realized market price at the binding day per
  at-risk unit - a naive upper bound that assumes the price is realizable for a unit the
  model prices at zero (it is not; see Section 12).

## 6. Observability classification

| Data | Source | Status |
|---|---|---|
| Pressure / cleared / survived events | `h0_allocations` (final, byte-faithful) | Fully observable |
| Arrival wave, at-risk selection, V, discard_risk | `h0_valuations` | Fully observable (with pool ownership semantics) |
| Raw projected peaks | `h0_projections` + validation formula | Observable (MAE 5.46 class; under-prediction possible, see Section 13) |
| Force-dump signature | `sell_orders_by_day` | Fully observable |
| Realized discard quantity | Env `_drop_inventories_to_shed` (kaggriculture.py ~830-844) silently drops per-inventory EOD overflow | **NOT observable (Q6)** - proxied by saturation |
| Saturation (h0 >= 95) / full (h0 = 100) | `h0_shed_totals` | Fully observable |

All "at-risk" quantities are therefore conservative, and all "materialized loss" figures
are proxies, in the direction that cannot overstate the opportunity.

## 7. Raw per-seed evidence (20 games, seeds 1..20)

| seed | score | pressure builds | cleared | sat days | full days | events | at-risk units | fn cand. |
|---|---|---|---|---|---|---|---|---|
| 1 | 62668 | 0 | 0 | - | - | 0 | 0 | 0 |
| 2 | 71914 | 0 | 0 | - | - | 0 | 0 | 0 |
| 3 | 78430 | 0 | 0 | - | - | 0 | 0 | 0 |
| 4 | 81539 | 0 | 0 | - | - | 0 | 0 | 0 |
| 5 | 57100 | 1 | 1 | - | - | 0 | 0 | 0 |
| 6 | 80705 | 6 | 5 | 20, 24 | - | **1** | **9** | 0 |
| 7 | 44955 | 0 | 0 | 24 | - | 0 | 0 | 0 |
| 8 | 64983 | 0 | 0 | - | - | 0 | 0 | 0 |
| 9 | 64920 | 2 | 2 | 20 | - | 0 | 0 | 0 |
| 10 | 70613 | 0 | 0 | 23 | - | 0 | 0 | 0 |
| 11 | 68313 | 0 | 0 | - | - | 0 | 0 | 0 |
| 12 | 76742 | 0 | 0 | - | - | 0 | 0 | 0 |
| 13 | 71156 | 0 | 0 | 20 | 20 | 0 | 0 | 1 |
| 14 | 91032 | 0 | 0 | - | - | 0 | 0 | 0 |
| 15 | 76664 | 2 | 2 | 23 | 23 | 0 | 0 | 0 |
| 16 | 53786 | 0 | 0 | - | - | 0 | 0 | 0 |
| 17 | 58883 | 0 | 0 | - | - | 0 | 0 | 0 |
| 18 | 71308 | 0 | 0 | - | - | 0 | 0 | 0 |
| 19 | 75904 | 0 | 0 | - | - | 0 | 0 | 0 |
| 20 | 78079 | 0 | 0 | - | - | 0 | 0 | 0 |

Score context: avg 69,985 (min 44,955 seed 7; max 91,032 seed 14). This seed set skews
lower than the 83-game benchmark pool average (~85k, env-default seeds); scores are
context only and not gated by WP1.

## 8. Aggregate statistics

| metric | value |
|---|---|
| games | 20 (seeds 1..20) |
| score avg | 69,985.0 |
| pressure builds (total / per game) | 11 / 0.55 (in 4 of 20 games) |
| cleared by exit | 10 / 11 (90.9%) |
| survived overflow days | 1 |
| events (at-risk windows) | 1 (5% of games) |
| at-risk units (total / per game) | 9 / 0.45 |
| force-dump days (any game) | 0 |
| saturation days (h0 >= 95) | 7 (in 6 of 20 games, 30%) |
| full days (h0 = 100) | 2 (seeds 13, 15) |
| fn candidates (full shed, no prior flag) | 1 |
| identity ON vs OFF | True (seeds 1-2 replay; plus validate_projection seeds 1-3) |
| at-risk qty dist | min 9 / max 9 / mean 9.0 |
| residual dist | min 9 / max 9 / mean 9.0 |
| exposure (V basis) | 0.0 |
| exposure (price basis, upper bound) | 1,902.0 |
| materialized share | 1.0 (1/1) |
| false-positive share | 0.0 (0/1) |
| at-risk by item | FERTILIZER 1, MELON 1, MILK 1, STRAWBERRY 1, WOOL 1 |
| at-risk by binding day | {24: 1} |
| at-risk by lead (binding - first arrival) | {3: 1} |

## 9. Opportunity frequency

- Entry-control events (survived at-risk windows): **1 in 20 games (5%)**.
- Shed pressure of any kind (raw peak > 100): 11 builds in 4 games (20% of games).
- Shed saturation (h0 >= 95): 7 days in 6 games (30% of games).

Interpretation: shed scarcity is common (30% of games reach a saturated shed), but the
specific entry-control phenomenon - an at-risk arrival wave surviving clearing - is rare
(5% of games). Under this distribution, a 30-game season expects ~1.5 events; the sample
size bounds this at wide confidence (1 event).

## 10. Overflow magnitude distribution

- Survived overflow: 9 units (single observation; residual 9, vacated 0).
- Raw pressure peaks (all 11 builds): min 101, median 107, max 115
  (101, 101, 101, 103, 104, 107, 109, 109, 113, 114, 115).
- Pressure binding days: d20 x6 (seeds 6, 9), d23 x2 (seed 15), d24 x3 (seeds 5, 6);
  the only survived binding day was d24.
- The survived event: build d20, binding d24, raw peak 109, final peak 109, overflow 9,
  vacated 0, residual 9, arrival wave 95 units (d21-d24), at-risk 9.
- All 11 pressure peaks lie within the projection's documented error class
  (MAE 5.46; worst cell day 11 +3 at 11.60): the largest raw over-projection (115)
  resolved to exactly 100 after one exit pass; the +9 residual at d24 is a 9-unit
  overflow on a projection of 109 - inside the class of errors the acceptance criteria
  already bound.

## 11. Realization accuracy

- The single event **materialized**: h0 at binding (d24) = 98 (saturated), then 64 after
  the binding-day sells. The d24 arrivals fit into the room the sells created; the actual
  discarded quantity is unobservable (Q6) and proxied as "saturated".
- False positives: **0**.
- The d24 window was foreseeable: builds d19 and d20 both flagged d24 (lead_builds = 2;
  first warning 5 days before binding, 1 day before the failing build). Build d19's
  prediction (raw 114) was fully cleared by exits (14 vacates). Build d20's could not
  clear because the valuation pool at d20 contained no in-shed unit to exit: the owner's
  own same-day sell intent exhausts the pool under the ownership semantics
  (`_pool_chunks` excludes the owner's predicted sells). The residual window is therefore
  an ownership-semantics boundary, not a mechanism failure: there was nothing the layer
  may exit without overriding the owner.
- Force-dump (the legacy's own overflow defense) never fired in any of the 20 games.

## 12. Economic significance

- Exposure on the model's own V basis: **$0.00**. All 9 at-risk units carry `value = 0.0`
  and `discard_risk = 1.0`: the two-point valuation already prices these marginal arrivals
  at the collapsed floor. Per the Stage 3 model, these units are worth nothing whether or
  not they are discarded.
- Naive price-basis upper bound: **$1,902** (9 units x realized d24 prices: FERTILIZER 77,
  MELON 234, MILK 312, STRAWBERRY 204, WOOL 248). This bound is not realizable: it prices
  units at realized market prices that only materialize on sold units, while the model's
  own marginal valuation for the same units is zero by price collapse.
- Relative size: $1,902 = 2.4% of the seed-6 game's score (80,705) and ~0.14% of the
  20-game revenue pool (1,399,694). A perfect admission-control policy could recover at
  most the V-basis value: **$0**.
- Conclusion: the opportunity is not material on any defensible basis.

## 13. False-negative analysis

- Entry-control-class false negatives: **0** (every saturated/full shed day was either
  flagged by a pressure build or caused by owner deposits, not by at-risk arrivals).
- Scarcity-radar false negatives: **1** (seed 13, day 20): h0 = 100 while the d19 build
  projected a raw peak of 92 - an ~8-unit under-prediction of the d19 EOD drop. This is
  the known projection-shortfall class (limitations #1/#2/#4: wheat-zone/melon/fertilizer
  execution under-prediction, bounded by the acceptance criterion MAE 5.46 and its
  worst-cell class), not a missed entry-control window: no pressure build and no at-risk
  arrivals were involved.
- Implication: entry-control advisories would not have changed seed 13; projection
  hardening (a WP outside the current authorization) is the only lever for that class.

## 14. Stage 3 parity / regression verification (run on the untouched baseline)

| suite | result |
|---|---|
| valuation logic | OK - 19 logical cases |
| allocation logic | OK - 13 logical cases |
| state (EconomicState) | OK - byte-faithful, sourced, deterministic, OFF-clean |
| projection (ledger identity, capacity clamp, force-dump gate, ON/OFF parity) | OK |
| strategy parity (monolith v11, days 0..29, land 0..4) | OK |
| navigation parity | OK |
| planner behavior (v11 rules) | OK |
| market parity vs Phase-3 sales oracle | OK (5/5 wins, 0 mismatches) |
| validate_projection --games 20 | identity seeds 1-3: OK; overall MAE 5.46 < 6.00: PASS (worst cell day 11 +3, MAE 11.60) |

All Stage 3 regression suites remain green; the measured ON/OFF identity holds; no
behavioral change was introduced by the measurement.

## 15. Limitations

1. Single-opponent protocol (starter only) per the Stage 4 constraint on opponent-private
   information; frequency estimates do not generalize to unseen opponents.
2. Sample size: 1 event in 20 games - frequency is a point estimate with wide confidence
   bounds; magnitude statistics are single-observation.
3. Q6 blind spot: realized discard quantities are unobservable (silent per-inventory EOD
   drops in the environment); materialization is proxied by saturation (h0 >= 95).
4. Projection under-prediction class can undercount pressure (raw peaks use the
   validation formula, MAE 5.46 class) - the seed 13 fn candidate is of this class.
5. At-risk attribution follows the model's own marginal-unit selection (highest-value
   arrivals); a different marginal definition would not change the V-basis exposure
   (all at-risk units are priced at zero).
6. The measurement harness lives outside the repository (temp dir) by authorization; the
   evidence JSON is the audit trail.
7. Scores on seeds 1..20 skew lower than the 83-game benchmark pool (different seeds);
   WP1 does not gate scores.

## 16. Recommendation for/against WP2

**AGAINST proceeding to WP2 (entry-control advisory prototype) as scoped.** Evidence:

- Frequency: 5% of games (1/20); per-game at-risk exposure 0.45 units.
- Magnitude: overflow 9 units; all pressure peaks within the projection's accepted error
  class (MAE 5.46).
- Economics: exposure $0 on the model's own V basis; <= $1,902 naive price-basis upper
  bound (~0.14% of sample revenue), not realizable in practice.
- Accuracy: 0 false positives; 0 entry-control false negatives; the one event materialized
  but was a foreseeable, ownership-boundary window that a WP2 advisory could not have
  altered without overriding the owner (the exits it would recommend are exactly the
  units the ownership model withholds); the legacy's force-dump never fired.
- The existing Stage 3 exit clearing already resolves 10/11 pressure events (90.9%),
  and the legacy's own gates keep raw overflow rare.

The entry-control opportunity is real but immaterial: its architectural cost (a new
admission authority seam, exposure of the frozen ownership model, amplification of the
projection's own error class) is not justified by a 5% frequency, sub-1% revenue
opportunity. If the shed-scarcity observation (30% of games reach h0 >= 95) is deemed
worth acting on, the correct lever is projection accuracy (the seed-13 shortfall class),
which is outside WP2's scope and would require a separate authorization.

---

*End of WP1 report. Evidence JSON: `C:\Users\muham\AppData\Local\Temp\opencode\wp1\wp1_evidence_20260819_165411.json`. No repository file was modified; no commit or push was made; awaiting the WP2 authorization decision.*