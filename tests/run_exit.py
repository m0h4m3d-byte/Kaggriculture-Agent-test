"""
run_exit.py - Anticipatory Exit experiment (PHASE 5.3): baseline vs exit, 83 games.

Single-variable isolation: the ONLY difference is economy.ANTICIPATORY_EXIT.
When ON, ONE rule is added: at the market step, if
  projected = current sellable occupancy + measured overnight growth rate
exceeds EXIT_BUDGET (75, fixed; below the 80 force-dump trigger), the
HELD strawberry (before its d13 sell gate) is sold up to the excess - a
pre-emptive, decision-side coordination move (interpretation A test).
The rate is the engine's own measured h0-to-h0 net sellable growth
(clamped >= 0); no forecasting, no valuation, no tuning.
planner.py, strategy.py, purchase logic, force-dump, gates, seeds, labor,
land, animals and all other market thresholds are byte-identical.

Protocol (same as E1/FDE/H2/SRA): 83 baseline + 83 exit, fresh env per game.

Metrics: exit behavior (fires + strawberry sale-day shift + strawberry
price at exit), shed (peak-hour distribution / crossing events / occ /
overflow / forcedump), cross-resource revenue, economy cash points,
score/win/std, guards (fed coverage, escapes, action displacement).

Usage:
  python tests/run_exit.py --games 83 --variants baseline,exit
"""

import argparse
import csv
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402
import src.economy as economy_mod  # noqa: E402
from src.main import agent_function, agent  # noqa: E402

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
TURNS = 720
SELLABLE = ("MILK", "WOOL", "EGG", "FERTILIZER", "MELON",
            "STRAWBERRY", "WHEAT", "CARROT", "TOMATO")
OCC_DAYS = (10, 11, 12, 13, 14)


def _is_melon_plant(t):
    return (isinstance(t, dict) and t.get("kind") == "PLANT"
            and t.get("crop") == "MELON")


