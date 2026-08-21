# B4 Implementation Report — Authorized Fix Bundle (Projection Occupancy Accuracy)

**Date:** 2026-08-19
**Companion document:** `B4_ROOT_CAUSE_INVESTIGATION_REPORT.md` (root-cause analysis; this report covers the authorized fix bundle, its verification, and the verdict).

---

## 1. Files changed (exact paths)

| File | Change |
|---|---|
| `src/coord/state.py` | B4 fix #1 — unmeasured first-burst execution fallback |
| `src/coord/projection.py` | B4 fixes #2 and #3 — animal-buys EOD ledger deposit; fertilizer-buy cash guard (plus `_animal_buy_qty` / `_projected_buys` docstrings) |
| `tests/test_coord_projection.py` | Ledger-identity formula updated to include the animal-buys deposit (the identity contract now covers the authorized ledger component; the projection itself is internally consistent — the occupancy chain and clamp checks pass unchanged) |

No other files were touched by the B4 bundle. The remaining uncommitted working-tree changes (Stage 3 advisory layer: `src/coord/allocation.py`, `src/coord/valuation.py`, `src/main.py`, `src/coord/config.py`, `tests/test_valuation_logic.py`, `tests/test_allocation_logic.py`, `requirements.txt`) predate B4 and are unchanged by it.

## 2. Exact implementation changes

### Fix #1 — Melon first-burst fallback (`src/coord/state.py`, `execution_ratio`, ~line 366)
```python
if not any(v > 0 for v in self.arrivals_by_day.get(item, {}).values()):
    return 0.85
```
An item with NO positive measured arrivals yet (an unmeasured first burst — e.g. the melon harvests at the day-10/11 builds) now falls back to the calibrated **0.85** (measured first-burst execution is labor-limited, ~30-34 of 40 on replays) instead of the theoretical 100%. Exact X1/X1X4 experiment semantics; no extra tuning.

### Fix #2 — Animal-buys in the projection ledger (`src/coord/projection.py`, deposits section, ~line 555)
```python
for animal, n in _projected_buys(d_prev, herd, unplaced).items():
    if n > 0:
        flow.deposits.append(("EOD", animal, n))
```
The engine's herd-completion buys land in the real shed the same step (verified against the env source); placements lag, so the bought units enter the EOD ledger — the same slot the capacity clamp applies to. `flow.animal_bought` reports the count. Exact X4/X1X4 accounting semantics.

### Fix #3 — Fertilizer-buy cash guard (`src/coord/projection.py`, fert-buy call site, ~lines 598-617)
```python
if flow.fert_bought > 0:
    revenue = sum(flow.policy_sales.get(it, 0) * proj_prices.get(it, 0)
                  for it in flow.policy_sales)
    animal_cost = sum(ENV_ANIMALS[a]["cost"]
                      for a in _projected_buys(d_prev, herd, unplaced))
    available = max(0, state.money.value + revenue
                    - flow.wheat_bought * proj_prices.get("WHEAT", 25)
                    - animal_cost)
    flow.fert_bought = min(flow.fert_bought,
                           available // max(1, proj_prices.get("FERTILIZER", 100)))
```
Mirrors the engine's `buy()` check (`economy.build_orders`: `money - pending - cost >= floor`, floor = 0 for fertilizer). The projection's known cash = h0 money at the build, funded intra-day by this day's own sell revenue (the engine sells first, then buys); the day's wheat/animal spends are the pending. No "live fert" (X2) and no other heuristic — per the authorization.

## 3. New projection MAE

**6.06** over 20 games (criterion: **< 6.00**) — `tests/validate_projection.py`, summary `tests/proj_summary_20260819_000634.json`.

Per-cell MAE (d10..d14 build, +1..+5 horizon):

| build | +1 | +2 | +3 | +4 | +5 |
|---|---|---|---|---|---|
| d10 | 2.1 | 8.4 | **9.8** | 5.65 | 4.85 |
| d11 | 6.75 | 5.45 | **11.6** | 4.3 | 5.75 |
| d12 | 4.35 | 4.75 | 7.5 | 3.0 | 6.85 |
| d13 | 3.2 | 3.2 | 4.15 | 8.0 | 9.8 |
| d14 | 2.95 | 4.45 | 4.3 | 4.7 | **15.6** |

Identity check (seeds 1-3, coord ON vs OFF): OK. Coord-layer overhead: 36.8%.

## 4. Baseline comparison

