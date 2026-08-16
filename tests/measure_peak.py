"""
measure_peak.py - PHASE 5.3 preliminary measurements (READ-ONLY, baseline only):
  1. peak-hour distribution: the (day, hour) at which shed sellable occupancy
     crosses 80 (the force-dump trigger), plus the composition at that moment.
  2. strawberry price path d8-d15 (the early-exit cost baseline).

No agent code is touched. The economy toggle stays OFF (baseline).

Usage: python tests/measure_peak.py --games 20
"""

import argparse
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402
from src.main import agent_function  # noqa: E402

TURNS = 720
SELLABLE = ("MILK", "WOOL", "EGG", "FERTILIZER", "MELON",
            "STRAWBERRY", "WHEAT", "CARROT", "TOMATO")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=20)
    args = ap.parse_args()

    # crossing events: list of (day, hour, composition-dict) per game
    crossings = []
    # daily peak hour: {game: {day: (hour, value)}}
    daily_peak = {}
    # strawberry price by day: {day: [prices across games]}
    straw_price = {}
    max_sellable_overall = 0

    for g in range(1, args.games + 1):
        env = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
        env.run([agent_function, "starter"])
        g_cross = []
        g_peak = {}
        for st in env.steps:
            o = st[0].observation if hasattr(st[0], "observation") else {}
            day = o.get("day", 0)
            hour = o.get("hour", 0)
            me = o.get("farms", [{}, {}])[0]
            priv = o.get("private", {}) or {}
            shed = priv.get("shed", {}) or {}
            sellable = sum(shed.get(p, 0) for p in SELLABLE)
            if sellable > max_sellable_overall:
                max_sellable_overall = sellable
            prev = g_peak.get(day)
            if prev is None or sellable > prev[1]:
                g_peak[day] = (hour, sellable)
            if sellable >= 80:
                comp = {p: shed.get(p, 0) for p in SELLABLE if shed.get(p, 0) > 0}
                g_cross.append((day, hour, sellable, comp))
            mp = o.get("market", {}).get("prices", {}) or {}
            if 8 <= day <= 15:
                straw_price.setdefault(day, []).append(mp.get("STRAWBERRY", 0))
        if g_cross:
            crossings.append(g_cross)
        daily_peak[g] = g_peak

    n = args.games
    print("=" * 70)
    print("MEASUREMENT 1: shed sellable >= 80 (force-dump trigger)")
    print("games=%d  max sellable overall=%.1f" % (n, max_sellable_overall))
    print("-" * 70)
    total_games_crossing = sum(1 for c in crossings if c)
    print("games with at least one crossing: %d/%d (%.0f%%)" % (
        total_games_crossing, n, 100.0 * total_games_crossing / n))
    if crossings:
        all_events = [e for c in crossings for e in c]
        print("total crossing events: %d  (avg %.2f/game)" % (
            len(all_events), len(all_events) / n))
        by_hour = {}
        by_day = {}
        for (d, h, v, comp) in all_events:
            by_hour[h] = by_hour.get(h, 0) + 1
            by_day[d] = by_day.get(d, 0) + 1
        print("crossing hour distribution (hour: count):")
        for h in sorted(by_hour):
            print("   h%-2d : %s" % (h, "#" * by_hour[h]))
        print("crossing day distribution (day: count):")
        for d in sorted(by_day):
            print("   d%-2d : %s" % (d, "#" * by_day[d]))
        print("composition at crossing (avg units, across all events):")
        comp_agg = {}
        for (d, h, v, comp) in all_events:
            for p, q in comp.items():
                comp_agg[p] = comp_agg.get(p, 0) + q
        for p in SELLABLE:
            if p in comp_agg:
                print("   %-11s : avg %.1f units at crossing" % (p, comp_agg[p] / len(all_events)))
        first_cross_hour = [min(e[1] for e in c) for c in crossings]
        print("hour of FIRST crossing per game: %s" % sorted(first_cross_hour))
    else:
        print("NO crossings in %d games" % n)

    print("-" * 70)
    print("MEASUREMENT 2: strawberry price path d8-d15")
    print("-" * 70)
    for d in range(8, 16):
        vals = straw_price.get(d, [])
        if vals:
            print("  d%-2d : min=%5d  avg=%6.1f  max=%5d  n=%d" % (
                d, min(vals), statistics.mean(vals), max(vals), len(vals)))
    print("-" * 70)
    print("MEASUREMENT 3 (context): daily peak hour across games")
    print("-" * 70)
    for d in range(10, 16):
        hours = []
        vals = []
        for g in range(1, n + 1):
            if d in daily_peak[g]:
                h, v = daily_peak[g][d]
                hours.append(h)
                vals.append(v)
        if hours:
            print("  d%-2d : peak-hour median=%2d  mean=%4.1f  | avg peak value=%6.1f (max %.1f)" % (
                d, statistics.median(hours), statistics.mean(hours),
                statistics.mean(vals), max(vals)))


if __name__ == "__main__":
    main()