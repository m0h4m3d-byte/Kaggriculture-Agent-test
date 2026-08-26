"""Backtest SENTINEL hooks against RECORDED ladder price curves.
No simulation - pure counterfactual arithmetic on real games.
  A) MILK_PEAK_BAIL: for bull-classified games (d12 milk >= MILK_BULL_D12),
     trigger = first day>=16 with milk < MILK_BAIL_FACTOR * running_peak.
     Delta = sum over our milk sold AFTER trigger of qty*(price@trigger - price@sale).
  B) MELON_FLOOR: first day>=12 with melon < floor. Reports (1) revenue we
     burned selling melon below floor: sum qty*(price-floor) for those sales,
     (2) melon seeds WE bought on/after the crash day x seed cost.
Usage: python tools/backtest_sentinel.py
"""
import glob
import json
import os
import sys

sys.path.insert(0, ".")
from src.economy import MILK_BULL_D12, MILK_BAIL_FACTOR
ROOT = "tools/out/replays_v16"
KNOWN = {"99334051": 60750.0, "99359344": 76295.0, "99363926": 23528.0,
         "99589291": 16085.0, "99659943": 25728.0}
# melon seed cost ~$80-100/unit (forensics: 7-12 stranded seeds ~= $1k)
MELON_SEED = 80
out = open("tools/out/_backtest.txt", "w", encoding="utf-8")
def P(*a): print(*a); print(*a, file=out)
P(f"params: MILK_BULL_D12={MILK_BULL_D12} BAIL_FACTOR={MILK_BAIL_FACTOR} MELON_SEED={MELON_SEED}")
for path in sorted(glob.glob(os.path.join(ROOT, "episode-*-replay.json"))):
    ep = os.path.basename(path).split("-")[1]
    data = json.load(open(path, encoding="utf-8"))
    rew = data.get("rewards") or [0, 0]
    us = 0 if abs((rew[0] or 0) - KNOWN[ep]) < abs((rew[1] or 0) - KNOWN[ep]) else 1
    curve = {}   # day -> dict(product->price @ hour0)
    sells = []   # (day, item, qty)
    seed_buys = []  # (day, item, qty)
    for st in data.get("steps") or []:
        if not st or len(st) < 2: continue
        o0 = (st[0] or {}).get("observation") or {}
        d = o0.get("day", -1)
        pr = ((o0.get("market") or {}).get("prices")) or {}
        if o0.get("hour") == 0 and pr: curve[d] = pr
        act = ((st[us] or {}).get("action") or {})
        for o in (act.get("market") or []):
            if isinstance(o, list) and len(o) >= 3:
                if o[0] == "SELL": sells.append((d, o[1], int(o[2])))
                elif o[0] == "BUY_SEED": seed_buys.append((d, o[1], int(o[2])))
    # A) milk
    pk = None; trig = None
    for d in sorted(curve):
        p = curve[d].get("MILK")
        if p is None: continue
        pk = p if pk is None else max(pk, p)
        if trig is None and d >= 16 and p < MILK_BAIL_FACTOR * pk: trig = d
    milk_delta = sum(q * (curve.get(trig, {}).get("MILK", 0) - next((c[2] for c in [s] ), 0))
                     ) if False else 0
    milk_delta = 0
    if trig is not None:
        ptrig = curve.get(trig, {}).get("MILK")
        for (d, item, q) in sells:
            if item == "MILK" and trig is not None and d > trig:
                pd = curve.get(d, {}).get("MILK")
                if pd is not None: milk_delta += q * (ptrig - pd)
    bull = curve.get(12, {}).get("MILK", 0) >= MILK_BULL_D12
    P(f"\n{ep}: bull={bull} milk_trigger_day={trig} milk_counterfactual_delta={milk_delta:+,.0f}")
    # B) melon
    crash = next((d for d in sorted(curve) if d >= 12 and curve[d].get("MELON", 999) < 100), None)
    leak = sum(q * (curve.get(d, {}).get("MELON", 0) - 100)
               for (d, i, q) in sells if i == "MELON" and crash and d > crash
               and curve.get(d, {}).get("MELON", 0) < 100)
    late_seeds = sum(q for (d, i, q) in seed_buys if i == "MELON" and crash and d >= crash)
    P(f"    melon_crash_day={crash} subfloor_sell_leak={leak:+,.0f} "
      f"seeds_bought_into_crash={late_seeds} (capital={late_seeds*MELON_SEED:,})")
out.close(); print("\ndone -> tools/out/_backtest.txt")
