# BUY_SIDE_MARGINAL_MEASUREMENT_REGISTRY_INVENTORY

**Phase:** Research-Only Measurement Contract (pre-fork gate)
**Date:** 2026-08-20
**Scope:** exact inventory of every series the corrected marginal evaluator could consume, classified into the five buckets, with the `branch_diff` decomposition traced explicitly so no economic effect is charged twice.
**Constraint honored:** no synthetic series, no new coefficients, no fork implementation, no production changes, no commits. This document is the measurement contract the fork must satisfy.

---

## 1. The reading pipeline (who records what, when)

The layer builds once per day, at h0, in `src/main.py`:

1. `MarketEngine.build_orders(...)` produces the day's market orders (production side).
2. `registry.record_action(orders, day)` records our own SELL / BUY_PRODUCT orders **before** the read (main.py:89; per-day accumulation).
3. `build_economic_state(obs, registry)` reads the observation into `EconomicState` (main.py:86) and calls `registry.record_prices(day, prices)` (state.py:533).
4. `build_projection(state, registry)` runs the horizon shed flow model (main.py:92).
5. `registry.record(obs, state, projection)` stores h0 snapshots and the day-1 measurement series (main.py:93).
6. `value_flows` (main.py:100), `allocate` (main.py:120), and — only when `COORD_BUY` — `candidate_set` + `evaluate_action` (main.py:132-139) build the advisory layers.

Sampling frequencies: `price_history`, `h0_money`, `h0_shed`, `h0_shed_totals`, `projected_discards`, `planted_by_day`, `arrivals_by_day`, `scheduled_arrivals` = **once per day, at h0** (or day-1 as seen from h0). `buy_orders_by_day` / `sell_orders_by_day` = per-day accumulators fed at action time. The branch simulations and all valuation/allocation/advisory outputs are **h0-only, deterministic**.

---

## 2. The measurement contract: five buckets

