"""
run_wheat_engine.py - Wheat Engine experiment, 83 games, single variable.

The ONLY difference vs the recorded baseline (tests/e1_baseline_games.csv,
identical agent) is the Wheat Engine in src/wheat_engine.py:
  * from day 14 the Q4 quadrant is reserved for wheat (plant priority),
  * wheat plants become fertilizable (same idle-fill priority 5).

Nothing else changes: melon timing, animal mix, feeding, strawberry,
hiring, fertilizer policy, sell gates, market orders.

Per-game metrics (wheat protocol):
  score / opp / result (win rate)
  wheat planted (total / zone / outside), harvested (conservation),
  sold + revenue, purchased (product), seeds bought + cost
  feed ops (wheat consumed), fert applied on wheat vs strawberry
  strawberry/melon planted + sold + revenue (side effects)
  milk/wool sold + revenue, animal mix, escapes
  cash-flow failures: min cash, day-15 cash
  inventory overflow: peak shed usage, days >= 90
  cash curve day 10..29 (hour-0 cash)

Usage:
  python tests/run_wheat_engine.py --games 83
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
from src.main import agent_function  # noqa: E402
from src.wheat_engine import WHEAT_ZONE_SET  # noqa: E402

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
TURNS = 720


def run_games(games: int) -> list:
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
        seeds_bought = {}
        wheat_planted = 0
        wheat_planted_zone = 0
        fert_on_wheat = 0
        fert_on_strawberry = 0
        strawberry_planted = 0
        melon_planted = 0
        fed_ops = 0
        min_cash = 10 ** 9
        day15_cash = None
        peak_shed = 0
        overflow_days = 0
        escapes = 0
        anim_placed = {"COW": 0, "SHEEP": 0, "GOOSE": 0}
        prices = {}
        wheat_rev = 0
        strawberry_rev = 0
        milk_rev = 0
        wool_rev = 0
        shed_wheat_start = None
        shed_wheat_end = 0
        hands_wheat_start = 0
        hands_wheat_end = 0
        cash_curve = {}

        for idx, st in enumerate(steps):
            o0 = st[0].observation if hasattr(st[0], "observation") else {}
            a0 = st[0].action if hasattr(st[0], "action") else {}
            obs, act = o0, a0
            day = obs.get("day", 0)
            hour = obs.get("hour", 0)
            me = obs.get("farms", [{}, {}])[0]
            money = me.get("money", 10 ** 9)
            min_cash = min(min_cash, money)
            if hour == 0 and 10 <= day <= 29:
                cash_curve[day] = money
            if day == 15 and day15_cash is None and hour >= 0:
                day15_cash = money
            priv = obs.get("private", {}) or {}
            shed = priv.get("shed", {}) or {}
            usage = sum(shed.values())
            peak_shed = max(peak_shed, usage)
            if usage >= 90:
                overflow_days += 1
            invs = priv.get("inventories", []) or []
            hands_wheat = sum((i or {}).get("WHEAT", 0) for i in invs)
            if idx == 0:
                shed_wheat_start = shed.get("WHEAT", 0)
                hands_wheat_start = hands_wheat
            shed_wheat_end = shed.get("WHEAT", 0)
            hands_wheat_end = hands_wheat

            tiles = me.get("tiles", [])
            placed = {"COW": 0, "SHEEP": 0, "GOOSE": 0}
            for row in tiles:
                for t in row:
                    if isinstance(t, dict) and "animal" in t:
                        placed[t["animal"]] = placed.get(t["animal"], 0) + 1
                        if t.get("consecutive_unfed", 0) >= 2:
                            escapes += 1
            for k in placed:
                anim_placed[k] = max(anim_placed[k], placed[k])

            mp = obs.get("market", {}).get("prices", {})
            prices = mp or prices
            hands_pos = me.get("hands", []) or []
            farmer_act = act.get("farmer", [])
            all_acts = [farmer_act] + (act.get("hands", []) or [])
            for h_idx, h in enumerate(all_acts):
                if not h:
                    continue
                op = h[0]
                pos = hands_pos[h_idx] if h_idx < len(hands_pos) else None
                if op == "FEED":
                    fed_ops += 1
                if op == "PLANT" and len(h) > 1:
                    crop = h[1]
                    if crop == "WHEAT":
                        wheat_planted += 1
                        if pos is not None and tuple(pos) in WHEAT_ZONE_SET:
                            wheat_planted_zone += 1
                    elif crop == "STRAWBERRY":
                        strawberry_planted += 1
                    elif crop == "MELON":
                        melon_planted += 1
                if op == "FERTILIZE" and pos is not None:
                    x, y = pos
                    t = tiles[y][x]
                    if isinstance(t, dict) and t.get("kind") == "PLANT":
                        if t.get("crop") == "WHEAT":
                            fert_on_wheat += 1
                        elif t.get("crop") == "STRAWBERRY":
                            fert_on_strawberry += 1
            for o in act.get("market", []) or []:
                if not o or len(o) < 3:
                    continue
                kind, item = o[0], o[1]
                qty = o[2]
                price = (prices or {}).get(item)
                if kind == "SELL":
                    sell[item] = sell.get(item, 0) + qty
                    if item == "WHEAT" and price:
                        wheat_rev += qty * price
                    if item == "STRAWBERRY" and price:
                        strawberry_rev += qty * price
                    if item == "MILK" and price:
                        milk_rev += qty * price
                    if item == "WOOL" and price:
                        wool_rev += qty * price
                elif kind == "BUY_PRODUCT":
                    buy[item] = buy.get(item, 0) + qty
                elif kind == "BUY_SEED":
                    seeds_bought[item] = seeds_bought.get(item, 0) + qty

        wheat_bought = buy.get("WHEAT", 0)
        wheat_harvested = (sell.get("WHEAT", 0) + fed_ops
                           + (shed_wheat_end - (shed_wheat_start or 0))
                           + (hands_wheat_end - hands_wheat_start)
                           - wheat_bought)
        results.append({
            "game": g, "score": our, "opp": opp, "result": result,
            "wheat_planted": wheat_planted,
            "wheat_planted_zone": wheat_planted_zone,
            "wheat_planted_out": wheat_planted - wheat_planted_zone,
            "wheat_harvested": wheat_harvested,
            "wheat_sold": sell.get("WHEAT", 0),
            "wheat_rev": round(wheat_rev),
            "wheat_bought": wheat_bought,
            "wheat_seeds_bought": seeds_bought.get("WHEAT", 0),
            "wheat_seeds_cost": seeds_bought.get("WHEAT", 0) * 10,
            "fed_ops": fed_ops,
            "fert_on_wheat": fert_on_wheat,
            "fert_on_strawberry": fert_on_strawberry,
            "strawberry_planted": strawberry_planted,
            "strawberry_sold": sell.get("STRAWBERRY", 0),
            "strawberry_rev": round(strawberry_rev),
            "melon_planted": melon_planted,
            "melon_sold": sell.get("MELON", 0),
            "milk_sold": sell.get("MILK", 0), "wool_sold": sell.get("WOOL", 0),
            "milk_rev": round(milk_rev), "wool_rev": round(wool_rev),
            "cows": anim_placed["COW"], "sheep": anim_placed["SHEEP"],
            "geese": anim_placed["GOOSE"],
            "min_cash": min_cash, "day15_cash": day15_cash,
            "peak_shed": peak_shed, "overflow_days": overflow_days,
            "escapes": escapes,
        })
        for d in range(10, 30):
            results[-1]["cash_d%02d" % d] = cash_curve.get(d)
        if g % 10 == 0:
            print("  %d/%d games (%.0fs)" % (g, games, time.time() - t0), flush=True)
    return results


def summarize(results):
    scores = [r["score"] for r in results]
    wins = sum(1 for r in results if r["result"] == "WIN")
    keys = [k for k in results[0].keys() if k not in ("game", "result")]
    s = {"variant": "wheat", "games": len(results),
         "win_rate": wins / len(results) * 100,
         "avg": statistics.mean(scores),
         "median": statistics.median(scores),
         "min": min(scores), "max": max(scores),
         "std": statistics.stdev(scores) if len(scores) > 1 else 0}
    for k in keys:
        if k == "score":
            continue
        vals = [r[k] for r in results if r[k] is not None]
        if vals:
            s[k + "_avg"] = statistics.mean(vals)
            if k.startswith("cash_d"):
                s[k + "_min"] = min(vals)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=83)
    args = ap.parse_args()
    print("=" * 80)
    print("RUNNING WHEAT ENGINE, %d GAMES (single variable)" % args.games)
    print("=" * 80)
    res = run_games(args.games)
    with open(os.path.join(OUT_DIR, "wheat_games.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0].keys()))
        w.writeheader()
        w.writerows(res)
    s = summarize(res)
    ts = time.strftime("%Y%m%d_%H%M%S")
    with open(os.path.join(OUT_DIR, "wheat_summary_%s.json" % ts), "w") as f:
        json.dump(s, f, indent=2)
    print(json.dumps(s, indent=2))
    print("saved wheat_games.csv + wheat_summary_%s.json" % ts)


if __name__ == "__main__":
    main()
