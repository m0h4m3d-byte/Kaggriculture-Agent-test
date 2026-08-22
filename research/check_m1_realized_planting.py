"""
check_m1_realized_planting.py - Phase 5D ground-truth cross-check (offline).

For each of the 16 M1 cases (seed, day): did the REAL agent (legacy gates,
production timeline) plant wheat on day d or d+1 anyway? Reads the existing
Phase-5B.6 per-tile lifecycle summaries (tile label 'x,y:CROP@pd').

If wheat was planted at those moments regardless of the advisory DN row,
then the 5C ceiling ($5,475) counted crops that were NEVER foregone.
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")

CASES = [(6, 13), (6, 14), (12, 15), (15, 14), (15, 25), (15, 26), (15, 27),
         (17, 13), (17, 14), (17, 16), (17, 17), (17, 18), (17, 19), (17, 20),
         (17, 21), (17, 22)]


def wheat_pd_by_seed():
    out = {}
    for s in (6, 12, 15, 17):
        with open(os.path.join(OUT, f"wh_seed{s}_trace.json")) as f:
            summ = json.load(f)
        pds = []
        for t in summ["tiles"]:
            if ":WHEAT@" in t["tile"]:
                pds.append(int(t["tile"].split("@d")[1]))
        out[s] = sorted(pds)
    return out


def main():
    pds = wheat_pd_by_seed()
    print("=== real wheat plant-days per seed ===")
    for s in (6, 12, 15, 17):
        print(f"s{s}: n={len(pds[s])} pds={pds[s]}")
    print("=== per-case: wheat planted on {d, d+1} in real timeline? ===")
    hit_same = hit_next = miss = 0
    for s, d in CASES:
        same = sum(1 for p in pds[s] if p == d)
        nxt = sum(1 for p in pds[s] if p == d + 1)
        near = sum(1 for p in pds[s] if d - 1 <= p <= d + 2)
        tag = "PLANTED_ANYWAY" if (same or nxt) else \
            ("NEARBY" if near else "GAP")
        if same:
            hit_same += 1
        elif nxt:
            hit_next += 1
        else:
            miss += 1
        print(f"s{s} d{d}: same_day={same} next_day={nxt} "
              f"in_[d-1,d+2]={near} => {tag}")
    print(f"TOTALS: same_day={hit_same} next_only={hit_next} "
          f"none_adjacent={miss} (of {len(CASES)})")


if __name__ == "__main__":
    main()
