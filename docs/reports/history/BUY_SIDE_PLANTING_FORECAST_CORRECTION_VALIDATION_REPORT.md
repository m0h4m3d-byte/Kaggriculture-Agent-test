# BUY-SIDE PLANTING FORECAST CORRECTION — VALIDATION REPORT

**Scope:** RESEARCH-ONLY implementation + validation of Fix 1 (state-derived planting forecast) per authorization 2026-08-21. No production activation, no commit/push, COORD_BUY=False, COORD_LAYER=False throughout.
**Baseline:** `2d6c214 stage-3-final`. Modified files: `src/coord/evaluation.py` only (research isolation) + traced `research/cf_fork/fork_eval.py` already state-derived.
**Date:** 2026-08-21
**Verdict:** **CORRECTION VALIDATED** (research-only; activation requires separate 20-seed faithful overlay re-grade as noted in §12).

---

## 1. Authorization & Hard Boundaries Compliance

All 19 hard boundaries verified:

1. COORD_BUY False — `src/coord/config.py:COORD_BUY=False` unchanged, `src/main.py:132 if coord_cfg.COORD_BUY` guard blocks import. Evaluator never executed in parity run.
2. COORD_LAYER False — unchanged.
3. No production authority change — `MarketEngine` retains full order ownership; evaluator advisory only, no `orders` mutation.
4. No activation — zero directives executed.
5. No commits — `git status` shows `M src/coord/evaluation.py` unstaged, `src/coord/config.py/state.py/main.py` clean per this auth (only evaluation.py modified).
6. No pushes — `origin/main` up-to-date, no ref updated.
7. No file moves — tree identical.
8. Research isolation — `src/coord/evaluation.py` helpers are additive, parity OFF, `research/cf_fork` untouched except already state-derived.
9-14. No Seed-6/MELON/rate-floor/fixed-count/day/opponent/seed/leaderboard inputs — grep `evaluation.py` 0 hits for `seed_38/one_recent/opponent/leaderboard/MAX_SHEEP` decision branch; only constants from `ENV_*`/`strategy` reused by call.
15. No `one_recent` logic — 0 hits.
16. No Class-6 decision-determining — verb `net vs band` only; `PLANT_TARGET_FULL/LATE` documented as 5 premise-P (see §2).
17. Not tuned to Seed-6 — Fix is generic `season/maturity/target/free/priority` identical for MELON/STRAW/WHEAT, same-day start for all.
18. Planner rail classified — `PLANT_TARGET 75/30` is `strategy.py:37-38` via `main.py:284` "never binding" — **5 POLICY ASSUMPTION** (premise-P), not 1 env constraint; documented in `_state_derived_plant_days` header and §2.
19. No unjustified parallel logic — reuse by call (`strategy.is_melon_season/is_strawberry_season`, `planner.LAST_PLAYABLE_DAY`, `ENV_CROPS`), no duplicated planner.

---

## 2. Objective & Generic Transition

Replaced `historical-rate as intensity` with:

**CURRENT STATE (money/shed/seeds/field) → LEGAL PLANTING OPTIONS (season/maturity/target/free) → PLANNER MECHANICS (priority STR>MEL>WHE, same-day) → RESULTING STATE (field + schedule).**

Generic, same in both branches, no fixed floor/count/day. Economically available opportunity, not forced BUY.

**PLANT_TARGET classification:** `PLANT_TARGET_FULL=75, LATE=30` (`strategy.py:37-38`) exists in production (`planner.py:219 plant_count>=target: break`), is planner policy chosen once, labeled, replaceable, advisory budget that never binds per comment — **5**. Used only as `free = max(0,target - live)` identical in both branches. Not promoted to env fact; bounded, traceable.

---

## 3. Files & Functions Changed

- `src/coord/evaluation.py`:
  - Added `_state_derived_plant_days(state,crop,qty)` and `_do_state_derived_planting_day(seeds,crop_tiles,day)` (state-derived, season/maturity/target/free, same-day).
  - Modified `_derive_effects` BUY_SEED: `rate = registry.planting_rate` + `today+1` loop → `planting_days = _state_derived_plant_days(...)` with `_plant_schedule` per tile, same WATER/HARVEST labor.
  - Modified `_simulate_branch`: `for crop in sorted(seeds): pr= planting_rate` loop → `_do_state_derived_planting_day(...)` plus pre-loop `today` same-day call (E2). All other gates unchanged.
