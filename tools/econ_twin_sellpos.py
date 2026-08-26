"""Per-op adjacency gating statistics.

For each op type in market orders, measure execution vs anyUnitAdjacency:
  SELL         -> executed iff market inv delta(item) > 0
  BUY_PRODUCT  -> executed iff delta < 0
  BUY_SEED     -> executed iff private.seeds[item] increased
  HIRE         -> executed iff farms.hires_today increased (within-day)
"""
import json
import os
import sys

ROOT = os.path.join("tools", "out", "replays_v16")
ACCESS = {(4, 4), (5, 4), (4, 5), (5, 5)}
OPS = ("SELL", "BUY_PRODUCT", "BUY_SEED", "HIRE")


def q(entry):
    a = entry.get("action") or {}
    m = a.get("market") if isinstance(a, dict) else None
    return m if isinstance(m, list) else []


def main():
    ep = sys.argv[1]
    data = json.load(open(os.path.join(
        ROOT, f"episode-{ep}-replay.json"), encoding="utf-8"))
    steps = data["steps"]
    # stats[op][(adj, executed)] += 1
    stats = {op: {(True, True): 0, (True, False): 0,
                  (False, True): 0, (False, False): 0} for op in OPS}
    for i in range(len(steps) - 1):
        cur = steps[i]
        nxt = steps[i + 1]
        cur_obs0 = cur[0]["observation"]
        nxt_obs0 = nxt[0]["observation"]
        dinv = {it: nxt_obs0["market"]["inventory"][it]
                - cur_obs0["market"]["inventory"][it] for it in
                ("WHEAT", "FERTILIZER")}
        for p in range(2):
            farm_c = cur[p]["observation"]["farms"][p]
            farm_n = nxt[p]["observation"]["farms"][p]
            fx, fy = farm_c["farmer"]
            adj = ((fx, fy) in ACCESS
                   or any(tuple(h) in ACCESS for h in farm_c.get("hands", [])))
            priv_c = cur[p]["observation"].get("private", {})
            priv_n = nxt[p]["observation"].get("private", {})
            for o in q(nxt[p]):
                if not (isinstance(o, list) and o):
                    continue
                op = o[0]
                if op not in OPS:
                    continue
                if op == "SELL":
                    ex = dinv.get(o[1], 0) > 0
                elif op == "BUY_PRODUCT":
                    ex = dinv.get(o[1], 0) < 0
                elif op == "BUY_SEED":
                    ex = (priv_n.get("seeds", {}).get(o[1], 0)
                          > priv_c.get("seeds", {}).get(o[1], 0))
                else:  # HIRE
                    ex = (farm_n.get("hires_today", 0)
                          > farm_c.get("hires_today", 0))
                stats[op][(adj, ex)] += 1
    out = open(f"tools/out/_opgate_{ep}.txt", "w", encoding="utf-8")
    print(f"episode {ep}", file=out)
    for op in OPS:
        s = stats[op]
        tot = sum(s.values())
        print(f"{op:<12} total={tot:<5} "
              f"adj&ex={s[(True, True)]:<5} adj&NOTex={s[(True, False)]:<5} "
              f"NOadj&ex={s[(False, True)]:<5} NOadj&NOTex={s[(False, False)]}",
              file=out)
    out.close()
    print(f"done -> tools/out/_opgate_{ep}.txt")


if __name__ == "__main__":
    main()

