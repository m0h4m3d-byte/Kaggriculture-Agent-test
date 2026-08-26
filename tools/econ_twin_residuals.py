"""PURE-drain analysis: only turns where BOTH players sent zero market orders.
true_delta == town drain EXACTLY (no order-effect estimation error).
Anchor advances EVERY turn so deltas never span multiple turns.
"""
import glob
import json
import os

ROOT = os.path.join("tools", "out", "replays_v16")
PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
            "EGG", "MILK", "WOOL", "FERTILIZER"]


def market_of(entry):
    a = entry.get("action") or {}
    m = a.get("market") if isinstance(a, dict) else None
    return m if isinstance(m, list) else []


def main():
    by_mod = {}          # (mod24,item) -> {drain_value: count}
    wheat_by_day = {}    # day -> [drain values]
    nturns = nused = 0
    for fn in sorted(glob.glob(os.path.join(ROOT, "episode-*-replay.json"))):
        data = json.load(open(fn, encoding="utf-8"))
        steps = data["steps"]
        prev_inv = dict(steps[0][0]["observation"]["market"]["inventory"])
        for i in range(len(steps) - 1):
            cur = steps[i]
            nxt = steps[i + 1][0]["observation"]
            inv = nxt["market"]["inventory"]
            nturns += 1
            if not market_of(cur[0]) and not market_of(cur[1]):
                nused += 1
                day = i // 24
                for it in PRODUCTS:
                    d = inv[it] - prev_inv[it]
                    slot = by_mod.setdefault((i % 24, it), {})
                    slot[d] = slot.get(d, 0) + 1
                    if it == "WHEAT":
                        wheat_by_day.setdefault(day, []).append(d)
            prev_inv = dict(inv)
    out = open("tools/out/_econ_pure_drains.txt", "w", encoding="utf-8")
    print(f"turns={nturns} pure_turns={nused}", file=out)
    print("== per (step%24, item): drain histogram ==", file=out)
    for key in sorted(by_mod):
        top = sorted(by_mod[key].items(), key=lambda kv: -kv[1])[:8]
        print(f"%24={key[0]:>2} {key[1]:<11} {top}", file=out)
    print("== WHEAT drain per day-index ==", file=out)
    for day in sorted(wheat_by_day):
        vals = wheat_by_day[day]
        mean = sum(vals) / len(vals)
        print(f"day{day:>2}: n={len(vals):>4} mean={mean:7.2f} "
              f"min={min(vals)} max={max(vals)}", file=out)
    out.close()
    print("done -> tools/out/_econ_pure_drains.txt")


if __name__ == "__main__":
    main()
