# Phase 7.1 D0 — Feasibility Reconstruction

**Status:** READ-ONLY (no src/, no instrumentation, no V)

## Summary
- EXACTLY: ['cash']
- PARTIALLY: ['feed wheat inventory (shed WHEAT)', 'animal inventory (shed vs placed)', 'field availability (empty unlocked tiles)']
- NOT: ['seed inventory (per crop)']

## Detail

| Resource | Needed for | Telemetry | Reconstructable | Method | Instrumentation |
|---|---|---|---|---|---|
| cash | BUY_* feasibility (BUY_SEED, BUY_ANIMAL, HIRE, BUY_LAND) | YES — steps[day,0,money] gives exact money at decision time (hour 0) | EXACTLY RECONSTRUCTABLE | read steps where hour==0; no inference needed | NO |
| seed inventory (per crop) | PLANT feasibility | NO — private.seeds not in p7; market BUY_SEED orders are logged but PLANT actions are farm actions, not market orders | NOT RECONSTRUCTABLE | would need farm action log (PLANT) + seed slot telemetry; p7 orders are market-only | YES — need private.seeds at hour 0 (or farm action trace) |
| feed wheat inventory (shed WHEAT) | FEED feasibility, also wheat as seed vs feed tradeoff | PARTIAL — eod[day-1].shed.WHEAT gives EOD wheat, but per-turn FEED consumption and BUY_PRODUCT WHEAT timing not fully logged | PARTIALLY RECONSTRUCTABLE (bounds) | lower bound: max(0, shed_WHEAT - herd_size) if all fed; upper bound: shed_WHEAT (if none fed). Exact requires farm FEED actions | CONDITIONAL — if sensitivity shows feed feasibility flips ranking, need farm FEED trace; otherwise bounds suffice |
| animal inventory (shed vs placed) | PLACE feasibility (need animal in shed + free pasture/coop) | PARTIAL — eod.animals = placed count, eod.shed COW/SHEEP/GOOSE = shed count, but not per-structure occupancy | PARTIALLY RECONSTRUCTABLE | placed = animals, shed = shed[COW/SHEEP/GOOSE]; free structures not logged (need tiles with COOP/PASTURE kind) | CONDITIONAL — for feasibility, need tile-level pasture/coop occupancy |
| field availability (empty unlocked tiles) | PLANT feasibility (need empty tile) and DIG/BUILD feasibility | PARTIAL — eod.crops gives planted count, but not empty vs weed vs locked breakdown | PARTIALLY RECONSTRUCTABLE (bounds) | total unlocked 25..75 minus planted minus weeds (weed count not in p7) — can bound empty as [0, unlocked - planted] | CONDITIONAL — need per-tile tiles[y][x] state or at least weed/empty counts |
| shed availability (capacity 100) | PICKUP/DROP feasibility, overflow risk, sell pressure | YES — eod.shed sum gives occupancy | EXACTLY RECONSTRUCTABLE (at EOD granularity) | shed_total = sum(shed values); capacity 100 is game rule; available = 100 - shed_total | NO for EOD feasibility; YES if intraday shed dynamics matter before next EOD |
| market state (prices/inventory) | SELL/BUY_PRODUCT feasibility and value | YES — prices0 and market inventory not in p7 but prices are | EXACTLY RECONSTRUCTABLE for prices; inventory PARTIAL (prices imply inventory via market_price curve but not logged) | prices_h0 observed; inventory could be inverted via MARKET_PARAMS if needed | NO for prices; CONDITIONAL for inventory if needed for sell pressure model |

## Verdict
- YES — seed inventory NOT reconstructable blocks L1; feed/field/animal PARTIAL block exact L2
- Next: - D instrument seed inventory (private.seeds at hour 0) — Tier 1, blocks L1
- If D seed fixed, remaining PARTIAL (feed/field/animal) can be bounded; test if bounds flip ranking before instrumenting
- Shed and cash are EXACT at EOD — no instrumentation needed for feasibility at decision time