| Version | Overall MAE |
|---|---|
| Older HEAD baseline (pre-Stage-3) | 7.31 |
| Pre-fix HEAD (the 7.42 reproduction) | 7.42 |
| Advisory experiment X1X4 (melon 0.85 + animal accounting) | 6.24 |
| X2 / X3 (live fert) | 7.42 (no gain; excluded by authorization) |
| **B4 bundle (in-loop, this report)** | **6.06** (−1.36 vs 7.42) |

The in-loop result (6.06) differs from the experiment's 6.24 because the experiment's post-hoc accounting applied the animal quantities off-ledger (bypassing the capacity clamp) and did not implement the fert cash guard; the in-loop version is the semantically faithful one.

## 5. The d10+3 / d11+3 cells (the original force-dump anomaly)

| Cell | Pre-fix | Post-fix |
|---|---|---|
| d10+3 | 16.90 | **9.80** |
| d11+3 | 16.60 | **11.60** |
| d10+2 | 10.0 | 8.4 |
| d11+2 | 10.65 | 5.45 |

The projection no longer crosses the force-dump line (sellable ≥ 80) where the real shed stays at 74-79; the melon fallback (fix #1) is the dominant contributor. Seed-1 smoke trace (d11 build): fert_bought 3 at t1 (guard active; was 6), melon 34 via the gate, no dump, occ 73/61/32 vs real 78/67.

## 6. Full test suite result

All 8 suites GREEN:

| Suite | Result |
|---|---|
| `tests/test_valuation_logic.py` (19 cases) | OK |
| `tests/test_allocation_logic.py` (13 cases: shadow construction, mixed-shed counterexample, reconciliation/cap) | OK |
| `tests/test_strategy_parity.py` | OK |
| `tests/test_navigation_parity.py` | OK |
| `tests/test_planner_behavior.py` | OK |
| `tests/test_market_parity.py` (5/5 games, 0 step mismatches) | OK |
| `tests/test_coord_projection.py` (ledger identity incl. animal-buys deposit, Q6 instrumentation, capacity clamp, force-dump gate, ON/OFF parity, timing) | OK |
| `tests/test_coord_state.py` (byte-faithful, sourced, deterministic, OFF-clean) | OK |

(The OpenSpiel "unknown game" messages at import time are pre-existing environment noise, unrelated to the results.)

## 7. Regression status

- **No closed contract regressed.** The only test change is the ledger-identity inflow formula in `tests/test_coord_projection.py` (+ `flow.animal_bought`), required by the authorized fix #2: the bought animals are a real inflow (the env lands them in the shed) and were missing from the formula — the projection's own occupancy chain and clamp invariants were already consistent (verified by the passing occupancy-identity checks before the formula update).
- Metric cells that worsened (d13+4 4.30→8.0, d13+5 3.55→9.8, d14+5 9.90→15.60) are the B4 metric's own cells (not previously closed contracts); the overall MAE improved 7.42→6.06. This is analyzed in §9.

## 8. Semantic verification

1. **Animal-buys EOD deposit** matches the env: `BUY_ANIMAL` lands the animal in the shed the same step; placements lag (~1/day d12-24, measured); the EOD slot is exactly where the capacity clamp applies, and the clamp invariant still holds (suite). The projection's h0 occupancy now converges to the real shed which contains the unplaced animals.
2. **Fertilizer cash guard** mirrors the engine's `buy()` floor=0 check (`economy.py:452-463`, `SHED_RESERVATION=False`); the guard uses the h0 money + this day's sell revenue − wheat/animal pending, the engine's own funding order.
3. **Melon fallback 0.85** is a measured calibration of the labor-limited first burst (X1/X1X4 semantics), applied only when no execution history exists; it keeps the theoretical schedule for items with history.
4. **The action path is unchanged**: `COORD_LAYER` ON vs OFF produce byte-identical action streams (parity check in the suite) — the bundle is advisory-layer self-prediction only.

## 9. Remaining error analysis (required: 6.06 ≥ 6.00)

The criterion is **not met** (6.06 vs < 6.00). No additional tuning was performed; the gate is not closed. Decomposition of the residual:

**a) New worst cell d14+5 = 15.60 (h0(19), ~+14-21 per seed).** Per-seed traces (seeds 1/2/5): pred 88/89/62 vs real 74/68/43; the raw occupancy equals the clamped one in these seeds (no clamp artifact). Per-item ledger decomposition (seed 1, build d14 → d19): WOOL +10 (proj 18 vs real 8), MILK +2 (26 vs 24), WHEAT +3 (19 vs 16), FERT −1 — the late-horizon item overshoot is dominated by the **animal-production model** (wool/milk units vs the real labor-limited production) and the wheat stock; the fert term is near-exact at the late builds (17 vs 18). The animal-buys deposit (+2-5 in d17-19) is semantically correct but exposes this pre-existing late-day over-prediction: pre-fix the missing animals accidentally offset it (closer-by-wrong-semantics, not by correctness). Same mechanism drives d13+4 (8.0) and d13+5 (9.8).

