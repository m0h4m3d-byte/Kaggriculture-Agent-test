"""Extract exact per-day decision tables (with quantities) from the Ryo replay.

Research artifact for the Ryo_Hasegawa behavioral clone (MEASURED tables).
Parses ONLY replays/LEADER DATA/Ryo Hasegawa-8-22-2026.json, seat 1.
Same extraction rules as leader_behavioral_clone/validation/analyze_replay.py.
"""
import json

RAW = json.load(open("replays/LEADER DATA/Ryo Hasegawa-8-22-2026.json", encoding="utf-8"))
SEAT = 1
days = {}
order = []
for step in RAW["steps"]:
    frame = step[SEAT]
    obs = frame.get("observation") or {}
    if not obs:
        continue
    d = int(obs["day"])
    if d not in days:
        days[d] = {"hires": 0, "land": 0, "animals": {}, "seeds": {},
                   "wheat_product": 0, "sells": {}}
        order.append(d)
    day = days[d]
    action = frame.get("action") or {}
    for o in (action.get("market") or []):
        op = o[0]
        if op == "HIRE":
            day["hires"] += 1
        elif op == "BUY_LAND":
            day["land"] += 1
        elif op == "BUY_ANIMAL":
            day["animals"][o[1]] = day["animals"].get(o[1], 0) + int(o[2])
        elif op == "BUY_SEED":
            day["seeds"][o[1]] = day["seeds"].get(o[1], 0) + int(o[2])
        elif op == "BUY_PRODUCT" and o[1] == "WHEAT":
            day["wheat_product"] += int(o[2])
        elif op == "SELL":
            day["sells"][o[1]] = day["sells"].get(o[1], 0) + int(o[2])

out = []
for d in order:
    t = days[d]
    out.append("d%-2d hires=%-3d land=%d animals=%-22s seeds=%-38s wheatProd=%s"
               % (d, t["hires"], t["land"],
                  json.dumps(t["animals"]), json.dumps(t["seeds"]),
                  t["wheat_product"]))
    out.append("     sells=%s" % json.dumps(t["sells"]))
open("research/output/ryo_orders_exact.txt", "w", encoding="utf-8").write("\n".join(out))
print("WROTE", len(order), "days")