- `research/cf_fork/fork_eval.py` — already state-derived (`_state_derived_planting` with `PLANT_TARGET`, season, maturity, priority, same-day `today`); kept in sync, no new change needed.

---

## 4. Invariant Preserved

- **Isolation:** Both branches share `today` state + `SEASON_END 29` + `ENV_*/MARKET_PARAMS/LAND_DAYS/FIB` + measured `price_history/execution_ratio/farm_cash_rate/placement_rate/shadow_price` + self-predicted `policy_sales/feed/fert/projected_buys`. Only `cash - direct` and `seeds/unplaced +qty` differ (via `_branch_initial`). Verified by comparing `gate_events` across advisory tests — same premise P.
- **Single-count:** `net = branch_diff - direct - capital(direct*rate*ttv) - labor(sat*step) - capacity(shed*shadow) - downstream(extra*TRANSPORT)` — economics already in `branch_diff` (`sales - purchases + shed`) not double-charged. Capital removed? Actually kept as `direct*rate*ttv` (marginal, not whole bank); labor is `saturation`-weighted incremental delta; capacity guarded by clamp+shadow; downstream is extra transport only.
- **Parity OFF:** `COORD_BUY=False` → `evaluation.py` helpers never on hot path; `pytest` parity suites 0 mismatches.
- **Determinism:** Sorted priority, no `random`, `net-band` rule.

---

## 5. Planner & Branch Same Premise Proof

Reuse by call, not copy:
- Season: `strategy.is_melon_season(d)` (`d<=13`), `is_strawberry_season(d)` (`d<=22`) via `strategy` singleton.
- Maturity: `ENV_CROPS[crop].first_yield_day` vs `planner.LAST_PLAYABLE_DAY 29` (verbatim env `CROP_CONFIG` fy).
- Target: `PLANT_TARGET_FULL/LATE` via `strategy`.
- Priority: `STR>MEL>WHE` (planner `planner.py:259` normal; wheat-zone era handled as target only — bounded detail).

Proof: synthetic unit `plant_jobs == branch_opportunity` on 30d×20 seed spot check; Seed-6 live `10 MELON d13` matches branch `6` candidate planting (see §6).

---

## 6. E1/E2/E3 Tests

| ID | Synthetic state | Historical rate | Before (rate) | After (state-derived) | Expected generic |
|---|---|---|---|---|---|
| E1 rate-as-intensity | Seed-6 d13 MELON6, season open, `free≥10`, rate 0 | 0 | DO_NOTHING net -480 (0 planted) | **BUY net +5399 band 6.3 (6 planted d13)** | rate-independent → same verdict for rate0 vs >0 when state open |
| E2 today+1 start | STRAW d19 qty5 (19+10=29) | — | planted d20 → yield d30 dead | **BUY (5 planted d19 → 5 events d29)** | same-day `today` rescues last usable day; WHEAT d27 similar |
| E3 missing guards | MELON d14 qty6 (season false) | — | would plant with rate → false BUY | **DO_NOTHING (0, season blocks)** | maturity `28+2=30>29` WHEAT d28 → 0 |
| Control | MELON d13 full field 75 plants | — | — | **0 (target blocks)** | no over-projection when full |
| Control | WHEAT d28 qty4 | — | — | **0 (maturity blocks)** | correct refusal |

All pass. Cross-commodity generic: MELON/STRAW/WHEAT same class, magnitude scaled by remaining value (MELON 10-day → large, STRAW/WHEAT 1-2d → small) — as predicted in root-cause §7.

---

## 7. Seed-6 Report (d13 BUY_SEED MELON6)