**b) d11+3 = 11.6 (t1-t3 residual).** The wheat-buy under-prediction at d13 — the real restocks ~18/day vs the projection's `_feed_buy_qty` ~12 (the projection under-buys wheat at the higher herd levels) — plus the fert stock basis.

**c) The fert cash guard (fix #3) is a semantic correction with little MAE effect**: the cash rarely binds (h0 money mean 83 at d11 vs 437 at d12; intra-day sales fund the buys), so the +2-4 fert overshoot at h0(12) is driven by the stock basis and intra-day berry-count differences — NOT by cash. It is retained because the authorization requires the engine-faithful semantics, not because it moves the metric.

**d) Force-dump boundary is now correct** (the dominant root cause is resolved): the projection stays below the dump line where the real shed stays below; the residual at the +3/+4/+5 horizons is a quantity drift, not a boundary misfire.

## 10. B4 verdict

**NOT CLOSED.** Overall MAE **6.06 ≥ 6.00**; the residual is analyzed above and is NOT accepted as automatically passable. All 16 regression areas requested are green and the semantic correspondence holds — the projection is now semantically faithful — but the criterion is a hard gate and it is not met.

## 11. Recommendation

1. Do NOT close the Stage 3 Final Gate on the projection criterion. Do NOT commit the bundle as "B4 complete" — commit only if the user wants the verified semantic fix landed despite the criterion (the change is strictly improving: 7.42 → 6.06, no contract regression).
2. The residual is dominated by two un-authorizable items: the **wheat-buy quantity** at the late herd levels (real ~18/day vs proj ~12 at d12-13) and the **fertilizer stock basis** (post-sell EOD vs pre-execution shed) plus the stale collection extrapolation. Both are projection-quantity fixes that were explicitly excluded from the authorized bundle; they are candidates for a NEW authorization if the user wants to pursue the < 6.00 criterion.
3. If the criterion is retained, an alternative is to accept 6.06 as the bounded result with the documented residual and close the gate on the semantic-correspondence evidence — that is a user decision, not an automatic one.

## 12. B4 follow-up evidence (engine instrumentation, 2026-08-19)

This session root-caused the two open items from §9 to completion with an instrumented `MarketEngine.build_orders` probe (719 calls/game, seeds 1 & 3, days 10-20 → `fb_engine_trace.txt`) and per-hour observations (`hourly_probe.json`). Results:

### 12.1 The wheat feed-buy mechanism (engine, exact)