| Bucket | Definition | What lives here |
|---|---|---|
| **STATE OBSERVATION** | what the environment actually gives us (or a recorded copy of it) | obs fields, `EconomicState` measured tags, registry recordings of observations |
| **BRANCH STATE** | what the projection/evaluation produce for BUY vs DO_NOTHING (or for the real farm's future) | `Projection.DayFlow`, `BranchOutcome`, `CandidateEffects`, `UnitValuation`, `Allocation` |
| **MARGINAL DELTA** | BUY − DO_NOTHING of any branch quantity | `branch_diff`, Δ produced, Δ gate buys, Δ labor, ... |
| **ECONOMIC TERM** | a delta that is safe to convert into monetary value exactly once | direct cost, Δ-labor at measured marginal value, terminal shed value, band components |
| **ALREADY-ACCOUNTED TERM** | anything already embedded inside the branch simulation / `branch_diff` — charging it again is a double count | cash timing, re-buy production, downstream re-buy costs, feed, discards, rates, leftover value |

---

## 3. The `branch_diff` decomposition trace (the ALREADY-ACCOUNTED baseline)

Definition (evaluation.py:738-740):

```
branch_buy    = buy.terminal_cash + effects.direct_cost + buy.terminal_shed_value
branch_nothing= nothing.terminal_cash                    + nothing.terminal_shed_value
branch_diff   = branch_buy − branch_nothing
```

The gross-up `+ direct_cost` removes the candidate's upfront from the BUY world's cash, so `branch_diff` is a pure economic difference. The branch simulation has **exactly two cash flows** per day: sales revenue (`cash += q * proj_prices`, evaluation.py:553) and purchase costs (feed/fert/animal/seed gates + land + the candidate itself). There are no other cash events. Therefore:

```
branch_diff = Δ(Σ sales revenue) − Δ(Σ purchase costs) + Δ(terminal shed value)
```

where Σ purchase costs includes the candidate's direct cost (World A only), every gate purchase in each world, and the land gate (which is shared state but fires on world-specific cash, so its **timing** can shift between worlds).

What is already represented inside `branch_diff` — and is therefore forbidden as a separate charge:

| # | Economic effect | Where it lives inside the trace | Evidence |
|---|---|---|---|
| E1 | **Cash timing of the candidate's cost** (paid today vs the gate re-buying later; partial fills when cash is tight) | Δ(Σ purchases) + the land-timing shift inside Δ(cash) | re-buy measurement: delta_cash equal in 204/462 cases, within $50 in 317/462; branch_diff already ±fill deltas |
| E2 | **Production value of the candidate** — but only the world-delta: when the World-B gate re-buys the same item, the production exists in BOTH worlds | Δ(Σ sales revenue) | 95.1% of DO_NOTHING verdicts were re-buy cases (348/366); for them branch_diff ≈ timing + fill deltas, NOT full production value |
| E3 | **Downstream re-buy costs** (the BUY world's higher inventory changes the gates' later purchases; extra feed/fert/animal buys in World B) | Δ(Σ purchases) | branch_diff mean +496.8 / median +288.1 on re-buy cases — the sim's own content is positive |
| E4 | **Feed consumption** (herd × 1 wheat/day, `feed_ok` production scaling) | both world ledgers (identical herd, so ≈0 delta except via feed_ok on production) | evaluation.py:516-524, 532 |
| E5 | **Shed discards / capacity clamp** (EOD overflow scaled away) | both world ledgers → Δ(terminal shed value), Δ(cash via sales) | evaluation.py:638-652 |
| E6 | **Placement rate, planting rate** (measured series used as sim inputs) | applied identically to both worlds by the sim | evaluation.py:481-501 |
| E7 | **Terminal leftover value** (unsold sellable at terminal projected prices) | Δ(terminal shed value) | evaluation.py:657-660 |
| E8 | **Sales revenue of produced units**, including the 1-day wheat timing shift | Δ(Σ sales revenue) | seed re-buys: World B harvests one day later |

Consequence (the root-cause finding, now structurally confirmed): the old `capital` term (`direct_cost × farm_cash_rate × ttv`, evaluation.py:742-744) charged **E1 again** — the cash-timing it priced is inside Δ(Σ purchases). The old `labor` term (`effects.labor_steps_total + per_day × remaining` × step_value × saturation, evaluation.py:746-750) charged **non-delta labor**: the full candidate steps, while World B performs the same steps; it is not a BUY−DO_NOTHING difference. The old `capacity` term (`shed_units × shadow`, evaluation.py:752-753) charged **E5 again** whenever the sim clamp fired (measured shadow = 0 in 270/270 states, so it was inert but structurally double). The old `downstream` term (evaluation.py:680-687) charged only extra TRANSPORT steps — the extra buys' **cost** was already in Δ(Σ purchases); its labor part is the only legitimate residue, and it is a delta labor charge in disguise.

**What is genuinely NOT inside `branch_diff`:** labor displacement. The branch sim never throttles execution by labor (crop events land at full schedule units; only `feed_ok` scales animal production — evaluation.py:527-540). Real farms are labor-limited (measured execution ratios, arrival series). Labor is a **missing** economic term, not a double-counted one — the corrected form is a world-delta of steps valued at a measured marginal step value.

---

## 4. SERIES INVENTORY

Legend for attribute 5 (classification): **OBS** = observed state · **DER** = derived constraint (spec arithmetic) · **MODEL** = model output (measured series) · **POLICY** = policy assumption · **HEUR** = hard-coded heuristic (self-prediction). Attribute 6 asks whether the series differs between the BUY and DO_NOTHING branches: **invariant** means it is a single scalar/record both branches consume identically; **per-world** means each branch produces its own copy.

### Part A — STATE OBSERVATION (env-given + recorded)

#### A1. `obs.day / obs.hour / obs.step` → `EconomicState.day/hour/step`
1. `obs["day"]`, `obs["hour"]`, `obs["step"]` (read at state.py:527-529).
2. Env observation; owned by `build_economic_state` (src/coord/state.py).
3. Season day 0-29, hour 0-23, step counter. Integer.
4. Every observation (hourly); the layer reads them at h0.
5. OBS.
6. Invariant.
7. Not in `branch_diff` (it is the clock the sim runs on).
8. No (not monetized).
9. Timing effects only.
10. None.

#### A2. `farms[player].money` → `EconomicState.money`
1. `me.get("money", 0)` (state.py:642); recorded copy `registry.h0_money[day]` (state.py:229).
2. Env observation; recorded by `CoordRegistry.record`.
3. Cash, dollars, one sample per h0.
4. Observed hourly; **recorded once per day at h0** (`hour == 0` guard, state.py:228).
5. OBS (recorded).
6. Invariant.
7. Not directly; its recorded series feeds `farm_cash_rate` (the old capital-term multiplier — the double count, see E1).
8. **Yes if reused as a capital multiplier on the direct cost** (cash timing already inside branch_diff). Safe as a *context* series (affordability, budget constraints).
9. Cash.
10. None.

#### A3. `farms[player].hands` / `hires_today` → `EconomicState.hands` / `hires_today`
1. `len(me.get("hands", []))`, `me.get("hires_today", 0)` (state.py:644-645).
2. Env observation.
3. Worker count (hands reset daily per the hire law — economy.py:58-63 note); hires today.
4. Observed hourly; **not recorded in the registry** (gaps: no per-day hands series).
5. OBS.
6. Invariant.
7. Not in `branch_diff`.
8. No.
9. Labor (availability denominator).
10. **h0 hands per day is the one observation not recorded** — needed for the labor-availability denominator of a marginal step value (derivable today from `state.hands` at build time with a documented approximation; exact if recorded).

#### A4. `farms[player].unlocked_quadrants` → `EconomicState.unlocked_quadrants`
1. `me.get("unlocked_quadrants", [])` (state.py:622).
2. Env observation.
3. Unlocked land quadrants; drives `next_land_cost` and the land gate.
4. Observed at h0.
5. OBS.
6. Invariant (both worlds inherit the same unlock state; the sim advances it on world-specific cash — the land-timing effect is inside branch_diff).
7. Partially (the land gate runs inside the sim on world cash).
8. No (only used as gate input).
9. Capacity (land), purchases (land).
10. None.

#### A5. `private.shed` → `EconomicState.shed` (per item)
1. `private.get("shed", {})` (state.py:535); recorded copy `registry.h0_shed[day]` (state.py:230) and `h0_shed_totals` (state.py:238).
2. Env observation; recorded by `CoordRegistry.record`.
3. Inventory units per item (products + unplaced animals), one shed of capacity 100.
4. Observed hourly; recorded once per day at h0.
5. OBS (recorded).
6. Invariant (the sim clones it per world at `_branch_initial`, evaluation.py:403-446).
7. It is the sim's initial ledger — every downstream branch effect starts from it (in branch_diff through the branch states).
8. No (initial condition, not a chargeable term).
9. Inventory, capacity.
10. None.

#### A6. `private.seeds` → `EconomicState.seeds`
1. `private.get("seeds", {})` (state.py:536).
2. Env observation.
3. Seed units per crop (inventory).
4. Observed hourly.
5. OBS.
6. Invariant (sim initial condition, evaluation.py:406).
7. Yes — the seed stock drives the sim's seed gate and planting (in branch_diff via branch states).
8. No (initial condition).
9. Seeds, inventory.
10. None.

#### A7. `private.inventories` → `EconomicState.in_transit`
1. `inv.get(...)` summed over `private.get("inventories", [])` (state.py:542-547).
2. Env observation (worker carry; **empty at h0 by construction** — state.py:547).
3. Units carried by hands; lands in the shed at EOD (projection `in_transit_drop`, projection.py:576).
4. Observed hourly; empty at h0.
5. OBS.
6. Invariant (≈0 at the build).
7. In the projection only (`in_transit_drop`, projection.py:576); not in the evaluation sim.
8. No.
9. Inventory, production/harvest (timing).
10. None.

#### A8. `market.prices` → `EconomicState.market_prices` → `registry.price_history`
1. `market.get("prices", {})` (state.py:531); `registry.price_history[item] = [(day, price)]` (state.py:156, 216-222).
2. Env observation; recorded by `CoordRegistry.record_prices` (once per day, deduped by `_last_price_day`).
3. Dollars per unit, constant within a day.
4. Observed hourly; **recorded once per day**.
5. OBS (recorded).
6. Invariant (the sim prices both worlds with `_projected_price` over the same series).
7. **Yes — it is the pricing backbone of branch_diff** (every sales credit and purchase debit in the sim uses `_projected_price` from this series; evaluation.py:477-478, 553, 657).
8. **Yes if a monetary charge is computed from it outside the sim** (e.g., pricing the candidate's production again — that production's revenue is already in Δ(Σ sales revenue)). Safe as a measurement input to model outputs (confidence, spread, drift).
9. Prices (all cash items), sales, purchases.
10. None.

#### A9. `market.inventory` → `EconomicState.market_inventory`
1. `market.get("inventory", {})` (state.py:550).
2. Env observation.
3. Shared market inventory per item (units) — the input to the env's own price curve.
4. Observed at h0.
5. OBS.
6. Invariant.
7. Not in the eval sim (the sim prices at `_projected_price` with no inventory response; the **valuation** layer applies the env curve marginal response, valuation.py:215-228).
8. No (not monetized in the eval sim).
9. Prices (marginal response), downstream consequences (market pressure).
10. None — but see C16 (own-market price response is derivable and currently unused on the buy side).

#### A10. Crop tile views → `EconomicState.crop_tiles` (per tile: crop, planted_day, yield_units, watered_today, fertilized_until_day, unwatered_days, decay_step, first/max_yield_day, interval, max_yield, ongoing, ready_today, schedule)
1. `tile` dicts → `CropView` (state.py:66-86, 555-580).
2. Env observation + env-spec schedule arithmetic (state.py:440-484).
3. Per-tile planting date, current yield units, watering/fertilization state, and the derived remaining harvest events `[(day, units)]`.
4. Observed hourly; schedule derived at each h0 build.
5. OBS (measured fields) + DER (schedule).
6. Invariant (sim clone, evaluation.py:416-429; the sim mutates its own copy).
7. Yes — the schedules are the sim's production engine (events land per schedule, evaluation.py:535-540) → inside branch_diff.
8. No (initial condition). **Caution:** `fertilized_until_day` per tile is observable — a measured basis for counting fert applications (see C13).
9. Production/harvest, seeds (planting), timing effects, labor (water/plant steps), capacity (shed inflow).
10. None.

#### A11. Animal tile views → `EconomicState.animal_tiles` (per tile: kind, animal, placed_day, yield_units, fed_today, cared_today, pending_care_bonus, consecutive_unfed, fertilizer_available, first_yield_day, interval, max_held, product, schedule, at_escape_risk)
1. `tile` dicts → `AnimalView` (state.py:88-108, 581-601).
2. Env observation + env-spec schedule arithmetic (state.py:487-518).
3. Per-tile animal kind, placement day, current yield units, care/feed state, and remaining production events (care-bonus scaled).
4. Observed hourly; schedule derived at each h0 build.
5. OBS + DER.
6. Invariant (sim clone, evaluation.py:409-415; `feed_ok` scales production per world, evaluation.py:532).
7. Yes — animal production events are the sim's milk/wool/egg credits → inside branch_diff.
8. No (initial condition).
9. Animals, feed (demand), production/harvest, capacity (shed inflow), labor (feed/care/collect steps).
10. None.

#### A12. `town.unlocked_shops`
1. `obs.get("town", {}).get("unlocked_shops", [])` (state.py:651).
2. Env observation.
3. Town shop availability (affects which buys are legal).
4. Observed at h0.
5. OBS.
6. Invariant.
7. Not in `branch_diff` (legality only, evaluation.py:238-260).
8. No.
9. Purchases (availability).
10. None.

#### A13. `registry.planted_by_day[day] = {crop: count}` (and `planting_rate(crop, window=3)`)
1. `CoordRegistry.planted_by_day` (state.py:160, 278-284); method `planting_rate` (state.py:286-292).
2. src/coord/state.py — recorded at h0 from tile `planted_day`.
3. Plants actually planted on day d (count by crop); plants/day as a 3-day average.
4. Once per day at h0 (day−1 plantings).
5. OBS→MODEL (recording of observation; the rate is a model output).
6. Invariant; **the rate is a sim input** (seed planting step, evaluation.py:497-501; and the BUY_SEED effect's planting days, evaluation.py:302-311).
7. Yes — planting rate drives both worlds' planting → inside branch_diff via production.
8. **Yes if charged again as a planting-rate-based monetary term**; safe as the *basis of the step-value measurement* (plant steps derive from it).
9. Seeds, labor (plant steps), production/harvest, timing effects.
10. None.

#### A14. `registry.h0_money` (see A2) and `registry.farm_cash_rate(window=3)`
1. `h0_money` (state.py:177, 229); `farm_cash_rate` (state.py:414-427): mean Δh0-money / mean level, clamped ≥ 0, last 3 days.
2. src/coord/state.py.
3. Per-day fraction (1/day) of the farm's own working capital; measured on the REAL trajectory (measured 0.59-1.41/day late-season vs 0.03-0.05 on the validated synthetic grid).
4. Once per day at h0.
5. MODEL.
6. Invariant.
7. Not in `branch_diff` (measures the real farm, not the branch).
8. **Yes as a multiplier on the candidate's direct cost** — the timing it prices is inside Δ(Σ purchases) (E1). Legitimate only as a *measured context series* (e.g., the valuation's budget-regime flag already uses the same shape differently, valuation.py:307-311).
9. Cash (capital productivity — context only).
10. The w1-window artifact (always 0) is a measurement defect, not a missing series.

#### A15. `registry.arrivals_by_day[item][day]` + `registry.scheduled_arrivals[item][day]` + `registry.current_arrivals(...)` + `registry.execution_ratio(item, window=3)` + `registry.measured_spread(item)`
1. `arrivals_by_day` (state.py:172, 252-267), `scheduled_arrivals` (state.py:173, 271-275), `current_arrivals` (state.py:324-347), `execution_ratio` (state.py:349-382), `measured_spread` (state.py:384-391).
2. src/coord/state.py — arrivals = implied arrivals of day−1 from h0-shed deltas + sells − buys + feed (measured reconciliation); scheduled = the day's harvest INTENT from tile schedules.
3. Units/day per item; execution fraction = measured/scheduled (0.85 fallback for unmeasured first bursts); spread = max−min of the last 3 arrivals.
4. Once per day at h0 (day−1 reconciliation).
5. MODEL (from OBS recordings).
6. Invariant — **and NOT used by the eval branch sim** (the eval sim lands full schedule units; only the projection uses `execution_ratio`). This is the crux: real labor-limited execution is measured here but absent from both branches.
7. Not in `branch_diff` (eval sim ignores execution); in the projection only.
8. No — these are the correct measurement basis for a **marginal labor world-delta** (Δ steps valued by measured execution evidence). The old `_labor_saturation = 1 − mean(execution_ratio)` (evaluation.py:199-210) is the same family but was applied as a global multiplier on non-delta steps.
9. Labor, production/harvest (execution), timing effects, capacity (inflow pressure).
10. None for the labor side; the **fert-application step count is not directly recorded** (see C13).

#### A16. `registry.buy_orders_by_day[day][item]` + `sell_orders_by_day[day][item]` + `last_sell_orders`
1. `buy_orders_by_day` (state.py:162, 307-309), `sell_orders_by_day` (state.py:163, 303-306), `last_sell_orders` (state.py:157, 305-311).
2. src/coord/state.py — `record_action` (state.py:294-312), fed by main.py:89 with the production agent's real orders.
3. Our own BUY_PRODUCT / SELL order quantities per day (units).
4. Per-day accumulators, action time.
5. OBS (our own orders).
6. Invariant (real-world record; the sim uses its own gate-predicted orders).
7. In the arrivals reconciliation (A15) and `_placement_rate` (evaluation.py:178-196 — a sim input).
8. No (only as reconciliation/sim inputs).
9. Purchases, sales, feed, animals, seeds (what the legacy actually did).
10. None.

#### A17. `registry.h0_shed_totals[day]` + `projected_discards[day]`
1. `h0_shed_totals` (state.py:203, 238-239), `projected_discards` (state.py:204, 240-242).
2. src/coord/state.py — Q6 overflow-pressure evidence.
3. Total occupancy units / projected discard units per day.
4. Once per day at h0.
5. OBS (total) + MODEL (discard projection).
6. Invariant.
7. Not in `branch_diff` (the sim clamps its own ledgers).
8. No (evidence series).
9. Capacity.
10. None.

#### A18. Derived state series: `shed_occupancy`, `shed_sellable`, `shed_headroom`, `feed_demand`, `feed_gap_today`, `placed_herd`, `price_direction`, `alternatives` (next_land_cost/order, next_hire_cost, seed_costs)
1. `EconomicState` fields (state.py:652-661, 622-634).
2. src/coord/state.py — spec arithmetic over observations.
3. Occupancy/headroom in units; feed demand = placed animals (1 wheat/day each); price direction = delta over the trend window; alternatives = next land cost/order (ENV spec), hire fib cost, seed costs.
4. Derived at each h0 build.
5. DER (+ CONFIG for the env tables).
6. Invariant (sim initial conditions / legality / gates).
7. Mostly in `branch_diff` through the sim (occupancy→clamp, feed demand→feed, herd→production); `alternatives` feed `_legality` and `candidate_set`.
8. No (constraints, not charges).
9. Capacity, feed, animals, purchases, labor context.
10. None.

### Part B — BRANCH STATE (model outputs, per world where noted)

#### B1. `Projection.DayFlow` — `crop_arrivals`, `animal_production`, `fert_collected`, `feed_consumption`, `wheat_bought`, `fert_bought`, `animal_bought`, `policy_sales`, `committed_sales`, `committed_removed`, `in_transit_drop`, `discarded`, `net_delta`, `occupancy`, `raw_occupancy`, `sellable`, `force_dump`, `deposits`, `uncertainty_band`, `threshold_ambiguous`
1. `DayFlow` (projection.py:67-101) built by `build_projection` (projection.py:412-719).
2. src/coord/projection.py.
3. Per-day future shed flows for the REAL farm under the CURRENT policy (units/day, h0-boundary timing).
4. Built once per day at h0, horizon `HORIZON_DAYS`.
5. MODEL (measured rates + self-predicted gates).
6. **Not per-world** — it is a single forecast of the real farm (the BUY-side evaluator builds its OWN per-world sims; the projection is only the input context).
7. The projection's occupancy/policy_sales feed the **valuation/allocation** layers; the eval sim does not consume the projection ledger.
8. No (context; the eval's branch states are separate).
9. Inventory, purchases, sales, feed, animals, seeds, production, capacity, timing, downstream.
10. None.

#### B2. `_projected_price(registry, item, today_price, day, today)` + `price_confidence(registry, item)`
1. projection.py:190-215 / 218-226.
2. src/coord/projection.py.
3. Price forecast = fitted level + confidence-shrunk, distance-decayed drift (dollars/unit); confidence = depth × snr (0..1).
4. Evaluated per call at h0.
5. MODEL.
6. Invariant (both worlds priced identically).
7. **Yes — it prices every branch cash flow** (evaluation.py:477-478, 553, 657-659) → the pricing backbone of branch_diff.
8. **Yes if used to price a quantity outside the sim that the sim already priced** (see A8).
9. Prices.
10. None.

#### B3. `_feed_buy_qty`, `_fert_buy_qty`, `_animal_buy_qty`, `_projected_buys`, `_policy_sales`, `_milk_classification` (the gate self-prediction functions)
1. projection.py:249-312, 315-378, 114-123.
2. src/coord/projection.py (the legacy gates from src/economy.py, reused by call in the eval sim — evaluation.py:546-601).
3. The current agent's own buy/sell behavior as functions of state (units/day).
4. Per sim day.
5. HEUR (self-prediction of the production gates; group-6, never decision bounds).
6. Per-world — **the same gate functions run in both worlds** (this is exactly the policy premise the fork parameterizes).
7. **Yes — these ARE the branch dynamics** (their purchases/sales are branch_diff).
8. No (they are the sim, not a charge).
9. Purchases, sales, feed, animals, seeds, timing, downstream.
10. None.

#### B4. `CandidateEffects` (per candidate) — `direct_cost`, `shed_units`, `placement_day`, `production`, `feed_per_day`, `labor_steps_total`, `labor_steps_per_day`, `cash_delta`
1. evaluation.py:124-137, built by `_derive_effects` (evaluation.py:267-385).
2. src/coord/evaluation.py.
3. The candidate's spec-derived arithmetic: one-time cost, shed slots until placed/consumed, production events, per-day feed demand, total/per-day labor steps (spec constants LABOR_STEPS).
4. Per evaluation (h0).
5. DER (from env spec + measured rates).
6. Per-candidate (applied to the BUY world only).
7. **Partially** — `direct_cost` is in branch_diff (grossed up); `production`/`shed_units` materialize inside the BUY world's sim.
8. **Yes for `labor_steps_total`/`labor_steps_per_day` as a full charge** (non-delta — World B performs the same steps; the old labor double-count). Safe only as the *input to a world-delta*.
9. Cash, capacity, production, labor, timing.
10. None.

#### B5. `BranchOutcome` (per world) — `terminal_cash`, `cash_curve`, `shed_curve`, `gate_events`, `produced`, `unfed_days`, `terminal_shed_value`, `feed_bought`, `fert_bought`, `animals_bought`, `seeds_bought`, `labor_used`
1. evaluation.py:139-152, produced by `_simulate_branch` (evaluation.py:449-667).
2. src/coord/evaluation.py.
3. Per-world terminal cash, per-day cash/shed curves, the full per-day gate purchase log `(day, gate, item, qty, cost)`, produced totals, unfed days, terminal leftover value, per-kind buy totals, and the labor-step counter.
4. Per evaluation (h0), deterministic.
5. MODEL (branch simulation).
6. **Per-world** (BUY and DO_NOTHING each produce one).
7. These ARE the components of branch_diff (B5's `terminal_cash`, `terminal_shed_value`; the rest are deltas).
8. Only the *unrecorded* aggregations risk double counting (see C9-C12); the recorded fields are the safe delta basis.
9. Cash, inventory, purchases, sales (implicit), feed, animals, seeds, labor (counter), capacity, production, timing, downstream.
10. **Σ sales revenue per world and Σ purchase costs per world are NOT recorded** (the sim computes them internally — evaluation.py:553, 561-601 — but drops them). Derivable by instrumentation inside the fork; needed for the double-count-free identity proof (section 3).

#### B6. `UnitValuation` / `ItemValuation` / `Valuation` (value_flows output)
1. valuation.py:143-186, 295-424.
2. src/coord/valuation.py.
3. Per-k-unit executable value (sell price today vs hold value at the terminal day, discard-risk and budget-regime cash-cost adjusted); forgone gain `g = V − S`.
4. Once per day at h0.
5. MODEL.
6. Not per-world (built on the real farm's pool).
7. Not in branch_diff (advisory layer).
8. No (context for the shadow price only).
9. Prices, sales, capacity, cash (budget regime), production.
10. None.

#### B7. `Allocation.shadow_price` / `binding_day` / `peak_occupancy` / `directives` / `conflicts`
1. allocation.py:107-117, 163-323 (shadow = g of the best displaced unit, allocation.py:247).
2. src/coord/allocation.py.
3. The sell-side marginal value of one shed slot (dollars/unit/day of the binding day; the forgone gain of the highest-g exited unit).
4. Once per day at h0.
5. MODEL.
6. Not per-world.
7. Not in branch_diff (advisory layer).
8. **Yes if charged as `shed_units × shadow` on top of the sim's clamp** (E5) — the clamp already realizes discards; the shadow prices the *sell-side* displacement of a different resource. Empirically inert (0 in 270/270 states). Only legitimate with an overlap guard (skip when the sim clamp fired) — and even then it is a sell-side object, not a buy-side cost.
9. Capacity.
10. None.

#### B8. `registry.measured_spread`, `registry.price_delta`, `registry.price_at` (see A15/A14 for series; helpers)
1. state.py:384-397, 399-412.
2. src/coord/state.py.
3. Arrival swing (units), price delta over the trend window (dollars), price at a specific day (dollars).
4. Derived at call time from the recorded series.
5. MODEL.
6. Invariant.
7. In the eval band only (`spread_unc = spread × price`, evaluation.py:702-708) and the projection band.
8. No (band components are risk, not value).
9. Prices, production (spread).
10. None.

### Part C — MARGINAL DELTA (BUY − DO_NOTHING)

#### C1. `branch_diff` (existing)
1. evaluation.py:738-740.
2. src/coord/evaluation.py.
3. Dollars; the pure branch difference (Δ terminal cash + Δ terminal shed value, candidate cost grossed out).
4. Per evaluation (h0).
5. MODEL (branch states delta).
6. n/a (it IS the delta).
7. n/a.
8. n/a — the baseline every other charge must not overlap.
9. All cash domains.
10. **Decomposition into Δ(Σ sales), Δ(Σ purchases), Δ(terminal shed value) is not recorded** (derivable — see C9/C10).

#### C2. Δ `produced` (existing)
1. `BranchOutcome.produced` both worlds (evaluation.py:145, 634-636).
2. src/coord/evaluation.py.
3. Units per item produced over the horizon per world; delta = BUY − DO_NOTHING.
4. Per evaluation.
5. MODEL (per-world).
6. Per-world.
7. Inside branch_diff via the sales they generate.
8. **Yes if priced again outside the sim** (their revenue is already in Δ sales, unless the production never sold — unsold production affects only shed value, also already in Δ terminal shed value).
9. Production/harvest, timing effects.
10. None.

#### C3. Δ feed/fert/animals/seeds bought (existing)
1. `BranchOutcome.feed_bought/fert_bought/animals_bought/seeds_bought` (evaluation.py:148-151).
2. src/coord/evaluation.py.
3. Units per kind per world; delta = the gate-refire coupling magnitude.
4. Per evaluation.
5. MODEL (per-world).
6. Per-world.
7. Inside branch_diff via Δ(Σ purchases).
8. **Yes if their cost is charged again** (only the Δ TRANSPORT steps are a legitimate extra charge — that labor is not in the sim).
9. Purchases, feed, animals, seeds, downstream.
10. None.

#### C4. Δ `gate_events` (existing) — the fill-delta evidence
1. `BranchOutcome.gate_events` both worlds (evaluation.py:143, 565, 575, 584, 601).
2. src/coord/evaluation.py.
3. Full per-day purchase log `(day, gate, item, qty, cost)` per world — the cash-timing and partial-fill record.
4. Per evaluation.
5. MODEL (per-world).
6. Per-world.
7. Inside branch_diff (they ARE the Δ purchases).
8. No — they are the *evidence* that cash timing is inside branch_diff (delta_cash equality measured in 204/462 cases).
9. Purchases, cash timing, downstream.
10. None.

#### C5. Δ `cash_curve` / Δ `shed_curve` (existing)
1. `BranchOutcome.cash_curve/shed_curve` (evaluation.py:142-144, 473-474, 654-655).
2. src/coord/evaluation.py.
3. Per-day cash and occupancy per world (dollars/units).
4. Per evaluation.
5. MODEL (per-world).
6. Per-world.
7. Yes (their terminal values ARE branch_diff).
8. No (trace only).
9. Cash, inventory, capacity.
10. None.

#### C6. Δ `unfed_days` (existing)
1. `BranchOutcome.unfed_days` (evaluation.py:146, 519-521).
2. src/coord/evaluation.py.
3. Days with unfed animals per world (integer).
4. Per evaluation.
5. MODEL (per-world).
6. Per-world.
7. Not directly monetized in branch_diff (it scales production via `feed_ok` — evaluation.py:522, 532 — which IS in branch_diff).
8. No (the feed_ok scaling is the monetized form).
9. Feed, animals, production.
10. None.

#### C7. Δ `terminal_shed_value` (existing)
1. `BranchOutcome.terminal_shed_value` (evaluation.py:147, 657-660).
2. src/coord/evaluation.py.
3. Leftover sellable × terminal projected prices, per world (dollars).
4. Per evaluation.
5. MODEL (per-world).
6. Per-world.
7. **Inside branch_diff by definition** (E7).
8. **Yes if charged again.**
9. Inventory, prices, sales.
10. None.

#### C8. Δ `labor_used` (existing at world-total level)
1. `BranchOutcome.labor_used` (evaluation.py:152, accumulated 487, 504, 523-524, 534, 540, 564, 574, 631).
2. src/coord/evaluation.py.
3. Total worker-steps per world (steps).
4. Per evaluation.
5. MODEL (per-world counter).
6. Per-world.
7. **Not in branch_diff** — the sim never throttles execution by labor (the counter is passive).
8. No — this is the legitimate basis of the corrected labor term, PROVIDED the delta is used: `(buy.labor_used − nothing.labor_used) × marginal step value × scarcity`. The old term charged the FULL candidate steps instead of this delta.
9. Labor.
10. **Per-task breakdown is not recorded** (derivable — instrumentation of the same loop).

#### C9. Δ(Σ sales revenue) per world — MISSING
1. Not recorded anywhere; the sim computes each sale's credit internally (evaluation.py:553) then discards it.
2. Would live in the fork's branch state (instrumentation of the existing sim).
3. Dollars of gross sales per world over the horizon.
4. Per evaluation.
5. MODEL (derivable from sim internals — zero new observables).
6. Per-world.
7. Inside branch_diff implicitly (terminal_cash includes it).
8. No — recording it is the double-count PROOF (identity `branch_diff = Δ sales − Δ purchases + Δ shed value`).
9. Sales, prices, production, timing.
10. None beyond recording.

#### C10. Δ(Σ purchase costs) per world — MISSING (derivable)
1. Not recorded as a total; `gate_events` already carry every gate cost (C4), the candidate cost is `effects.direct_cost`, and land costs fire inside the sim (evaluation.py:603-609) unrecorded.
2. Fork branch state (sum of existing fields + one land accumulator).
3. Dollars of total purchases per world over the horizon.
4. Per evaluation.
5. MODEL (derivable).
6. Per-world.
7. Inside branch_diff implicitly.
8. No (recording = proof).
9. Purchases, cash timing, feed, animals, seeds, capacity (land).
10. None beyond recording.

#### C11. Fill-delta value (Δ purchases × prices, by item) — MISSING (derivable)
1. From C4/C10.
2. Fork.
3. Dollars — the exact cash-timing/partial-fill difference the old capital term double-charged.
4. Per evaluation.
5. MODEL (derivable).
6. Per-world.
7. Inside branch_diff.
8. No (diagnostic; makes the E1 evidence structural).
9. Cash timing, downstream.
10. None.

#### C12. Δ labor steps by task (harvest/water/plant/feed/care/collect/transport/place/fertilize) — MISSING (derivable)
1. The sim accumulates a single `labor_used` scalar (C8).
2. Fork instrumentation.
3. Steps per task per world; delta = the marginal labor the BUY world truly adds.
4. Per evaluation.
5. MODEL (derivable from the existing loop's task events).
6. Per-world.
7. Not in branch_diff (passive counter).
8. No.
9. Labor.
10. None beyond recording.

#### C13. Measured `steps_used` per day (real farm) — MISSING (derivable from recorded series)
1. Not recorded. Derivable from existing series: `steps_used(d) = 2 × Σ arrivals_by_day[·][d] + (FEED+CARE+COLLECT=3) × placed_herd(d) + 2 × Σ planted_by_day[d] + 5 × fert applications(d)`.
2. Fork measurement (class-3, no new observables).
3. Worker-steps actually consumed per day.
4. Daily at h0, last 3 days.
5. MODEL (derived from recorded observations).
6. Invariant.
7. Not in branch_diff.
8. No.
9. Labor, production/harvest, seeds, feed, animals.
10. Fert application count is NOT directly recorded — derivable from the per-tile `fertilized_until_day` observations (A10) as the count of tiles whose fertilizer window starts on day d (exact from state; approximate from the registry series which stores only the previous day).

#### C14. Measured marginal step value — MISSING (derivable)
1. Not present. `marginal_step_value = Σ(production value)/Σ(steps_used)` over the last 3 days, where production value = `arrivals_by_day[item][d] × price_history[item][d]` summed over items.
2. Fork measurement (class-3).
3. Dollars per worker-step — bounded and measured (contrast: the old `_step_value = farm_cash_rate × money / (hands × 20)`, evaluation.py:213-219, which explodes to 1005.5 max when capital grows).
4. Daily at h0.
5. MODEL.
6. Invariant.
7. Not in branch_diff.
8. No — this is the legitimate labor price.
9. Labor, production, prices, cash.
10. Needs C13 + the h0-hands denominator (A3).

#### C15. Labor availability / scarcity — MISSING (derivable with one recording)
1. Not present. `scarcity = min(1, avg(steps_used(d) / (hands(d) × 20)))` over the last 3 days; `hands(d)` requires recording h0 hands (A3) — today only the current `state.hands` is available.
2. Fork measurement.
3. 0..1 — the fraction of the farm's labor capacity actually used (the execution-displacement evidence).
4. Daily at h0.
5. MODEL.
6. Invariant.
7. Not in branch_diff.
8. No (replaces the crop-harvest-only `_labor_saturation`, evaluation.py:199-210).
9. Labor, capacity.
10. h0 hands recording (observation recording, not a new model).

#### C16. Own-market price response of the candidate's production — MISSING (derivable)
1. Not used on the buy side. Derivable from `MARKET_PARAMS` + `market_inventory` + predicted own sells: `market_price(item, inv_base + k) − market_price(item, inv_base)` (the valuation layer already prices this for the sell side, valuation.py:215-228).
2. Fork (env-spec arithmetic).
3. Dollars per unit of the price impact of the k-th extra unit sold into the shared market.
4. Per evaluation.
5. DER (env spec) + MODEL (inventory).
6. Invariant (same curve both worlds).
7. Not in branch_diff (the sim prices at `_projected_price` with no inventory response).
8. No — a genuinely missing marginal effect; second-order; architecture choice whether to include.
9. Prices, downstream consequences.
10. None.

### Part D — ECONOMIC TERM audit (the six-term formula, verdict per term)

| Term | Old formula (evaluation.py) | Verdict | Corrected form |
|---|---|---|---|
| `direct_cost` | `effects.direct_cost` (evaluation.py:744) | **LEGITIMATE** — charged once; branch_diff grosses it back up so it nets to the true one-time cost | unchanged |
| `capital_cost` | `direct_cost × farm_cash_rate × ttv` (742-744) | **DOUBLE COUNT (E1)** — cash timing inside Δ(Σ purchases); rate explodes on real trajectories (0.59-1.41/day) | **REMOVE**; the branch sim is cash-aware (fill deltas, partial fills) by construction |
| `labor_cost` | `(labor_steps_total + per_day × remaining) × step_value × saturation` (746-750) | **NOT A DELTA** — World B performs the same steps; step_value explodes (max 1005.5) | **Δ-labor**: `(buy.labor_used − nothing.labor_used) × marginal_step_value × scarcity` (C12/C14/C15) |
| `capacity_cost` | `shed_units × shadow` (752-753) | **DOUBLE COUNT when the clamp fires (E5); inert otherwise** (shadow = 0 in 270/270 states) | **Overlap guard**: keep the sim clamp (env-faithful), charge shadow only when no clamp fired and shadow > 0; otherwise 0 |
| `downstream_effects` | `Δ(feed+fert+animals bought) × TRANSPORT × step_value × saturation` (680-687) | **PARTIALLY DOUBLE** — the extra buys' COST is inside branch_diff; only the Δ TRANSPORT labor is a legitimate charge | Fold into the Δ-labor term (Δ transport steps × marginal step value × scarcity) |
| `risk_band` | `max(price_unc, spread_unc, cap_unc)` (690-710) | **LEGITIMATE as risk, NOT value** — but `cap_unc = shadow × units` rides the same shadow | keep price_unc/spread_unc; add the measured calibration spread of the marginal-step series × Δ labor steps; drop the shadow cap_unc (or keep with the same guard) |

Net formula after the corrections (fork-only):

```
MV = branch_diff − direct_cost − Δ_labor − capacity(guarded) − downstream_labor(Δ steps)
Δ_labor = (buy.labor_used − nothing.labor_used) × marginal_step_value × scarcity
```

with every component mapped to a distinct world-level quantity (identity in section 3) — no component counted twice.

---

## 5. Domain coverage matrix

| Domain | Available series (existing) | Missing (derivable) |
|---|---|---|
| cash | A2 (money, h0_money), C1 (branch_diff), C5 (cash_curve) | C9/C10 (sales/purchase totals), C11 (fill deltas) |
| inventory | A5 (shed, h0_shed), B1 (DayFlow ledger), C5 (shed_curve) | none |
| purchases | A16 (real orders), C4 (gate_events), C3 (per-kind totals) | C10 (Σ purchases) |
| sales | A16 (real orders), B1 (policy_sales) | C9 (Σ sales revenue per world) |
| prices | A8 (price_history), B2 (projection/confidence), B8 (spread/delta/at) | none |
| feed | A11/A18 (demand), C3 (feed_bought Δ), C6 (unfed_days) | none |
| animals | A5/A11 (shed/placed), C3 (animals_bought Δ) | none |
| seeds | A6 (seeds), A13 (planted_by_day/rate), C3 (seeds_bought Δ) | none |
| labor | A3 (hands, unrecorded), A15 (arrivals/execution), C8 (labor_used Δ) | C12 (per-task Δ steps), C13 (steps_used/day), C14 (marginal step value), C15 (scarcity + h0 hands) |
| capacity | A5/A17/A18 (occupancy/clamp/discards), B7 (shadow) | none (guard logic only) |
| production/harvest | A10/A11 (schedules), A15 (arrivals), C2 (Δ produced) | C13 (steps via arrivals) |
| timing effects | A1 (clock), A10/A11 (schedules), C4 (fill deltas) | C11 (fill-delta value) |
| downstream | B3 (gates), C3/C4 (Δ buys) | C16 (own-market price response, optional) |

---

## 6. Missing series and derivability (exact list)

| # | Missing series | Decision-determining? | Derivable from existing state/projection? | Genuinely new observable/model needed? |
|---|---|---|---|---|
| M1 | Δ(Σ sales revenue) per world (C9) | No (proof/diagnostic) | **Yes** — instrument the existing sim's sales accumulator | No |
| M2 | Δ(Σ purchase costs) per world (C10) | No (proof/diagnostic) | **Yes** — sum `gate_events` costs + `direct_cost` + one land accumulator | No |
| M3 | Fill-delta value (C11) | No (diagnostic) | **Yes** — from M2/M1 components | No |
| M4 | Per-task labor breakdown (C12) | **Yes** (the Δ-labor term) | **Yes** — instrument the existing sim's task events | No |
| M5 | `steps_used` per day (C13) | **Yes** (marginal step value) | **Yes** — from `arrivals_by_day`, `planted_by_day`, herd, and per-tile `fertilized_until_day` | No (fert applications from tile observations, exact at build time) |
| M6 | Marginal step value (C14) | **Yes** | **Yes** — M5 ÷ Σ(production value from `arrivals_by_day` × `price_history`) | No |
| M7 | Labor scarcity (C15) | **Yes** (scaling) | **Yes** — M5 ÷ (hands × 20); hands from `state.hands` at build time (approx) or a new h0 recording (exact) | No (recording of an existing observation) |
| M8 | Own-market price response (C16) | No (second-order, optional) | **Yes** — `MARKET_PARAMS` + `market_inventory` + predicted own sells | No |

**No missing series requires a genuinely new observable or a new model coefficient.** The largest gap is M5/M6/M7 — the measured labor productivity block — and every input to it is either already recorded (`arrivals_by_day`, `planted_by_day`, `price_history`, herd) or already observable at build time (`hands`, per-tile `fertilized_until_day`).

---

## 7. READY / NOT READY

### READY — with three fork-local instrumentations, all derivable, none decision-inventing

The existing registry and branch state are **sufficient to construct the corrected marginal evaluator without inventing decision-determining inputs**. Every corrected term maps to a distinct, recorded or trivially-derivable quantity:

1. **branch value delta** — `branch_diff` exists (C1) and its components (`gate_events`, `produced`, `terminal_shed_value`, per-kind buy totals, `cash_curve`) are recorded (C2-C7).
2. **Direct cost** — recorded in `CandidateEffects` (B4), charged once.
3. **Δ-labor** — needs M4/M5/M6/M7 (per-task world-delta steps × measured marginal step value × measured scarcity). All inputs derivable from recorded series (`arrivals_by_day`, `planted_by_day`, `price_history`, herd) plus two pure instrumentations (per-task breakdown in the sim; `steps_used` series) and one recording of an existing observation (h0 hands, or the current `state.hands` approximation). The value is **bounded and measured** — it cannot reproduce the old term's explosion (the exploding `farm_cash_rate × money` step value is abandoned).
4. **Capacity** — the sim clamp is env-faithful; the shadow is an existing model output (B7) to be used **only with the clamp-overlap guard**, and it is empirically 0 today (270/270 states) — structurally safe.
5. **Band** — existing price/spread components (B8, B2) plus the measured spread of the marginal-step series (M6) as a calibration uncertainty.
6. **Cash timing** — already inside `branch_diff` (E1, C4, C11); the capital term is **removed**, and the M1/M2 identity becomes the structural proof that nothing is charged twice.

**What the corrected evaluator still needs (fork-only, never production):**
- M1/M2/M4: three accumulators instrumented inside the fork's branch sim (sales revenue, purchase costs, per-task labor) — zero new observables, zero new coefficients.
- M5/M6/M7: the measured labor-productivity block from recorded series + one h0-hands recording (or the documented build-time approximation).
- M8 (optional, second-order): the env-curve own-market price response, already implemented on the sell side (valuation.py:215-228) and reusable by call.

**What is NOT derivable and would block readiness:** none. The only series absent from the registry is h0 `hands` — and it is an *existing observation* that merely needs recording, not a new model. No candidate in the corrected design consumes a synthetic series or a new coefficient.

**Design constraint carried into the fork:** the policy premise (World-A and World-B gates) must be parameterized as a single `Policy` object used by both worlds — the 95.1% self-reference dissolves by construction (both worlds share the premise), not by external veto.

---

*This document is research-only. No production files were modified. The fork implementation, when authorized, must satisfy the identity `branch_diff = Δ(Σ sales) − Δ(Σ purchases) + Δ(terminal shed value)` as an explicit recorded check in every evaluation.*