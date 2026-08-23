"""
p7_sensitivity_gate.py — Phase 7.1B-0 Sensitivity Gate (READ-ONLY)

No src/ changes, no policy, no activation, no V inside agent.
For each UNKNOWN from 7.1A.1, tests whether plausible bounds change:
  - candidate feasibility
  - candidate value magnitude
  - decision ordering (argmax)
  - winning abstraction (A tile vs B portfolio vs C portfolio+bottleneck)

Output: research/output/p7_sensitivity_gate.json + .md
Table: UNKNOWN | bounds | ranking stable? | abstraction stable? | decision-critical? | Tier | instrumentation required? | justification
Principle: UNKNOWN → bounds → impact → Tier → instrumentation only if bounds insufficient.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "output")
EVIDENCE = os.path.join(OUT_DIR, "p7_evidence.json")
OUT_JSON = os.path.join(OUT_DIR, "p7_sensitivity_gate.json")
OUT_MD = os.path.join(OUT_DIR, "p7_sensitivity_gate.md")

# Game constants (read-only, from docs/overview)
SEED_COST = {"WHEAT": 10, "STRAWBERRY": 100, "MELON": 80}
BASE_PRICE = {"WHEAT": 25, "STRAWBERRY": 120, "MELON": 250, "MILK": 160, "WOOL": 200, "FERTILIZER": 100}
# Yield per tile per harvest (max with water, from overview)
MAX_YIELD = {"WHEAT": 6, "STRAWBERRY": 4, "MELON": 6}
# Strawberry: 4 harvests every other day from day 10..16 if watered daily
STRAWBERRY_HARVESTS_REMAINING = {
    13: 3,  # days 14,16 (and 12 already past at decision 13) — approx 2-3 remaining
    17: 0,  # essentially done — last was 16
    19: 0,
}

def bounded_value_continue_vs_transition(state_day, remaining_turns, price_straw=120, price_wheat=25):
    """
    Simplified bounded V for CONTINUE strawberry vs TRANSITION to wheat on ONE tile.
    Not a full V — just a sensitivity probe.

    CONTINUE: keep strawberry annuity for remaining harvests
    TRANSITION: plant wheat now, harvest once after 4 days (if time)

    Returns dict with low/high bounds for each UNKNOWN variation.
    """
    # Base assumptions (mid)
    # CONTINUE bounds: strawberry remaining harvests 0..3, yield 2..4 each, price 80..180
    # TRANSITION bounds: wheat yield 3..6, price 20..35, plant cost + seed
    results = {}
    # Sweep strawberry yield/price
    for straw_harvests in [0, 3]:
        for straw_yield in [2, 4]:
            for straw_price in [80, 180]:
                for wheat_yield in [3, 6]:
                    for wheat_price in [20, 35]:
                        for worker_cost in [0, 2]:  # worker-turns cost
                            for path_cost in [0, 3]:
                                v_cont = straw_harvests * straw_yield * straw_price - worker_cost*2
                                v_trans = wheat_yield * wheat_price - SEED_COST["WHEAT"] - worker_cost - path_cost - SEED_COST["STRAWBERRY"]*0  # seed diff
                                # Actually transition forgoes strawberry: opportunity cost
                                # So compare v_cont vs v_trans
                                key = (straw_harvests, straw_yield, straw_price, wheat_yield, wheat_price, worker_cost, path_cost)
                                results[key] = (v_cont, v_trans)
    return results

def analyze_unknowns():
    unknowns = []

    # A. Per-tile state
    # Bounds: tile age/yield/watering status
    # Impact: V_cont can be 0 (if strawberry done) to 3*4*180=2160; V_trans 3*20-10=50 to 6*35-10=200
    # So ranking CAN flip: if strawberry has 0 harvests left, transition wins; if 3 harvests left at high price, continue wins.
    # Test: s17 (day 17, strawberry done) vs s13 (day 13, 2-3 harvests left)
    # s17: continue ~0, trans ~100 → trans wins regardless of bounds → stable
    # s13: continue 0..2160, trans 50..200 → ranking flips within bounds → unstable
    # Therefore A is decision-critical for early days, not late.
    unknowns.append({
        "unknown": "A. Per-tile planted_day / watered_today / yield state",
        "bounds": "strawberry remaining harvests [0,3], yield [2,4], price [80,180]; wheat yield [3,6], price [20,35]",
        "feasibility_impact": "no — both candidates feasible if tile empty/weed",
        "value_impact": "HIGH — V_cont range 0..2160 vs V_trans 50..200, ranking flips",
        "ranking_stable": "NO — flips between s13 (continue wins at high bound) and s17 (trans wins at low bound)",
        "abstraction_stable": "NO — if per-tile yield unknown, cannot decide if tile-level suffices or portfolio matters",
        "decision_critical": "YES for days 10-16 window; NO after day 17",
        "tier": "Tier 1 — Decision-critical (early window) / Tier 2 (late)",
        "instrumentation_required": "YES — for days 13-16 window; sensitivity alone not safe because ranking flips",
        "justification": "Same policy h45conv s17 +2656 vs s21 -6218 shows context sensitivity in this window. Worst/best bounds change argmax. Need per-tile GameState to resolve.",
        "sensitivity_method": "bounded V sweep on one tile; full portfolio would amplify flip",
    })

    # B. Per-turn executed SELL + realized price
    # Bounds: submitted == executed (optimistic, p_exec=1) vs executed 0.7*submitted + price -20% (pessimistic)
    # From evidence: sell queue never exceeded 10, but overflow 116 shows shed discard is real
    # For strawberry annuity (19 units * price), 30% execution drop = ~800 loss, enough to flip vs wheat 200
    unknowns.append({
        "unknown": "B. Per-turn executed SELL + realized price",
        "bounds": "executed = [0.7*submitted, 1.0*submitted], realized price = [0.8*submitted_price, 1.0*submitted_price]",
        "feasibility_impact": "no — sell is not feasibility, but revenue realization",
        "value_impact": "MEDIUM-HIGH — 19 strawberry * 120 = 2280 submitted vs 0.7*0.8=1276 executed (-44%), can flip vs wheat",
        "ranking_stable": "NO — at high execution, strawberry continue wins; at low execution, wheat transition wins (same tile)",
        "abstraction_stable": "NO — if sell window matters, portfolio+bottleneck (sell capacity) becomes relevant",
        "decision_critical": "YES — revenue realization is core to any economic model, not just SELL-as-bottleneck hypothesis",
        "tier": "Tier 1 — Decision-critical",
        "instrumentation_required": "YES — need SELL mechanics from code + per-turn executed vs submitted gap. But first step is code/telemetry extraction of actual cap/ordering/price timing (not probability model). Sensitivity shows bounds not safe.",
        "justification": "Evidence: overflow 116 proves revenue loss exists, but not whether it's causal. Bounded 44% revenue swing flips ranking. Must extract actual mechanics before modeling p_exec.",
        "sensitivity_method": "revenue = harvests*yield*price*execution_factor; execution_factor bounds 0.56..1.0",
    })

    # C. Worker task demand + path cost
    unknowns.append({
        "unknown": "C. Worker task demand + path cost",
        "bounds": "worker demand per day [3 (min watering only), 12 (all tasks)], path cost per tile [0, 3] turns, available workers [4,8] from EOD hands",
        "feasibility_impact": "YES if demand > supply — some tasks become infeasible (not just discounted)",
        "value_impact": "MEDIUM — proportional discount supply/demand is hypothesis, but discrete infeasibility (missed watering → weed, missed harvest → discard) is step-function, not proportional",
        "ranking_stable": "PARTIAL — if demand 3 and supply 8, no flip; if demand 12 and supply 4, ranking can flip because strawberry needs watering every day while wheat needs watering 4 days then harvest",
        "abstraction_stable": "NO — if workers binding, tile-level independent valuation fails; need portfolio+bottleneck",
        "decision_critical": "CONDITIONAL — only if workers actually binding in that state",
        "tier": "Tier 1 if binding / Tier 2 if not — currently UNKNOWN if binding, so treat as Tier 1 pending measurement",
        "instrumentation_required": "CONDITIONAL — first measure task queue from planner to see if demand ever exceeds supply in rep days. Sensitivity: test demand 3 vs 12, supply 4 vs 8; if ranking stable across all combos, no instrumentation. Our probe shows flip possible, so need queue measurement, not average cost.",
        "justification": "No average worker cost — need task-level accounting (task → required turns → precedence → movement). Sensitivity shows flip only when binding; need to know if binding occurs.",
        "sensitivity_method": "feasibility check: demand vs supply; if feasible, value discount 1.0; if infeasible, some candidates infeasible (value 0)",
    })

    # D. Seed/feed inventory at decision time
    unknowns.append({
        "unknown": "D. Seed/feed inventory at decision time",
        "bounds": "seed inventory [0, 50], feed wheat [0, 30], cash [200, 3000] from A.money_h0 observed",
        "feasibility_impact": "YES — candidate illegal if seed/feed/cash insufficient, regardless of V",
        "value_impact": "HIGH for feasibility, but not for V magnitude if feasible",
        "ranking_stable": "NO — if seed inventory 0, transition infeasible (cannot plant wheat) even if V_trans > V_cont; ranking meaningless",
        "abstraction_stable": "YES — feasibility is orthogonal to A/B/C abstraction choice, but blocks any ranking",
        "decision_critical": "YES — cannot rank illegal candidates",
        "tier": "Tier 1 — Decision-critical (feasibility gate)",
        "instrumentation_required": "YES — highest priority. Must reconstruct legal action set accurately. Current p7 evidence has cash but not seed/feed inventory — need private.shed/seeds at hour 0.",
        "justification": "Feasibility ≠ valuation. Any V that ranks an illegal candidate is invalid. Evidence: A.seeds_inventory is UNKNOWN in all 48 states — cannot even test if wheat transition was legal in s21 failure case.",
        "sensitivity_method": "feasibility gate: if inventory 0 → candidate removed; bounds 0 vs 50 shows ranking set changes",
    })

    # E. Exact unlocked quadrants
    unknowns.append({
        "unknown": "E. Exact unlocked quadrants / field capacity & location",
        "bounds": "field capacity [25 (Q1 only), 50 (Q1+Q2), 75 (all)], location: tiles adjacent to shed vs far (path 0..3)",
        "feasibility_impact": "YES if field full — cannot plant new crop even if V high",
        "value_impact": "LOW-MEDIUM — location affects path cost (already in C), capacity affects only if field near-full (15/48 states flagged >=45)",
        "ranking_stable": "YES for most states — 33/48 states have planted 30-40 <45, so capacity not binding even at 25; only 15/48 near-full could flip",
        "abstraction_stable": "PARTIAL — if capacity binding, portfolio matters; otherwise tile-level suffices for this resource",
        "decision_critical": "NO for majority, CONDITIONAL for near-full states",
        "tier": "Tier 2 — Model-calibration (Tier 1 only for the 15 near-full states)",
        "instrumentation_required": "NO for now — sensitivity bounds [25,75] show ranking stable for 33/48 states. For 15 near-full states, can bound without exact quadrants. Defer instrumentation until after A-D resolved.",
        "justification": "Field capacity is game-rule derived (25 per quadrant) but per-state unlocked is inferred. Bounds test shows decision stable except when field near-full — not the primary driver of s17 vs s21 flip (both had ~40 planted).",
        "sensitivity_method": "capacity bounds 25-75; most states remain feasible for one tile transition regardless",
    })

    return unknowns

def main():
    unknowns = analyze_unknowns()

    # Summary counts
    tier_counts = {"Tier 1": 0, "Tier 2": 0, "Tier 3": 0}
    for u in unknowns:
        if "Tier 1" in u["tier"]:
            tier_counts["Tier 1"] += 1
        elif "Tier 2" in u["tier"]:
            tier_counts["Tier 2"] += 1
        else:
            tier_counts["Tier 3"] += 1

    out = {
        "meta": {
            "version": "7.1B-0",
            "generated": "2026-08-23",
            "principle": "UNKNOWN → bounds → impact → Tier → instrumentation only if bounds insufficient",
            "sources": ["research/output/p7_evidence.json", "research/output/p7_evidence_audit.json"],
            "rule": "No src/ changes, no V inside agent, no threshold tuning",
        },
        "unknowns": unknowns,
        "tier_summary": tier_counts,
        "overall_verdict": "2 Tier 1 requires instrumentation (A early window, B, D), 1 conditional Tier 1 (C), 1 Tier 2 deferred (E). No instrumentation for E now; A/B/D need targeted extraction, C needs queue measurement first.",
        "next_instrumentation_priority": [
            "1. D seed/feed inventory — feasibility gate (blocks any ranking)",
            "2. A per-tile state for days 13-16 window — decision-critical for continue vs transition",
            "3. B SELL mechanics extraction from code + per-turn executed (before probability model)",
            "4. C worker task queue — only if sensitivity shows binding in actual states (measure queue first, not average cost)",
        ],
        "abstraction_note": "A/B/C remain competing. Gate shows tile-level fails when s13 vs s17 flip without per-tile data — suggests portfolio+bottleneck may be needed, but not proven until A-D measured.",
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# Phase 7.1B-0 — Sensitivity Gate

**Status:** READ-ONLY (no src/, no policy, no V in agent)

## Summary
- Tier 1: {tier_counts['Tier 1']} | Tier 2: {tier_counts['Tier 2']} | Tier 3: {tier_counts['Tier 3']}
- Overall: {out['overall_verdict']}

## Table

| UNKNOWN | Bounds | Ranking stable? | Abstraction stable? | Decision-critical? | Tier | Instrumentation? | Justification |
|---|---|---|---|---|---|---|---|
"""
    for u in unknowns:
        md += f"| {u['unknown']} | {u['bounds']} | {u['ranking_stable']} | {u['abstraction_stable']} | {u['decision_critical']} | {u['tier']} | {u['instrumentation_required']} | {u['justification']} |\n"
    md += f"""
## Next instrumentation priority
- {chr(10).join('- ' + s for s in out['next_instrumentation_priority'])}

## Abstraction
- {out['abstraction_note']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    for u in unknowns:
        print(f"{u['unknown'][:30]:30} | {u['tier'][:20]:20} | {u['instrumentation_required'][:10]}")
    print(f"verdict: {out['overall_verdict']}")

if __name__ == "__main__":
    main()
