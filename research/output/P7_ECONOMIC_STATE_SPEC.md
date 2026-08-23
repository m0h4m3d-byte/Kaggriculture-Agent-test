# P7 Economic State Specification

**Status:** READ-ONLY, defensible joint state (C.7), no V

## Verdict

- **DEFENSIBLE JOINT ECONOMIC STATE — not proven minimal, but removing any component not proven safe**
- Production+Portfolio+Market+Temporal must stay together until proven safe to remove.

## EconomicState fields

| Field | Source | Class | Semantic | Relevance | Uncertainty |
|---|---|---|---|---|---|
| crop_composition | tiles_sparse crop counts | OBSERVED | CROPS max_yield_day/first_yield_day dete | determines remaining harvests | low — exact at hour 0 |
| planted_tiles | tiles_sparse positions | OBSERVED | field capacity + location for yield | PLANT feasibility + yield | low |
| maturity_age | day - planted_day | DERIVED | age determines yield window (kaggricultu | harvest eligibility | low |
| yield_units | tiles_sparse yield_units | OBSERVED | current harvestable amount | immediate HARVEST value | low |
| fertilization | fertilized_until_day | OBSERVED | bonus +1 if watered during window (kaggr | yield bonus | low |
| production_deadlines | max_lifespan_step | DERIVED | decay after max_lifespan | horizon for harvest | low |
| cash | farms[0].money hour 0 | OBSERVED | LAND 1000/2000/4000, seed 10/100, hire f | BUY legality | low |
| shed_composition | private.shed hour 0 | OBSERVED | capacity 100, overflow at EOD | SELL/HARVEST feasibility + realization | low at hour 0, intraday unknown |
| seed_inventory | private.seeds hour 0 (A1) | OBSERVED | PLANT requires seed | L1 legality — blocking | low (now observed) |
| field_capacity | unlocked_quadrants *25 | DERIVED | NW 25 + NE/SW/SE 25 each | PLANT feasibility | low |
| animal_feed_state | animals, fed_today, consecutive_unfed | OBSERVED | 2 misses → escape, 1 wheat/day | FEED legality | low |
| current_prices | market.prices hour 0 | OBSERVED | MARKET_PARAMS base/I0/T + price(inv) | SELL value | low |
| market_inventory | market.inventory | OBSERVED | price = f(inventory), town consumes | price evolution | low |
| sell_mechanics | B1: cap 10/player/turn, order matters, per-unit price, overflow EOD | DERIVED (code) | kaggriculture.py:538-615 deterministic | SELL realization | low — deterministic |
| day_hour | obs.day/hour | OBSERVED | 30 days *24, liquidation 27 | horizon | low |
| remaining_horizon | derived (29-day)*24 | DERIVED | remaining turns for maturity | PLANT requires 4-16 days | low |
| maturity_deadlines | planted_day + max_yield_day | DERIVED | harvest window | temporal feasibility | low |

## Outside EconomicState

| Field | Reason | Where |
|---|---|---|
| worker_positions | execution/navigation, not economic value; affects path cost but not yield/price | ExecutionState |
| path_cost | movement cost, execution feasibility, not production value | ExecutionState |
| geometry_detailed | tile adjacency for movement, not economic | ExecutionState |
| history_trajectory | not required by current evidence (B.3 history 0/21, C.7 insufficient) | not in EconomicState |
| hands_task_queue | planner queue, execution layer | ExecutionState |

## Separation

- **EconomicState:** Production+Portfolio+Market+Temporal — for valuation (what is worth doing?)
- **ExecutionState:** Workers, geometry, path, legal_farm details — for feasibility/cost (can we do it? at what movement cost?)
- **Interface:** EconomicState proposes ranked economic candidates; ExecutionState filters by feasibility and adds execution cost; no V includes worker position directly

## Next

EconomicState is now specified — next is valuation on this state, with execution cost separate.
