"""Replay -> per-day decision trace of the KAWASHIGI seat.

Extracts the leader's *decisions* (the order quantities and the op counts
as submitted) day by day from a LEADER DATA replay, for comparison with
the clone in decision_trace.py.

Usage:
    python -m leader_behavioral_clone.validation.analyze_replay \\
        "replays/LEADER DATA/0KAWASHIGI.json" 0 [out.json]
"""

import json
import sys

OPS = (
    "FEED", "CARE", "COLLECT_FERTILIZER", "WATER", "HARVEST", "PLANT",
    "FERTILIZE", "DIG", "BUILD_PASTURE", "BUILD_COOP", "PICKUP", "PLACE",
    "DROP", "DEPOSIT",
)


def empty_day():
    return {
        "day": -1, "money": None,
        "hires": 0, "land": [], "animals": {}, "seeds": {}, "wheat_product": 0,
        "sells": {}, "ops": {op: 0 for op in OPS},
    }


def analyze(raw, seat):
    # raw["steps"] = 720 steps; each step = [player0_frame, player1_frame].
    steps = raw.get("steps")
    if not steps:
        return []
    days = {}
    order = []
    for step in steps:
        frame = step[seat]
        obs = frame.get("observation") or {}
        d = int(obs["day"])
        if d not in days:
            days[d] = empty_day()
            days[d]["day"] = d
            days[d]["money"] = obs["farms"][seat].get("money")
            order.append(d)
        day = days[d]
        action = frame.get("action") or {}
        market = action.get("market") or []
        for order_ in market:
            op = order_[0]
            if op == "HIRE":
                day["hires"] += 1
            elif op == "BUY_LAND":
                day["land"].append(1)
            elif op == "BUY_ANIMAL":
                day["animals"][order_[1]] = day["animals"].get(order_[1], 0) + int(order_[2])
            elif op == "BUY_SEED":
                day["seeds"][order_[1]] = day["seeds"].get(order_[1], 0) + int(order_[2])
            elif op == "BUY_PRODUCT":
                if order_[1] == "WHEAT":
                    day["wheat_product"] += int(order_[2])
            elif op == "SELL":
                day["sells"][order_[1]] = day["sells"].get(order_[1], 0) + int(order_[2])
        acts = [action.get("farmer", [])]
        acts += action.get("hands", [])
        for act in acts:
            if act and act[0] in day["ops"]:
                day["ops"][act[0]] += 1
    return [days[d] for d in order]


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    path = sys.argv[1]
    seat = int(sys.argv[2])
    out = sys.argv[3] if len(sys.argv) > 3 else None
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    trace = analyze(raw, seat)
    text = json.dumps(trace, indent=1, ensure_ascii=False)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {len(trace)} days to {out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