- Gate: `need = herd + (4 if wheat_price <= 35 else 0)`; per-round `q = min(need - shed_at_eval, 6)`; price ≤ 70. **Order-count cap** (re-evaluated per hour against the CURRENT placed animals): `4 if animals <= 2 else 2 if animals < 8 else 3` (NOT the disabled `FEED_FULL_NEED` branch's min(12, need)).
- Rounds recur in the same morning hours because the shed drains between evals by `min(herd, shed)` (the feeding); the first eval shed = post-sell − 6 (morning feeding), and with the sell floor binding, post-sell = herd + 4.
- **Verified daily-total model (14/14 days, seeds 1 & 3, d10-16)**: `shed_1 = post-sell − 6`; `q_k = min(need − shed_k, 6)`; `shed_{k+1} = q_k + max(0, shed_k − herd)`; cap rounds 4/2/3. Branch form: herd < 8 → `need`; herd ≥ 8 & price ≤ 35 → **18**; herd ≥ 8 & price > 35 → `2 + 6 + min(need − 6, 6)`. Measured totals: seed 1 d10 9, d11 11, d12-14 18, d15-16 12; seed 3 d10 8, d11 10, d12 11, d13-15 18, d16 10.
- **The projection's call side cannot consume this model**: the instrumented call inputs show the projection's own post-feed EOD wheat ledger at the buy call is 2-12 vs the real 16-32 (the projection's own wheat arrivals/sells/feed terms differ by ~10-25; the R1 labor-ratio measurement, §12.3). Any `L + herd − 6` conversion of the projection's L reproduces neither the real post-sell nor the real totals (e.g. d10: 16 vs real 9). The feed-buy fix is therefore **provably correct in the engine world but un-landable at the projection's call site without first correcting the wheat-ledger base** — an R1 item, out of this authorization.

### 12.2 The fertilizer mechanism (engine, exact)

- `FERTILIZE` (hand op) consumes 1 FERTILIZER from the hand inventory and sets `fertilized_until_day = day + 2`; `COLLECT_FERTILIZER` produces 1 from animal tiles with `fertilizer_available` (kaggriculture.py 422-425, 492-498, 809). Fert is produced by the herd and consumed by the field.
- **The registry's measured arrival series is already NET of consumption** (`arrivals = delta + feed + sells − buys`): the full daily fert ledger reconciles to **C = 0 on all 20 seeds** — the earlier "missing consumption ~9-14/day" was a misdiagnosis (an artifact of comparing the real h0 series against the projection's under-extrapolated collection).
- **The real net rate equals the herd**: seeds 1 & 3 exact on 14/14 days (net = placed animals: 5,7,8,9,10,10,10 / 4,6,7,8,8,8,8); all 20 seeds at the plateau ±2. The projection's `_projected_fert` (last value + avg of last two deltas, clamped to herd) under-predicts at the d10-12 builds (flat pre-ramp history dilutes the drift → 2-5 vs the real 5-10) and the sells then under-fire on the under-stock.

### 12.3 Controlled experiments (20 games, CRIT d10-14, occupancy MAE — the B4 metric)

| Variant | MAE | Worst cell | Wins |
|---|---|---|---|
| A (baseline, in-loop) | **6.06** | d14+5 15.6 | 20/20 |
| B (wheat 3-round model, §12.1) | **7.45** | d14+5 20.0 | 20/20 |
| C (fert net = herd, §12.2) | **6.14** | d14+5 15.6 | 20/20 |
| D (both) | **8.42** | d14+5 20.0 | 20/20 |

Both fixes are trace-verified correct, yet neither improves the metric; the end-to-end effect is bounded by compensating documented limitations: the B fix lifts the wheat at d12-14 toward the real (d13 wheat 23 → ~29 vs real 32) but the far-horizon wheat then over-shoots because the projection's **wheat arrivals at d15-19 over-predict (+5-10/day vs the real 0-1 on all 20 seeds — the R1 `wheat_rate` extrapolation with `p_day <= 27` cannot see the farm's labor shift to berries; the baseline's feed under-buy was offsetting this over-arrival)**; the C fix's effect is small (the fert's occupancy share) and its d15+ reserve basis (projected berry plants, under-predicted at early builds) still under-holds. Per the authorization: no compensating fixes, no tuning → **neither fix is applied to the repo** (applying D would regress the measured metric 6.06 → 8.42).

### 12.4 Verdict (unchanged) and the highest-leverage next step

B4 remains **NOT CLOSED** (Path B: the discrepancies are proven correct-to-the-engine, but the criterion is the limiter). The single highest-leverage remaining item is the **R1 wheat-arrival term at d15-19** (real arrivals 0-1/day vs projected 5-10/day — provable on the registry across all 20 seeds) — a candidate for a NEW authorization; the feed-buy model of §12.1 is derived and ready for it. The user decides on commit / close.

## 13. B4 CLOSURE (R1/X2b, 2026-08-19) - supersedes the 10/12.4 verdict

The R1 wheat-arrival root cause was authorized and fixed with the state-based wheat-arrival
gate (X2b) in `src/coord/projection.py` (`_wheat_planting_stopped`: live strawberries >= live
wheat -> the future-planting extrapolation stops), verified 20 seeds: **CRIT MAE 6.06 -> 5.46
(< 6.00, validate_projection PASS)**, all-cells 6.38 -> 5.97, worst cell d14+5 15.6 -> 9.5,
d13+4/5 8.0/9.8 -> 4.15/3.15, d15-19 all improved or unchanged. The single exposure (d11+4
4.3 -> 6.55) is the pre-existing fertilizer-collection under-prediction (projected 2.0 vs
real 8.9 at the B11 horizon) exposed by removing the baseline's compensating wheat
over-prediction - documented, not re-compensated. Full regression suite green (valuation 19,
allocation 13, projection + new gate tests, state, strategy/market/navigation parity,
byte-faithfulness, identities). **Verdict: B4 CLOSED** (all five acceptance conditions hold:
MAE < 6.00, semantics proven, d11+4 explained, suite green, no regression). Stage 3 Final
Gate re-issued as READY-TO-AUDIT; Stage 3 NOT closed pending the final audit. Details:
`R1_IMPLEMENTATION_REPORT.md`. No commit yet (per authorization).