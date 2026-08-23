"""
p7_sell_mechanics_audit.py — Phase 7.1 B1 SELL Mechanics Reconstruction (READ-ONLY)

No src/ changes, no V, no ranking, no p_exec model.
Answers 14 mechanics questions from actual code + existing telemetry.
Factual extraction only: what is deterministic vs what needs estimation.

Sources (read-only):
  kaggriculture.py  (installed env, authoritative)
  src/economy.py, src/main.py (agent side)
  research/output/sell_telemetry_results.json (existing telemetry)
  research/output/p7_cf_results.json (market orders context)

Output:
  research/output/p7_sell_mechanics.json
  research/output/p7_sell_mechanics.md

Each entry:
  mechanic, status (EXACT/PARTIAL/UNKNOWN), source, evidence,
  deterministic, impacts_legality/feasibility/valuation,
  additional_instrumentation_required
"""
import json
import os
import pathlib

HERE = pathlib.Path(__file__).parent
OUT_DIR = HERE / "output"
OUT_JSON = OUT_DIR / "p7_sell_mechanics.json"
OUT_MD = OUT_DIR / "p7_sell_mechanics.md"

# We hardcode mechanics extracted from kaggriculture.py read above
# Each answer cites line numbers from the installed file

MECHANICS = [
    {
        "id": "Q1_limit_value",
        "question": "ما الحد الفعلي لـSELL execution؟",
        "mechanic": "maxMarketOrdersPerTurn = 10 (kaggriculture.py:538, config default; sliced at 547: queues.append(q[:max_orders]))",
        "status": "EXACT",
        "source": "kaggriculture.py:538 + kaggriculture.json spec; also docs/overview.txt maxMarketOrdersPerTurn 10",
        "evidence": "env slices market orders to first 10 per player per turn before any execution; no global cap across players",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": False,
        "additional_instrumentation_required": False,
        "notes": "Hard limit, not statistical. Over-cap orders silently dropped (not rejected with error).",
    },
    {
        "id": "Q2_where_enforced",
        "question": "هل limit = 10 فعلًا؟ وأين يفرض؟",
        "mechanic": "Enforced in _process_market at queue construction (line 547), before per-unit lockstep. Not in _commit_unit.",
        "status": "EXACT",
        "source": "kaggriculture.py:543-547",
        "evidence": "queues = q[:max_orders] — truncation happens before parsing; excess orders never enter lockstep",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": False,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q3_per_turn",
        "question": "هل الحد per turn؟",
        "mechanic": "Yes, per turn per player. Resets each turn (interpreter called once per step, queues rebuilt fresh).",
        "status": "EXACT",
        "source": "kaggriculture.py:531 (def _process_market called once per turn from interpreter) + 543-547",
        "evidence": "No carry-over of truncated orders to next turn; next turn's market list is new",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": True,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q4_per_agent_or_global",
        "question": "هل الحد per agent أم global؟",
        "mechanic": "Per agent. Each player's queue sliced independently to 10 (line 547 loops per player). Global concurrent commits happen afterwards in lockstep.",
        "status": "EXACT",
        "source": "kaggriculture.py:542-547 + 551-614 (per-player quoted, then joint commit)",
        "evidence": "Player 0 can submit 10 and Player 1 can submit 10 same turn — both executed up to 10 each, interleaved per-unit",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": True,
        "impacts_valuation": False,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q5_over_limit",
        "question": "ماذا يحدث للـorders التي تتجاوز الحد؟",
        "mechanic": "Silently dropped — sliced off at 547, never parsed, never reflected in sell_units_sample. No error, no carry-over, no refund (they were never paid for; cost only on commit).",
        "status": "EXACT",
        "source": "kaggriculture.py:547 + sell_telemetry confirms 0 turns with submitted>10 (gate never hit in our data)",
        "evidence": "p7_sensitivity_gate: 0 turns with submitted>10; but mechanics says 11th order would disappear",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
        "notes": "Agent that submits 12 SELLs effectively sells only first 10 in list order. Ordering matters — see Q6.",
    },
    {
        "id": "Q6_ordering",
        "question": "هل ترتيب orders deterministic؟",
        "mechanic": "Two levels: (1) intra-player order = list order submitted (MarketEngine.build_orders order); (2) inter-player interleaving = per-unit lockstep where both players' i-th order unit is quoted at same pre-commit inventory (line 598-599), then committed in player 0 then 1 order (line 601).",
        "status": "EXACT",
        "source": "kaggriculture.py:549-613 (max_len loop over i, then quoted per player, then committed 0 then 1)",
        "evidence": "Both players see same price for same unit index before either commits — concurrent pricing, sequential commit",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
        "notes": "Order priority DOES change execution: earlier in list gets earlier inventory (and price). For SELL, earlier = higher price (gluts lower price).",
    },
    {
        "id": "Q7_priority",
        "question": "هل order priority يغير execution؟",
        "mechanic": "Yes — see Q6. Earlier SELL in list sees lower market inventory (higher price). Also within same turn, per-unit loop means first orders' units fill before later orders' units start.",
        "status": "EXACT",
        "source": "kaggriculture.py:571-613 (per-unit lockstep) + market_price inventory dependence line 584",
        "evidence": "Selling 10 WHEAT then 10 STRAWBERRY in same turn yields different revenue than reverse, due to inventory shift",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q8_price_timing",
        "question": "هل price يتم تحديده وقت submission أم وقت execution؟",
        "mechanic": "At execution time, per unit, using current market inventory at that unit (line 584 for SELL: market_price(inventory), line 588 for BUY_PRODUCT: inventory-1). SELL quoted at pre-sell inventory, BUY at post-buy inventory, so buy+sell round-trip nets zero (comment lines 585-588).",
        "status": "EXACT",
        "source": "kaggriculture.py:583-588",
        "evidence": "Not a single price at submission — each unit re-quoted as inventory mutates within the same turn",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q9_inventory_mutation",
        "question": "هل inventory mutation يحدث عند submission أم execution؟",
        "mechanic": "At per-unit execution (line 646-647 for SELL: market inventory +=1 if price>1; line 658 for BUY_PRODUCT: inventory -=1). No mutation at submission.",
        "status": "EXACT",
        "source": "kaggriculture.py:639-673 (_commit_unit)",
        "evidence": "Inventory shifts one unit at a time inside the lockstep loop, affecting next unit's price",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q10_overflow_timing",
        "question": "متى يحدث shed overflow/discard بالنسبة إلى SELL؟",
        "mechanic": "Overflow is EOD after _drop_inventories_to_shed (line 830-865, called from _end_of_day line 865), NOT per-turn. SELL execution happens mid-turn (_process_market line 928), hours before EOD. Dropped inventories (farmer hands) also go to shed at EOD via same capacity check (340-342). Price>1 sales do NOT increase inventory via overflow — they increase market inventory (646-647).",
        "status": "EXACT",
        "source": "kaggriculture.py:847-865 + 299-343 + 928-933 (order: market → town → decay → end_of_day if step%24==23)",
        "evidence": "SELL and shed are decoupled per-turn; overflow only at day boundary after inventories dropped. sell_telemetry overflow=116 are EOD events, not per-turn queue rejects.",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": True,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
        "notes": "This corrects earlier conflation: 116 overflows are not SELL queue evidence.",
    },
    {
        "id": "Q11_rejected_orders",
        "question": "هل rejected orders تعود للـagent أم تضيع؟",
        "mechanic": "SELL: if shed lacks item, _commit_unit returns False (641-642) and that order's remaining units are abandoned (line 610: order_states[player]=None — stops that order, does not retry next turn). BUY_PRODUCT/BUY_SEED/BUY_ANIMAL: if money/capacity insufficient, same abort. Over-cap (>10) orders: never entered, so never retried.",
        "status": "EXACT",
        "source": "kaggriculture.py:639-673 + 606-613 + 547",
        "evidence": "No retry queue — agent must resubmit next turn. sell_telemetry 'rej' counts are per-turn commit failures (e.g., line 649: rej=1 where SELL lacked shed item or queue cap left no slot).",
        "deterministic": True,
        "impacts_legality": True,
        "impacts_feasibility": True,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q12_market_inventory_before_after",
        "question": "هل market inventory يتغير قبل/بعد SELL execution؟",
        "mechanic": "During turn: SELL adds +1 per unit (646-647) unless price==1 (floor, no inventory change). Town consume then subtracts (723-735) after market, then _refresh_prices (615,736). So next turn's price reflects both player sells and town consumption.",
        "status": "EXACT",
        "source": "kaggriculture.py:639-647 + 715-736 + 928-936",
        "evidence": "Player sells raise inventory (lower future price) within same turn; town consumption lowers it after (raise price). Net effect is stateful across days.",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q13_build_orders_vs_env_order",
        "question": "هل execution order داخل MarketEngine.build_orders() يطابق execution order في environment؟",
        "mechanic": "Yes — build_orders returns list in priority order, environment executes in that list order per player (Q6). No reordering by env. Agent controls priority by list order.",
        "status": "EXACT",
        "source": "kaggriculture.py:543-547 (env uses submitted list order) + src/economy.py:build_orders (agent constructs list)",
        "evidence": "Economy builds SELLs in priority order; env respects it. Tests test_market_parity verify agent vs env agreement.",
        "deterministic": True,
        "impacts_legality": False,
        "impacts_feasibility": False,
        "impacts_valuation": True,
        "additional_instrumentation_required": False,
    },
    {
        "id": "Q14_telemetry_coverage",
        "question": "هل existing sell_telemetry_results.json يعكس كل هذه mechanics أم جزءًا منها فقط؟",
        "mechanic": "Partial — telemetry logs submitted (market list) and executed (sell_units ok/rej/rev) per turn where trade occurred (sparse), but not dense per-turn queue depth, not per-unit price, not inventory mutation trace, not overflow vs queue distinction per turn.",
        "status": "PARTIAL",
        "source": "research/output/sell_telemetry_results.json: inst.data.submitted/sell_units/overflow/turn_meta (sparse, seeds 6,12,15,17 only)",
        "evidence": "Sample shows ok/rej per item per turn, but turns with 0 trade absent; queue depth not explicitly logged; 116 overflows logged as EOD, not per-unit",
        "deterministic": False,
        "impacts_legality": False,
        "impacts_feasibility": True,
        "impacts_valuation": True,
        "additional_instrumentation_required": True,
        "notes": "To close gap, need dense per-turn log: submitted list, executed list with per-unit price, inventory before/after, queue truncated count, overflow per EOD. Current telemetry sufficient for cap/overflow existence but not for per-unit realization model.",
    },
]

