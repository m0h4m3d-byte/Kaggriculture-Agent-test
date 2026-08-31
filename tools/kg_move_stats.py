"""Movement/order stats from a kaggriculture replay (read-only forensic).

Usage: python tools/kg_move_stats.py <replay.json> [<replay.json> ...]
Per-seat: moves / tile-ops / PASS / market orders + per-day move rate,
to compare ladder opponents against our tools/move_audit.py local numbers.
"""
import io
import json
import sys
from collections import Counter

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

MOVES = {"NORTH", "SOUTH", "EAST", "WEST"}
TILE_OPS = {"WATER", "HARVEST", "FERTILIZE", "CARE", "FEED", "COLLECT_FERTILIZER",
            "BUILD_PASTURE", "BUILD_COOP", "DIG", "PLACE", "PICKUP", "PLANT"}

for path in sys.argv[1:]:
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    teams = d["info"]["TeamNames"]
    steps = d["steps"]
    tpd = d["configuration"].get("turnsPerDay", 24)
    ndays = len(steps) // tpd
    finals = d.get("rewards") or [a.get("reward") for a in steps[-1]]
    print(f"EPISODE {d['info']['EpisodeId']}  TEAMS {teams}  FINAL={finals}")
    for p, name in enumerate(teams):
        c = Counter()
        byday = Counter()
        for t in range(1, len(steps)):
            a = steps[t][p].get("action") or {}
            ops = []
            if a.get("farmer"):
                ops.append(a["farmer"][0] if isinstance(a["farmer"], list) and a["farmer"] else a["farmer"])
            for h in (a.get("hands") or []):
                ops.append(h[0] if h else "PASS")
            if not ops:
                ops = ["PASS"]
            day = t // tpd
            for op in ops:
                op = str(op)
                if op in MOVES:
                    c["moves"] += 1
                    byday[day] += 1
                elif op in TILE_OPS:
                    c["tile_ops"] += 1
                elif op == "PASS":
                    c["pass"] += 1
                else:
                    c["other_" + op] += 1
            c["orders"] += len(a.get("market") or [])
        peak_day = max(byday, key=lambda k: byday[k]) if byday else -1
        print(f"  [{p}] {name}: moves={c['moves']} tile_ops={c['tile_ops']} "
              f"pass={c['pass']} orders={c['orders']} "
              f"moves/day avg={c['moves']/max(1, ndays):.1f} "
              f"peak_day={peak_day}({byday[peak_day]}) "
              f"move_share={c['moves']/max(1, c['moves']+c['tile_ops']+c['pass']):.1%}")
    print()
