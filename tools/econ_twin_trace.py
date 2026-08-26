"""Forensic tracer: pinpoint the FIRST divergence turn for one episode.

Usage: python econ_twin_trace.py <episode_id> [max_turns]
Prints, per turn around the first mismatch: orders, twin vs true money,
twin vs true inventory deltas, quoted prices.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_twin import EconTwin, PRODUCTS  # noqa: E402

ROOT = os.path.join("tools", "out", "replays_v16")


def q(entry):
    a = entry.get("action") or {}
    m = a.get("market") if isinstance(a, dict) else None
    return m if isinstance(m, list) else []


def main():
    ep = sys.argv[1]
    fn = os.path.join(ROOT, f"episode-{ep}-replay.json")
    data = json.load(open(fn, encoding="utf-8"))
    steps = data["steps"]

    obs0 = steps[0][0].get("observation") or {}
    mkt0 = obs0.get("market") or {}
    farms0 = obs0.get("farms") or []
    twin = EconTwin()
    sheds0 = [steps[0][p]["observation"].get("private", {}).get("shed", {})
              for p in range(2)]
    invs0 = [steps[0][p]["observation"].get("private", {}).get(
        "inventories", []) for p in range(2)]
    twin.hydrate(
        inventory=mkt0.get("inventory"), prices=mkt0.get("prices"),
        money=[farms0[0]["money"], farms0[1]["money"]],
        sheds=sheds0, inventories=invs0,
        n_extra_land=[len(f.get("unlocked_quadrants", ["NW"])) - 1
                      for f in farms0],
        hires_today=[f.get("hires_today", 0) for f in farms0],
    )

    first_bad = None
    log = []
    for i in range(len(steps) - 1):
        cur = steps[i]
        nxt = steps[i + 1][0].get("observation") or {}
        nxt_acts = steps[i + 1]
        shops = ((cur[0].get("observation") or {}).get("town") or {}).get(
            "unlocked_shops") or []
        twin.sheds = [dict(cur[p]["observation"].get("private", {}).get(
            "shed", {})) for p in range(2)]
        twin.inventories = [
            [dict(d) for d in cur[p]["observation"].get("private", {}).get(
                "inventories", [])] for p in range(2)]
        for p in range(2):
            farm = cur[p]["observation"]["farms"][p]
            acc = twin.shed_access
            twin.unit_at_shed[p] = (
                [tuple(farm["farmer"]) in acc]
                + [tuple(h) in acc for h in farm.get("hands", [])])
        pre_money = list(twin.money)
        pre_inv = dict(twin.inv)
        o0, o1 = q(nxt_acts[0]), q(nxt_acts[1])
        twin.step_turn(o0, o1, i, shops)
        true_inv = nxt["market"]["inventory"]
        nfarms = nxt.get("farms") or []
        bad = []
        for it in PRODUCTS:
            if twin.prices[it] != (nxt.get("market", {}).get("prices") or {}).get(it):
                bad.append(f"price {it}: twin={twin.prices[it]} "
                           f"true={nxt['market']['prices'][it]}")
        for p in range(2):
            tm = nfarms[p]["money"]
            if abs(twin.money[p] - tm) > 1e-6:
                bad.append(f"money p{p}: twin={twin.money[p]:.0f} true={tm:.0f}")
        if bad and first_bad is None:
            first_bad = i
        if first_bad is not None and i <= first_bad + 2 and i >= first_bad - 3:
            inv_d_twin = {k: twin.inv[k] - pre_inv[k] for k in PRODUCTS
                          if twin.inv[k] != pre_inv[k]}
            inv_d_true = {k: true_inv[k] - pre_inv[k] for k in PRODUCTS
                          if true_inv[k] != pre_inv[k]}
            log.append(
                f"--- turn {i} (day {i // 24} h{i % 24}) shops={shops}\n"
                f"  orders0={json.dumps(o0)[:220]}\n"
                f"  orders1={json.dumps(o1)[:220]}\n"
                f"  money twin {pre_money} -> {twin.money}\n"
                f"  money true {[nfarms[0]['money'], nfarms[1]['money']]}\n"
                f"  dInv twin ={inv_d_twin}\n"
                f"  dInv true ={inv_d_true}\n"
                f"  BAD={bad}")
        if first_bad is not None and i > first_bad + 2:
            break
    print("\n".join(log) if log else "NO DIVERGENCE FOUND")
    print(f"first_bad_turn={first_bad}")


if __name__ == "__main__":
    main()
