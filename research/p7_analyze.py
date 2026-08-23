"""
p7_analyze.py - Phase 7 counterfactual results analyzer (read-only).
Consumes research/output/p7_cf_results.json telemetry and produces:
  * paired reward deltas per arm/seed + pre-registered verdict
  * mechanism metrics per (seed, arm): crop mix @d19/@25/@29, max standing
    wheat + day, herd @d19/@d29, unfed-animal EOD counts, hands12 day
  * submitted-order facts: strawberry->wheat conversion post-d13, melon buys
    post-d0, melon sell qty + peak-window share, fert sell qty, feed buys
Submitted quantities are UPPER BOUNDS (env executes <=10 orders/turn).

Verdict rule (pre-registered in PHASE7 report):
  ACTIONABLE               mean delta >= +400 AND positive in >=80% seeds
                           AND worst seed >= -1500
  REJECTED                 mean <= 0 OR positives <= n/3
  PROMISING-BUT-UNPROVEN   otherwise
  VALUATION-ONLY           reserved by report analysis (no realized delta)
"""

import json
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "output", "p7_cf_results.json")
SEEDS = [3, 6, 12, 15, 17, 21]
ARMS = ["base", "h45conv", "h8feed", "h6export", "h3oneshot", "h3exit"]


def eod(g, day):
    return g["eod"].get(str(day), {})


def crop_at(g, day, crop):
    return eod(g, day).get("crops", {}).get(crop, 0)


def orders_scan(g):
    """Aggregate submitted-order facts over all steps."""
    f = defaultdict(int)
    melon_sell_by_day = defaultdict(int)
    last_melon_buy_day = None
    steps = g["steps"]
    for i, ords in enumerate(g["orders"]):
        day = steps[i][0] if i < len(steps) else 0
        for o in ords:
            if o[0] == "BUY_SEED":
                if o[1] == "STRAWBERRY":
                    f["straw_seed_units"] += o[2]
                    if day >= 13:
                        f["straw_seed_post13"] += o[2]
                elif o[1] == "WHEAT":
                    f["wheat_seed_units"] += o[2]
                elif o[1] == "MELON":
                    f["melon_seed_units"] += o[2]
                    if day > 0:
                        f["melon_seed_post0"] += o[2]
                        last_melon_buy_day = day
            elif o[0] == "SELL" and len(o) > 2:
                if o[1] == "FERTILIZER":
                    f["fert_sell_units"] += o[2]
                elif o[1] == "MELON":
                    f["melon_sell_units"] += o[2]
                    melon_sell_by_day[day] += o[2]
                elif o[1] == "WHEAT":
                    f["wheat_sell_units"] += o[2]
            elif o[0] == "BUY_PRODUCT" and o[1] == "WHEAT":
                f["feed_buy_units"] += o[2]
    f["last_melon_buy_day"] = last_melon_buy_day or -1
    pw = sum(q for d, q in melon_sell_by_day.items() if 9 <= d <= 12)
    f["melon_sell_peak_window"] = pw
    f["melon_sell_days"] = sorted(melon_sell_by_day.keys())
    return dict(f)


def unfed_days(g):
    return sum(v.get("unfed", 0) for v in g["eod"].values())


def max_wheat(g):
    best, bd = 0, None
    for d in sorted(int(k) for k in g["eod"]):
        w = g["eod"][str(d)].get("crops", {}).get("WHEAT", 0)
        if w > best:
            best, bd = w, d
    return best, bd


def hands12(g):
    for d in sorted(int(k) for k in g["eod"]):
        if g["eod"][str(d)].get("hands", 0) >= 12:
            return d
    return None


def main():
    with open(RES, encoding="utf-8") as fh:
        res = json.load(fh)

    print("=== MECHANISM TABLE (per seed/arm) ===")
    hdr = (f"{'seed':<5}{'arm':<10}{'reward':>8}{'W@19':>5}{'S@19':>5}"
           f"{'W@25':>5}{'S@25':>5}{'maxW':>5}@{'dy':>3}{'hrd19':>6}"
           f"{'hrd29':>6}{'unfed':>6}{'h12@':>5}{'frtSold':>8}"
           f"{'feedBuy':>8}{'melPeak':>8}")
    print(hdr)
    mech = {}
    for s in SEEDS:
        for arm in ARMS:
            g = res.get(str(s), {}).get(arm)
            if not g:
                continue
            mw, md = max_wheat(g)
            of = orders_scan(g)
            row = {
                "reward": g["reward"],
                "W19": crop_at(g, 19, "WHEAT"),
                "S19": crop_at(g, 19, "STRAWBERRY"),
                "W25": crop_at(g, 25, "WHEAT"),
                "S25": crop_at(g, 25, "STRAWBERRY"),
                "M25": crop_at(g, 25, "MELON"),
                "maxW": mw, "maxWday": md,
                "herd19": eod(g, 19).get("animals", -1),
                "herd29": eod(g, 29).get("animals", -1),
                "unfed_days": unfed_days(g), "hands12": hands12(g),
                **{k: of.get(k, 0) for k in
                   ("straw_seed_post13", "wheat_seed_units",
                    "melon_seed_post0", "melon_sell_units",
                    "melon_sell_peak_window", "fert_sell_units",
                    "feed_buy_units", "last_melon_buy_day")},
                "melon_sell_days": of.get("melon_sell_days", []),
            }
            mech[(s, arm)] = row
            print(f"{s:<5}{arm:<10}{g['reward']:>8.0f}{row['W19']:>5}"
                  f"{row['S19']:>5}{row['W25']:>5}{row['S25']:>5}"
                  f"{mw:>5}@{str(md):>3}{row['herd19']:>6}"
                  f"{row['herd29']:>6}{row['unfed_days']:>6}"
                  f"{str(row['hands12']):>5}{row['fert_sell_units']:>8}"
                  f"{row['feed_buy_units']:>8}"
                  f"{row['melon_sell_peak_window']:>8}")

    print("\n=== PAIRED DELTAS + VERDICT ===")
    summary = {}
    for arm in ARMS[1:]:
        ds, per = [], {}
        for s in SEEDS:
            b = res.get(str(s), {}).get("base")
            a = res.get(str(s), {}).get(arm)
            if b and a:
                d = a["reward"] - b["reward"]
                ds.append(d)
                per[s] = d
        if not ds:
            continue
        n = len(ds)
        mean = sum(ds) / n
        pos = sum(1 for d in ds if d > 0)
        worst = min(ds)
        if mean >= 400 and pos >= max(1, round(0.8 * n)) and worst >= -1500:
            verd = "ACTIONABLE"
        elif mean <= 0 or pos <= n / 3:
            verd = "REJECTED"
        else:
            verd = "PROMISING-BUT-UNPROVEN"
        summary[arm] = {"per_seed": per, "mean": mean, "pos": pos,
                        "n": n, "worst": worst, "verdict": verd}
        cells = "".join(f"s{s}:{d:+.0f} " for s, d in per.items())
        print(f"{arm:<10} {cells}mean={mean:+.0f} pos={pos}/{n} "
              f"worst={worst:+.0f} -> {verd}")

    with open(os.path.join(HERE, "output", "p7_analysis.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"mechanism": {f"{s}|{a}": v
                                 for (s, a), v in mech.items()},
                   "summary": summary}, fh, indent=1)
    print("\nwrote research/output/p7_analysis.json")


if __name__ == "__main__":
    main()

