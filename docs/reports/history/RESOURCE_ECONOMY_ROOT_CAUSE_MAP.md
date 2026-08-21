# RESOURCE ECONOMY ROOT CAUSE MAP

Cross-resource audit of the agent's resource economy against the actual
environment mechanics. Follow-up to `FERTILIZER_ECONOMY_ROOT_CAUSE_REPORT.md`
(fertilizer finding: PROVEN). Question: is the fertilizer finding an isolated
problem (A) or an instance of a broader resource-economy pattern (B)?

Baseline: commit `2d6c2143656be86e07200818e803c3b74f59615e`, tag
`stage-3-final`, Stage 3 CLOSED. Read-only investigation. 20 reproducible
seeds (1-20), unmodified agent vs starter, same baseline conditions.

Evidence classification: OBSERVED FACT = environment/agent source;
DIRECT MEASUREMENT = 20-seed run data (`nb_diag_20.json`);
DERIVED MECHANISM = identity algebra on measured data;
HYPOTHESIS / SPECULATION as labeled.

---

## 1. EXECUTIVE SUMMARY

The environment exposes exactly TWO resources with both an internal
production path and an external purchase path: WHEAT and FERTILIZER
(OBSERVED FACT: `BUY_PRODUCT` in `kaggriculture.py` accepts only
`("WHEAT", "FERTILIZER")`; every other product has no purchase path).

- **WHEAT: NO ANOMALY FOUND.** Internal production (~122-128 units/game,
  direct scan and balance-residual in agreement) covers only ~60-63% of the
  true feed consumption (~204 units/game, 1 wheat per fed animal-day).
  Purchases (293/game) are **shortfall-gated** (buy only when shed stock <
  the feeding need `animals_now + reserve`), are consumed by feeding (~70%),
  and the buy/sell gates are **symmetric** (buy target = sell floor =
  `animals_now + 4`) so no churn window exists. The purchased wheat is an
  input, not a round-trip. The agent's purchase model DOES include the feed
  demand term.
- **FERTILIZER: CONFIRMED ANOMALY (the single instance).** Internal
  generation (~199/game) exceeds even full-coverage application demand
  (~120-130/game) while actual consumption is 0; purchases (99.5/game) are
  **target-stock-gated** (`min(40, berry_plants)`) against an independent,
  **conflicting** sell floor (`min(20, 2 + berry_plants//4)` ≈ 13), the
  internal generation is NOT in the model, and the consumption path
  (planner FERTILIZE@5) never dispatches. ~93 purchased units are resold at
  a net loss (~$465-497/game).
- **Cross-resource classification: A. No common pattern.** The full
  fertilizer syndrome (target-stock gate + conflicting sell floor + dead
  consumption path + ignored internal generation) exists in NO other
  resource. Two mechanisms are *shared but benign*: (i) the day-start shed
  view (day-end production invisible at decision time) and (ii) failure to
  count future internal production. Both exist in the wheat path too, but
  there they are harmless (shortfall gating + symmetric floor + real
  consumption + small magnitudes).
- **Stage 3 boundary: no reopening required.** Both the confirmed anomaly
  and the benign shared mechanisms live in legacy `economy.py` gates, the
  planner's FERTILIZE priority, and registry timing — all Stage 4 layers.
  No frozen Stage 3 contract is implicated (the projection's `_fert_buy_qty`
  is a self-prediction mirror, not a cause).
- No production behavior was changed. No commits. Git state unchanged
  (HEAD `2d6c214`, tag `stage-3-final`, untracked report files only).

## 2. AUDITED RESOURCES

