"""
p7_economic_evidence.py — Phase 7.1A Economic Evidence Extraction (READ-ONLY)

No src/ or policy changes, no V computation, no ranking, no optimization.
Consumes:
  research/output/p7_cf_results.json      (paired counterfactuals, 6 seeds x 6 arms)
  research/output/sell_telemetry_results.json (executed SELL baseline, mandatory)
  src/coord/valuation.py MARKET_PARAMS    (game spec, read-only)
  src/constants.py (if available)

Produces:
  research/output/p7_evidence.json  — evidence table with strict A/B/C/D/E/F split
    A — Decision-time information (what agent knew at hour 0 of day d)
    B — Observed outcome (what happened after, used only for validation)
    C — Historical estimators (derivable from history < t only)
    D — Counterfactual evidence (paired arm same seed/day)
    E — Shared constraints / bottlenecks (all resources, evidence-driven)
    F — Unknowns + uncertainty

Principles:
  Evidence → Hypothesis → Validation → Capability
  No future outcome used as decision-time input.
  No assumed formula for SELL/worker/path — facts extracted first, models later.
"""
import json
import os
import statistics
from collections import defaultdict, Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "output")
P7_CF = os.path.join(OUT_DIR, "p7_cf_results.json")
SELL_TEL = os.path.join(OUT_DIR, "sell_telemetry_results.json")
OUT_JSON = os.path.join(OUT_DIR, "p7_evidence.json")

SEEDS = [3, 6, 12, 15, 17, 21]
ARMS = ["base", "h45conv", "h8feed", "h6export", "h3oneshot", "h3exit"]
# Representative days covering engine transitions, market inflections, bottlenecks,
# high inventory, pre-terminal horizon — not just h45conv days
REP_DAYS = [0, 7, 13, 17, 19, 22, 25, 27, 29]

ALL_RESOURCES = [
    "workers", "sell_capacity_queue", "shed_capacity", "cash",
    "field_capacity", "seeds_feed_inventory", "crop_maturity_timing",
    "animal_production_feed", "remaining_turns", "movement_path", "market_state"
]

def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)

def eod(g, day):
    return g.get("eod", {}).get(str(day), {})

def extract_sell_mechanics(sell_tel):
    """Extract SELL execution facts without assuming formula."""
    facts = {"sources": ["research/output/sell_telemetry_results.json"], "notes": []}
    # sell_telemetry has per-seed {plain, inst}; inst.data contains submitted/sell_units/overflow/turn_meta
    # Check hard cap, ordering, overflow, price timing across available seeds
    caps = []
    overflows = []
    submitted_vs_executed = []
    for seed_key, entry in sell_tel.items():
        inst = entry.get("inst", {}).get("data", {})
        submitted = inst.get("submitted", [])
        sell_units = inst.get("sell_units", {})
        overflow = inst.get("overflow", {})
        turn_meta = inst.get("turn_meta", [])
        # cap evidence: max submitted orders per turn
        for turn_orders in submitted:
            caps.append(len(turn_orders))
        # overflow evidence
        if isinstance(overflow, dict):
            overflows.extend(list(overflow.values()))
        elif isinstance(overflow, list):
            overflows.extend(overflow)
        # submitted vs executed gap (sell_units is per-item executed totals vs submitted)
        if sell_units:
            facts.setdefault("sell_units_sample", {})[seed_key] = sell_units
    facts["max_submitted_orders_per_turn_observed"] = max(caps) if caps else None
    facts["max_submitted_orders_p95"] = sorted(caps)[int(0.95*len(caps))] if caps else None
    # Check if any turn exceeded 10 and what happened
    over_cap = sum(1 for c in caps if c > 10)
    facts["turns_with_submitted_gt_10"] = over_cap
    facts["overflow_events_observed"] = sum(1 for v in overflows if v) if overflows else 0
    facts["unknowns"] = [
        "ordering within queue deterministic? needs turn_meta ordering check",
        "price at submission vs execution? needs kaggriculture.py verification (valuation.py:market_price assumes execution inventory)",
        "market inventory effect on execution? SELL never rejected for inventory, only queue cap",
        "overflow timing EOD vs per-turn? env sheds overflow at EOD (SHED_CAPACITY=100)",
    ]
    return facts

