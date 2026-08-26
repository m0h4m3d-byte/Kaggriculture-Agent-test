"""Isolation probe: sync EVERYTHING from truth before each turn.

Any remaining single-turn mismatch = pure kernel bug in one-turn mechanics
(lockstep quoting, commit rules, hire/land math, town drains).
Dumps every isolated bad turn with full detail.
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
    data = json.load(open(os.path.join(
        ROOT, f"episode-{ep}-replay.json"), encoding="utf-8"))
    steps = data["steps"]
    twin = EconTwin()
    bad = []
    for i in range(len(steps) - 1):
        cur = steps[i]
        nxt = steps[i + 1][0]["observation"]
        obs_i = cur[0]["observation"]
        # --- full truth sync ---
        twin.inv = dict(obs_i["market"]["inventory"])
        twin.prices = dict(obs_i["market"]["prices"])
        twin.money = [float(cur[p]["observation"]["farms"][p]["money"])
                      for p in range(2)]
        twin.n_extra_land = [len(cur[p]["observation"]["farms"][p].get(
            "unlocked_quadrants", ["NW"])) - 1 for p in range(2)]
        twin.hires_today = [cur[p]["observation"]["farms"][p].get(
            "hires_today", 0) for p in range(2)]
        shops = ((obs_i.get("town") or {}).get("unlocked_shops")) or []
        acts = [q(steps[i + 1][p]) for p in range(2)]
        # pools as seen by deciding agent = source snapshot
        for p in range(2):
            pr = cur[p]["observation"].get("private", {})
            twin.sheds[p] = dict(pr.get("shed", {}))
            twin.inventories[p] = [dict(d) for d in pr.get(
                "inventories", [])]
            farm = cur[p]["observation"]["farms"][p]
            acc = twin.shed_access
            twin.unit_at_shed[p] = (
                [tuple(farm["farmer"]) in acc]
                + [tuple(h) in acc for h in farm.get("hands", [])])
        pre_money = list(twin.money)
        pre_inv = dict(twin.inv)
        twin.step_turn(acts[0], acts[1], i, shops)
        errs = []
        for it in PRODUCTS:
            tp = nxt["market"]["prices"][it]
            if twin.prices[it] != tp:
                errs.append(f"price {it}: {twin.prices[it]}!={tp} "
                            f"(dInv tw={twin.inv[it]-pre_inv[it]:+d} "
                            f"tr={nxt['market']['inventory'][it]-pre_inv[it]:+d})")
        for p in range(2):
            tm = nxt["farms"][p]["money"]
            if abs(twin.money[p] - tm) > 1e-6:
                errs.append(f"money p{p}: {twin.money[p]:.0f}!={tm:.0f} "
                            f"(pre={pre_money[p]:.0f})")
        if errs:
            bad.append({
                "turn": i, "day": i // 24, "h": i % 24, "shops": shops,
                "orders0": json.dumps(acts[0])[:200],
                "orders1": json.dumps(acts[1])[:200],
                "errs": errs})
    out = open("tools/out/_isolated_bad.txt", "w", encoding="utf-8")
    print(f"total turns={len(steps)-1} isolated_bad_turns={len(bad)}",
          file=out)
    for b in bad[:60]:
        print(json.dumps(b, ensure_ascii=False), file=out)
    out.close()
    print(f"bad_turns={len(bad)} -> tools/out/_isolated_bad.txt")


if __name__ == "__main__":
    main()
