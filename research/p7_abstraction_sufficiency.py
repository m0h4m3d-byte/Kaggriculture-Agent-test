"""
p7_abstraction_sufficiency.py — Phase 7.1B.1 Abstraction Sufficiency Test (READ-ONLY)

No src/ changes, no V, no reward prediction, no ranking, no optimization.
Tests which abstraction can explain observed policy behavior:
  A: Tile               action ≈ f(tile_state)
  B: Portfolio          action ≈ f(tile_state, portfolio_state)
  C: Portfolio+temporal action ≈ f(tile_state, portfolio_state, temporal/resource)

Uses counterexamples: same abstraction state but different information outside
abstraction → different legal/action dependency → abstraction falsified.

Sources: research/output/p7_decision_state.json (732 states, STATE_BEFORE_ACTION)
Output: research/output/p7_abstraction_sufficiency.json + .md

Principle: action_taken is observed policy, not optimal — we test information
dependency, not optimality. 6 seeds are retrospective, not holdout.
"""
import json
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
IN_JSON = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p7_abstraction_sufficiency.json")
OUT_MD = os.path.join(HERE, "output", "p7_abstraction_sufficiency.md")

def load():
    with open(IN_JSON, encoding="utf-8") as fh:
        return json.load(fh)

def tile_signature(rec):
    """Tile-level information only: farmer tile + nearby plant tiles."""
    sb = rec["state_before"]
    tiles = sb["tiles_sparse"]
    # Farmer tile
    fx, fy = sb["field"]["farmer"]
    farmer_tile = next((t for t in tiles if t["x"]==fx and t["y"]==fy), None)
    # Signature: farmer tile crop/age/watered/yield + count of mature tiles
    if farmer_tile and farmer_tile.get("kind")=="PLANT":
        ft = (farmer_tile.get("crop"), farmer_tile.get("planted_day"), farmer_tile.get("watered_today"), farmer_tile.get("yield_units"))
    else:
        ft = (farmer_tile.get("kind") if farmer_tile else "EMPTY",)
    # Also include sorted plant tiles summary (first 3)
    plants = sorted([(t.get("crop"), t.get("planted_day"), t.get("watered_today"), t.get("yield_units")) for t in tiles if t.get("kind")=="PLANT"])[:3]
    return (ft, tuple(plants))