def build_state_evidence(p7):
    rows = []
    # For each seed, pick base as anchor; D will be paired deltas
    for s in SEEDS:
        skey = str(s)
        base = p7.get(skey, {}).get("base")
        if not base:
            continue
        for d in REP_DAYS:
            ed = eod(base, d)
            if not ed:
                continue
            # A: decision-time info (hour 0 of day d)
            # shed, crops, animals, unfed, hands at EOD of previous day = decision-time for next day
            # For day d, decision-time is EOD d-1 (or initial for d=0)
            prev_ed = eod(base, d-1) if d > 0 else {}
            # money at hour 0: from steps list; steps is [[day,hour,money],...]
            money_h0 = None
            for step in base.get("steps", []):
                if step[0] == d and step[1] == 0:
                    money_h0 = step[2]
                    break
            prices_h0 = base.get("prices0", {}).get(str(d), {})
            A = {
                "day": d,
                "money_h0": money_h0,
                "prices_h0": prices_h0,
                "shed_EOD_prev": prev_ed.get("shed", {}),
                "crops_EOD_prev": prev_ed.get("crops", {}),
                "animals_prev": prev_ed.get("animals"),
                "unfed_prev": prev_ed.get("unfed"),
                "hands_prev": prev_ed.get("hands"),
                "field_capacity_prev": {"total_tiles": 25, "note": "Q1 only until land buys; exact unlocked quadrants not in p7 telemetry — UNKNOWN"},
                "seeds_inventory": "UNKNOWN — not in p7 telemetry (needed for plant feasibility)",
                "remaining_turns": (29 - d) * 24,
            }
            # B: observed outcome after decision (EOD d and later)
            B = {
                "shed_EOD": ed.get("shed", {}),
                "crops_EOD": ed.get("crops", {}),
                "animals": ed.get("animals"),
                "unfed": ed.get("unfed"),
                "hands": ed.get("hands"),
                "reward_final": base.get("reward"),
                "orders_submitted_today": "see per-turn orders (not aggregated here)",
            }
            # C: historical estimators (only history < d)
            # For now, report what could be estimated: price trend, cash rate, etc. — but not computed
            hist_prices = []
            for dd in range(max(0, d-5), d):
                pp = base.get("prices0", {}).get(str(dd), {})
                if pp:
                    hist_prices.append(pp)
            C = {
                "hist_prices_window_5d": hist_prices,
                "hist_money_window": [step for step in base.get("steps", []) if step[0] < d and step[1]==0][-5:],
                "note": "drift/confidence/cash_rate estimators would be C, but not computed in 7.1A — only evidence that they are derivable",
            }
            # D: counterfactual evidence (paired arms same seed/day)
            D = {}
            for arm in ARMS[1:]:
                ag = p7.get(skey, {}).get(arm)
                if not ag:
                    continue
                aed = eod(ag, d)
                D[arm] = {
                    "delta_reward_vs_base": ag.get("reward", 0) - base.get("reward", 0),
                    "delta_crops": {k: aed.get("crops", {}).get(k,0) - ed.get("crops", {}).get(k,0) for k in set(list(ed.get("crops", {}).keys()) + list(aed.get("crops", {}).keys()))},
                    "delta_shed": {k: aed.get("shed", {}).get(k,0) - ed.get("shed", {}).get(k,0) for k in ["FERTILIZER","WHEAT","MILK","WOOL"] if k in ed.get("shed", {}) or k in aed.get("shed", {})},
                    "delta_hands": (aed.get("hands") or 0) - (ed.get("hands") or 0),
                    "delta_unfed": (aed.get("unfed") or 0) - (ed.get("unfed") or 0),
                }
            # E: shared constraints / bottlenecks (evidence-driven, all resources)
            E = {}
            # shed constraint
            shed_total = sum(v for v in ed.get("shed", {}).values() if isinstance(v, int))
            E["shed_capacity"] = {"occupancy": shed_total, "capacity": 100, "utilization": shed_total/100 if shed_total else 0, "bottleneck": shed_total >= 90}
            # sell capacity: from submitted orders length vs cap (if available)
            # p7 orders are per game, not per day — rough: count orders with day mapping via steps index
            # For evidence, just report that per-turn queue depth is UNKNOWN in p7 (needs sell_telemetry turn_meta)
            E["sell_capacity_queue"] = {"per_turn_queue_depth": "UNKNOWN in p7 — see sell_telemetry turn_meta", "cap": 10, "bottleneck_evidence": "needs executed vs submitted gap"}
            # workers
            hands = ed.get("hands", 0) or 0
            E["workers"] = {"hands_EOD": hands, "worker_turns_today": hands*24 if hands else 0, "bottleneck": "UNKNOWN — demand not measured (needs task queue length)"}
            # cash
            E["cash"] = {"money_h0": money_h0, "bottleneck": money_h0 is not None and money_h0 < 1000}
            # field
            crops_total = sum(ed.get("crops", {}).values())
            E["field_capacity"] = {"planted_tiles": crops_total, "bottleneck": crops_total >= 45}
            # remaining turns
            E["remaining_turns"] = {"remaining": (29-d)*24, "bottleneck": d >= 27}
            # market state
            E["market_state"] = {"prices_h0": prices_h0, "bottleneck": "UNKNOWN — price floor/crash not evaluated here"}
            # others UNKNOWN
            for r in ["seeds_feed_inventory","crop_maturity_timing","animal_production_feed","movement_path"]:
                E[r] = {"status": "UNKNOWN — not in p7 telemetry at tile granularity"}

            # F: unknowns + uncertainty
            F = {
                "unknowns": [
                    "per-tile planted_day/watered_today/consecutive_unwatered (needs GameState tiles)",
                    "per-worker position and path cost (needs navigation telemetry)",
                    "per-turn executed SELL qty and realized price (needs sell_telemetry turn_meta)",
                    "exact unlocked quadrants and land cost at decision time",
                    "seed inventory and feed wheat inventory at decision time",
                    "task queue length and precedence (water vs harvest vs plant)",
                ],
                "uncertainty": "p7 telemetry is EOD-aggregated; intraday scheduling and queue dynamics are not observable here — Level 1-4 validation must account for this",
            }

            rows.append({
                "seed": s,
                "day": d,
                "anchor_arm": "base",
                "A_decision_time": A,
                "B_observed_outcome": B,
                "C_historical_estimators": C,
                "D_counterfactual": D,
                "E_shared_constraints": E,
                "F_unknowns": F,
            })
    return rows

