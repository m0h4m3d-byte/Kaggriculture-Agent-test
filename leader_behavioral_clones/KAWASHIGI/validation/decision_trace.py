"""Decision-level validation: the clone's day plans vs the leader's replays.

For every day of both LEADER DATA replays, the leader's observed decisions
(analyze_replay.py) are compared against the decisions the clone would take
from the same day-0 observation (policy/decisions.py). No environment run,
no score comparison: this is a decision-trace match.

Usage:
    python -m leader_behavioral_clone.validation.decision_trace
"""

import json
import os
import sys

from ..state.farm_state import FarmState
from ..policy.decisions import plan_day
from ..config.schedule import HIRE_SCHEDULE, DAY29_HIRES

REPLAYS = [
    ("replays/LEADER DATA/0KAWASHIGI.json", 0, "game0"),
    ("replays/LEADER DATA/1KAWASHIGI.json", 1, "game1"),
]

HIRE_EXACT_DAYS = {**HIRE_SCHEDULE, 29: DAY29_HIRES}
MEASURED_SEED_DAYS = {0, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14}
MEASURED_WHEAT_DAYS = set(range(0, 16))
MEASURED_ANIMAL_DAYS = {0, 3, 5, 7, 8, 9, 11}
MEASURED_LAND_DAYS = {6, 11}


def load_trace(path, seat):
    import importlib
    from . import analyze_replay
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return analyze_replay.analyze(raw, seat)


def day_zero_states(path, seat):
    """Yield (day, FarmState-at-hour-0) for each day of the replay."""
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    steps = raw.get("steps")
    if not steps:
        return
    for step in steps:
        frame = step[seat]
        obs = frame.get("observation") or {}
        if not obs:
            continue
        # Some replays omit "step" but always carry "hour".
        hour = obs.get("step", obs.get("hour"))
        if hour is None:
            continue
        if int(hour) % 24 == 0:
            yield int(obs["day"]), FarmState(obs)


def compare_day(trace, plan, state):
    """Compare one day; returns a dict of category -> (matched, total)."""
    d = state.day
    out = {}
    t = trace

    def check(name, ok):
        out[name] = out.get(name, [0, 0])
        out[name][0] += 1 if ok else 0
        out[name][1] += 1

    # hires
    if d in HIRE_EXACT_DAYS:
        check("hires(exact)", plan.hires == t["hires"])
    else:
        check("hires(+/-3)", abs(plan.hires - t["hires"]) <= 3)

    # land
    leader_land = 1 if d in {6, 11} else 0
    plan_land = 1 if plan.land else 0
    check("land", leader_land == plan_land)

    # animals
    if d in MEASURED_ANIMAL_DAYS:
        check("animals(exact)", plan.animals == t["animals"])
    else:
        check("animals(none)", plan.animals == {} and t["animals"] == {})

    # seeds per crop
    crops = ("MELON", "STRAWBERRY", "WHEAT", "CARROT")
    for crop in crops:
        lq = t["seeds"].get(crop, 0)
        pq = plan.seeds.get(crop, 0)
        if d in MEASURED_SEED_DAYS:
            check(f"seeds.{crop}(exact)", lq == pq)
        elif d >= 16 and crop in ("WHEAT", "CARROT"):
            both = lq > 0 and pq > 0
            neither = lq == 0 and pq == 0
            check(f"seeds.{crop}(presence)", both or neither)
        else:
            check(f"seeds.{crop}", lq == pq)

    # wheat product
    if d in MEASURED_WHEAT_DAYS:
        check("wheat_buy(exact)", plan.wheat_product == t["wheat_product"])
    else:
        lq = t["wheat_product"]
        pq = plan.wheat_product
        ok = (lq == 0 and pq == 0) or (lq > 0 and pq > 0 and pq / max(1, lq) < 4)
        check("wheat_buy(magnitude)", ok)

    # sells: presence per item
    for item in ("MILK", "WOOL", "FERTILIZER", "WHEAT", "STRAWBERRY", "CARROT", "MELON"):
        leader = t["sells"].get(item, 0) > 0
        clone = item in plan.sell_items
        check(f"sell.{item}", leader == clone)

    # fertilize
    if d >= 14:
        check("fertilize", (t["ops"].get("FERTILIZE", 0) > 0) == (plan.fertilize > 0))
    else:
        check("fertilize", t["ops"].get("FERTILIZE", 0) == 0 and plan.fertilize == 0)

    # plant presence (the leader also plants leftover seeds, e.g. the day-11
    # strawberry surplus carried into days 12-14; from day 28 nothing could
    # mature before the game ends, so it never plants even with free tiles)
    leader_plant = t["ops"].get("PLANT", 0) > 0
    clone_plant = any(v > 0 for v in plan.seeds.values()) or (
        d < 28
        and any(v > 0 for v in state.seeds().values())
        and len(state.free_tiles()) > 0
    )
    check("plant", leader_plant == clone_plant)

    # dig presence (weeds) from day 17; the leader never digs before that
    # or on the final day (it skips clearing the dead crops on day 29)
    if 17 <= d < 29:
        check("dig", (t["ops"].get("DIG", 0) > 0) == (state.weeds() != []))

    return out


def main():
    # Repo root: three levels up from this file
    # (leader_behavioral_clones/KAWASHIGI/validation/decision_trace.py).
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    totals = {}
    rows = []
    for rel, seat, label in REPLAYS:
        path = os.path.join(root, rel)
        trace = load_trace(path, seat)
        traces = {t["day"]: t for t in trace}
        for d, state in day_zero_states(path, seat):
            plan = plan_day(state)
            t = traces[d]
            res = compare_day(t, plan, state)
            for cat, (m, n) in res.items():
                tot = totals.setdefault(cat, [0, 0])
                tot[0] += m
                tot[1] += n
            rows.append((label, d, plan, t, res))

    print("=" * 88)
    print("DECISION-LEVEL VALIDATION: KAWASHIGI clone vs LEADER DATA replays")
    print("=" * 88)
    print(f"{'category':<22}{'matched':>8}{'total':>7}{'pct':>8}")
    for cat in sorted(totals):
        m, n = totals[cat]
        pct = 100.0 * m / n if n else 0.0
        print(f"{cat:<22}{m:>8}{n:>7}{pct:>7.0f}%")
    print("-" * 88)
    mismatches = 0
    for label, d, plan, t, res in rows:
        bad = [c for c, (m, _n) in res.items() if m == 0]
        if bad:
            mismatches += 1
            print(f"[{label}] day {d:02d}: {plan}")
            print(f"          leader: hires={t['hires']} animals={t['animals']} "
                  f"seeds={t['seeds']} wheat={t['wheat_product']} sells={t['sells']}")
            print(f"          mismatches: {', '.join(bad)}")
    print("-" * 88)
    print(f"days with any mismatch: {mismatches}/{len(rows)}")


if __name__ == "__main__":
    main()
