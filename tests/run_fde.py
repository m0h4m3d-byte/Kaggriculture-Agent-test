"""
run_fde.py - FDE (Feed Demand Engine) experiment: baseline vs full-need
feeding with the shed/cash guards, 83 games each.

Single-variable isolation: the ONLY difference between the two variants is
the feed-buy behavior in src/economy.py - FEED_FULL_NEED=True scales the
buy to the full daily need (animals + reserve), bounded by the FDE guards
(FEED_SHED_BUDGET 70 keeps headroom below the 80 force-dump, FEED_CASH_FLOOR
600 protects the expansion ramp). Baseline keeps the 2-4/day cap. Everything
else (hiring, land, seeds, animals, sell gates, fert engine) is identical.

E1 (2026-08) measured the naive full-feed buy at -$5,440: shed peaked 98.9,
force-dumps crushed the milk/berry holds, day-15 cash collapsed to $1.3k.
FDE is the shed-aware + cash-aware version of the same toggle.

Per-game metrics mirror run_e1.py: score/win, fed coverage, fert, wheat
bought/sold, animal mix, milk/wool revenue, cash-flow (min, day-15), shed
overflow, escapes.

Usage:
  python tests/run_fde.py --games 83 --variants baseline,fde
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
from src.main import agent_function  # noqa: E402

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
TURNS = 720


def run_variant(variant: str, games: int) -> list:
    economy_mod.FEED_FULL_NEED = (variant == "fde")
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

        sell = {}
        buy = {}
        collect_ops = 0
        min_cash = 10 ** 9
        day15_cash = None
        peak_shed = 0
        overflow_days = 0
        fed_cov = {}  # day -> best fed ratio
        anim_placed = {"COW": 0, "SHEEP": 0, "GOOSE": 0}
        escapes = 0
        prices = {}
        fert_rev = 0
        milk_rev = 0
        wool_rev = 0

        for st in steps:
            o0 = st[0].observation if hasattr(st[0], "observation") else {}
            a0 = st[0].action if hasattr(st[0], "action") else {}
            obs = o0
            act = a0
            day = obs.get("day", 0)
            hour = obs.get("hour", 0)
            me = obs.get("farms", [{}, {}])[0]
            money = me.get("money", 10 ** 9)
            min_cash = min(min_cash, money)
            if day == 15 and day15_cash is None and hour >= 0:
                day15_cash = money
            priv = obs.get("private", {}) or {}
            shed = priv.get("shed", {}) or {}
            usage = sum(shed.values())
            peak_shed = max(peak_shed, usage)
            if usage >= 90:
                overflow_days += 1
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
            total = sum(placed.values())
            for k in placed:
                anim_placed[k] = max(anim_placed[k], placed[k])
            if total > 0:
                ratio = fed / total
                fed_cov[day] = max(fed_cov.get(day, 0.0), ratio)
            mp = obs.get("market", {}).get("prices", {})
            prices = mp or prices
            farmer_act = act.get("farmer", [])
            if farmer_act and farmer_act[0] == "COLLECT_FERTILIZER":
                collect_ops += 1
            for h in act.get("hands", []) or []:
                if h and h[0] == "COLLECT_FERTILIZER":
                    collect_ops += 1
            for o in act.get("market", []) or []:
                if not o or len(o) < 3:
                    continue
                kind, item = o[0], o[1]
                qty = o[2]
                if kind == "SELL":
                    sell[item] = sell.get(item, 0) + qty
                    price = (prices or {}).get(item)
                    if item == "FERTILIZER" and price:
                        fert_rev += qty * price
                    if item == "MILK" and price:
                        milk_rev += qty * price
                    if item == "WOOL" and price:
                        wool_rev += qty * price
                elif kind == "BUY":
                    buy[item] = buy.get(item, 0) + qty
                elif kind == "BUY_PRODUCT":
                    buy[item] = buy.get(item, 0) + qty

        min_fed_cov = min(fed_cov.values()) if fed_cov else 0.0
        avg_fed_cov = statistics.mean(fed_cov.values()) if fed_cov else 0.0
        results.append({
            "game": g, "score": our, "opp": opp, "result": result,
            "fed_cov_min": round(min_fed_cov, 3), "fed_cov_avg": round(avg_fed_cov, 3),
            "fert_collected": collect_ops, "fert_sold": sell.get("FERTILIZER", 0),
            "fert_bought": buy.get("FERTILIZER", 0), "fert_rev": round(fert_rev),
            "wheat_bought": buy.get("WHEAT", 0), "wheat_sold": sell.get("WHEAT", 0),
            "milk_sold": sell.get("MILK", 0), "wool_sold": sell.get("WOOL", 0),
            "milk_rev": round(milk_rev), "wool_rev": round(wool_rev),
            "cows": anim_placed["COW"], "sheep": anim_placed["SHEEP"], "geese": anim_placed["GOOSE"],
            "min_cash": min_cash, "day15_cash": day15_cash,
            "peak_shed": peak_shed, "overflow_days": overflow_days, "escapes": escapes,
        })
        if g % 10 == 0:
            print("  %s: %d/%d games (%.0fs)" % (variant, g, games, time.time() - t0), flush=True)
    return results


def summarize(variant, results):
    scores = [r["score"] for r in results]
    wins = sum(1 for r in results if r["result"] == "WIN")
    def avg(k):
        return statistics.mean([r[k] for r in results])
    return {
        "variant": variant, "games": len(results),
        "win_rate": wins / len(results) * 100,
        "avg": statistics.mean(scores), "median": statistics.median(scores),
        "min": min(scores), "max": max(scores), "std": statistics.stdev(scores) if len(scores) > 1 else 0,
        "fed_cov_min": avg("fed_cov_min"), "fed_cov_avg": avg("fed_cov_avg"),
        "fert_collected": avg("fert_collected"), "fert_sold": avg("fert_sold"),
        "fert_bought": avg("fert_bought"), "fert_rev": avg("fert_rev"),
        "wheat_bought": avg("wheat_bought"), "wheat_sold": avg("wheat_sold"),
        "milk_sold": avg("milk_sold"), "wool_sold": avg("wool_sold"),
        "milk_rev": avg("milk_rev"), "wool_rev": avg("wool_rev"),
        "cows": avg("cows"), "sheep": avg("sheep"), "geese": avg("geese"),
        "min_cash": avg("min_cash"), "day15_cash": avg("day15_cash"),
        "peak_shed": avg("peak_shed"), "overflow_days": avg("overflow_days"),
        "escapes": avg("escapes"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=83)
    ap.add_argument("--variants", default="baseline,fde")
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
        with open(os.path.join(OUT_DIR, "fde_%s_games.csv" % v), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(res[0].keys()))
            w.writeheader()
            w.writerows(res)
        s = summarize(v, res)
        all_sum[v] = s
        print(json.dumps(s, indent=2))
    ts = time.strftime("%Y%m%d_%H%M%S")
    with open(os.path.join(OUT_DIR, "fde_summary_%s.json" % ts), "w") as f:
        json.dump(all_sum, f, indent=2)
    print("saved fde_summary_%s.json" % ts)
    if "baseline" in all_sum and "fde" in all_sum:
        b, e = all_sum["baseline"], all_sum["fde"]
        print()
        print("FDE vs BASELINE:")
        for k in ("avg", "median", "min", "max", "std", "win_rate", "fed_cov_avg",
                  "fed_cov_min", "fert_collected", "fert_sold", "fert_rev",
                  "wheat_bought", "wheat_sold", "milk_sold", "wool_sold",
                  "milk_rev", "wool_rev", "cows", "sheep", "min_cash",
                  "day15_cash", "peak_shed", "overflow_days", "escapes"):
            dv = e[k] - b[k]
            print("  %-16s baseline=%10s  fde=%10s  delta=%10s" % (
                k, _fmt(b[k]), _fmt(e[k]), _fmt(dv, sign=True)))


def _fmt(v, sign=False):
    if isinstance(v, float):
        s = "%+.0f" % v if sign else "%.1f" % v
    else:
        s = str(v)
    return s


if __name__ == "__main__":
    main()