def main():
    p7 = load_json(P7_CF)
    sell_tel = load_json(SELL_TEL) if os.path.exists(SELL_TEL) else {}

    sell_facts = extract_sell_mechanics(sell_tel)
    rows = build_state_evidence(p7)

    # Summary bottlenecks across all rows
    bottleneck_counts = Counter()
    for r in rows:
        for k, v in r["E_shared_constraints"].items():
            if isinstance(v, dict) and v.get("bottleneck") is True:
                bottleneck_counts[k] += 1

    # Unknowns that block defensible V
    blocking_unknowns = [
        "per-tile state (planted_day, watered_today, yield_units) — blocks q(d) estimation",
        "per-turn executed SELL and realized price — blocks p_exec(d)",
        "per-worker task demand and path cost — blocks C_maintain and supply/demand",
        "seed/feed inventory at decision time — blocks feasibility",
        "exact field capacity (unlocked quadrants) — blocks portfolio coupling",
    ]

    out = {
        "meta": {
            "version": "7.1A",
            "generated": "2026-08-23",
            "sources": ["research/output/p7_cf_results.json", "research/output/sell_telemetry_results.json", "src/coord/valuation.py MARKET_PARAMS"],
            "principle": "Evidence → Hypothesis → Validation → Capability; no future outcome used as decision-time input",
            "seeds": SEEDS,
            "arms": ARMS,
            "rep_days": REP_DAYS,
        },
        "sell_mechanics_evidence": sell_facts,
        "states": rows,
        "bottleneck_summary": dict(bottleneck_counts),
        "blocking_unknowns_for_defensible_V": blocking_unknowns,
        "next_steps": [
            "Extract per-tile and per-turn telemetry (instrumented env) to resolve UNKNOWNs before any V",
            "Build constraint/bottleneck model (7.1B) from evidence, not assumed formulas",
            "Then candidate abstraction (7.1C) and shadow valuation (7.1D) with strict A/B/C/D split",
        ],
        "validation_hierarchy": {
            "L1": "local economic prediction (per-day harvest value)",
            "L2": "counterfactual direction (sign of D vs predicted)",
            "L3": "shared-resource constraints (does prediction survive bottleneck?)",
            "L4": "final reward delta (full 720-step counterfactual)",
            "note": "Failure at L4 does not invalidate L1 — diagnose which layer diverged"
        },
        "candidate_abstraction_note": "Tile-level vs portfolio vs portfolio+bottleneck not assumed; evidence table will decide. Minimal candidate set to explain >$100k gap is UNKNOWN until bottlenecks measured.",
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    print(f"wrote {OUT_JSON} with {len(rows)} states, {len(bottleneck_counts)} bottleneck types, {len(blocking_unknowns)} blocking unknowns")
    # Also print concise summary
    print("\n=== Bottleneck summary (count of states where bottleneck=True) ===")
    for k, c in bottleneck_counts.most_common():
        print(f"  {k}: {c}/{len(rows)}")
    print("\n=== Blocking unknowns for defensible V ===")
    for u in blocking_unknowns:
        print(f"  - {u}")

if __name__ == "__main__":
    main()
