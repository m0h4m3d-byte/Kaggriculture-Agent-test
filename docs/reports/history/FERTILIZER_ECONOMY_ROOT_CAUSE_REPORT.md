# FERTILIZER ECONOMY ROOT CAUSE REPORT

**Scope**: read-only root-cause investigation of the fertilizer economy. No production changes, no implementation, no commits, no tag changes.
**Evidence base**: environment source (`kaggle_environments/envs/kaggriculture/kaggriculture.py`), agent source (`src/economy.py`, `src/planner.py`, `src/coord/projection.py`), and a 20-game diagnostic run (seeds 1-20, unmodified agent vs `starter`; per-step market/shed recording + per-day farm tile scans; scores match the baseline arm exactly).
**Classification tags**: OBSERVED FACT / DIRECT MEASUREMENT / DERIVED MECHANISM / HYPOTHESIS / SPECULATION.
**Status**: investigation complete; STOP per mandate after this report.

---

## 1. Executive summary

The user's hypothesis is **PROVEN (A)**:

> The animal system provides enough fertilizer to satisfy the farm's legitimate fertilizer demand, with surplus potentially available for sale; therefore external fertilizer purchasing should normally be unnecessary or substantially lower.

The full causal chain, established from the environment implementation and measured game state:

1. **Every animal generates exactly 1 fertilizer per day, unconditionally** - no feeding, care, or production requirement (env `kaggriculture.py:818`). With ~10 animals, the farm generates **~204 fertilizer units/game** (DIRECT MEASUREMENT: 204.1 animal-days/game), of which the agent collects **~199 (97.5% coverage)**.
2. **The farm's legitimate fertilizer demand is currently 0** - the agent applies zero fertilizer (DIRECT MEASUREMENT: `fertilized_until_day = -1` on every crop tile in every game; the planner's FERTILIZE@5 idle-fill never dispatches). Under a hypothetical full-coverage application regime, the demand would be only **~120-130 units/game** (DERIVED from the measured 185 strawberry production events/game at ~0.65-0.7 applications per event).
3. **Internal generation exceeds even the full-coverage demand** (~204 vs ~120-130) - a structural surplus of ~74-84 units/game. **External purchasing is never necessary.**
4. **The agent nevertheless buys 99.5 units/game (~$8,683)** because the purchase engine (`economy.py:542-557`) targets a shed stock of `min(40, berry_plants)` - a "stock for the berry field's demand" that the planner never consumes - while the sell gate (`economy.py:594-601`) simultaneously sells everything beyond a ~13-unit reserve. The buy engine and sell gate **fight each other**: every day the buy refills toward 40, every day the sell drains to 13. The bought fertilizer is never applied; it is **round-tripped through the market at a loss** (bought at ~$87.3 avg, sold at ~$82.3 avg; the fertilizer price falls monotonically $100 -> $63 over the season).
5. **The net economic waste** (DIRECT MEASUREMENT + DERIVED): ~$8,683/game of gross expenditure, ~$497/game net round-trip loss, ~$1.2-1.3k of idle capital tied in the shed stock, and shed occupancy pressure (the stock occupies 13-20 of 100 capacity).

The mass balance **reconciles exactly** on all 20 seeds: `opening + collected + bought - applied - sold = closing`.

## 2. Environment fertilizer mechanics

All from the environment source (`kaggriculture.py`):

- **FERTILIZER is a market product** (line 25, PRODUCTS), tradeable via SELL and BUY_PRODUCT. It is excluded from town-center products (line 101) - it can only be bought via market orders.
- **Fertilizer's market price** (line 50): base 100, T=200, `I0 = MARKET_I0`; observed series falls monotonically **$100 (d0-3) -> $63 (d29)**, ~-$1.3/day (DIRECT MEASUREMENT, 20 games, all recorded steps).
- **FERTILIZE action** (lines 462-469): consumes exactly 1 unit of FERTILIZER from the acting worker's inventory; sets `fertilized_until_day = max(current, day + 2)` (active for day, day+1, day+2 inclusive). It is a **manual, agent-driven action** - nothing in the environment auto-applies fertilizer.
- **Fertilizer's crop effect** (line 786-787): a production event yields +2 units iff the plant was watered the previous day AND `fertilized_until_day >= current_day`; otherwise +1.
- **BUY_PRODUCT FERTILIZER** (lines 649-659): requires money >= price; the unit lands in the **shed** (capacity-gated, like every deposit path); market inventory decreases.
- **SELL** (lines 640-648): takes from the shed, credits money, adds market inventory (price > 1).
- **COLLECT_FERTILIZER** (lines 502-509): yields exactly 1 unit into the worker's inventory from an animal tile whose `fertilizer_available` flag is set; clears the flag.
- **Daily animal refresh** (line 818): `tile["fertilizer_available"] = True` for **every animal tile, every day, unconditionally** (independent of feeding, care, production schedule, or escape status).
- **End-of-day** (lines 865, 830-844): every worker's inventory is dropped into the shed (up to capacity, overflow discarded).

