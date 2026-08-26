"""Debug v2: raw market inventory trajectory over early steps."""
import json
import sys

fn = sys.argv[1] if len(sys.argv) > 1 else \
    "tools/out/replays_v16/episode-99334051-replay.json"
data = json.load(open(fn, encoding="utf-8"))
steps = data["steps"]
ITEMS = ["WHEAT", "MILK", "MELON", "WOOL", "STRAWBERRY"]
print("obs0.step =", steps[0][0]["observation"].get("step"))
for i in range(0, 6):
    oi = steps[i][0]["observation"]
    m = oi.get("market") or {}
    inv = m.get("inventory") or {}
    pr = m.get("prices") or {}
    sel = {k: inv.get(k) for k in ITEMS}
    prsel = {k: pr.get(k) for k in ITEMS}
    acts = [json.dumps(steps[i][p].get("action"))[:80] for p in range(2)]
    print(f"--- step{i} day={oi.get('day')} hour={oi.get('hour')}")
    print("   inv:", sel)
    print("   pr :", prsel)
    print("   act0:", acts[0])
    print("   act1:", acts[1])