# Separate legality / execution / realization
CATEGORIES = {
    "SELL legality": ["Q11_rejected_orders"],  # can SELL be submitted? (needs shed item)
    "SELL execution": ["Q1_limit_value","Q2_where_enforced","Q3_per_turn","Q4_per_agent_or_global","Q5_over_limit","Q6_ordering","Q7_priority","Q11_rejected_orders","Q14_telemetry_coverage"],
    "SELL realization": ["Q8_price_timing","Q9_inventory_mutation","Q10_overflow_timing","Q12_market_inventory_before_after","Q14_telemetry_coverage"],
}

def main():
    out = {
        "meta": {
            "version": "B1",
            "generated": "2026-08-23",
            "principle": "mechanics before valuation; legality → execution → realization separate",
            "sources": [
                "kaggriculture.py (installed)",
                "src/economy.py, src/main.py",
                "research/output/sell_telemetry_results.json",
                "research/output/p7_cf_results.json",
            ],
            "rule": "No p_exec, no V, no ranking, no optimization in B1",
        },
        "mechanics": MECHANICS,
        "categories": CATEGORIES,
        "summary": {
            "EXACT": [m["id"] for m in MECHANICS if m["status"] == "EXACT"],
            "PARTIAL": [m["id"] for m in MECHANICS if m["status"] == "PARTIAL"],
            "UNKNOWN": [m["id"] for m in MECHANICS if m["status"] == "UNKNOWN"],
            "verdict": "13/14 EXACT from code; 1 PARTIAL (telemetry coverage). SELL is deterministic and fully specified — no probability model needed for legality/execution. Realization (price) is deterministic per-unit given inventory, but needs per-unit trace to validate against submitted.",
            "next": "B1 closes SELL uncertainty without instrumentation for mechanics. Next is A1 generic decision-state (includes seed inventory) — now with SELL mechanics clarified, A1 can be designed without assuming p_exec.",
        },
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    # Markdown
    md = f"""# Phase 7.1 B1 — SELL Mechanics Reconstruction

**Status:** READ-ONLY (no src/, no V, no ranking)

## Summary
- EXACT: {len(out['summary']['EXACT'])} — {', '.join(out['summary']['EXACT'])}
- PARTIAL: {len(out['summary']['PARTIAL'])} — {', '.join(out['summary']['PARTIAL'])}
- UNKNOWN: {len(out['summary']['UNKNOWN'])}
- Verdict: {out['summary']['verdict']}

## Detail (14 questions)

| Q | Mechanic | Status | Source | Deterministic | Impacts |
|---|---|---|---|---|---|
"""
    for m in MECHANICS:
        impacts = []
        if m["impacts_legality"]: impacts.append("legality")
        if m["impacts_feasibility"]: impacts.append("feasibility")
        if m["impacts_valuation"]: impacts.append("valuation")
        md += f"| {m['id']} | {m['mechanic'][:80]} | {m['status']} | {m['source'][:50]} | {m['deterministic']} | {','.join(impacts) or 'none'} |\n"
    md += f"""
## Categories
- **SELL legality:** {CATEGORIES['SELL legality']} — needs shed item at commit time
- **SELL execution:** {CATEGORIES['SELL execution']} — deterministic, list order matters, 10/turn/player, truncated dropped
- **SELL realization:** {CATEGORIES['SELL realization']} — per-unit price at execution inventory, overflow is EOD not per-turn

## Telemetry gap
- Current telemetry: sparse per-turn ok/rej/rev, not dense per-unit price/inventory trace
- No instrumentation needed for mechanics; dense trace needed only if we later model per-unit realization accuracy

## Next
- {out['summary']['next']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"EXACT {len(out['summary']['EXACT'])}/14, verdict: {out['summary']['verdict'][:100]}")

if __name__ == "__main__":
    main()
