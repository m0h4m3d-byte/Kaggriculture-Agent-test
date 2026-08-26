"""Deep forensic on episode 99781149 (vs Leonid Matetskiy, won by $43)."""
import json
import sys

sys.path.insert(0, ".")
data = json.load(open("episode-99781149-replay.json", encoding="utf-8"))
rew = data.get("rewards") or [0, 0]
us = 0 if abs((rew[0] or 0) - 59472) < abs((rew[1] or 0) - 59472) else 1
them = 1 - us
out = open("tools/out/_forensic_leonid.txt", "w", encoding="utf-8")
def P(*a):
    print(*a)
    print(*a, file=out)

P(f"rewards={rew} us_idx={us}")
curve = {}
our_sells = {}
our_buys = {}
their_orders = {}
their_moves = 0
end_priv = None
for st in data.get("steps") or []:
    if not st or len(st) < 2:
        continue
    o0 = (st[0] or {}).get("observation") or {}
    d = o0.get("day", -1)
    pr = ((o0.get("market") or {}).get("prices")) or {}
    if o0.get("hour") == 0 and pr:
        curve[d] = pr
    a_us = ((st[us] or {}).get("action") or {})
    for o in (a_us.get("market") or []):
        if isinstance(o, list) and len(o) >= 3:
            k = (o[0], o[1])
            if o[0] == "SELL":
                our_sells.setdefault((d, o[1]), 0)
                our_sells[(d, o[1])] += int(o[2])
            elif o[0] in ("BUY_PRODUCT", "BUY_SEED"):
                our_buys.setdefault((d, o[0], o[1]), 0)
                our_buys[(d, o[0], o[1])] += int(o[2])
    a_th = ((st[them] or {}).get("action") or {})
    acts = a_th.get("market") or []
    if acts:
        their_orders[d] = their_orders.get(d, 0) + len(acts)
        for o in acts:
            if isinstance(o, list) and len(o) >= 3 and o[0] == "SELL":
                pass
    fa = a_th.get("farmer")
    ha = [x for x in (a_th.get("hands") or [])]
    mv = sum(1 for x in ([fa] + ha) if isinstance(x, list) and x and str(x[0]) in ("MOVE", "N", "S", "E", "W"))
    their_moves += mv
    last_obs = st[us].get("observation") or {}

P(f"their_total_order_lines={sum(their_orders.values())} their_move_like_actions~{their_moves}")
for prod in ("MELON", "MILK", "WOOL", "FERTILIZER", "WHEAT", "STRAWBERRY"):
    days = [(d, curve[d][prod]) for d in sorted(curve) if prod in curve[d]]
    if not days:
        continue
    vals = [v for _, v in days]
    peak_d, peak_v = max(days, key=lambda t: t[1])
    P(f"\n{prod}: min={min(vals)} max={max(vals)} peak_day={peak_d}")
    P("   curve: " + " ".join(f"d{d}:{v}" for d, v in days if d % 2 == 0))
P("\n-- OUR SELLS by (day, product): --")
for (d, p), q in sorted(our_sells.items()):
    price = curve.get(d, {}).get(p, "?")
    P(f"  d{d} {p} x{q} @~{price}")
P("\n-- OUR SEED/PRODUCT BUYS summary: --")
agg = {}
for (d, kind, item), q in our_buys.items():
    agg[(kind, item)] = agg.get((kind, item), 0) + q
for (kind, item), q in sorted(agg.items()):
    P(f"  {kind} {item}: {q}")
out.close()
print("done -> tools/out/_forensic_leonid.txt")
