"""
p6_baseline_trace_quant.py - Phase 6E: cross-validate H1/H2/H4/H5/H8 metrics
on OUR baseline agent using the EXISTING Phase 5B.6 trace recordings
(research/output/wh_seed{6,12,15,17}_trace_traces.json; 'trace' arm =
instrumented production path, zero behavior change). READ-ONLY research.

Metrics mirror the leader table so rows are comparable:
  reward, first-day-hands>=12, hands@d29, idle-cash days pre-saturation,
  wheat-vs-strawberry @d19/d25/d29, max wheat field + day, herd + feed
  coverage @d19, melon crop size + last-melon-tile day + price there vs peak.
Market SELL orders are not recorded in traces, so melon timing is bounded by
the last day a MELON tile stands (= harvest completed) - a lower bound on
monetization lag, not an exact sell date.

Output: research/output/p6_baseline_traces.log (+ printed).
"""

import json
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
SEEDS = (6, 12, 15, 17)


def load_game(seed):
    with open(os.path.join(OUT, f"wh_seed{seed}_trace.json"),
              encoding="utf-8") as f:
        summary = json.load(f)
    with open(os.path.join(OUT, f"wh_seed{seed}_trace_traces.json"),
              encoding="utf-8") as f:
        steps = json.load(f)
    return summary, steps


def eod_rows(steps):
    """day -> end-of-day snapshot + day-max hands."""
    per_day = {}
    for s in steps:
        d = s["day"]
        row = per_day.setdefault(d, {"snap": s, "hands": 0,
                                     "money_first": None})
        hn = len((s.get("pos") or {}).get("hands") or [])
        row["hands"] = max(row["hands"], hn)
        if row["money_first"] is None:
            row["money_first"] = s.get("money", 0)
        if s.get("hour", 0) >= (per_day[d]["snap"].get("hour", 0)):
            row["snap"] = s
    return per_day


def crop_counts(snap):
    c = defaultdict(int)
    for p in snap.get("plants") or []:
        c[p["crop"]] += 1
    return c


def main():
    lines = []
    hdr = (f"{'game':<10}{'reward':>8}{'hands12@':>9}{'h@29':>5}"
           f"{'idle':>5}{'W@19':>5}{'S@19':>5}{'W@25':>5}{'S@25':>5}"
           f"{'maxW':>5}@{'day':>3}{'herd19':>7}{'cov19':>6}"
           f"{'melMax':>7}{'melLast':>8}{'p(last)':>8}{'p(peak)':>8}")
    lines.append(hdr)
    for seed in SEEDS:
        try:
            summary, steps = load_game(seed)
        except Exception as exc:
            lines.append(f"seed{seed:<6} FAILED {exc!r}")
            continue
        per_day = eod_rows(steps)
        rew = summary.get("reward")
        hands12 = None
        idle = 0
        max_wheat = 0
        max_wheat_day = None
        for d in sorted(per_day):
            row = per_day[d]
            if hands12 is None and row["hands"] >= 12:
                hands12 = d
            m = row["snap"].get("money", 0)
            if m >= 1000 and row["hands"] < 12 and d <= 11:
                idle += 1
            cc = crop_counts(row["snap"])
            if cc["WHEAT"] > max_wheat:
                max_wheat = cc["WHEAT"]
                max_wheat_day = d

        def probe(day, key):
            if day not in per_day:
                return "-"
            cc = crop_counts(per_day[day]["snap"])
            return cc.get(key, 0)

        r19 = per_day.get(19, {}).get("snap", {})
        herd19 = len(r19.get("animals") or [])
        cov19 = ((r19.get("shed_wheat", 0) / herd19) if herd19 else None)
        # melon lifecycle
        mel_max = 0
        mel_last_day = None
        mel_last_price = None
        peak_price = 0.0
        for s in steps:
            mc = sum(1 for p in (s.get("plants") or [])
                     if p["crop"] == "MELON")
            if mc > mel_max:
                mel_max = mc
            if mc > 0:
                mel_last_day = s["day"]
                mel_last_price = (s.get("prices") or {}).get("MELON", 0)
            if 8 <= s["day"] <= 14:
                peak_price = max(peak_price,
                                 (s.get("prices") or {}).get("MELON", 0))
        h29 = per_day.get(29, {}).get("hands", "-")
        lines.append(
            f"seed{seed:<5}{str(rew):>8}{str(hands12):>9}{str(h29):>5}"
            f"{idle:>5}{probe(19, 'WHEAT'):>5}{probe(19, 'STRAWBERRY'):>5}"
            f"{probe(25, 'WHEAT'):>5}{probe(25, 'STRAWBERRY'):>5}"
            f"{max_wheat:>5}@{str(max_wheat_day):>3}{herd19:>7}"
            f"{(f'{cov19:.2f}' if cov19 is not None else '-'):>6}"
            f"{mel_max:>7}{str(mel_last_day):>8}"
            f"{int(mel_last_price or 0):>8}{int(peak_price):>8}")
    out_path = os.path.join(OUT, "p6_baseline_traces.log")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