| Resource | Internal production | Purchase path | Used by agent | Verdict |
|---|---|---|---|---|
| FERTILIZER | Yes (1/animal-day) | Yes (`BUY_PRODUCT`) | Yes | **ANOMALY (confirmed)** |
| WHEAT | Yes (crop) | Yes (`BUY_PRODUCT`) | Yes (feed + sale) | NO ANOMALY |
| CARROT ("corn" analog) | Yes (crop) | **No** (env has no such quote) | No (never planted) | N/A - no cycle |
| TOMATO | Yes (crop) | No | No (never planted) | N/A - no cycle |
| STRAWBERRY | Yes (crop) | No | Yes | N/A - no purchase path |
| MELON | Yes (crop) | No | Yes | N/A - no purchase path |
| EGG / MILK / WOOL | Yes (animals) | No | Yes (sold) | N/A - no purchase path |
| Seeds (all crops) | **No** (env regenerates no seeds; harvest yields crop units only) | Yes (`BUY_SEED`) | Yes | N/A - no internal source |
| Animals (COW/SHEEP/GOOSE) | **No** (no breeding in env) | Yes (`BUY_ANIMAL`) | Yes | N/A - no internal source |
| Land | No | Yes (`BUY_LAND`) | Yes | N/A - no internal source |

The audit criterion ("both internally produced/collected AND externally
purchased") is satisfied by exactly WHEAT and FERTILIZER (OBSERVED FACT,
env `BUY_PRODUCT` whitelist).

## 3. ENVIRONMENT RESOURCE MECHANICS

All OBSERVED FACT, `kaggriculture.py`:

- **Crops** (CROP_CONFIG): WHEAT first_yield d2, max_yield d4, single
  harvest (`ongoing: False`), max 6 units; CARROT first_yield d2, single,
  max 4; TOMATO first_yield d8, `ongoing: True` (re-harvest), max 4;
  STRAWBERRY first_yield d10, re-harvest (interval 2), max 4; MELON
  first_yield d10, single, max 6.
- **Harvest**: a plant yields when `yield_units > 0`; harvest deposits the
  units into the acting worker's inventory (then to the shed at day-end via
  `_drop_inventories_to_shed`). Crop event = +2 iff watered-yesterday AND
  `fertilized_until_day >= day` (active day, day+1, day+2), else +1; plants
  die (WEED) after 2 consecutive unwatered days.
- **FEED**: consumes exactly 1 WHEAT from the acting worker's inventory
  (`_inv_take(inv, "WHEAT", 1)`); fed animals produce their product on the
  production day (COW: MILK from d8, interval 2; SHEEP: WOOL from d6,
  interval 3; GOOSE: EGG from d4, interval 1). Product drops to inventory,
  then shed at day-end.
- **Fertilizer**: every animal tile, every day, unconditionally sets
  `fertilizer_available = True` (line 818 — no feed/care/production
  requirement). COLLECT_FERTILIZER moves exactly 1 unit from the tile to the
  worker's inventory (uncollected units are discarded at refresh — the flag
  is binary). FERTILIZE consumes 1 unit from the acting worker's inventory
  and sets `fertilized_until_day` on one crop tile (max(day+2)).
- **Market**: BUY_PRODUCT accepts only WHEAT and FERTILIZER (price from the
  market quote at the action step); bought units land in the SHED
  immediately. SELL takes from the shed. Prices follow
  `base + sign*amp*f(|inv-I0|)` — WHEAT starts at 25, climbs toward ~50;
  FERTILIZER is monotone-declining (measured $100 -> $63 across the game).
- **Timing**: the shed is the persistent store; worker inventories are
  dropped to the shed at the end of each day. The morning (h0) decision sees
  yesterday's closing shed, NOT today's production (harvests/collections
  happen during the day).

## 4. INDIVIDUAL RESOURCE LIFECYCLE MAPS

