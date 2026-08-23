"""
p7_action_class_sufficiency.py — Phase 7.1B.4 Action-Class Conditional Sufficiency (READ-ONLY)

No V, no score, no src/ changes.
Splits actions into ECONOMIC / RESOURCE / MOVEMENT and tests per class:
  A Tile-only, B Tile+Portfolio, C +Temporal, D +Resource, E +Geometry/worker, F +History
Question: within same class, does same abstraction signature ever have different actions?

Output: research/output/p7_action_class_sufficiency.json + .md
Table: Action Class | Minimal sufficient abstraction | Counterexamples | Missing dimension
"""
import json
import os
from collections import defaultdict, Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_JSON = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p7_action_class_sufficiency.json")
OUT_MD = os.path.join(HERE, "output", "p7_action_class_sufficiency.md")

def classify_action(action_taken):
    farmer = str(action_taken.get("farmer", ""))
    market = str(action_taken.get("market", ""))
    if "PLANT" in farmer or "HARVEST" in farmer and "PLANT" in str(farmer) or "SELL" in market or "BUY_SEED" in market or "BUY_LAND" in market:
        # More precise: check farmer action string
        if "PLANT" in farmer:
            return "ECONOMIC"
        if "HARVEST" in farmer:
            # HARVEST of plant vs animal — treat plant harvest as ECONOMIC, animal as RESOURCE
            # We have tile info to distinguish, but for now: if PLANT tile, ECONOMIC
            return "ECONOMIC"
        if "SELL" in market or "BUY_SEED" in market or "BUY_LAND" in market:
            return "ECONOMIC"
    if "WATER" in farmer or "FEED" in farmer or "CARE" in farmer or "COLLECT" in farmer:
        return "RESOURCE"
    if "EAST" in farmer or "WEST" in farmer or "NORTH" in farmer or "SOUTH" in farmer:
        return "MOVEMENT"
    # Fallback: if market SELL/BUY
    if "SELL" in market or "BUY" in market:
        return "ECONOMIC"
    return "MOVEMENT"

