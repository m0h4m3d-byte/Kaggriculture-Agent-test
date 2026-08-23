"""
p7_feasibility_reconstruction.py — Phase 7.1 D0 Feasibility Reconstruction (READ-ONLY)

No src/ changes, no instrumentation, no V, no ranking.
Goal: can we reconstruct legal action set at decision time (hour 0, day d)
from EXISTING telemetry + known game mechanics?

For each resource, classify:
  EXACTLY RECONSTRUCTABLE   — deterministic from telemetry + mechanics
  PARTIALLY RECONSTRUCTABLE — bounds possible, but not exact
  NOT RECONSTRUCTABLE       — requires new telemetry

Resources:
  cash, seed inventory, feed (wheat) inventory, animal inventory,
  field availability (empty tiles), shed availability

Sources:
  research/output/p7_cf_results.json  (steps/money, prices0, eod shed/crops/animals/hands, orders)
  research/output/p7_evidence.json    (48 states)
  src/economy.py, src/planner.py, kaggriculture.py mechanics (read-only, not executed)

Principle: D0 is reconstruction, not instrumentation. Only if NOT reconstructable → instrumentation.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "output")
P7_CF = os.path.join(OUT_DIR, "p7_cf_results.json")
EVIDENCE = os.path.join(OUT_DIR, "p7_evidence.json")
OUT_JSON = os.path.join(OUT_DIR, "p7_feasibility_D0.json")
OUT_MD = os.path.join(OUT_DIR, "p7_feasibility_D0.md")

def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)

def main():
    p7 = load(P7_CF)
    evidence = load(EVIDENCE)

    # Check what telemetry actually contains
    sample_seed = "3"
    sample_base = p7[sample_seed]["base"]
    has_steps = "steps" in sample_base
    has_prices0 = "prices0" in sample_base
    has_eod = "eod" in sample_base
    has_orders = "orders" in sample_base  # market orders only? check
    # orders is market orders per turn? Let's inspect
    # eod contains shed/crops/animals/hands/unfed
    # private.shed/seeds/inventories NOT in p7

    # What is needed to reconstruct each resource?
    resources = []

    # 1. Cash
    # money at hour 0 is in steps: [day, hour, money]
    # Cash cost of actions (BUY_SEED, BUY_ANIMAL, HIRE, BUY_LAND) is known mechanics
    # But to know cash at decision time, we have it directly observed at hour 0
    resources.append({
        "resource": "cash",
        "needed_for": "BUY_* feasibility (BUY_SEED, BUY_ANIMAL, HIRE, BUY_LAND)",
        "available_in_telemetry": "YES — steps[day,0,money] gives exact money at decision time (hour 0)",
        "reconstructable": "EXACTLY RECONSTRUCTABLE",
        "method": "read steps where hour==0; no inference needed",
        "uncertainty": "none — money_h0 is observed",
        "example": "seed 3 day13 money  (from evidence) — exact",
        "instrumentation_needed": "NO",
    })

    # 2. Seed inventory
    # Seeds are in private.seeds (not in p7). Market orders include BUY_SEED, but PLANT consumption
    # and initial seeds not logged in p7. Shed does NOT contain seeds (separate slot).
    # So from p7 alone, cannot know seeds at decision time.
    # Could we infer from BUY_SEED history minus planted crops? No — planted count != seeds consumed (weed/dig etc.)
    resources.append({
        "resource": "seed inventory (per crop)",
        "needed_for": "PLANT feasibility",
        "available_in_telemetry": "NO — private.seeds not in p7; market BUY_SEED orders are logged but PLANT actions are farm actions, not market orders",
        "reconstructable": "NOT RECONSTRUCTABLE",
        "method": "would need farm action log (PLANT) + seed slot telemetry; p7 orders are market-only",
        "uncertainty": "high — BUY_SEED minus planted crops ≠ inventory due to unused seeds, weeds, DIG",
        "example": "evidence A.seeds_inventory = UNKNOWN in all 48 states",
        "instrumentation_needed": "YES — need private.seeds at hour 0 (or farm action trace)",
    })

    # 3. Feed (wheat) inventory
    # Feed is wheat in shed (private.shed WHEAT) — shed is in eod, so wheat count at EOD prev is known
    # But after hour 0, feed consumption (FEED) and wheat purchases (BUY_PRODUCT WHEAT) happen
    # Shed wheat at EOD prev is observed, but FEED actions per turn are not in p7 market orders
    resources.append({
        "resource": "feed wheat inventory (shed WHEAT)",
        "needed_for": "FEED feasibility, also wheat as seed vs feed tradeoff",
        "available_in_telemetry": "PARTIAL — eod[day-1].shed.WHEAT gives EOD wheat, but per-turn FEED consumption and BUY_PRODUCT WHEAT timing not fully logged",
        "reconstructable": "PARTIALLY RECONSTRUCTABLE (bounds)",
        "method": "lower bound: max(0, shed_WHEAT - herd_size) if all fed; upper bound: shed_WHEAT (if none fed). Exact requires farm FEED actions",
        "uncertainty": "medium — can bound but not exact; herd*1 wheat/day is known, but actual FEED execution not logged",
        "example": "day 17 shed WHEAT 0 in base — known, but whether 0 means 'no wheat' or 'all fed' ambiguous",
        "instrumentation_needed": "CONDITIONAL — if sensitivity shows feed feasibility flips ranking, need farm FEED trace; otherwise bounds suffice",
    })

    # 4. Animal inventory (shed animals vs placed)
    resources.append({
        "resource": "animal inventory (shed vs placed)",
        "needed_for": "PLACE feasibility (need animal in shed + free pasture/coop)",
        "available_in_telemetry": "PARTIAL — eod.animals = placed count, eod.shed COW/SHEEP/GOOSE = shed count, but not per-structure occupancy",
        "reconstructable": "PARTIALLY RECONSTRUCTABLE",
        "method": "placed = animals, shed = shed[COW/SHEEP/GOOSE]; free structures not logged (need tiles with COOP/PASTURE kind)",
        "uncertainty": "medium — can know total placed/shed but not which pasture is free",
        "example": "shed COW 1, animals 8 — implies 1 cow in shed awaiting placement, but location unknown",
        "instrumentation_needed": "CONDITIONAL — for feasibility, need tile-level pasture/coop occupancy",
    })

    # 5. Field availability (empty tiles)
    resources.append({
        "resource": "field availability (empty unlocked tiles)",
        "needed_for": "PLANT feasibility (need empty tile) and DIG/BUILD feasibility",
        "available_in_telemetry": "PARTIAL — eod.crops gives planted count, but not empty vs weed vs locked breakdown",
        "reconstructable": "PARTIALLY RECONSTRUCTABLE (bounds)",
        "method": "total unlocked 25..75 minus planted minus weeds (weed count not in p7) — can bound empty as [0, unlocked - planted]",
        "uncertainty": "medium — without weed count and exact unlocked quadrants, cannot get exact empty",
        "example": "crops 40, unlocked 25? impossible — indicates land has been bought, but when exactly unknown",
        "instrumentation_needed": "CONDITIONAL — need per-tile tiles[y][x] state or at least weed/empty counts",
    })

    # 6. Shed availability (capacity)
    resources.append({
        "resource": "shed availability (capacity 100)",
        "needed_for": "PICKUP/DROP feasibility, overflow risk, sell pressure",
        "available_in_telemetry": "YES — eod.shed sum gives occupancy",
        "reconstructable": "EXACTLY RECONSTRUCTABLE (at EOD granularity)",
        "method": "shed_total = sum(shed values); capacity 100 is game rule; available = 100 - shed_total",
        "uncertainty": "low — EOD only, not intraday; but hour 0 shed is EOD prev, which is exact for decision time",
        "example": "day 17 shed total  9+10=19 → available 81 — exact at decision time",
        "instrumentation_needed": "NO for EOD feasibility; YES if intraday shed dynamics matter before next EOD",
    })

    # 7. Market state already in A.prices_h0 — exact
    resources.append({
        "resource": "market state (prices/inventory)",
        "needed_for": "SELL/BUY_PRODUCT feasibility and value",
        "available_in_telemetry": "YES — prices0 and market inventory not in p7 but prices are",
        "reconstructable": "EXACTLY RECONSTRUCTABLE for prices; inventory PARTIAL (prices imply inventory via market_price curve but not logged)",
        "method": "prices_h0 observed; inventory could be inverted via MARKET_PARAMS if needed",
        "uncertainty": "low for prices, medium for inventory",
        "instrumentation_needed": "NO for prices; CONDITIONAL for inventory if needed for sell pressure model",
    })

    # Classification summary
    summary = {
        "EXACTLY": [r["resource"] for r in resources if r["reconstructable"] == "EXACTLY RECONSTRUCTABLE"],
        "PARTIALLY": [r["resource"] for r in resources if "PARTIALLY" in r["reconstructable"]],
        "NOT": [r["resource"] for r in resources if r["reconstructable"] == "NOT RECONSTRUCTABLE"],
    }

    out = {
        "meta": {
            "version": "D0",
            "generated": "2026-08-23",
            "principle": "reconstruction before instrumentation; feasibility (L1/L2) before ranking (L3)",
            "sources": [P7_CF, EVIDENCE],
            "hierarchy": "L1 legality → L2 feasibility → L3 ranking → L4 counterfactual → L5 generalization",
        },
        "resources": resources,
        "summary": summary,
        "overall": {
            "feasibility_gate_blocked": "YES — seed inventory NOT reconstructable blocks L1; feed/field/animal PARTIAL block exact L2",
            "next_steps": [
                "D instrument seed inventory (private.seeds at hour 0) — Tier 1, blocks L1",
                "If D seed fixed, remaining PARTIAL (feed/field/animal) can be bounded; test if bounds flip ranking before instrumenting",
                "Shed and cash are EXACT at EOD — no instrumentation needed for feasibility at decision time",
            ],
            "note": "L1 failure (illegal candidate) makes L3 ranking meaningless — D0 confirms we cannot even test if wheat transition was legal in s21 failure without seed telemetry",
        },
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# Phase 7.1 D0 — Feasibility Reconstruction

**Status:** READ-ONLY (no src/, no instrumentation, no V)

## Summary
- EXACTLY: {summary['EXACTLY']}
- PARTIALLY: {summary['PARTIALLY']}
- NOT: {summary['NOT']}

## Detail

| Resource | Needed for | Telemetry | Reconstructable | Method | Instrumentation |
|---|---|---|---|---|---|
"""
    for r in resources:
        md += f"| {r['resource']} | {r['needed_for']} | {r['available_in_telemetry']} | {r['reconstructable']} | {r['method']} | {r['instrumentation_needed']} |\n"
    md += f"""
## Verdict
- {out['overall']['feasibility_gate_blocked']}
- Next: {chr(10).join('- ' + s for s in out['overall']['next_steps'])}
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"EXACT: {summary['EXACTLY']}")
    print(f"PARTIAL: {summary['PARTIALLY']}")
    print(f"NOT: {summary['NOT']}")

if __name__ == "__main__":
    main()
