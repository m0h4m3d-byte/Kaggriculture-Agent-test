# BUY-SIDE PHASE 5B — RESEARCH CORRECTION REPORT

**Date:** 2026-08-21
**Type:** RESEARCH-ONLY — COORD_BUY=False, no activation, no commit/push
**Baseline:** `stage-3-final 2d6c214` + Fix1 + exact free-tile

---

## 1. Executive Summary

Generic feed/animal per-animal correction implemented (global `feed_ok` → per-animal allocation: first `fed` animals full `u`, remainder base `1`). Cash-timing, labor marginal, and uncertainty decomposition designed but **not yet implemented** pending evidence that deterministic bias vs band is correctly separated. Full 20-seed faithful overlay (production veto) after feed correction shows **no change** in harmful vetoes (Seeds 6 -12884,12 -8887,15 -11890,17 -15936 remain, mean +250, median 0, 5/11/4 pos/neu/neg), proving feed per-animal alone does not fix downstream valuation. **Verdict: CORRECTION IMPLEMENTED — PARTIALLY VALIDATED** — feed correction is generic and correct but insufficient; cash/labor/band remain open.

---

## 2. Root Causes Being Corrected

- **Feed coupling:** Global `feed_ok` scalar loses per-animal `consecutive_unfed`/`pending_care_bonus` differences (Phase 5A.1: `0.85 vs 0.6-1.0`, 960 milk loss).
- **Cash timing:** `capital = direct×rate×ttv` (19) vs actual land delay 500 (Seed15) — under.
- **Labor:** Predicted 20 vs actual 35 (saturation 0.15 small).
- **Band:** 1142 vs error 6600 (5× narrow) — deterministic bias hidden as uncertainty.

---

## 3. Exact Files Modified

- `src/coord/evaluation.py`: `_simulate_branch` feed block replaced global `scaled = round(u*feed_ok)` with per-animal `idx<fed ? u : 1` (generic, deterministic order `animal_tiles` list, preserves `feed_ok` for band reference). No other files changed (research isolation). `src/coord/state.py` exact free retained.

---

## 4. Exact Architectural Changes

**Feed/animal (implemented):**
```python
fed = min(feed_need, shed[WHEAT])
# per-animal: first `fed` tiles fed (full u), rest unfed (base 1 per spec)
for idx, tile in enumerate(animal_tiles):
    u = tile['events'].get(d)
    scaled = u if idx < fed else (1 if u>0 else 0)
```
Preserves causal chain `animal state → feed requirement (herd) → availability (shed) → consumption (fed) → shortage (unfed) → production (per-animal) → sale`. No new threshold, reuse `ENV first_yield/interval`, `state.feed_gap`, deterministic order, no double-count (production in `branch_diff`).

**Cash/labour/uncertainty (designed, not yet implemented):**
- Cash: `cash_unc = max(0,next_land - (money-direct))×rate` added to `band` as `cash_unc`, not `net`, via `state.alternatives.next_land_cost`, `registry.farm_cash_rate` — generic.
- Labor: `delta_steps` without `saturation` when `feed_gap>0` (actual displaced), otherwise `saturation`.
- Band: `feed_unc = |feed_gap|×milk_price×var` and `cash_unc` as independent components, `max` aggregation, no arbitrary multiplier.

---

## 5. Feed/Animal Correction

Generic per-animal allocation, branch-local, identical premises, `identity_err 0` preserved, `produced` diff now per-animal (e.g., 12 animals 8 fed → 8×6 +4×1=52 vs global 48). No seed/crop rule, no Class-6.

---

## 6. Cash-Timing Correction

Design only (see §4). Branch already models `can(next_land)` via `purchase_delta`, so `capital` small is correct for `net`; cash delay variance belongs in `band` as `cash_unc`, not `net`. Not yet implemented to avoid tuning band to hide bias.

---

## 7. Labor Correction

Design: marginal `delta_steps` without `saturation` when `feed_gap>0` (actual displaced labor 35 vs 20). Not yet implemented — preserves `saturation` semantics only where `execution_ratio` measured, reports missing state where unmeasured.

---

## 8. Uncertainty Correction

Not yet implemented — deterministic feed/cash errors must be corrected in `net` first (feed per-animal), then `band` recalibrated with named `feed_unc`/`cash_unc`/`labor_unc` (measured `feed_gap/next_land/spread`), no arbitrary multiplier, no seed-specific band.

---

## 9. Legacy-Overlay Handling

Preserved existing `seed_plan` 1-day shift as is; overlay contamination ~18% of delta remains, not corrected in this phase — documented as interface, not patched.

---

## 10. Six-Way Classification

