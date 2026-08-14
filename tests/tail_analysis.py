"""
tail_analysis.py - Diagnose the worst games of the latest benchmark run.

Reads the newest benchmark_*/detailed_* exports from tests/ and reports:
  1. score distribution (mean/median/std/p10/p5/worst)
  2. the worst 8 games vs the best 8 games side by side:
     per-product market prices (min/avg/end vs base), day-15 trajectory,
     shed usage, plants, animals
  3. per-product correlation of end price with score

Usage:
    python tests/tail_analysis.py [--n 8]
"""

import csv
import glob
import json
import os
import statistics
import sys

EXPORT_DIR = os.path.dirname(os.path.abspath(__file__))
N = 8
if "--n" in sys.argv:
    N = int(sys.argv[sys.argv.index("--n") + 1])


def latest(pattern):
    files = sorted(glob.glob(os.path.join(EXPORT_DIR, pattern)))
    return files[-1] if files else None


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    results = read_csv(latest("benchmark_results_*.csv"))
    market = read_csv(latest("detailed_market_*.csv"))
    daily = read_csv(latest("detailed_daily_*.csv"))

    games = {r["Game"]: {"score": float(r["Our Score"]), "result": r["Result"]} for r in results}
    mkt = {}
    for r in market:
        g = r["Game"]
        mkt.setdefault(g, {})[r["Product"]] = {
            "base": float(r["Base"]), "min": float(r["Min_Price"]), "avg": float(r["Avg_Price"]),
            "end": float(r["End_Price"]), "abv": float(r["Above_Base_Share(%)"]),
        }
    d15 = {}
    for r in daily:
        if r["Day"] == "15":
            d15[r["Game"]] = {
                "money": float(r["Money"]), "shed": float(r["Shed_Usage"]),
                "plants": float(r["Plants"]), "animals": float(r["Animals"]),
            }

    scores = sorted(games.values(), key=lambda x: x["score"])
    mean = statistics.mean(g["score"] for g in games.values())
    std = statistics.pstdev(g["score"] for g in games.values())
    ordered = sorted(games.items(), key=lambda kv: kv[1]["score"])
    p10 = ordered[max(0, int(len(ordered) * 0.10) - 1)][1]["score"]
    p05 = ordered[max(0, int(len(ordered) * 0.05) - 1)][1]["score"]

    print(f"games={len(games)}  mean=${mean:,.0f}  std=${std:,.0f}  "
          f"worst=${ordered[0][1]['score']:,.0f}  p5=${p05:,.0f}  p10=${p10:,.0f}  "
          f"best=${ordered[-1][1]['score']:,.0f}")

    worst = ordered[:N]
    best = ordered[-N:]

    def block(title, subset):
        print(f"\n=== {title} ===")
        for gid, g in subset:
            m = mkt.get(gid, {})
            d = d15.get(gid, {})
            pieces = []
            for p in ("STRAWBERRY", "MILK", "WOOL", "EGG", "MELON", "WHEAT", "FERTILIZER"):
                if p in m:
                    x = m[p]
                    pieces.append(f"{p}: base${x['base']:.0f} end${x['end']:.0f} "
                                  f"(min${x['min']:.0f} avg${x['avg']:.0f})")
            dstr = (f"d15:${d.get('money', 0):,.0f} shed{d.get('shed', 0):.0f} "
                    f"plants{d.get('plants', 0):.0f} anim{d.get('animals', 0):.0f}") if d else "d15: n/a"
            print(f"game {gid:>3} ${g['score']:>9,.0f} {g['result']:<4} | {dstr} | "
                  + " | ".join(pieces))

    block(f"WORST {N}", worst)
    block(f"BEST {N}", best)

    print("\n=== score vs end-price correlation (all games) ===")
    for p in ("STRAWBERRY", "MILK", "WOOL", "EGG", "MELON", "WHEAT", "FERTILIZER"):
        xs, ys = [], []
        for gid, info in games.items():
            if p in mkt.get(gid, {}):
                xs.append(mkt[gid][p]["end"])
                ys.append(info["score"])
        if len(xs) >= 5:
            mx, my = statistics.mean(xs), statistics.mean(ys)
            cov = sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / len(xs)
            sx = statistics.pstdev(xs)
            r = cov / (sx * statistics.pstdev(ys)) if sx and statistics.pstdev(ys) else 0
            print(f"  {p:<12} corr={r:+.2f}")


if __name__ == "__main__":
    main()