def run_variant(variant: str, games: int) -> list:
    economy_mod.ANTICIPATORY_EXIT = (variant == "exit")
    results = []
    t0 = time.time()
    for g in range(1, games + 1):
        env = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
        env.run([agent_function, "starter"])
        steps = env.steps
        final = steps[-1]
        our = final[0].reward if final[0].reward is not None else 0
        opp = final[1].reward if final[1].reward is not None else 0
        result = "WIN" if our > opp else ("LOSS" if our < opp else "TIE")
        exit_fires = agent.market.anticipatory_exits

        sold = {}
        rev = {}
        harvest_ev = {}
        harvest_hrs = {}
        shed_melon_eod = {}
        occ = {d: None for d in OCC_DAYS}
        occ_total = {d: None for d in OCC_DAYS}
        comp = {d: None for d in OCC_DAYS}
        peak_sellable = 0
        peak_total = 0
        overflow_days = 0
        forcedump_days = set()
        forcedump_qty = 0
        actions = {"WATER": 0, "PLANT": 0, "HARVEST": 0, "FEED": 0,
                   "CARE": 0, "COLLECT_FERTILIZER": 0}
        first_sale_day = None
        melon_events_hi = 0
        min_cash = 10 ** 9
        day10_cash = day15_cash = final_cash = None
        fed_cov = {}
        escapes = 0
        prices = {}
        prev_tiles = None
        prev_day = prev_hour = None
        buy_by_day = {}   # (item) -> {day: qty}
        daily_peak_hour = {}   # day -> (hour of max sellable, value)
        crossing_events = []   # (day, hour, sellable)
        straw_price = {}       # day -> [prices]

        for st in steps:
            o0 = st[0].observation if hasattr(st[0], "observation") else {}
            a0 = st[0].action if hasattr(st[0], "action") else {}
            obs, act = o0, a0
            day = obs.get("day", 0)
            hour = obs.get("hour", 0)
            me = obs.get("farms", [{}, {}])[0]
            money = me.get("money", 10 ** 9)
            min_cash = min(min_cash, money)
            if hour == 0:
                if day == 10:
                    day10_cash = money
                if day == 15:
                    day15_cash = money
            mp = obs.get("market", {}).get("prices", {})
            prices = mp or prices
            priv = obs.get("private", {}) or {}
            shed = priv.get("shed", {}) or {}
            sellable_used = sum(shed.get(p, 0) for p in SELLABLE)
            total_used = sum(shed.values())
            peak_sellable = max(peak_sellable, sellable_used)
            prev_peak = daily_peak_hour.get(day)
            if prev_peak is None or sellable_used > prev_peak[1]:
                daily_peak_hour[day] = (hour, sellable_used)
            if sellable_used >= 80:
                crossing_events.append((day, hour, sellable_used))
            sp = (obs.get("market", {}).get("prices", {}) or {}).get("STRAWBERRY")
            if 10 <= day <= 14 and sp:
                straw_price.setdefault(day, []).append(sp)
            peak_total = max(peak_total, total_used)
            if sellable_used >= 90:
                overflow_days += 1
            if sellable_used >= 80:
                forcedump_days.add(day)
            if hour == 0:
                for d in OCC_DAYS:
                    if day == d:
                        occ[d] = sellable_used
                        occ_total[d] = total_used
                        comp[d] = {p: shed.get(p, 0) for p in SELLABLE}
            if hour == 23:
                shed_melon_eod[day] = shed.get("MELON", 0)

            tiles = me.get("tiles", [])
            placed = {"COW": 0, "SHEEP": 0, "GOOSE": 0}
            fed = 0
            for row in tiles:
                for t in row:
                    if isinstance(t, dict) and "animal" in t:
                        placed[t["animal"]] = placed.get(t["animal"], 0) + 1
                        if t.get("fed_today"):
                            fed += 1
                        if t.get("consecutive_unfed", 0) >= 2:
                            escapes += 1
            total_a = sum(placed.values())
            if total_a > 0:
                ratio = fed / total_a
                fed_cov[day] = max(fed_cov.get(day, 0.0), ratio)

            units_pos = [list(me.get("farmer") or [0, 0])]
            units_pos += [list(h) for h in (me.get("hands") or [])]
            acts = [act.get("farmer", [])]
            acts += [list(h) for h in (act.get("hands") or [])]
            for u_idx, a in enumerate(acts):
                if not a:
                    continue
                op = a[0]
                if op in actions:
                    actions[op] += 1

            if prev_tiles is not None:
                for y in range(10):
                    for x in range(10):
                        t_prev = prev_tiles[y][x]
                        t_now = tiles[y][x]
                        if _is_melon_plant(t_prev) and not _is_melon_plant(t_now):
                            harvest_ev[prev_day] = harvest_ev.get(prev_day, 0) + 1
                            harvest_hrs.setdefault(prev_day, []).append(prev_hour)
                            if prices.get("MELON", 0) >= 200:
                                melon_events_hi += 1
            prev_tiles = [list(row) for row in tiles]
            prev_day, prev_hour = day, hour

            for o in act.get("market", []) or []:
                if not o or len(o) < 3:
                    continue
                kind, item = o[0], o[1]
                qty = o[2]
                if kind == "SELL":
                    sold[item] = sold.get(item, 0) + qty
                    price = (prices or {}).get(item)
                    if price:
                        rev[item] = rev.get(item, 0) + qty * price
                        if item == "MELON" and first_sale_day is None:
                            first_sale_day = day
                elif kind in ("BUY", "BUY_PRODUCT"):
                    sold.setdefault("__buy_" + item, 0)
                    sold["__buy_" + item] = sold.get("__buy_" + item, 0) + qty
                    if item in ("WHEAT", "FERTILIZER"):
                        bd = buy_by_day.setdefault(item, {})
                        bd[day] = bd.get(day, 0) + qty

        for d in sorted(forcedump_days):
            forcedump_qty += sum(sold.get(p, 0) for p in SELLABLE
                                 if p != "WHEAT")

        sold_by_day = {}
        sold_rev_by_day = {}
        for st in steps:
            o0 = st[0].observation if hasattr(st[0], "observation") else {}
            a0 = st[0].action if hasattr(st[0], "action") else {}
            obs2, act2 = o0, a0
            d2 = obs2.get("day", 0)
            p2 = (obs2.get("market", {}).get("prices", {}) or {}).get("MELON")
            for o in act2.get("market", []) or []:
                if o and len(o) >= 3 and o[0] == "SELL" and o[1] == "MELON":
                    sold_by_day[d2] = sold_by_day.get(d2, 0) + o[2]
                    if p2:
                        sold_rev_by_day[d2] = sold_rev_by_day.get(d2, 0) + o[2] * p2
        eods = {d: shed_melon_eod.get(d, 0) for d in range(30)}
        melon_harv_units = {}
        prev = 0
        for d in range(30):
            eod = eods[d]
            melon_harv_units[d] = max(0, (eod - prev) + sold_by_day.get(d, 0))
            prev = eod

        melon_sold = sold.get("MELON", 0)
        melon_rev = rev.get("MELON", 0)
        avg_melon_price = (melon_rev / melon_sold) if melon_sold else 0.0
        min_fed_cov = min(fed_cov.values()) if fed_cov else 0.0
        avg_fed_cov = statistics.mean(fed_cov.values()) if fed_cov else 0.0
        final_cash = money
        results.append({
            "game": g, "score": our, "opp": opp, "result": result,
            "exit_fires": exit_fires,
            "peak_hour_by_day": {d: daily_peak_hour.get(d, (None, 0))[0]
                                 for d in range(10, 16)},
            "crossing_events": crossing_events,
            "straw_price_by_day": {d: (statistics.mean(straw_price[d])
                                       if straw_price.get(d) else None)
                                   for d in range(10, 15)},
            "wheat_bought": sold.get("__buy_WHEAT", 0),
            "fert_bought": sold.get("__buy_FERTILIZER", 0),
            "wheat_bought_by_day": buy_by_day.get("WHEAT", {}),
            "fert_bought_by_day": buy_by_day.get("FERTILIZER", {}),
            "melon_sold": melon_sold, "melon_rev": round(melon_rev),
            "avg_melon_price": round(avg_melon_price, 1),
            "first_melon_sale_day": first_sale_day,
            "melon_harv_d10": melon_harv_units.get(10, 0),
            "melon_harv_events": sum(harvest_ev.values()),
            "melon_harv_hi_price": melon_events_hi,
            "melon_harv_d10_hours": (statistics.median(harvest_hrs.get(10, [0]))
                                     if harvest_hrs.get(10) else None),
            "melon_harv_by_day": {d: melon_harv_units.get(d, 0) for d in range(30)},
            "melon_sold_by_day": sold_by_day,
            "occ_d10": occ[10], "occ_d11": occ[11], "occ_d12": occ[12],
            "occ_d13": occ[13], "occ_d14": occ[14],
            "peak_sellable": peak_sellable, "peak_total": peak_total,
            "overflow_days": overflow_days,
            "forcedump_days": len(forcedump_days), "forcedump_qty": forcedump_qty,
            "comp_d10": comp[10], "comp_d11": comp[11], "comp_d12": comp[12],
            "comp_d13": comp[13], "comp_d14": comp[14],
            "milk_rev": round(rev.get("MILK", 0)), "wool_rev": round(rev.get("WOOL", 0)),
            "fert_rev": round(rev.get("FERTILIZER", 0)),
            "strawberry_rev": round(rev.get("STRAWBERRY", 0)),
            "wheat_rev": round(rev.get("WHEAT", 0)),
            "act_water": actions["WATER"], "act_plant": actions["PLANT"],
            "act_harvest": actions["HARVEST"], "act_feed": actions["FEED"],
            "act_care": actions["CARE"], "act_collect": actions["COLLECT_FERTILIZER"],
            "fed_cov_min": round(min_fed_cov, 3), "fed_cov_avg": round(avg_fed_cov, 3),
            "escapes": escapes,
            "day10_cash": day10_cash, "day15_cash": day15_cash,
            "final_cash": final_cash, "min_cash": min_cash,
        })
        if g % 10 == 0:
            print("  %s: %d/%d games (%.0fs)" % (variant, g, games, time.time() - t0), flush=True)
    return results