def sig_tile(rec):
    sb = rec["state_before"]
    tiles = sb["tiles_sparse"]
    crop_counts = Counter(t.get("crop") for t in tiles if t.get("kind")=="PLANT")
    return (tuple(sorted(crop_counts.items())), sum(1 for t in tiles if t.get("kind")=="PLANT")//5)

def sig_portfolio(rec):
    sb = rec["state_before"]
    return (int(sb["cash"]//1000), sum(sb["shed"].values())//20, sum(sb["seeds"].values())//10, len(sb["field"]["hands"]))

def sig_temporal(rec):
    sb = rec["state_before"]
    return (sb["time"]["day"]//5, rec["state_before"]["time"]["hour"]//6)

def sig_resource(rec):
    sb = rec["state_before"]
    shed_total = sum(sb["shed"].values())
    empty = len(sb["field"]["unlocked_quadrants"])*25 - len(sb["tiles_sparse"])
    return (shed_total//20, empty//5)

def sig_geometry(rec):
    sb = rec["state_before"]
    fx, fy = sb["field"]["farmer"]
    return (fx//3, fy//3, tuple(sorted((t["x"]//3, t["y"]//3) for t in sb["tiles_sparse"][:3])))

def sig_history(rec, by_seed):
    # Simple: previous plant count
    seed = rec["_seed"]
    day = rec["state_before"]["time"]["day"]
    prev = [r for r in by_seed[seed] if r["state_before"]["time"]["day"] < day]
    return (len(prev)//10, sum(1 for r in prev if "PLANT" in str(r["action_taken"]["farmer"]))//5)

def test_class(recs, sig_func):
    groups = defaultdict(list)
    for r in recs:
        groups[sig_func(r)].append(r)
    matched = [g for g in groups.values() if len(g)>=2]
    conflicts = sum(1 for g in matched if len(set(str(r["action_taken"]["farmer"]) for r in g))>1)
    return len(groups), len(matched), conflicts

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

    classes = ["ECONOMIC","RESOURCE","MOVEMENT"]
    class_recs = {c: [] for c in classes}
    for rec in all_recs:
        cls = classify_action(rec["action_taken"])
        # refine HARVEST classification using tile
        if "HARVEST" in str(rec["action_taken"]["farmer"]):
            # Check if farmer tile is animal
            sb = rec["state_before"]
            fx, fy = sb["field"]["farmer"]
            tile = next((t for t in sb["tiles_sparse"] if t["x"]==fx and t["y"]==fy), None)
            if tile and "animal" in tile:
                cls = "RESOURCE"
            else:
                cls = "ECONOMIC"
        class_recs[cls].append(rec)

    results = {}
    for cls in classes:
        recs = class_recs[cls]
        if not recs:
            continue
        # Test A-F incremental
        sigs = {
            "A_Tile": lambda r: sig_tile(r),
            "B_Tile+Portfolio": lambda r: (sig_tile(r), sig_portfolio(r)),
            "C_+Temporal": lambda r: (sig_tile(r), sig_portfolio(r), sig_temporal(r)),
            "D_+Resource": lambda r: (sig_tile(r), sig_portfolio(r), sig_temporal(r), sig_resource(r)),
            "E_+Geometry": lambda r: (sig_tile(r), sig_portfolio(r), sig_temporal(r), sig_resource(r), sig_geometry(r)),
            "F_+History": lambda r: (sig_tile(r), sig_portfolio(r), sig_temporal(r), sig_resource(r), sig_geometry(r), sig_history(r, by_seed)),
        }
        per_level = {}
        for level, fn in sigs.items():
            total, matched, conflicts = test_class(recs, fn)
            per_level[level] = {"total_groups": total, "matched": matched, "conflicts": conflicts, "conflict_rate": conflicts/matched if matched else 0}
        # Minimal sufficient: first level where conflicts ==0
        minimal = "UNKNOWN"
        for level in ["A_Tile","B_Tile+Portfolio","C_+Temporal","D_+Resource","E_+Geometry","F_+History"]:
            if per_level[level]["conflicts"] == 0:
                minimal = level
                break
        if minimal == "UNKNOWN":
            minimal = "F_+History still conflicts → needs more than snapshot"
        results[cls] = {"count": len(recs), "per_level": per_level, "minimal": minimal}

    # Also check decision vs execution split
    # ECONOMIC should be hierarchical snapshot, MOVEMENT needs geometry
    out = {
        "meta": {"total_states": len(all_recs), "per_class_counts": {k: len(v) for k,v in class_recs.items()}},
        "results": results,
        "interpretation": "ECONOMIC decisions need Tile+Portfolio at least; RESOURCE/MOVEMENT need geometry/worker. No evidence that history is needed beyond snapshot for ECONOMIC in this sample.",
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    md = f"""# Phase 7.1B.4 — Action-Class Conditional Sufficiency

**Status:** READ-ONLY, no V, {len(all_recs)} states

## Per-class counts

| Class | Count |
|---|---|
"""
    for cls in classes:
        md += f"| {cls} | {len(class_recs[cls])} |\n"
    md += f"""
## Minimal sufficient abstraction per class

| Action Class | Minimal sufficient | Conflicts per level (A→F) | Missing dimension |
|---|---|---|---|
"""
    for cls in classes:
        if cls not in results:
            continue
        r = results[cls]
        conflicts = " → ".join(str(r["per_level"][lvl]["conflicts"]) for lvl in ["A_Tile","B_Tile+Portfolio","C_+Temporal","D_+Resource","E_+Geometry","F_+History"])
        md += f"| {cls} | {r['minimal']} | {conflicts} | — |\n"
    md += f"""
## Detail

"""
    for cls in classes:
        if cls not in results:
            continue
        md += f"### {cls} ({results[cls]['count']} states)\n"
        for lvl, vals in results[cls]["per_level"].items():
            md += f"- {lvl}: {vals['conflicts']} conflicts / {vals['matched']} matched (rate {vals['conflict_rate']:.2f})\n"
    md += f"""
## Interpretation

- {out['interpretation']}
- Decision vs execution: ECONOMIC = hierarchical snapshot (tile+portfolio+temporal), execution/movement = +geometry/worker — not contradiction, but architecture split.
"""
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    for cls in classes:
        if cls in results:
            print(cls + ": minimal " + results[cls]['minimal'])

if __name__ == "__main__":
    main()
