"""Convention sweeper: try all pairings on ONE episode, count mismatches.

Dims:
  A: acts source      -> src_off in {0, +1}   (transition i uses steps[i+off])
  B: gating pools src -> pool_off in {0, +1}  (relative to transition source)
  C: sell pool        -> shed_only | shed_plus_hands
Reports (A,B,C) -> (price_bad, money_bad) over all turns.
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


def priv(steps, k, p):
    return steps[k][p]["observation"].get("private", {})


def run_combo(steps, src_off, pool_off, mode):
    """mode: 'shed' | 'hands_all' | 'hands0'"""
    twin = EconTwin()
    obs0 = steps[0][0]["observation"]
    farms0 = obs0["farms"]
    twin.hydrate(
        inventory=obs0["market"]["inventory"], prices=obs0["market"]["prices"],
        money=[farms0[0]["money"], farms0[1]["money"]],
        sheds=[priv(steps, 0, p).get("shed", {}) for p in range(2)],
        inventories=[priv(steps, 0, p).get("inventories", []) for p in range(2)],
        n_extra_land=[len(f.get("unlocked_quadrants", ["NW"])) - 1
                      for f in farms0],
        hires_today=[f.get("hires_today", 0) for f in farms0])
    pb = mb = 0
    n = len(steps)
    for i in range(n - 1):
        ai = min(max(i + src_off, 0), n - 1)
        pi = min(max(i + pool_off, 0), n - 1)
        shops = ((steps[i][0]["observation"].get("town") or {}).get(
            "unlocked_shops")) or []
        for p in range(2):
            pr = priv(steps, pi, p)
            twin.sheds[p] = dict(pr.get("shed", {}))
            invs = pr.get("inventories", [])
            farm = steps[pi][p]["observation"]["farms"][p]
            acc = twin.shed_access
            twin.unit_at_shed[p] = (
                [tuple(farm["farmer"]) in acc]
                + [tuple(h) in acc for h in farm.get("hands", [])])
            # map legacy modes to sell_policy values:
            #  shed_all -> shed_all | shed_hands0 -> shed_main |
            #  noshed_all -> adj_only | noshed_hands0 -> main_only
            mode_map = {
                "shed_all": "shed_all",
                "shed_hands0": "shed_main",
                "noshed_all": "adj_only",
                "noshed_hands0": "main_only",
            }
            twin.sell_policy = mode_map.get(mode, "shed_adj")
            hands_all = mode.endswith("all")
            if hands_all:
                twin.inventories[p] = [dict(d) for d in invs]
            else:
                twin.inventories[p] = ([dict(invs[0])] if invs else [])
        twin.step_turn(q(steps[ai][0]), q(steps[ai][1]), i, shops)
        nxt = steps[i + 1][0]["observation"]
        for it in PRODUCTS:
            if twin.prices[it] != nxt["market"]["prices"][it]:
                pb += 1
        for p in range(2):
            if abs(twin.money[p] - nxt["farms"][p]["money"]) > 1e-6:
                mb += 1
    return pb, mb


def main():
    ep = sys.argv[1]
    data = json.load(open(os.path.join(
        ROOT, f"episode-{ep}-replay.json"), encoding="utf-8"))
    steps = data["steps"]
    tag_out = sys.argv[2] if len(sys.argv) > 2 else "_convention_sweep.txt"
    out = open(os.path.join("tools", "out", tag_out), "w", encoding="utf-8")
    print(f"episode {ep} turns={len(steps)-1}", file=out)
    for src_off in (1,):
        for pool_off in (0,):
            for mode in ("shed_all", "shed_hands0",
                         "noshed_all", "noshed_hands0"):
                pb, mb = run_combo(steps, src_off, pool_off, mode)
                line = f"src={src_off} pool={pool_off} {mode:<10} " \
                       f"price_bad={pb:>5} money_bad={mb:>5}"
                print(line, file=out)
    out.close()
    print(f"done {ep} -> tools/out/{tag_out}")


if __name__ == "__main__":
    main()
