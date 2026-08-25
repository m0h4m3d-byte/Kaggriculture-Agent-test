"""Aggregate ladder replay harvest into a diagnostic report.

Usage: python tools/ladder_batch_report.py [harvest_csv]
Writes tools/out/_batch_report.txt and prints it.
"""
import csv
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "tools", "out", "replays_v16", "harvest.csv")
OUT_PATH = os.path.join(ROOT, "tools", "out", "_batch_report.txt")


def fnum(row, key):
    try:
        return float(row[key])
    except (KeyError, ValueError, TypeError):
        return 0.0


def main():
    with open(CSV_PATH, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        print("NO DATA")
        return

    n = len(rows)
    wins = sum(int(r["win"]) for r in rows)
    out = []
    out.append(f"GAMES={n}  WINS={wins}  LOSSES={n - wins}  WINRATE={100.0 * wins / n:.0f}%")

    our_avg = sum(fnum(r, "our_money") for r in rows) / n
    opp_avg = sum(fnum(r, "opp_money") for r in rows) / n
    out.append(f"AVG_OUR=${our_avg:.0f}  AVG_OPP=${opp_avg:.0f}  AVG_MARGIN=${our_avg - opp_avg:+.0f}")

    # loss severity split
    losses = [r for r in rows if r["win"] == "0"]
    narrow = [r for r in losses if abs(fnum(r, "margin")) / max(fnum(r, "opp_money"), 1) < 0.05]
    crush = [r for r in losses if abs(fnum(r, "margin")) / max(fnum(r, "opp_money"), 1) >= 0.10]
    mid = [r for r in losses if r not in narrow and r not in crush]
    out.append(
        f"LOSS_SEVERITY: narrow(<5%)={len(narrow)}  mid(5-10%)={len(mid)}  crush(>10%)={len(crush)}"
    )

    # per-opponent table
    opps = defaultdict(lambda: {"g": 0, "w": 0})
    for r in rows:
        k = r["opponent"]
        opps[k]["g"] += 1
        opps[k]["w"] += int(r["win"])
    out.append("-- OPPONENTS (played >=1) --")
    for k, v in sorted(opps.items(), key=lambda kv: (-kv[1]["g"], kv[1]["w"])):
        out.append(f"  {k}: {v['g']}g {v['w']}W/{v['g'] - v['w']}L")

    # behavior: ours vs opponents overall + losses-only contrast
    def agg(subset):
        cnt = len(subset) or 1
        return {
            "moves": sum(fnum(r, "our_moves") for r in subset) / cnt,
            "care": sum(fnum(r, "our_care") for r in subset) / cnt,
            "farm": sum(fnum(r, "our_farm_acts") for r in subset) / cnt,
            "market": sum(fnum(r, "our_market_orders") for r in subset) / cnt,
            "opp_moves": sum(fnum(r, "opp_moves") for r in subset) / cnt,
            "opp_market": sum(fnum(r, "opp_market_orders") for r in subset) / cnt,
        }

    a_all = agg(rows)
    out.append("-- BEHAVIOR PER GAME (ours vs opp) --")
    out.append(
        f"  ALL(n={n}): moves {a_all['moves']:.0f}/{a_all['opp_moves']:.0f} | "
        f"care {a_all['care']:.0f} | farmActs {a_all['farm']:.0f} | "
        f"mktOrders {a_all['market']:.1f}/{a_all['opp_market']:.1f}"
    )
    if losses:
        a_loss = agg(losses)
        a_win = agg([r for r in rows if r["win"] == "1"])
        nw = len(rows) - len(losses) or 1
        nl = len(losses) or 1
        out.append("  LOSS-GAME PROFILE vs WIN-GAME PROFILE (diagnose what flips):")
        out.append(
            f"    moves: wins~{a_win['moves']:.0f}/game  losses~{a_loss['moves']:.0f}/game  "
            f"(opp always ~{a_all['opp_moves']:.0f})"
        )
        out.append(
            f"    mktOrders: wins~{a_win['market']:.1f}/game  losses~{a_loss['market']:.1f}/game  "
            f"(opp always ~{a_all['opp_market']:.1f})"
        )
        out.append(
            f"    farmActs: wins~{a_win['farm']:.0f}/game  losses~{a_loss['farm']:.0f}/game"
        )
        # margin correlation with move gap
        gaps = [(fnum(r, "our_moves") - fnum(r, "opp_moves"), fnum(r, "margin")) for r in rows]
        import statistics

        xs = [g[0] for g in gaps]
        ys = [g[1] for g in gaps]
        if len(set(xs)) > 1 and len(set(ys)) > 1:
            corr = statistics.correlation(xs, ys)
            out.append(f"  CORR(margin, moveGap)={corr:+.2f}")

    txt = "\n".join(out)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        fh.write(txt)
    print(txt)


if __name__ == "__main__":
    main()