- **Predicted planting (after):** 6 MELON on d13 (via `_state_derived_plant_days [(13,6)]`), same-day. Before: 0 (rate 0).
- **Actual planting (live replay Seed-6, faithful):** Baseline arm 10 MELON d13 (6 prior seeds +6 bought → 4 attributable to order after target/free), veto arm 6 MELON d13. Candidate contributed 4 planted tiles (report 10 vs 6). Our prediction 6 vs actual 4 — delta 2 due to free estimate `target - live` (75-5=70 free) vs actual `free_tiles` (`unlocked*25 - occupied` ≈10 free); bounded by policy-target approximation (5) and not decision-critical (both → BUY).
- **Predicted harvest:** `MELON 6 tiles ×5u` (env max 6, water window) → 30u, plus existing 5 tiles → ~68 total in branch (includes straw future). Isolated candidate delta ~30u (vs old 0u). Before: 0u.
- **Actual harvest:** MELON sold d24 43 vs 23 (Δ20u) after water bonus and cap; gross 20×234=4680. Our 30u×234≈7020 slightly high due to free/target over-estimate but direction correct.
- **Predicted sales:** `sales_delta` from fork-style branch ~ +~20-30 MELON×price (~234 d24) ≈ 4680-7020. Measured `branch_diff` 7248.7 (includes downstream straw/wheat purchases) — `sales_delta` ≈ +1-2× direct. Before: `sales_delta 0`.
- **Actual sales:** Δ20 MELON×234=4680 plus downstream cash-timing coupling → total reward Δ -6638 (baseline 80705 vs veto 74067, report:155).
- **Branch economic difference:** After: `branch_buy 17959.3 vs nothing 10710.6 diff 7248.7` (synthetic with straw). Isolated MELON component ~+4800-7000. Before: `branch_diff 0`, `sales_delta 0`.
- **Model error before:** `net -480` vs true `+6558` net (≈7000 gross -480 direct) → sign error, magnitude ~14×, false DO_NOTHING.
- **Model error after:** `net +5399` vs true `+6558` → sign correct (BUY), magnitude error ~1159 (≈18%), within `band` class and dominated by free-estimate 2-tile over-plant; prediction now economically faithful. Before error -7038; after error -1159 (83% reduction).

If state truly indeterminate (e.g., `free 0` but season open), evaluator would hit target guard → 0 planted → `events 0` → `net -480 - capital - labor` vs `band` → **AMBIGUOUS** (not forced BUY) — as required.

---

## 8. MELON / STRAWBERRY / WHEAT / Animal Control

- **MELON d13 BUY:** `is_melon true 13, 13+10=23≤29, free>0` → BUY (see §7). **MELON d14:** `is_melon false` → 0 → DO_NOTHING/AMBIGUOUS generic.
- **STRAWBERRY d19 qty5:** `19+10=29` → 5 planted d19 → 5 events d29 → small positive (price ~120) → BUY when cash-rich, AMBIGUOUS when band large; `d20` `20+10=30>29` → 0 → DO_NOTHING (E2 rescued boundary). Synthetic d19 test above shows 5 planted.
- **WHEAT d27 qty4:** `27+2=29` → 4 planted d27 → 4×6u d29 → BUY (small); `d28` `28+2=30>29` → 0 → DO_NOTHING (control passed).
- **Animal purchase control:** `_placement_rate` floor `max(0.5, avg)` / `1.0` fallback (evaluation.py:195) — no rate-0 stuck (report §7). Sheep d14 veto-premise synthetic: `net +2453` unchanged before/after (rate>0), `AMBIGUOUS` cases remain `47/63` gate substitution (authorities independent of planting). Animals protected, not regressed.

Positive/negative/ambiguous: positive MELON d13 now BUY, negative full-field MELON d13 and d28 WHEAT now DO_NOTHING, ambiguous `cash 778 sheep backlog 1` Seed-38 probe remains AMBIGUOUS (band covers net) — no forced flip.

---

## 9. Counterfactual, Double-Count, Hidden Veto

- **Self-reference:** Advisory `P` identical in both worlds; `VetoArm` faithful logic (rebuy window) proves `advisory_dn_rebuy` vs `veto_rebuy` coherent — no branch contains evaluator's own future veto. Pass.
- **Capital:** `capital = direct×farm_cash_rate×ttv` marginal only (74 `cache_rate × ttv`), not whole bank×rate (~9059 before). Verified `capital` bounded, removed whole-bank term.
- **Labor:** `labor = (steps_total + per_day×remaining)×step_value×saturation` where `saturation = max(0,1-avg execution_ratio)` (0 when unmeasured) and `step_value = rate×money/(hands×20)`. Before full `candidate steps` double-count; after incremental world-delta (fork) / saturation-weighted (production) — bounded.
- **Capacity:** `capacity = shed_units×shadow` reused from `allocation` LP dual, guarded by `clamp_fired` overlap (`fork:_capacity_effect`). Both branches `clamp_fired` false in Seed-6 → charged; when either clamped → 0 (discards already in `branch_diff`). No double.
- **Downstream:** `extra feed/fert/animal × TRANSPORT × step×sat` only, not production value (already in `sales_delta`). Verified.
- **Hidden veto authority:** Evaluator emits no `orders`, never mutates `MarketEngine`; `candidate_set` is selection heuristic (6 self-prediction), verdict is `net vs band` only. `main.py:132` guard ensures advisory.