## 3. Animal -> fertilizer lifecycle

OBSERVED FACT (env source) + DIRECT MEASUREMENT (20-game data):

1. **What generates it**: each placed animal tile, via the daily `fertilizer_available = True` refresh.
2. **When**: set at the end-of-day refresh for the following day (available all of day d, starting with the day's first state).
3. **How much**: exactly 1 per animal per day (1 per COLLECT_FERTILIZER action, per flag).
4. **Depends on animal count**: YES - strictly 1 per animal-day. Measured: 204.1 animal-days/game (peak 9.9 animals, mean ~9.1 in the late game).
5. **Depends on feeding**: NO - the flag is set unconditionally. Feeding only affects the animal's product schedule, the care bonus, and escape prevention (lines 800-817); it does not affect fertilizer.
6. **Deterministic**: YES - 1 per animal-day, no RNG involved.
7. **When available**: the flag is available for the whole of day d; the collection must happen that day. If not collected, the flag is simply re-set next refresh - **uncollected fertilizer is discarded** (the flag is binary, no accumulation).
8. **Registry timing**: the collected unit enters the worker's inventory immediately (line 508), but only reaches the **shed registry at the end of that day** (`_drop_inventories_to_shed`, line 865). A day-d collection is visible in the shed only from day d+1's h0.
9. **Consumed automatically or manually**: manually, two ways - FERTILIZE actions (from the worker's carried inventory; the shed -> inventory path is the agent's own pickup logic) and SELL market orders (from the shed).
10. **Can it be sold**: YES - it is a PRODUCT; the agent sells it continuously (DIRECT MEASUREMENT: sells d3-29, 291.9 units/game avg).
11. **Are purchases necessary**: NO - see sections 6-7. The internal generation exceeds the demand in every regime.
12. **Does internal production satisfy the farm's demand**: YES, with structural surplus (section 6).

## 4. Fertilizer mass balance

DIRECT MEASUREMENT (20 seeds; opening, buys, sells, closing from the recorded shed/market; applied = 0 from the tile scans; collected inferred as the identity residual):

```
opening + collected + bought - applied - sold = closing
```

| seed | collected | bought | sold | closing | check |
|------|-----------|--------|------|---------|-------|
| 1 | 220.0 | 102 | 313 | 9 | 0+220+102-0-313 = 9 ✓ |
| 2 | 188.0 | 101 | 283 | 6 | ✓ |
| 3 | 176.0 | 102 | 275 | 3 | ✓ |
| 4 | 226.0 | 102 | 318 | 10 | ✓ |
| 5 | 189.0 | 102 | 287 | 4 | ✓ |
| 6 | 186.0 | 102 | 284 | 4 | ✓ |
| 7 | 207.0 | 78 | 274 | 11 | ✓ |
| 8 | 202.0 | 94 | 288 | 8 | ✓ |
| 9 | 177.0 | 102 | 273 | 6 | ✓ |
| 10 | 191.0 | 86 | 269 | 8 | ✓ |
| 11 | 188.0 | 102 | 288 | 2 | ✓ |
| 12 | 227.0 | 102 | 321 | 8 | ✓ |
| 13 | 190.0 | 102 | 288 | 4 | ✓ |
| 14 | 222.0 | 102 | 315 | 9 | ✓ |
| 15 | 212.0 | 103 | 306 | 9 | ✓ |
| 16 | 207.0 | 102 | 299 | 10 | ✓ |
| 17 | 186.0 | 101 | 283 | 4 | ✓ |
| 18 | 174.0 | 102 | 270 | 6 | ✓ |
| 19 | 220.0 | 102 | 314 | 8 | ✓ |
| 20 | 190.0 | 102 | 289 | 3 | ✓ |

**The identity reconciles exactly on all 20 seeds** (residual 0-1 unit, within recording granularity). Aggregate means: collected **198.9**, bought **99.5**, sold **291.9**, closing **6.6**, applied **0.0**.

The collected inference also cross-checks against the generation ceiling: 198.9 collected vs 204.1 max possible (animal-days) = **97.5% collection coverage** - the agent's collection system (priority-1 COLLECT_FERTILIZER jobs, `planner.py:131-132`) is nearly complete.

## 5. Agent purchase decision trace

The purchase's exact causal chain (code + measured behavior):

1. **Code**: `MarketEngine.build_orders` -> fertilizer engine (`src/economy.py:542-557`).
2. **Input state observed**: the **shed-only** fertilizer stock at the current hour (`fert_stock = shed.get("FERTILIZER", 0)`), `berry_plants`, the fertilizer price, money. The gate deliberately excludes the workers' carried inventory (comment: units carried by hands are "committed to the field").
3. **Forecast**: none. The gate is a level comparison against a static target - there is no demand forecast, no future-generation term, no sales term.
4. **Thresholds**: `FERT_BUY_FROM_DAY(10) <= day <= FERT_BUY_TO_DAY(24)`; `berry_plants > 0`; `price <= FERT_BUY_MAX_PRICE(99)`; `fert_stock < fert_target = min(40, max(4, berry_plants))` (~40 with the 45-berry field); `q = min(FERT_BUY_CAP(8), target - stock)`; money floor. Observed buys: d12-24 (not d10-11 - the d10-11 cash of ~$82-111 cannot clear the floor), 8/day near-cap, 99.5/game at ~$87.3 avg (DIRECT MEASUREMENT).
5. **Is animal-generated fertilizer included**: the current shed stock includes previously collected units, but the h0 decision sees the **pre-collection** state (collection lands in the shed only at the day's end - section 3.8) and there is **no term for the day's or future internal generation**. The engine's own comment documents the shed-only fix: counting the carried inventory "kept the gate permanently closed (0 buys across an 83-game run) because animal collection (2-4/day) masked the shed's true level" - the engine was *reversed* from inventory-inclusive to shed-only precisely to bypass the internal collection.
6. **Is the application demand included**: only through the static target (`min(40, berries)` - the Phase-13 design intent "stock the shed toward the berry field's demand"). The actual application rate (0) is not observed; the target assumes the stock will be consumed by applications that never happen.
7. **Is the expected sale considered**: no. The sell gate (`economy.py:594-601`) runs in the same `_sell` pass and independently sells everything beyond the reserve `fert_reserve = min(20, 2 + berry_plants//4)` (~13). **The buy target (40) exceeds the sell floor (13) - the two gates conflict by construction.**
8. **Registry timing**: yes - the h0 buy decision observes the pre-collection shed (stale by up to ~10 units/day), so the gate re-fires every morning against a stock that the afternoon's collection + the sell gate have drained.
9. **Projection error**: no. The projection's role is limited to `_reserve_qty` (a shed-occupancy cap on the buy quantity, `economy.py:393-405`); it is not the trigger. The Stage 3 coord projection's `_fert_buy_qty` (`projection.py:272-281`) is an exact **self-prediction mirror** of the engine's gate - it models the engine, it does not cause it.
10. **Intentional safety reserve**: the ~13-unit sell floor is the reserve; the engine's 40-unit target is *not* a reserve but a demand-stock assumption that is never realized.
11. **Ownership/architecture boundary**: YES - this is the root. The **market engine** (`economy.py`) stocks for a berry demand it assumes the **planner** (`planner.py:148-167`) will consume via FERTILIZE@5 ("field otherwise idle"); the priority-5 idle-fill never dispatches because the field is never idle, so the stock's purpose is never consumed and the sell gate re-exports it. Two layers with contradictory assumptions about the same resource.

**The answer to "why does the agent purchase": the agent purchases because the purchase engine targets a 40-unit shed stock sized for a berry application demand that (a) the planner never consumes (0 applications), (b) exceeds the sell gate's 13-unit floor, and (c) the internal animal generation (which the engine deliberately excludes) would cover anyway - so every bought unit is re-sold at a loss while the true environment provides ~204 units/game internally.**

## 6. Internal generation vs demand

DIRECT MEASUREMENT (generation) + DERIVED MECHANISM (demand):

| Quantity | Value | Class |
|---|---|---|
| Animal-days/game | 204.1 (178-231 across seeds) | DIRECT MEASUREMENT |
| Max generation | 1 per animal-day = 204.1/game | OBSERVED FACT (env) |
| Collected | 198.9/game (97.5% coverage) | DIRECT MEASUREMENT (identity) |
| Current application demand | 0/game (0 applications) | DIRECT MEASUREMENT |
| Full-coverage application demand | ~120-130/game (0.65-0.7 x 185 strawberry events/game) | DERIVED MECHANISM |
| Surplus vs full-coverage demand | ~74-84/game | DERIVED MECHANISM |
| Surplus vs current demand | ~199/game | DIRECT MEASUREMENT |

The full-coverage demand derivation: 185 strawberry production events/game (sold 183 + d29 end-yield ~2; the per-plant production is capped by `max_yield = 4`), each event needs a fertilized window; a FERTILIZE application covers ~1.5 events (3-day active window vs 2-day event interval), giving ~120-130 applications/game.

## 7. Purchase necessity analysis

- **Under the current behavior (0 applications): 100% of the 99.5 units/game purchased are unnecessary.** The bought stock is never consumed by its stated purpose; it is re-sold by the sell gate (DIRECT MEASUREMENT: the bought units are part of the 291.9/game sold; applied = 0).
- **Under a hypothetical full-coverage application regime: purchases would still be ~0.** Internal generation (~204) exceeds the full-coverage demand (~120-130). The buy engine's own target (40) is less than the daily internal generation (~10) - the internal system alone could refill a 40-unit stock in ~4 days.
- The purchase is **not** caused by a demand shortfall, a price-arbitrage opportunity (the price is falling), a projection error, or a safety reserve. It is caused by an **internal gate conflict plus a dead application path** (section 5.11).

## 8. Surplus analysis

- Structural internal surplus: ~74-84/game above the full-coverage demand; ~199/game above the current demand.
- The surplus is already monetized: the internal ~199 collected units are sold (DIRECT MEASUREMENT: sells d3-29 at the falling price series, ~$82.3 avg, ~$16.3k/game revenue from the internal share).
- The *bought* 99.5 units add sale revenue (~$8.2k) but at a **net loss**: bought at ~$87.3 avg (d12-24), sold at ~$82.3 avg (the price declines through the holding period) - **net round-trip loss ~$497/game** (DERIVED MECHANISM). The buys also tie ~$1.2-1.3k of capital in the shed stock (peak) and occupy 13-20/100 shed capacity mid-game, crowding toward the force-dump threshold.

## 9. Application analysis

- The application path is architecturally dead: FERTILIZE jobs exist at priority 5 ("field otherwise idle", `planner.py:148-167`) but never dispatch; `fertilized_until_day = -1` on every strawberry and melon tile in all 20 games (DIRECT MEASUREMENT).
- This report does **not** evaluate whether application is economically desirable (that is a separate question, per the mandate). What is established here: the application question is **independent of the purchase question** - the purchase is unnecessary regardless of whether application is ever implemented, because internal generation alone exceeds the full-coverage demand.

## 10. Twenty-seed evidence

- All 20 seeds: mass balance reconciles exactly (section 4); 0 applications (fertilized_until_day = -1 everywhere); buys 78-103 (mean 99.5) at ~$6.7-9.1k spend; sells 269-321 (mean 291.9) at ~$22.3-25.8k earned; closing shed fert 2-11 (mean 6.6); peak animals 8-12 (mean 9.9); animal-days 178-231 (mean 204.1); collected 174-227 (mean 198.9); collection coverage 97.5%.
- Daily time series (pooled over 20 seeds): animals rise 2.0 (d0) -> 9.9 (d29); shed fert hovers 4-20 (the sell floor ~13); buys 8/game/day d12-24 (160 pooled); sells 12-24/game/day d3-29 with spikes d17 (21.2) and d27 (23.8); fert price $100 -> $63.
- No seed shows any fertilizer shortage (no day where the shed + inventory + collection could not cover any realized demand; realized demand = 0).

## 11. Root cause classification

The fertilizer purchase is a **DERIVED MECHANISM** with three contributing causes, ranked:

1. **Gate conflict inside the market engine (PRIMARY)**: the buy target `min(40, berries)` (economy.py:552) exceeds the sell floor `min(20, 2+berries//4)` (economy.py:599). Every bought unit is re-sold; the engine and sell gate fight over the same stock by construction.
2. **Dead application path (co-equal primary)**: the engine stocks for a demand (`planner.py:148-167` FERTILIZE@5) that never dispatches; the stock's purpose is never consumed, so the only outlet is the sell gate.
3. **Stale registry view (secondary)**: the h0 buy decision sees the pre-collection shed (collection lands at the day's end); the engine's shed-only gate was deliberately designed to bypass the internal collection signal (economy.py:547-550), so the decision structurally ignores the ~10 units/day the animals provide.

The purchase is **not** a projection error (the projection only mirrors the engine's gate), **not** a demand shortfall (internal generation exceeds even full-coverage demand), and **not** a justified safety reserve.

## 12. Stage 3 boundary analysis

- No Stage 3 contract is implicated. The root cause sits in `MarketEngine` (economy.py buy/sell gates) and the planner's FERTILIZE scheduling - both Stage 4 (planner/execution-policy) scope.
- The Stage 3 coord projection's fertilizer model (`projection.py:272-281`) is a **self-prediction mirror** of the engine's gate: it reproduces the engine's behavior for the ledger. It is reflective, not causal; fixing the engine would update the mirror's inputs, not the projection's semantics.
- The projection's measured watering/yield path is consistent with the observed +1 events (no application), so no projection invariant is violated by the current behavior.
- **Verdict: no Stage 3 reopening is required or requested. If a future fix changes the engine's buy gate, the projection mirror (`_fert_buy_qty`) must be updated in lockstep - a maintenance obligation, not a semantics change.**

## 13. Economic impact

| Metric | Value | Class |
|---|---|---|
| Gross fertilizer spend | $8,683/game (99.5 units @ ~$87.3) | DIRECT MEASUREMENT |
| Net round-trip loss (bought fert re-sold at the falling price) | ~$497/game | DERIVED MECHANISM |
| Idle capital in the shed fert stock (peak) | ~$1.2-1.3k | DERIVED MECHANISM |
| Shed occupancy from the fert stock (mid-game) | 13-20 of 100 capacity | DIRECT MEASUREMENT |
| Internal surplus sales revenue (already captured) | ~$16.3k/game | DIRECT MEASUREMENT |
| Avoidable expenditure (if purchases removed) | ~$8.7k gross / ~$0.5k net + ~$1.2k capital + shed headroom | DERIVED MECHANISM |

The direct cash-flow effect is modest (~$500/game net) but the ~$8.7k gross is spent against the d12-24 window - the same window where the cash curve showed the tightest mid-game liquidity ($82 at d10, $2.8k at d14) - and the shed headroom is the scarce resource (the force-dump risk). The purchase is a structural misallocation, not a small rounding error.

## 14. Competing hypotheses

| Hypothesis | Verdict | Evidence |
|---|---|---|
| (User) Internal generation suffices; purchases unnecessary or substantially lower | **A. PROVEN** | Generation ~204 vs demand 0 (current) / ~120-130 (full coverage); purchases never consumed; mass balance exact |
| Purchase is a projection error | FALSE | Projection is a self-prediction mirror; the trigger is the level-comparison gate, not the projection |
| Purchase is an intentional safety reserve | FALSE (partially) | The sell floor (~13) is the reserve; the 40-unit target is a demand-stock assumption, not a reserve |
| Purchase exploits a price arbitrage | FALSE | Price falls monotonically; buy-then-sell loses ~$5/unit |
| Purchase is caused by an application demand | FALSE | Applications = 0; the engine's target is a static assumption, not a measured demand |
| Purchase is caused by stale registry timing alone | FALSE (secondary) | Contributes, but the gate conflict + dead application path would cause purchases even with perfect timing |

## 15. Final verdict

**The agent is economically and semantically misunderstanding the fertilizer lifecycle.** It purchases 99.5 units/game at ~$87.3 to stock a shed toward a berry demand that is (a) never consumed by the application path (0 applications), (b) already covered by the internal animal generation (~204/game, 97.5% collected), and (c) contradicted by its own sell gate (floor ~13 < target 40). Every purchased unit is re-sold at a loss into a falling market. The correct dependency order is established:

1. **Fertilizer generation is sufficient** (PROVEN - internal ~204/game > full-coverage demand ~120-130).
2. **Fertilizer purchasing is unnecessary** (PROVEN - 100% of current purchases are round-tripped).
3. **Fertilizer application remains a separate economic decision** (NOT evaluated here - it must be assessed independently, but its funding does not require purchases).

The +$30-40k application ceiling from the previous report is **not treated as actionable**; the binding finding of this investigation is the purchase's root cause.

## 16. Recommended next action

No implementation is proposed or authorized. The natural next step, pending separate authorization, would be a **validation work package** (WP-FERT1) that:

1. Removes/neutralizes the fertilizer purchase engine (economy.py:542-557) in an isolated A/B harness - 20 seeds, all other behavior identical.
2. Verifies: no application regression (unchanged), sell volumes collapse to the internal ~199, net cash improves by ~$500/game, mid-game cash frees up ~$8.7k of gross flow, shed headroom improves by ~13-20/100, projection self-prediction (`_fert_buy_qty`) updated in lockstep, entry-control counters and benchmark unaffected.
3. Optionally measures the shed-headroom benefit (the force-dump frequency) and the application-decision question separately.

STOPPING here per mandate. Awaiting review and separate authorization.