def _day_avg(results, key, d):
    vals = [r.get(key, {}) for r in results]
    vals = [v.get(d, 0) if isinstance(v, dict) else 0 for v in vals]
    return statistics.mean(vals) if vals else 0.0


def _day_avg_keyed(results, key, item, d):
    vals = [r.get(key, {}) for r in results]
    vals = [v.get(d, 0) if isinstance(v, dict) else 0 for v in vals]
    return statistics.mean(vals) if vals else 0.0


def summarize(variant, results):
    scores = [r["score"] for r in results]
    wins = sum(1 for r in results if r["result"] == "WIN")

    def avg(k, scale=1.0):
        vals = [r[k] for r in results]
        vals = [v for v in vals if v is not None]
        return (statistics.mean(vals) / scale) if vals else None

    return {
        "variant": variant, "games": len(results),
        "win_rate": wins / len(results) * 100,
        "avg": statistics.mean(scores), "median": statistics.median(scores),
        "min": min(scores), "max": max(scores),
        "std": statistics.stdev(scores) if len(scores) > 1 else 0,
        "exit_fires": avg("exit_fires"),
        "crossing_events": statistics.mean([len(r.get("crossing_events", [])) for r in results]),
        "peak_hour_d12": _sub_avg(results, "peak_hour_by_day", 12),
        "peak_hour_d13": _sub_avg(results, "peak_hour_by_day", 13),
        "straw_price_d10": _sub_avg(results, "straw_price_by_day", 10),
        "straw_price_d11": _sub_avg(results, "straw_price_by_day", 11),
        "straw_price_d12": _sub_avg(results, "straw_price_by_day", 12),
        "straw_price_d13": _sub_avg(results, "straw_price_by_day", 13),
        "straw_price_d14": _sub_avg(results, "straw_price_by_day", 14),
        "wheat_bought": avg("wheat_bought"), "fert_bought": avg("fert_bought"),
        "wheat_bought_by_day": {d: _day_avg_keyed(results, "wheat_bought_by_day", "WHEAT", d)
                                for d in range(8, 26)},
        "fert_bought_by_day": {d: _day_avg_keyed(results, "fert_bought_by_day", "FERTILIZER", d)
                               for d in range(8, 26)},
        "melon_sold": avg("melon_sold"), "melon_rev": avg("melon_rev"),
        "avg_melon_price": avg("avg_melon_price"),
        "first_melon_sale_day": avg("first_melon_sale_day"),
        "melon_harv_d10": avg("melon_harv_d10"),
        "melon_harv_events": avg("melon_harv_events"),
        "melon_harv_hi_price": avg("melon_harv_hi_price"),
        "melon_harv_d10_hours": avg("melon_harv_d10_hours"),
        "melon_harv_by_day": {d: _day_avg(results, "melon_harv_by_day", d)
                              for d in range(10, 16)},
        "melon_sold_by_day": {d: _day_avg(results, "melon_sold_by_day", d)
                              for d in range(10, 16)},
        "occ_d10": avg("occ_d10"), "occ_d11": avg("occ_d11"),
        "occ_d12": avg("occ_d12"), "occ_d13": avg("occ_d13"),
        "occ_d14": avg("occ_d14"),
        "peak_sellable": avg("peak_sellable"), "peak_total": avg("peak_total"),
        "overflow_days": avg("overflow_days"),
        "forcedump_days": avg("forcedump_days"), "forcedump_qty": avg("forcedump_qty"),
        "comp_d10": _comp_avg(results, "comp_d10"),
        "comp_d11": _comp_avg(results, "comp_d11"),
        "comp_d12": _comp_avg(results, "comp_d12"),
        "comp_d13": _comp_avg(results, "comp_d13"),
        "comp_d14": _comp_avg(results, "comp_d14"),
        "milk_rev": avg("milk_rev"), "wool_rev": avg("wool_rev"),
        "fert_rev": avg("fert_rev"),
        "strawberry_rev": avg("strawberry_rev"), "wheat_rev": avg("wheat_rev"),
        "act_water": avg("act_water"), "act_plant": avg("act_plant"),
        "act_harvest": avg("act_harvest"), "act_feed": avg("act_feed"),
        "act_care": avg("act_care"), "act_collect": avg("act_collect"),
        "fed_cov_min": avg("fed_cov_min"), "fed_cov_avg": avg("fed_cov_avg"),
        "escapes": avg("escapes"),
        "day10_cash": avg("day10_cash"), "day15_cash": avg("day15_cash"),
        "final_cash": avg("final_cash"), "min_cash": avg("min_cash"),
    }