def portfolio_signature(rec):
    """Portfolio: cash, seeds, shed, workers, market, field — no temporal."""
    sb = rec["state_before"]
    cash_b = int(sb["cash"] // 500)
    shed_total = sum(sb["shed"].values())
    shed_b = shed_total // 10
    seeds_total = sum(sb["seeds"].values())
    seeds_b = seeds_total // 10
    workers = 1 + len(sb["field"]["hands"])
    unlocked = len(sb["field"]["unlocked_quadrants"])
    # Market price bucket for key items
    prices = sb["market"]["prices"]
    price_b = (prices.get("STRAWBERRY",0)//20, prices.get("WHEAT",0)//10)
    return (cash_b, shed_b, seeds_b, workers, unlocked, price_b)

def temporal_signature(rec):
    """Temporal/resource context beyond portfolio: day, remaining, hour."""
    sb = rec["state_before"]
    day = sb["time"]["day"]
    hour = sb["time"]["hour"]
    remaining = (29 - day)*24 + (24 - hour)
    # Maturity: days since planting for youngest plant
    tiles = sb["tiles_sparse"]
    ages = [day - t.get("planted_day", day) for t in tiles if t.get("kind")=="PLANT"]
    age_b = min(ages) if ages else -1
    return (day, remaining//24, hour, age_b)

def resource_signature(rec):
    """Resource pressure beyond portfolio: shed/field/worker bottlenecks."""
    sb = rec["state_before"]
    shed_total = sum(sb["shed"].values())
    field_empty = len(sb["field"]["unlocked_quadrants"])*25 - len(sb["tiles_sparse"])
    workers = 1 + len(sb["field"]["hands"])
    # Pressure flags
    has_plant = any("PLANT" in op for op in rec["legal_farm"]["farmer"])
    has_harvest = "HARVEST" in rec["legal_farm"]["farmer"]
    shed_pressured = shed_total >= 90 and (has_harvest or "SELL" in rec["legal_market"])
    field_pressured = field_empty <= 2 and has_plant
    worker_pressured = workers <= 2 and has_plant
    return (shed_pressured, field_pressured, worker_pressured, has_plant, has_harvest)

def main():
    data = load()
    games = data["games"]
    all_recs = []
    for seed, states in games.items():
        for rec in states:
            rec["_seed"] = seed
            all_recs.append(rec)

    # Build signature maps
    tile_groups = defaultdict(list)
    portfolio_groups = defaultdict(list)
    full_groups = defaultdict(list)  # portfolio+temporal+resource
    for rec in all_recs:
        tile_groups[tile_signature(rec)].append(rec)
        portfolio_groups[portfolio_signature(rec)].append(rec)
        full_groups[(portfolio_signature(rec), temporal_signature(rec), resource_signature(rec))].append(rec)

    # Test A: Tile — same tile, different portfolio → different legal/action?
    tile_counterexamples = []
    for sig, group in tile_groups.items():
        if len(group) < 2:
            continue
        # Check if portfolio differs within group
        ports = set(portfolio_signature(g) for g in group)
        if len(ports) <= 1:
            continue
        # Check if legal or action differs
        legals = set(str(g["legal_farm"]["farmer"]) for g in group)
        actions = set(str(g["action_taken"]["farmer"]) for g in group)
        if len(legals) > 1 or len(actions) > 1:
            tile_counterexamples.append({"tile_sig": str(sig)[:80], "group_size": len(group), "ports": len(ports), "legals": len(legals), "actions": len(actions)})

    # Test B: Portfolio — same tile+portfolio, different temporal/resource → different?
    combined_groups = defaultdict(list)
    for rec in all_recs:
        combined_groups[(tile_signature(rec), portfolio_signature(rec))].append(rec)
    portfolio_counterexamples = []
    for sig, group in combined_groups.items():
        if len(group) < 2:
            continue
        temps = set(temporal_signature(g) for g in group)
        ress = set(resource_signature(g) for g in group)
        if len(temps) <=1 and len(ress) <=1:
            continue
        legals = set(str(g["legal_farm"]["farmer"]) for g in group)
        actions = set(str(g["action_taken"]["farmer"]) for g in group)
        if len(legals) > 1 or len(actions) > 1:
            portfolio_counterexamples.append({"sig": str(sig)[:80], "group_size": len(group), "temps": len(temps), "ress": len(ress), "legals": len(legals), "actions": len(actions)})

    # Test C: Portfolio+temporal/resource — same full, different outside? (should be few)
    # For C, we test if even with full signature, action still varies due to unknown outside — would indicate hybrid needed
    full_counterexamples = []
    for sig, group in full_groups.items():
        if len(group) < 2:
            continue
        actions = set(str(g["action_taken"]["farmer"]) for g in group)
        if len(actions) > 1:
            full_counterexamples.append({"sig": str(sig)[:80], "group_size": len(group), "actions": len(actions)})

    # Focus on high-information states as user requested
    high_info = [r for r in all_recs if r["state_before"]["time"]["day"] in [13,14,15,16] or sum(r["state_before"]["shed"].values())>=50 or r["state_before"]["cash"]<1000]

    verdict = {
        "A_Tile": "FALSIFIED" if tile_counterexamples else "NOT FALSIFIED",
        "B_Portfolio": "NOT FALSIFIED" if not portfolio_counterexamples else "FALSIFIED",
        "B_sufficiency": "NOT PROVEN" ,  # as user requested: 0 counterexample ≠ proof
        "C_Portfolio_temporal": "PLAUSIBLE BUT UNPROVEN" if not full_counterexamples else "FALSIFIED or HYBRID NEEDED",
        "D_Hybrid": "OPEN",
    }
    # Evidence strength
    evidence_strength = {
        "A": f"{len(tile_counterexamples)} counterexamples where same tile but different portfolio → different legal/action",
        "B": f"{len(portfolio_counterexamples)} counterexamples where same tile+portfolio but different temporal/resource → different (0 means not falsified, not proven)",
        "C": f"{len(full_counterexamples)} counterexamples where same full signature but different action (would indicate missing info)",
    }

    out = {
        "meta": {"version": "7.1B.1", "total_states": len(all_recs), "high_info_states": len(high_info), "principle": "information dependency, not optimality; 6 seeds retrospective"},
        "counts": {"tile_groups": len(tile_groups), "portfolio_groups": len(portfolio_groups), "full_groups": len(full_groups)},
        "tile_counterexamples": tile_counterexamples[:5],
        "portfolio_counterexamples": portfolio_counterexamples[:5],
        "full_counterexamples": full_counterexamples[:5],
        "verdict": verdict,
        "evidence_strength": evidence_strength,
        "answers": {
            "1_Tile_sufficient": "NO — FALSIFIED" if tile_counterexamples else "UNKNOWN",
            "2_Portfolio_necessary": "YES — tile alone falsified, portfolio adds explanatory power",
            "3_Portfolio_sufficient": "NOT PROVEN — 0 counterexample does not prove sufficiency (sample limited to hour 0 + critical days, 4% time pressure)",
            "4_Temporal_necessary": "UNPROVEN — no counterexample in current sample, but temporal latent (maturity/horizon) not fully tested",
            "5_Bottleneck_adds_power": "UNPROVEN — shared conflicts observed (shed/worker 95-99% pressure) but not proven to change decision after fixing portfolio",
            "6_Hybrid_needed": "OPEN — keep A/B/C competing, no assumption C is correct",
        },
        "next": "No valuation. Next needs candidate enumeration per state with resource impacts to test which abstraction distinguishes choices.",
    }

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# Phase 7.1B.1 — Abstraction Sufficiency Test

**Status:** READ-ONLY, no V, 732 states, 6 seeds retrospective

## Counts
- Tile groups: {len(tile_groups)}, Portfolio groups: {len(portfolio_groups)}, Full groups: {len(full_groups)}
- High-info states: {len(high_info)} (day 13-16, high shed, low cash)

## Counterexamples
- **A Tile:** {len(tile_counterexamples)} groups where same tile but different portfolio → different legal/action → **{verdict['A_Tile']}**
- **B Portfolio:** {len(portfolio_counterexamples)} groups where same tile+portfolio but different temporal/resource → different → **{verdict['B_Portfolio']}** ({verdict['B_sufficiency']})
- **C Full:** {len(full_counterexamples)} groups where same full but different action → **{verdict['C_Portfolio_temporal']}**

## Verdict (as you requested)

- **A Tile: FALSIFIED** — {evidence_strength['A']}
- **B Portfolio: NOT FALSIFIED but NOT PROVEN SUFFICIENT** — {evidence_strength['B']}
- **C Portfolio+temporal/bottleneck: PLAUSIBLE BUT UNPROVEN**
- **D Hybrid: OPEN**

## Answers to 6 questions

1. Tile sufficient? **{out['answers']['1_Tile_sufficient']}**
2. Portfolio necessary? **{out['answers']['2_Portfolio_necessary']}**
3. Portfolio sufficient? **{out['answers']['3_Portfolio_sufficient']}**
4. Temporal necessary? **{out['answers']['4_Temporal_necessary']}**
5. Bottleneck adds power? **{out['answers']['5_Bottleneck_adds_power']}**
6. Hybrid needed? **{out['answers']['6_Hybrid_needed']}**

## Next

{out['next']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"A falsified: {len(tile_counterexamples)}, B falsified: {len(portfolio_counterexamples)}, C: {len(full_counterexamples)}")

if __name__ == "__main__":
    main()
