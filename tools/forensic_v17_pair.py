"""Forensics for v17's worst ladder game (arman1o1) + its self-play validation."""
import json

def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)

PRODS = ("MELON", "MILK", "WOOL", "FERTILIZER", "WHEAT", "STRAWBERRY")

def dissect(data, us_idx, tag, out):
    P = lambda *a: (print(*a), print(*a, file=out))
    rew = data.get("rewards") or [0, 0]
    them = 1 - us_idx
    P(f"\n{'='*70}\n{tag}: rewards={rew} us={us_idx}")
    curve, sells, buys = {}, {}, {}
    sell_q = {0: {}, 1: {}}
    for st in data.get("steps") or []:
        if not st or len(st) < 2:
            continue
        o0 = (st[0] or {}).get("observation") or {}
        d, hr = o0.get("day", -1), o0.get("hour")
        pr = ((o0.get("market") or {}).get("prices")) or {}
        if hr == 0 and pr:
            curve[d] = pr
        for idx in (us_idx, them):
            act = ((st[idx] or {}).get("action") or {})
            for o in (act.get("market") or []):
                if isinstance(o, list) and len(o) >= 3:
                    if o[0] == "SELL":
                        sell_q[idx][(d, o[1])] = sell_q[idx].get((d, o[1]), 0) + int(o[2])
                    elif o[0] in ("BUY_SEED", "BUY_PRODUCT"):
                        k = (idx, o[0], o[1])
                        buys[k] = buys.get(k, 0) + int(o[2])
    for prod in PRODS:
        days = [(d, curve[d][prod]) for d in sorted(curve) if prod in curve[d]]
        if not days:
            continue
        vals = [v for _, v in days]
        peak_d, peak_v = max(days, key=lambda t: t[1])
        P(f"{prod}: min={min(vals)} max={max(vals)} peak=d{peak_d}@{peak_v} "
          f"last5={' '.join(f'{v}' for _, v in days[-5:])}")
    for idx, name in ((us_idx, "US"), (them, "OPP")):
        P(f"-- {name} sells (qty @ avg realized price vs day-price): --")
        agg = {}
        for (d, p), q in sell_q[idx].items():
            a = agg.setdefault(p, [0, 0.0])
            px = curve.get(d, {}).get(p, 0)
            a[0] += q
            a[1] += q * px
        for p in sorted(agg):
            q, rev = agg[p]
            P(f"   {p:<11} qty={q:>4} mktValue@dayPx=${rev:,.0f}")
        seeds = {k[2]: v for k, v in buys.items() if k[0] == idx and k[1] == 'BUY_SEED'}
        P(f"   {name} BUY_SEED: {seeds}")

out = open("tools/out/_forensic17.txt", "w", encoding="utf-8")
dissect(load("episode-99805947-replay.json"), 0, "ARMAN LOSS (worst ladder margin)", out)
dissect(load("episode-99799463-replay.json"), 0, "VALIDATION MIRROR (v17 vs v17)", out)
out.close()
print("done -> tools/out/_forensic17.txt")
