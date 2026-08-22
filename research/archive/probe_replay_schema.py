"""Probe farm/order/private schema of leader replays."""
import json

d = json.load(open("replays/LEADER DATA/0KAWASHIGI.json", encoding="utf-8"))
out = []
f = d["steps"][300][0]["observation"]["farms"][0]
out.append("farm keys: " + str(sorted(f.keys())))
for k in ("shed", "animals", "unlocked_quadrants", "structures"):
    out.append(f"{k}: {repr(f.get(k))[:220]}")
first = None
for t, st in enumerate(d["steps"]):
    a = (st[0] or {}).get("action") or {}
    mk = a.get("market") or []
    if mk:
        first = (t, mk[:3])
        break
out.append("first market orders: " + repr(first))
o = d["steps"][300][0]["observation"]
out.append("private keys: " + str(sorted((o.get("private") or {}).keys())))
out.append("town: " + repr(o.get("town"))[:200])
with open("research/output/p6_schema3.log", "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
print("ok")
