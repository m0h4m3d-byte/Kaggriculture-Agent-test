"""
p7_snapshot_history.py — Phase 7.1B.3 Snapshot vs History Disambiguation (READ-ONLY)

No V, no score, no src/ changes.
Question: can decision be explained by current snapshot + rich state,
or does it need history/trajectory even after fixing snapshot?

Builds matched-state pairs where current snapshot ≈ identical:
  tile state, geometry, portfolio, worker/farmer, market, temporal, legal, shared resources
Then checks if action differs. If yes, compare histories.

Output: research/output/p7_snapshot_history.json + .md
Coverage: total_states, matched_pairs, groups_with/without conflict, explainable fractions
Verdict: C hierarchical vs D trajectory
"""
import json
import os
from collections import defaultdict, Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_JSON = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p7_snapshot_history.json")
OUT_MD = os.path.join(HERE, "output", "p7_snapshot_history.md")

def snapshot_signature(rec):
    """Rich snapshot: coarse buckets to allow matching, but decision-relevant."""
    sb = rec["state_before"]
    # Tile summary: counts per crop, mature count, watered count
    tiles = sb["tiles_sparse"]
    crop_counts = Counter(t.get("crop") for t in tiles if t.get("kind")=="PLANT")
    mature = sum(1 for t in tiles if t.get("kind")=="PLANT" and t.get("yield_units",0)>0)
    watered = sum(1 for t in tiles if t.get("kind")=="PLANT" and t.get("watered_today"))
    # Geometry: farmer position bucket (quadrant) + hands count
    fx, fy = sb["field"]["farmer"]
    farmer_quad = ("N" if fy<5 else "S") + ("W" if fx<5 else "E")
    hands = len(sb["field"]["hands"])
    # Portfolio coarse
    cash_b = int(sb["cash"] // 1000)  # coarser than before
    shed_total = sum(sb["shed"].values())
    shed_b = shed_total // 20
    seeds_total = sum(sb["seeds"].values())
    # Market price buckets
    prices = sb["market"]["prices"]
    price_b = (prices.get("STRAWBERRY",0)//40, prices.get("WHEAT",0)//10, prices.get("MELON",0)//50)
    # Temporal
    day = sb["time"]["day"]
    # Legal
    legal_f = tuple(sorted(rec["legal_farm"]["farmer"]))
    legal_m = tuple(sorted(rec["legal_market"]))
    # Shared
    unlocked = len(sb["field"]["unlocked_quadrants"])
    return (tuple(sorted(crop_counts.items())), mature//5, watered//5, farmer_quad, hands, cash_b, shed_b, seeds_total//10, price_b, day//5, legal_f, legal_m, unlocked)

def history_signature(rec, all_recs_by_seed, seed):
    """History up to before this state: previous actions, purchases, harvests."""
    # Find all previous states in same seed with day < current day
    cur_day = rec["state_before"]["time"]["day"]
    prev = [r for r in all_recs_by_seed[seed] if r["state_before"]["time"]["day"] < cur_day]
    # Count previous PLANT actions
    plants = sum(1 for r in prev if "PLANT" in str(r["action_taken"]["farmer"]))
    buys = sum(1 for r in prev if "BUY_SEED" in str(r["action_taken"]["market"]))
    harvests = sum(1 for r in prev if "HARVEST" in str(r["action_taken"]["farmer"]))
    return (plants//5, buys//5, harvests//5, len(prev)//10)

def main():
    with open(IN_JSON, encoding="utf-8") as fh:
        data = json.load(fh)
    games = data["games"]
    all_recs = []
    by_seed = defaultdict(list)
    for seed, states in games.items():
        for rec in states:
            rec["_seed"] = seed
            all_recs.append(rec)
            by_seed[seed].append(rec)
    for seed in by_seed:
        by_seed[seed].sort(key=lambda r: (r["state_before"]["time"]["day"], r["state_before"]["time"]["hour"]))

    # Group by snapshot signature
    snap_groups = defaultdict(list)
    for rec in all_recs:
        snap_groups[snapshot_signature(rec)].append(rec)

    total_states = len(all_recs)
    matched_groups = [g for g in snap_groups.values() if len(g) >= 2]
    matched_pairs = sum(len(g)*(len(g)-1)//2 for g in matched_groups)
    groups_with_conflict = 0
    groups_without = 0
    conflict_details = []
    for group in matched_groups:
        actions = set(str(r["action_taken"]["farmer"]) for r in group)
        if len(actions) > 1:
            groups_with_conflict += 1
            # Check if history explains
            hist_sigs = set(history_signature(r, by_seed, r["_seed"]) for r in group)
            conflict_details.append({
                "group_size": len(group),
                "actions": list(actions)[:3],
                "hist_sigs": len(hist_sigs),
                "snap_sig": str(snapshot_signature(group[0]))[:80],
            })
        else:
            groups_without += 1

    total_groups = len(snap_groups)
    snapshot_explainable = groups_without / len(matched_groups) if matched_groups else 0
    history_explainable = 0
    # Among conflicting groups, does history differ?
    history_differs = sum(1 for g in matched_groups if len(set(str(r["action_taken"]["farmer"]) for r in g))>1 and len(set(history_signature(r, by_seed, r["_seed"]) for r in g))>1)
    if groups_with_conflict:
        history_explainable = history_differs / groups_with_conflict

    unresolved = 1 - snapshot_explainable - (history_explainable * (groups_with_conflict/len(matched_groups) if matched_groups else 0))

    # Verdict C vs D
    if groups_with_conflict == 0:
        verdict = "A/C — Snapshot sufficient (no conflict in matched snapshots) — but groups are coarse, need finer test"
    elif history_explainable > 0.6:
        verdict = "D — History/trajectory explains conflicts (history differs in >60% of conflicting groups)"
    elif len(matched_groups) < 10:
        verdict = "Insufficient matched groups — need coarser signature or more states to test C vs D"
    else:
        verdict = "C — Hierarchical snapshot (different action types need different partitions) — history helps but not dominant"

    out = {
        "meta": {"version": "7.1B.3", "total_states": total_states, "total_groups": total_groups, "matched_groups": len(matched_groups), "matched_pairs": matched_pairs},
        "coverage": {
            "total_states": total_states,
            "total_groups": total_groups,
            "matched_groups": len(matched_groups),
            "matched_pairs": matched_pairs,
            "groups_with_action_conflict": groups_with_conflict,
            "groups_without_action_conflict": groups_without,
            "snapshot_explainable_fraction": snapshot_explainable,
            "history_explainable_fraction": history_explainable,
            "unresolved_fraction": unresolved,
        },
        "conflict_details": conflict_details[:5],
        "verdict": verdict,
        "next": "No valuation. Snapshot vs history disambiguated.",
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# Phase 7.1B.3 — Snapshot vs History Disambiguation

**Status:** READ-ONLY, no V, {total_states} states, {total_groups} snapshot groups

## Coverage

- Total states: {total_states}
- Total snapshot groups: {total_groups}
- Matched groups (≥2 states same snapshot): {len(matched_groups)}
- Matched pairs: {matched_pairs}
- Groups with action conflict: {groups_with_conflict}
- Groups without conflict: {groups_without}
- Snapshot explainable: {snapshot_explainable:.2f}
- History explainable (among conflicts): {history_explainable:.2f}
- Unresolved: {unresolved:.2f}

## Verdict

- **{verdict}**

## Sample conflicts

| Group size | Actions | Hist sigs differ? | Snap sig |
|---|---|---|---|
"""
    for cd in conflict_details[:5]:
        md += f"| {cd['group_size']} | {cd['actions']} | {cd['hist_sigs']>1} | {cd['snap_sig']} |\n"
    md += f"""
## Next

{out['next']}
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"matched {len(matched_groups)}/{total_groups}, conflict {groups_with_conflict}, history_explainable {history_explainable:.2f}, verdict: {verdict}")

if __name__ == "__main__":
    main()