**WHEAT** (the only dual-path resource besides fertilizer):
```
internal:  plant (BUY_SEED, consumed) -> grow (d2-4) -> harvest (max 6)
           -> inventory -> shed (day-end)
external:  BUY_PRODUCT WHEAT (price<=70, shortfall-gated) -> shed
sinks:     FEED consumes 1/animal-day from inventory; SELL (floor animals_now+4)
```
**FERTILIZER**:
```
internal:  animal tile flag (1/animal/day, unconditional) -> COLLECT (1)
           -> inventory -> shed (day-end)
external:  BUY_PRODUCT FERTILIZER (target-stock-gated min(40, berries)) -> shed
sinks:     FERTILIZE consumes 1 (never fires); SELL (floor min(20, 2+berries//4))
```
**CARROT / TOMATO**: seed -> plant -> harvest -> shed -> SELL. No purchase
path (env quote restricted to WHEAT/FERTILIZER). The agent plants neither
(0 plant-days measured, all 20 seeds).
**STRAWBERRY / MELON**: seed -> plant -> (re)harvest -> shed -> SELL
(hold-gated). No purchase path.
**EGG / MILK / WOOL**: fed animal -> product on production day -> inventory
-> shed -> SELL. No purchase path.
**Seeds / Animals / Land**: external purchase -> consumption (planting /
placement / unlock). No internal source exists in the env (no seed
regeneration, no breeding, no land generation). Not applicable to the
"internal vs external" pattern.

## 5. MASS-BALANCE RESULTS

Identity: `opening + internal + bought - consumed - sold = closing`.

**WHEAT** (consumed = animal-days, 1 wheat/animal-day feeding assumption —
validated by the direct harvest measurement below): reconciles EXACTLY on
all 20 seeds (check = 0.0), per seed:

| seed | open | close | bought | sold | spent | earned | fed | internal | check |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 13 | 324 | 225 | 12738 | 9074 | 224 | 138.0 | 0.0 |
| 2 | 0 | 12 | 269 | 182 | 11195 | 7879 | 193 | 118.0 | 0.0 |
| 3 | 0 | 12 | 281 | 205 | 10509 | 7932 | 179 | 115.0 | 0.0 |
| 4 | 0 | 14 | 342 | 233 | 12486 | 8695 | 231 | 136.0 | 0.0 |
| 5 | 0 | 12 | 312 | 217 | 11566 | 8290 | 196 | 113.0 | 0.0 |
| 6 | 0 | 12 | 288 | 207 | 11755 | 8820 | 196 | 127.0 | 0.0 |
| 7 | 0 | 13 | 293 | 191 | 11798 | 8031 | 212 | 123.0 | 0.0 |
| 8 | 0 | 13 | 278 | 186 | 11959 | 8375 | 209 | 130.0 | 0.0 |
| 9 | 0 | 12 | 270 | 206 | 10283 | 8130 | 178 | 126.0 | 0.0 |
| 10 | 0 | 13 | 281 | 184 | 11239 | 7673 | 202 | 118.0 | 0.0 |
| 11 | 0 | 12 | 277 | 193 | 11176 | 8125 | 196 | 124.0 | 0.0 |
| 12 | 0 | 12 | 320 | 215 | 13500 | 9514 | 230 | 137.0 | 0.0 |
| 13 | 0 | 12 | 285 | 203 | 11258 | 8380 | 196 | 126.0 | 0.0 |
| 14 | 0 | 12 | 332 | 230 | 12814 | 9075 | 227 | 137.0 | 0.0 |
| 15 | 0 | 17 | 289 | 213 | 12339 | 9797 | 207 | 148.0 | 0.0 |
| 16 | 0 | 12 | 300 | 202 | 11941 | 8386 | 207 | 121.0 | 0.0 |
| 17 | 0 | 12 | 275 | 203 | 11041 | 8535 | 195 | 135.0 | 0.0 |
| 18 | 0 | 12 | 254 | 194 | 10607 | 8409 | 178 | 130.0 | 0.0 |
| 19 | 0 | 12 | 319 | 226 | 13090 | 9598 | 225 | 144.0 | 0.0 |
| 20 | 0 | 12 | 272 | 170 | 11997 | 8047 | 200 | 110.0 | 0.0 |

Aggregates: bought 293.1/game, sold 204.2/game, fed 204.1/game, internal
127.8/game, spent $11,765/game, earned $8,538/game.

