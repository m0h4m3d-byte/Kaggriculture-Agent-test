"""Verify 'sellable = shed + adjacent-unit inventories' hypothesis.

For turns with SELL orders: dump shed, each unit's inventory + adjacency,
true market delta, twin(all-pools) delta. If engine-delta <= adjacent-stock
on every previously-failing case => hypothesis confirmed.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_twin import EconTwin, PRODUCTS  # noqa: E402

ROOT = os.path.join("tools", "out", "replays_v16")
ACCESS = {(4, 4), (5, 4), (4, 5), (5, 5)}


def q(entry):
    a = entry.get("action") or {}
    m = a.get("market") if isinstance(a, dict) else None
    return m if isinstance(m, list) else []


def main():
    ep = sys.argv[1]
    data = json.load(open(os.path.join(
        ROOT, f"episode-{ep}-replay.json"), encoding="utf-8"))
    steps = data["steps"]
    twin = EconTwin()
    out_rows = []
    violations = 0
    checked_sells = 0
    for i in range(len(steps) - 1):
        cur = steps[i]
        nxt = steps[i + 1][0]["observation"]
        obs_i = cur[0]["observation"]
        acts = [q(steps[i + 1][p]) for p in range(2)]
        if not any(acts):
            continue
        # full sync
        twin.inv = dict(obs_i["market"]["inventory"])
        twin.money = [float(cur[p]["observation"]["farms"][p]["money"])
                      for p in range(2)]
        shops = ((obs_i.get("town") or {}).get("unlocked_shops")) or []
        sell_items = set()
        for p in range(2):
            pr = cur[p]["observation"].get("private", {})
            twin.sheds[p] = dict(pr.get("shed", {}))
            twin.inventories[p] = [dict(d) for d in pr.get(
                "inventories", [])]
            farm = cur[p]["observation"]["farms"][p]
            units = [farm["farmer"]] + list(farm.get("hands", []))
            for o in acts[p]:
                if isinstance(o, list) and o and o[0] == "SELL" and len(o) >= 3:
                    sell_items.add((p, o[1]))
            # stash adjacency per unit for this player
            farm["_flags"] = [tuple(u) in ACCESS for u in units]
        pre_inv = {it: twin.inv[it] for it in PRODUCTS}
        twin.step_turn(acts[0], acts[1], i, shops)
        for p, item in sorted(sell_items):
            true_d = nxt["market"]["inventory"][item] - pre_inv[item]
            twin_d = twin.inv[item] - pre_inv[item]
            checked_sells += 1
            if twin_d <= true_d:
                continue  # twin didn't oversell -> not our concern here
            farm = cur[p]["observation"]["farms"][p]
            flags = farm.get("_flags", [])
            priv = cur[p]["observation"].get("private", {})
            shed_n = priv.get("shed", {}).get(item, 0)
            invs = priv.get("inventories", [])
            adj_stock = shed_n + sum(invs[j].get(item, 0)
                                     for j in range(len(invs))
                                     if j < len(flags) and flags[j])
            all_stock = shed_n + sum(invs[j].get(item, 0)
                                     for j in range(len(invs)))
            ok = true_d <= adj_stock
            if not ok:
                violations += 1
            out_rows.append(
                f"t{i} p{p} {item:<11} true_d={true_d:+d} twin_d={twin_d:+d} "
                f"shed={shed_n} adj_stock={adj_stock} all={all_stock} "
                f"flags={flags} {'OK' if ok else 'VIOLATION'}")
    out = open("tools/out/_adjstock_check.txt", "w", encoding="utf-8")
    print(f"episode {ep} sell_orders_checked={checked_sells} "
          f"violations={violations}", file=out)
    print("\n".join(out_rows[:80]), file=out)
    out.close()
    print(f"sells={checked_sells} violations={violations}")


if __name__ == "__main__":
    main()