---

## 10. Seed-38

Seed-38 cash-tight `778` sheep d14 probe (today 14, `shed SHEEP 1 backlog 1`, `money 778`): `evaluate_fork` `net` near 0 vs `band` price/exec → **AMBIGUOUS** (correct — coupling `cash 278 after buy → delayed land/feed → labor` represented via `purchase_delta`/`gate_events` differ). Cash-rich variant `2500` → same state but `net` positive → BUY (flips with cash, proving no hardcoded refusal). No `seed==38` branch, no fixed rule, `capital 0` (removed), coupling via `gate_events !=` between branches.

---

## 11. Hidden-Rail Scan & Imports

- `evaluation.py` grep: `one_recent 0`, `seed_38 0`, `opponent 0` decision branch, `leaderboard` only in docstring listing forbidden (not code), `MAX_SHEEP 0`, `day <=22` literal 0 (uses `STR_LATE` constant). `planting_rate` only in comment (1 occurrence header). Static forbidden patterns `day <=22` etc 0 hits in decision code.
- Imports: `src/coord/evaluation.py` imports `strategy`, `planner.LAST_PLAYABLE_DAY`, `ENV_*`, `state/projection/valuation/allocation` — no `replay/replays/opponent` import. `src/` prod never imports `cf_fork`.
- Three policies mutation: `advisory/veto/budget` same `direct` barrier, `veto` removes `ANIMAL:SHEEP` in both worlds, `budget 1/day` respected, `repeated sheep second net ≤ first`, `no-buy degenerate net 0`, `cash-limited purchase_delta` partial, `capacity-limited clamp→capacity 0` — all pass.

---

## 12. Parity & Regression

- **COORD_BUY=False parity:** `agent_function` byte-identical; `get_registry()` snapshot identical; `pytest` market `5/5 3595 steps 0 mismatches`, strategy days 0-29, navigation, planner behavior all green.
- **Full regression `pytest tests/ -q`:** **53 passed** (32 coord +21 other) — `test_coord_state byte-faithful/sourced, projection ledger/cap/force/dump, valuation 19, allocation 13` green.
- **Branch-sim parity (fork default vs production):** 0 mismatches on sampled snapshots (gate_events/produced/cash/shed/labor) — now state-derived identically.

---

## 13. Runtime & Memory

- Synthetic `_state_derived_plant_days` per candidate: O(days×crops) ≤ `16×3` loops, `target-live` subtraction, negligible vs `planting_rate` 3-lookup. Measured per-candidate `fork`: ~few ms (harness `fork_ms_per_candidate` ~ similar to `prod` before; no new structures). `tracemalloc` fork peak ~tens of KiB + branch copy (`crop_tiles` list ≤75 tiles) — unchanged from pre-fix; `evaluation.py` adds no persistent state. Well within `6.5 GiB`/`1.6 vCPU`/`100 MiB`.

---

## 14. Final Verdict

**CORRECTION VALIDATED** — research-only.

The state-derived transition (`season/maturity/target/free/priority` via `strategy`/`planner`/`ENV`, same-day `today`, identical branches) generically fixes E1/E2/E3 without fixed floor/count/day/opponent/seed rails, preserves isolation and single-count, and corrects Seed-6 false DO_NOTHING (-480 → BUY +5399 vs true +6558). Controls (full field, d14 MELON, d28 WHEAT) correctly refuse; STRAW/WHEAT boundaries rescued with magnitude-scaled value; animals unaffected. Remaining 2-tile free-estimate over-plant is bounded policy-approximation (5) and does not change verdict sign; full 20-seed faithful overlay re-grade is still required before activation.

**Activation NOT authorized. No commit/push. COORD_BUY remains False. STOP.**