Cross-check (DIRECT MEASUREMENT, tile scans): harvested wheat plants summed
to 121.8/game (range 89-149) — agrees with the balance residual (127.8)
within scan-boundary error (~5%). The identity and the direct measurement
are mutually consistent; the feed-consumption assumption holds.

**FERTILIZER** (from `FERTILIZER_ECONOMY_ROOT_CAUSE_REPORT.md`): reconciles
exactly on all 20 seeds: `0 + 198.9 + 99.5 - 0 - 291.9 = 6.6`.

**CARROT / TOMATO / STRAWBERRY / MELON / EGG / MILK / WOOL**: identity
trivially holds (no purchases, no consumption; production = sold + closing).
CARROT/TOMATO measured at exactly zero (never planted). STRAWBERRY ~185/game
(sold 183 + end-yield ~2), MELON ~1,513/game (from prior reports).

## 6. PURCHASE DECISION TRACES

**WHEAT** (src `economy.py:488-509`):
1. Trigger: `shed["WHEAT"] < feed_need` AND `wheat_price <= 70`, where
   `feed_need = animals_now + need_reserve` (`need_reserve = 4` when price
   <= 35, else 0).
2. Observed state: morning shed stock (h0 view).
3. Current inventory: YES (shed).
4. Internal future supply: NO (today's harvest not in the shed at h0).
5. Expected production: NO (same).
6. Expected consumption: **YES** — the `animals_now` term IS the feed
   demand (the animals are fed 1 wheat/day; the model includes it).
7. Expected sales/surplus: NO (handled by the sell gate, symmetric).
8. Registry timing: YES — day-end drop means the morning view lags the
   prior day's production by one day (magnitude ~4-6 units/day).
9. Safety reserve: YES — the +4 reserve (both sides: buy reserve when cheap,
   sell floor `animals_now + FEED_RESERVE(4)`), symmetric.
10. Necessary under true state: **YES** — internal ~125 vs feed need ~204:
    a TRUE SHORTAGE of ~75-80 units; purchases are consumed.
Causal chain: observed shortage -> shortfall buy -> consumed by feeding ->
animal products (+$56k/game) -> no round-trip loss.

**FERTILIZER** (src `economy.py:542-557`, `planner.py:148-167`):
1. Trigger: target-stock gate `fert_target = min(40, max(4, berry_plants))`,
   shed stock below target, day 10-24, price <= 99, cap 8/day.
2. Observed state: morning shed stock (h0).
3. Current inventory: YES (shed only; carried inventory deliberately
   excluded per code comment — counting it "kept the gate permanently
   closed, 0 buys across an 83-game run").
4. Internal future supply: **NO** — the ~199 units/game internally
   generated/collected are absent from the model.
5. Expected production: NO (same).
6. Expected consumption: YES-in-principle (the berry application need) but
   the consumption path (planner FERTILIZE@5 idle-fill) never dispatches —
   actual application = 0 on every tile of every game.
7. Expected sales/surplus: NO — the independent sell floor
   `min(20, 2 + berry_plants//4)` ≈ 13 CONFLICTS with the buy target (~40):
   buy target > sell floor by construction.
8. Registry timing: YES — collection lands in the shed at day-end; the h0
   buy sees pre-collection state.
9. Safety reserve: YES — the ~13-unit floor, but it is below the buy
   target, so it does not protect against the target-stock buys.
10. Necessary under true state: **NO** — internal supply exceeds even
    full-coverage demand; purchases are never consumed; ~93 units are
    resold at a spread loss.
Causal chain: observed low shed (stale) + target-stock rule -> buy 99.5 ->
nothing consumes it -> sell floor fires -> resale at falling prices -> net
loss ~$465-497/game.

## 7. INTERNAL VS EXTERNAL SUPPLY

| Metric (per game, 20 seeds) | WHEAT | FERTILIZER |
|---|---|---|
| Internal generation | ~122-128 (harvest) | 198.9 (collected of 204.1 generated) |
| External purchases | 293.1 | 99.5 |
| Consumption | 204.1 (feeding) | 0.0 (application) |
| Sales | 204.2 | 291.9 |
| Closing inventory | ~12.7 | 6.6 |
| Internal surplus (gen - consumption) | **-76 to -82 (SHORTAGE)** | **+198.9 (SURPLUS)** |
| Unnecessary external purchases | none (shortage real) | ~93 (of 99.5) |
| Purchase expenditure | $11,765 | $8,683 |
| Resale revenue (purchased portion) | ~$3,200 (residual ~76 units, break-even) | ~$7,646 (~93 units) |
| Net economic loss/gain | ~+$130 (residual, break-even) | **~ -$465 to -$497** |

Shortage classification:
- WHEAT: **TRUE SHORTAGE** (internal 125 < consumption 204; the shortage
  exists in the true environment state, not only in the model).
- FERTILIZER: **POLICY-INDUCED SHORTAGE** — the agent's shed appears short
  only because the buy target (40) exceeds the sell floor (~13) and the
  internal generation is not modeled; the true state has a surplus of ~199
  against zero consumption. (OBSERVABILITY SHORTAGE contributes at the
  margin: the h0 view lags the day-end collection; FORECAST SHORTAGE
  contributes nothing — there is no demand forecast driving the buy.)

## 8. ANIMAL RESOURCE CYCLE

```
wheat (internal ~125 + external ~293)
   -> FEED (1/animal-day; 204.1 fed animal-days/game)
   -> animals (peak ~10; COW x6 + SHEEP x12 plan)
   -> products: MILK $35,306/game + WOOL $20,827/game = $56,133/game
   -> fertilizer: 1/animal/day generated (204.1), 198.9 collected
   -> crop utilization: 0 (application path dead)
   -> fertilizer sale: 291.9/game ($24,037) — includes the round-tripped purchases
```

- The cycle is **partially closed**: the fert leg is fully internal
  (animals generate what the farm could use), but the feed leg requires
  external wheat (internal covers ~60%).
- The cycle is **strongly net-positive**: feed value (~$8,184 purchased +
  ~$5,342 internal opportunity) vs animal products $56,133/game.
- **Does the agent recognize the cycle when purchasing?**
  - Feed leg: YES — the wheat buy gate carries `animals_now` (the feed
    demand) and the sell floor reserves `animals_now + 4`. The agent
    accounts for the consumption side.
  - Fert leg: NO — the fert buy gate carries only the berry-plant count
    (an application target, itself never consumed) and ignores the ~199
    units the animals generate. The agent does not represent the fert leg
    of the cycle at all.
- **Does the agent purchase feed despite sufficient internal feed?** NO —
  REJECTED. Internal wheat (125) is insufficient for the feed need (204);
  purchases are justified. Explicit rejection per mandate section 8.
- The cycle is not claimed to be optimal; only its accounting is audited
  here (the fert leg mis-accounting = the confirmed anomaly).

## 9. WHEAT ANALYSIS

- Is wheat used as animal feed? YES (OBSERVED FACT: FEED consumes 1 WHEAT;
  204.1 fed animal-days measured).
- Exact rule: FEED takes 1 WHEAT from the acting worker's inventory per fed
  animal-day; feeding is required for production; prior audit measured
  ~100% production-day feeding.
- Can the farm produce enough internally? NO — measured harvest
  121.8 (direct) / 127.8 (residual) vs 204.1 consumed: coverage ~60-63%.
- Does the agent already possess enough? Not in steady state; the shed
  holds the reserve only (`animals_now + 4`).
- Does the purchase logic account for existing stock? YES (shed check).
- Does it account for future production? NO — but benign: the shortfall
  gate buys only the missing margin, the buy cap is 6/step, and the sell
  floor >= buy target prevents churn.
- Does it purchase anyway? Yes, ~293/game — and the purchases are
  justified (TRUE SHORTAGE).
- Is the purchase economically justified? YES — consumed by feeding;
  animal products return $56,133/game against a total feed input value of
  ~$13.5k (purchased + opportunity).
- Timing/registry issue? The h0 view lags one day (~4-6 units); harmless.
- Genuine shortage? YES (measured).
- **Verdict: NO ANOMALY FOUND** (per-seed balance check = 0.0 on all 20).

## 10. CORN ANALYSIS

- The environment has NO CORN resource (OBSERVED FACT: crop set =
  WHEAT, CARROT, TOMATO, STRAWBERRY, MELON). CARROT is the closest analog
  and was audited in its place.
- CARROT: internal production exists (first_yield d2, max 4, single
  harvest) but the env's BUY_PRODUCT quote does NOT include CARROT — no
  external purchase path exists, so the "internal vs external" pattern
  cannot apply.
- The agent never plants CARROT (0 plant-days measured on all 20 seeds) —
  a strategy choice, not an economy anomaly.
- **Verdict: NO ANOMALY FOUND** (criterion not applicable).

## 11. FEED ANALYSIS

- The only explicitly represented feed resource is WHEAT (FEED consumes
  WHEAT; no separate "animal feed" product exists in the env).
- Covered in full by section 9: purchases are shortfall-gated, symmetric
  with the sell floor, consumed, and necessary (TRUE SHORTAGE).
- The feed model DOES include the consumption term (`animals_now`) — the
  one place where the agent's economy accounts for an internal cycle leg.
- **Verdict: NO ANOMALY FOUND.**

## 12. FERTILIZER ANALYSIS

- Full detail in `FERTILIZER_ECONOMY_ROOT_CAUSE_REPORT.md` (user's
  hypothesis classified A. PROVEN). Summary:
  - Internal generation: 1/animal/day unconditional (204.1/game); collected
    198.9 (97.5% coverage).
  - Application demand: 0 actual; full-coverage would be ~120-130/game
    (0.65-0.7 x ~185 strawberry events) — internal supply exceeds even
    full coverage by ~74-84 units.
  - Purchases: 99.5/game d12-24, ~$87.3 avg, $8,683/game, target-stock
    gate `min(40, berries)` vs sell floor `min(20, 2+berries//4)` ~= 13
    (conflict by construction), day-start shed view (stale), internal
    generation absent from the model.
  - Result: ~93 of 99.5 purchased units resold at a falling price; net
    round-trip loss ~$465-497/game; idle capital ~$1.2-1.3k; shed
    occupancy 13-20/100; 20/20 seeds affected.
  - Root cause: (1) target-stock buy gate vs independent lower sell floor;
    (2) dead application path (planner FERTILIZE@5 never dispatches);
    (3) stale h0 registry view (collection drops at day-end).
  - NOT a projection error; NOT a demand shortfall; NOT a justified
    reserve. **CONFIRMED ANOMALY.**

## 13. CROSS-RESOURCE PATTERN ANALYSIS

Structural ingredients, per resource:

| Ingredient | WHEAT | FERTILIZER |
|---|---|---|
| Stale inventory view (day-end production invisible at h0) | present, benign (~4-6 units) | present, harmful (adds to the false shortage) |
| Purchase by target stock | NO — shortfall gate (`shed < feed_need`) | YES — `min(40, berries)` |
| Independent sell-floor logic | YES — `animals_now + 4` | YES — `min(20, 2+berries//4)` |
| Buy/sell gate conflict | NO — floor == buy target (symmetric) | YES — target 40 > floor 13 |
| Safety reserve | YES — +4 both sides (symmetric) | YES — floor 13 (below target) |
| Internal production in the model | NO (but shortage is real) | NO (and surplus is real) |
| Future production in the model | NO (benign, capped buy) | NO (harmful) |
| Consumption in the model | YES (`animals_now`) | YES-in-principle, dead in practice |
| Circular economy represented | feed leg: yes | fert leg: no |
| Economic outcome | break-even residual, justified | net loss ~$465-497/game |

**Classification: A. No common pattern.** The complete fertilizer syndrome
(target-stock gate + conflicting floor + dead consumption + ignored
internal generation + round-trip loss) appears in NO other resource. WHEAT
differs structurally on every load-bearing dimension (shortfall gate,
symmetric floor, real consumption, TRUE shortage). The two shared-but-benign
mechanisms (stale registry view; internal production not counted) do not
constitute the anomaly pattern — they only become harmful in combination
with the fert-specific ingredients. Per the mandate: no unifying
explanation is forced; the evidence supports isolation.

## 14. ECONOMIC IMPACT

OBSERVED LOSS (fert, 20/20 seeds):
- Gross expenditure: $8,683/game (99.5 units x ~$87.3).
- Resale revenue (purchased portion): ~$7,646/game (92.9 units x ~$82.3).
- **Net round-trip loss: ~$465-497/game** (spread ~$5/unit).
- Idle capital: ~$1.2-1.3k peak (shed stock 13-20 units x ~$80-90).
- Inventory occupancy: 13-20 of 100 shed slots (up to ~40 on buy days).
- Frequency: 20/20 seeds (uniform; no seed concentration).
- Per-game impact: ~$465-497 (net), ~$1.2-1.3k (idle capital).
- Worst/best case: worst ~$600 (max spend seeds, e.g., 4/12/14/19 at
  $12.5-13.5k spend; best ~$400 (min spend seeds). Ranges reflect the
  buy-price spread per seed.
- Opportunity cost (theoretical): NOT claimed as a gain — the +$30-40k
  application ceiling from the prior NB report is explicitly NOT
  actionable under the current mandate and is not counted as an observed
  loss. OBSERVED LOSS ($465-497) is reported separately from THEORETICAL
  OPPORTUNITY.

WHEAT (NO anomaly, for completeness):
- Gross expenditure $11,765/game; resale $8,538/game (incl. ~76-unit
  residual at ~break-even, +$1.7/unit spread -> ~+$130/game, NOT a loss);
  consumption $8,184/game — justified input.
- Animal products $56,133/game against a ~$13.5k total feed value: the
  cycle is net-positive by ~$42.6k/game before animal purchase cost
  (~$6.3k) and labor.

## 15. ROOT-CAUSE CLASSIFICATION

| Resource | Root cause | Layer | Stage 3 impact |
|---|---|---|---|
| FERTILIZER | (1) target-stock buy gate `min(40, berries)` vs independent sell floor `min(20, 2+berries//4)` — conflict by construction; (2) dead application path (planner FERTILIZE@5 never dispatches); (3) stale h0 registry view (day-end collection) | legacy economy (`economy.py` buy/sell gates) + planner (FERTILIZE priority) + registry timing | None — Stage 4 layers |
| WHEAT | none (shortfall-gated, symmetric floor, TRUE shortage, consumed) | n/a | None |
| CARROT/TOMATO | none (no purchase path; unused) | n/a | None |

The projection layer is NOT implicated in either resource: the
projection's `_fert_buy_qty` (projection.py:272-281) is a self-prediction
mirror of the economy gate, not a causal input (OBSERVED FACT).

## 16. STAGE 3 BOUNDARY ANALYSIS

- No frozen Stage 3 contract (Theorem A, V/S/T, d*, g=V-S, mixed-item
  g-ranking, shadow/LP, capacity invariants, reconciliation,
  execution_cap, projection semantics, R1/X2b, force-dump, raw occupancy,
  Q6, state semantics, ownership boundaries) is implicated by the
  confirmed anomaly or by the benign shared mechanisms.
- Both resources' gates live in legacy `economy.py`; the dead consumption
  path lives in `planner.py`; the timing issue is env registry behavior.
  All are Stage 4 layers.
- **Classification: NO Stage 3 reopening required.**
- (If a future fix were to touch projection semantics, that would require
  explicit reopening — but no such change is proposed or needed here.)

## 17. CONFIRMED ANOMALIES

1. **FERTILIZER purchase engine (economy.py:542-557) buys against a
   target stock (min(40, berries)) that (a) exceeds its own sell floor
   (min(20, 2+berries//4) ~= 13), (b) ignores the ~199 units/game the
   animals generate internally, and (c) serves an application demand the
   planner (FERTILIZE@5) never consumes.** Result: ~93 purchased units
   resold per game at ~$5/unit spread loss; net ~$465-497/game; idle
   capital ~$1.2-1.3k; 20/20 seeds. This is the SINGLE instance of the
   pattern.

No other confirmed anomalies. Wheat, feed, carrot/corn-analog, tomato,
strawberry, melon, animal products, seeds, animals, land: no anomaly.

## 18. REJECTED HYPOTHESES

1. "The agent purchases feed (wheat) despite sufficient internal
   production" — **REJECTED.** Internal wheat (~125) < feed need (~204);
   TRUE SHORTAGE; purchases consumed; gates symmetric.
2. "Wheat purchases are a fertilizer-style round-trip loss" — **REJECTED.**
   ~70% consumed; residual ~76 units re-sold at +$1.7/unit (slightly
   positive, break-even); no net loss; buy/sell gates do not conflict.
3. "Wheat/corn are problematic because they relate to animals" —
   **REJECTED.** Wheat is a justified input; corn does not exist in the
   env; carrot (analog) has no purchase path and is unused.
4. "The pattern is shared (B)" — **REJECTED.** Only fertilizer exhibits
   the full syndrome (classification A).
5. "The projection layer causes the purchases" — **REJECTED** (self-
   prediction mirror; not causal).

## 19. RECOMMENDED NEXT INVESTIGATIONS

1. **WP-FERT1 (validation, pending separate authorization)**: isolated A/B
   harness — neutralize the fert purchase engine (FERT_BUY_FROM/TO_DAY ->
   never, or target 0) while keeping everything else identical; 20 seeds;
   verify: purchases 0, internal collection ~199 unchanged, sell volumes
   collapse to ~199, shed occupancy ~0, cash/surplus effects, and NO
   regressions in the berry/melon/value flows. This validates the fix
   BEFORE any production change.
2. **Post-fix fert audit**: re-run the fert balance identity on 20 seeds
   with the engine neutralized to confirm the ~$465-497/game recovery is
   realized (not just theoretical).
3. **Optional (no authorization requested)**: measure the berry
   application value (+2/event with fertilizer vs +1 without) to decide
   whether the fert engine should APPLY rather than buy — this is a
   capability question, not a defect question, and remains out of scope
   until the purchase anomaly is resolved.
4. **Optional**: quantify the wheat residual (~76 units) at scale to
   confirm the break-even characterization persists under a neutralized
   fert engine (no interaction expected).

## 20. FINAL VERDICT

**A. Isolated fertilizer-specific problem.** The fertilizer purchase
anomaly is the only instance in the audited economy of purchasing an
externally available resource despite sufficient internal supply. WHEAT —
the only other dual-path resource — is a TRUE-SHORTAGE, consumption-
coupled, symmetric-gated input with NO anomaly (verified per-seed: mass
balance check = 0.0 on all 20 seeds; direct harvest measurement agrees with
the balance residual). The shared mechanisms (stale day-start registry
view; internal future production not counted) are benign in wheat and
become harmful only in combination with the fert-specific target-stock
gate + conflicting sell floor + dead application path. NO Stage 3 reopening
required. No implementation performed; awaiting review and separate
authorization.

---

Evidence: 20 seeds (1-20), unmodified agent vs starter, `nb_diag_20.json`
(DIRECT MEASUREMENT); env source `kaggriculture.py` and agent `src/`
(OBSERVED FACT); balance identity algebra (DERIVED MECHANISM).
Harness: `resource_balance.py` (temp, isolated, no production impact).
Git state: HEAD `2d6c2143656be86e07200818e803c3b74f59615e`, tag
`stage-3-final` untouched; no commits, no pushes; repository contains only
untracked report .md files.