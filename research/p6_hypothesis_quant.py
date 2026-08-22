"""
p6_hypothesis_quant.py - Phase 6C: quantify hypothesis evidence per replay.
(READ-ONLY; consumes research/output/p6_metrics.json.)

H1 melon-timing  : revenue actual vs selling ALL melon at the best price day.
H2 fert economy  : fertilizer sold qty x avg price = byproduct revenue.
H3 idle cash     : #days with money>=1000 while hands<12 (under-investment).
H4 labor ramp    : first day with hands>=12; hands on final day.
H5 SE land       : first day with 3 unlocked quadrants (leaders: never).
H6 wheat pivot   : wheat vs strawberry standing @d25 (engine conversion).
H7 feed buffer   : shed wheat vs herd @d19 (starvation risk).
H8 melon window  : melon price curve d8..d14 (peak location, shared market).
"""

import json
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")

with open(os.path.join(OUT, "p6_metrics.json"), encoding="utf-8") as f:
    RESULTS = json.load(f)


def day_prices(res):
    prices = {}
    for d, row in res["days"].items():
        for k, v in (row.get("prices") or {}).items():
            prices.setdefault(int(d), {})[k] = v
    return prices


def main():
    lines = []
    hdr = (f"{'file':<8}{'reward':>8}{'melonAct':>9}{'melon@peak':>11}"
           f"{'timingLoss':>11}{'fertRev':>8}{'idleDays':>9}{'hands12@':>9}"
           f"{'handsD29':>9}{'SE@':>4}{'W@25':>5}{'S@25':>5}{'cov19':>6}")
    lines.append(hdr)
    melon_curve = defaultdict(dict)
    for res in RESULTS:
        prices = day_prices(res)
        for d, pp in prices.items():
            if "MELON" in pp:
                melon_curve[d][res["tag"]] = pp["MELON"]
        act = peak = 0.0
        best_day = None
        # shared market: use max MELON price over d8..d14 as the window peak
        window = {d: pp.get("MELON", 0) for d, pp in prices.items()
                  if 8 <= d <= 14}
        pk = max(window.values()) if window else 0
        pk_day = max(window, key=window.get) if window else None
        for d, row in res["days"].items():
            q = row["sell_qty"].get("MELON", 0)
            if q:
                p = row["prices"].get("MELON", 0)
                act += q * p
                peak += q * pk
        fert_rev = 0.0
        fert_q = 0
        for d, row in res["days"].items():
            q = row["sell_qty"].get("FERTILIZER", 0)
            fert_q += q
            fert_rev += q * row["prices"].get("FERTILIZER", 0)
        idle = 0
        hands12 = None
        hands_d29 = None
        se_day = None
        for d in sorted(res["days"], key=int):
            row = res["days"][d]
            m = row.get("money_last") or 0
            hn = row.get("hands_n") or 0
            if m >= 1000 and hn < 12:
                idle += 1
            if hands12 is None and hn >= 12:
                hands12 = d
            if int(d) == 29:
                hands_d29 = hn
            if se_day is None and row.get("unlocked", 0) >= 3:
                se_day = d
        w25 = res["days"].get("25", {}).get("plants_end", {}).get("WHEAT", 0)
        s25 = res["days"].get("25", {}).get("plants_end", {})
        s25 = s25.get("STRAWBERRY", 0)
        r19 = res["days"].get("19", {})
        herd19 = sum(r19.get("animals_end", {}).values())
        cov19 = (r19.get("shed_wheat_last", 0) / herd19) if herd19 else None
        rew = max(res["rewards"]) if res["rewards"] else 0
        lines.append(
            f"{res['tag']:<8}{int(rew):>8}{int(act):>9}{int(peak):>11}"
            f"{int(peak-act):>11}{int(fert_rev):>8}{idle:>9}"
            f"{str(hands12):>9}{str(hands_d29):>9}{str(se_day):>4}"
            f"{w25:>5}{s25:>5}"
            f"{(f'{cov19:.2f}' if cov19 is not None else 'None'):>6}")
    lines.append("")
    lines.append("MELON price curve (shared market) d8..d14:")
    for d in range(8, 15):
        vals = melon_curve.get(d, {})
        if vals:
            sample = dict(list(vals.items())[:3])
            lines.append(f"  d{d}: " + ", ".join(f"{k}:{v}" for k, v
                                                 in sample.items()))
    with open(os.path.join(OUT, "p6_hypotheses.log"), "w",
              encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
