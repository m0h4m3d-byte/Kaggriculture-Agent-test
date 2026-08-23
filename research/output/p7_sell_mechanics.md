# Phase 7.1 B1 — SELL Mechanics Reconstruction

**Status:** READ-ONLY (no src/, no V, no ranking)

## Summary
- EXACT: 13 — Q1_limit_value, Q2_where_enforced, Q3_per_turn, Q4_per_agent_or_global, Q5_over_limit, Q6_ordering, Q7_priority, Q8_price_timing, Q9_inventory_mutation, Q10_overflow_timing, Q11_rejected_orders, Q12_market_inventory_before_after, Q13_build_orders_vs_env_order
- PARTIAL: 1 — Q14_telemetry_coverage
- UNKNOWN: 0
- Verdict: 13/14 EXACT from code; 1 PARTIAL (telemetry coverage). SELL is deterministic and fully specified — no probability model needed for legality/execution. Realization (price) is deterministic per-unit given inventory, but needs per-unit trace to validate against submitted.

## Detail (14 questions)

| Q | Mechanic | Status | Source | Deterministic | Impacts |
|---|---|---|---|---|---|
| Q1_limit_value | maxMarketOrdersPerTurn = 10 (kaggriculture.py:538, config default; sliced at 547 | EXACT | kaggriculture.py:538 + kaggriculture.json spec; al | True | none |
| Q2_where_enforced | Enforced in _process_market at queue construction (line 547), before per-unit lo | EXACT | kaggriculture.py:543-547 | True | none |
| Q3_per_turn | Yes, per turn per player. Resets each turn (interpreter called once per step, qu | EXACT | kaggriculture.py:531 (def _process_market called o | True | feasibility,valuation |
| Q4_per_agent_or_global | Per agent. Each player's queue sliced independently to 10 (line 547 loops per pl | EXACT | kaggriculture.py:542-547 + 551-614 (per-player quo | True | feasibility |
| Q5_over_limit | Silently dropped — sliced off at 547, never parsed, never reflected in sell_unit | EXACT | kaggriculture.py:547 + sell_telemetry confirms 0 t | True | valuation |
| Q6_ordering | Two levels: (1) intra-player order = list order submitted (MarketEngine.build_or | EXACT | kaggriculture.py:549-613 (max_len loop over i, the | True | valuation |
| Q7_priority | Yes — see Q6. Earlier SELL in list sees lower market inventory (higher price). A | EXACT | kaggriculture.py:571-613 (per-unit lockstep) + mar | True | valuation |
| Q8_price_timing | At execution time, per unit, using current market inventory at that unit (line 5 | EXACT | kaggriculture.py:583-588 | True | valuation |
| Q9_inventory_mutation | At per-unit execution (line 646-647 for SELL: market inventory +=1 if price>1; l | EXACT | kaggriculture.py:639-673 (_commit_unit) | True | valuation |
| Q10_overflow_timing | Overflow is EOD after _drop_inventories_to_shed (line 830-865, called from _end_ | EXACT | kaggriculture.py:847-865 + 299-343 + 928-933 (orde | True | feasibility,valuation |
| Q11_rejected_orders | SELL: if shed lacks item, _commit_unit returns False (641-642) and that order's  | EXACT | kaggriculture.py:639-673 + 606-613 + 547 | True | legality,feasibility,valuation |
| Q12_market_inventory_before_after | During turn: SELL adds +1 per unit (646-647) unless price==1 (floor, no inventor | EXACT | kaggriculture.py:639-647 + 715-736 + 928-936 | True | valuation |
| Q13_build_orders_vs_env_order | Yes — build_orders returns list in priority order, environment executes in that  | EXACT | kaggriculture.py:543-547 (env uses submitted list  | True | valuation |
| Q14_telemetry_coverage | Partial — telemetry logs submitted (market list) and executed (sell_units ok/rej | PARTIAL | research/output/sell_telemetry_results.json: inst. | False | feasibility,valuation |

## Categories
- **SELL legality:** ['Q11_rejected_orders'] — needs shed item at commit time
- **SELL execution:** ['Q1_limit_value', 'Q2_where_enforced', 'Q3_per_turn', 'Q4_per_agent_or_global', 'Q5_over_limit', 'Q6_ordering', 'Q7_priority', 'Q11_rejected_orders', 'Q14_telemetry_coverage'] — deterministic, list order matters, 10/turn/player, truncated dropped
- **SELL realization:** ['Q8_price_timing', 'Q9_inventory_mutation', 'Q10_overflow_timing', 'Q12_market_inventory_before_after', 'Q14_telemetry_coverage'] — per-unit price at execution inventory, overflow is EOD not per-turn

## Telemetry gap
- Current telemetry: sparse per-turn ok/rej/rev, not dense per-unit price/inventory trace
- No instrumentation needed for mechanics; dense trace needed only if we later model per-unit realization accuracy

## Next
- B1 closes SELL uncertainty without instrumentation for mechanics. Next is A1 generic decision-state (includes seed inventory) — now with SELL mechanics clarified, A1 can be designed without assuming p_exec.