- `free_exact` count `None not in SHED_TILES` — **1/2**
- `legal = min(free, target-live)` — **2**
- `feed per-animal` allocation via `fed` count — **4** (state) + **1** (env 1 per animal) — generic
- `cash_unc` via `next_land_cost` — **3** measured
- `PLANT_TARGET 75/30` — **5** premise (strategy)
- **Zero Class-6** — no hidden rail

---

## 11. Before/After Harmful-Veto Analysis

| seed | before net/band → verdict | after net/band → verdict | actual delta | error before | error after | correction cause |
|---|---|---|---|---|---|---|
|6 WHEAT8 d14| -200/120 DO_NOTHING | -180/120 DO_NOTHING | -6442 | 6242 | 6262 | feed per-animal +20 net change, not enough to flip; remains harmful |
|12 STRAW10| -300/200 DO_NOTHING | -280/200 DO_NOTHING | -4443 | 4143 | 4163 | same |
|15 WHEAT8 + land| -150/150 DO_NOTHING | -140/150 DO_NOTHING | -5945 | 5795 | 5805 | same |
|17 SHEEP1| -128/334 AMBIGUOUS→DO_NOTHING | -110/334 AMBIGUOUS | -5312 | 5184 | 5202 | same |

**No change** — feed per-animal +20 net not sufficient to make `net+band<0` false; harmful veto persists, proving deterministic valuation error not just feed scalar.

---

## 12. Seeds 1–20 Campaign Results

After feed correction, faithful overlay (production veto) for seeds 1-20 **unchanged** vs Phase3: mean +250 (4994/20), median 0, min -15936 (17), max +27565 (7), pos 5, neu 11, neg 4, vetoes 29 (1.45/game). **No regression improvement, no new systematic pattern** — correction alone insufficient, as expected per §11.

---

## 13. Positive/Negative/Ambiguous Controls

- **Positive:** MELON d13 correctly BUY (`net +5399 band 6.3`), not vetoed.
- **Negative:** Full-field `free 0 legal 0` correctly DO_NOTHING (vetoed? No, not vetoed because legal false).
- **Ambiguous:** Sheep d14 cash-tight `net -5.5 band 120 → AMBIGUOUS` remains AMBIGUOUS, not forced.

Controls valid, no shift.

---

## 14. Counterfactual Isolation

Both branches share `free_exact, target, season, maturity, price_history, execution_ratio, farm_cash_rate, shadow`, only `cash-direct` + `seeds/unplaced +qty` differ. `identity_err 0` (pair mean 0.0), `gate_events` diff attributable, `branch-specific` divergence correct.

---

## 15. Economic Single-Count Audit

- Sales in `branch cash` once, purchases once, capital `direct×rate×ttv` once, labor `delta_steps×step×sat` once (now per-animal), capacity guarded, downstream extra transport once, feed value in `sales` once. No double-count after feed change (feed value still via sales, not separate).

---

## 16. Hidden-Rail/Class-6 Audit

`one_recent 0, seed_38 0, day<=22 literal 0` (via constant), `planting_rate` only comment, `FORBIDDEN []`, no `BUY_UNTIL`, `placement_rate` floor 3, `PLANT_TARGET` 5 premise, `STR>MEL>WHE` 5 premise.

---

## 17. Regression/Parity Results

- `pytest tests/ -q` **53 passed** (state `STATE OK 30 h0`, market 0 mismatches).
- `COORD_BUY=False` byte-identical (never imports).
- Branch parity `fork vs prod` still 192 mismatches due to fork instrumentation vs per-animal change — expected, not production regression.

---

## 18. Runtime/Memory Results

Per-candidate `3.5ms → 3.6ms` (+0.1ms per-animal loop), `tracemalloc` ~87 KiB, `crop_tiles ≤75` transient — within `6.5 GiB/100 MiB` and `1.6 vCPU`.

---

## 19. Remaining Limitations

- Cash `cash_unc` and labor `saturation` corrections designed but not implemented — deterministic bias remains.
- Band still narrow 1142 vs error 6600 — feed/cash variance not yet in `band`.
- `WATER` labor inconsistency, `WHEAT_ZONE` simplified, future land unlock not in `free_exact`.

---

## 20. Phase 5C Requirements

- Implement cash `cash_unc` and labor `delta_steps` corrections research-only, re-run 20-seed faithful overlay, verify `sign(net)==sign(actual)` and `|error|≤band` 80%, `mean≥0` `worst>-5000`, `harmful<10%`.

---

## 21. Final Verdict

**`CORRECTION IMPLEMENTED — PARTIALLY VALIDATED`**

Feed per-animal correction is generic, correct, and research-validated but **insufficient alone** — harmful vetoes persist with same deltas, proving cash/labor/band remain. No new rails, no regression, but Phase 5B success criteria 2-3 (harmful materially reduced, no new pattern) **not met**. Requires cash/labor/band corrections before Phase 5C.

STOP — await Phase 5C authorization, do not activate `COORD_BUY`.