def _comp_avg(results, key):
    comps = {}
    for r in results:
        c = r.get(key) or {}
        for p, v in c.items():
            comps[p] = comps.get(p, 0) + v
    n = max(1, len(results))
    return {p: round(v / n, 1) for p, v in comps.items()}


def _sub_avg(results, key, sub):
    vals = [r.get(key, {}) for r in results]
    vals = [v.get(sub) for v in vals if isinstance(v, dict)]
    vals = [v for v in vals if v is not None]
    return statistics.mean(vals) if vals else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=83)
    ap.add_argument("--variants", default="baseline,exit")
    ap.add_argument("--only", type=str, default=None)
    args = ap.parse_args()
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    if args.only:
        variants = [args.only]
    all_sum = {}
    for v in variants:
        print("=" * 80)
        print("RUNNING VARIANT:", v)
        print("=" * 80)
        res = run_variant(v, args.games)
        with open(os.path.join(OUT_DIR, "exit_%s_games.csv" % v), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(res[0].keys()))
            w.writeheader()
            w.writerows(res)
        s = summarize(v, res)
        all_sum[v] = s
        print(json.dumps(s, indent=2))
    ts = time.strftime("%Y%m%d_%H%M%S")
    with open(os.path.join(OUT_DIR, "exit_summary_%s.json" % ts), "w") as f:
        json.dump(all_sum, f, indent=2)
    print("saved exit_summary_%s.json" % ts)
    if "baseline" in all_sum and "exit" in all_sum:
        b, h = all_sum["baseline"], all_sum["exit"]
        print()
        print("EXIT vs BASELINE:")
        for k in ("avg", "median", "min", "max", "std", "win_rate",
                  "exit_fires", "crossing_events",
                  "peak_hour_d12", "peak_hour_d13",
                  "straw_price_d10", "straw_price_d11", "straw_price_d12",
                  "straw_price_d13", "straw_price_d14",
                  "melon_sold", "melon_rev", "avg_melon_price",
                  "first_melon_sale_day", "melon_harv_d10",
                  "melon_harv_events", "melon_harv_hi_price",
                  "melon_harv_d10_hours",
                  "occ_d10", "occ_d11", "occ_d12", "occ_d13", "occ_d14",
                  "peak_sellable", "peak_total", "overflow_days",
                  "forcedump_days", "forcedump_qty",
                  "milk_rev", "wool_rev", "fert_rev",
                  "strawberry_rev", "wheat_rev",
                  "act_water", "act_plant", "act_harvest", "act_feed",
                  "act_care", "act_collect",
                  "fed_cov_min", "fed_cov_avg", "escapes",
                  "day10_cash", "day15_cash", "final_cash", "min_cash"):
            dv = (h[k] - b[k]) if isinstance(h[k], (int, float)) and isinstance(b[k], (int, float)) else None
            if dv is None:
                continue
            print("  %-22s baseline=%10s  exit=%10s  delta=%10s" % (
                k, _fmt(b[k]), _fmt(h[k]), _fmt(dv, sign=True)))
        for label, key in (("melon_harv_by_day", "melon_harv_by_day"),
                           ("melon_sold_by_day", "melon_sold_by_day")):
            print("  %s (d10-15):" % label)
            for d in range(10, 16):
                print("    d%-2d baseline=%7s  exit=%7s  delta=%7s" % (
                    d, _fmt(b[key].get(d, 0)), _fmt(h[key].get(d, 0)),
                    _fmt(h[key].get(d, 0) - b[key].get(d, 0), sign=True)))
        for label, key in (("wheat_bought_by_day", "wheat_bought_by_day"),
                           ("fert_bought_by_day", "fert_bought_by_day")):
            print("  %s (d8-25):" % label)
            for d in range(8, 26):
                bd = b[key].get(d, 0)
                hd = h[key].get(d, 0)
                if bd or hd:
                    print("    d%-2d baseline=%7s  sra=%7s  delta=%7s" % (
                        d, _fmt(bd), _fmt(hd), _fmt(hd - bd, sign=True)))
        print("  comp_d10-14 (MELON/MILK/WOOL/FERT at h0):")
        for d in (10, 11, 12, 13, 14):
            k = "comp_d%d" % d
            bc, hc = b[k], h[k]
            print("    d%-2d MELON %6s->%6s  MILK %6s->%6s  WOOL %6s->%6s  FERT %6s->%6s" % (
                d, _fmt(bc.get("MELON", 0)), _fmt(hc.get("MELON", 0)),
                _fmt(bc.get("MILK", 0)), _fmt(hc.get("MILK", 0)),
                _fmt(bc.get("WOOL", 0)), _fmt(hc.get("WOOL", 0)),
                _fmt(bc.get("FERTILIZER", 0)), _fmt(hc.get("FERTILIZER", 0))))
        print("  strawberry comp at h0 d12-13 (exit's target block):")
        for d in (12, 13):
            k = "comp_d%d" % d
            bc, hc = b[k], h[k]
            print("    d%-2d STRAWBERRY %6s->%6s" % (
                d, _fmt(bc.get("STRAWBERRY", 0)), _fmt(hc.get("STRAWBERRY", 0))))


def _fmt(v, sign=False):
    if v is None:
        return "n/a"
    if isinstance(v, float):
        s = "%+.0f" % v if sign else "%.1f" % v
    else:
        s = ("%+d" % v) if sign else ("%d" % v)
    return s


if __name__ == "__main__":
    main()