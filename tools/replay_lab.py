"""REPLAY LAB (D1 build candidate) — automated policy sweep over real replays.

For each downloaded ladder replay, drive EconTwin under every candidate SELL
sourcing policy and record how closely the twin reproduces the recorded ground
truth (prices + both players' money). The policy with the fewest mismatches
across ALL replays is the empirically-correct server rule — no manual
guess-and-check, no single-tile forensic digging.

Policies swept : shed_adj, shed_all, shed_main, main_only, adj_only.

Run:  python tools/replay_lab.py [episode_id ...]
      (default: all replays under tools/out/replays_v16)
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_twin import EconTwin, PRODUCTS  # noqa: E402

ROOT = os.path.join("tools", "out", "replays_v16")
POLICIES = ["shed_adj", "shed_all", "shed_main", "main_only", "adj_only"]


def market_queue(entry):
    act = entry.get("action") or {}
    m = act.get("market") if isinstance(act, dict) else None
    return m if isinstance(m, list) else []


def run_policy(fn, policy):
    """Return (checked_turns, price_bad, money_bad, first_err) under `policy`."""
    with open(fn, encoding="utf-8") as fh:
        data = json.load(fh)
    steps = data.get("steps") or []
    if len(steps) < 2:
        return 0, 0, 0, "TOO_SHORT"

    obs0 = steps[0][0].get("observation") or {}
    mkt0 = obs0.get("market") or {}
    farms0 = obs0.get("farms") or []
    override = (mkt0.get("params") is not None)

    twin = EconTwin()
    twin.sell_policy = policy
    sheds0 = [steps[0][p]["observation"].get("private", {}).get("shed", {})
              for p in range(2)]
    invs0 = [steps[0][p]["observation"].get("private", {}).get(
        "inventories", []) for p in range(2)]
    twin.hydrate(
        inventory=mkt0.get("inventory"),
        prices=mkt0.get("prices"),
        money=[farms0[0]["money"], farms0[1]["money"]],
        sheds=sheds0,
        inventories=invs0,
        n_extra_land=[len(f.get("unlocked_quadrants", ["NW"])) - 1
                      for f in farms0],
        hires_today=[f.get("hires_today", 0) for f in farms0],
    )

    price_bad = money_bad = 0
    first_err = None
    for i in range(len(steps) - 1):
        cur = steps[i]
        nxt = steps[i + 1][0].get("observation") or {}
        shops = ((cur[0].get("observation") or {}).get("town") or {}).get(
            "unlocked_shops") or []
        for p in range(2):
            priv = cur[p]["observation"].get("private", {})
            twin.sheds[p] = dict(priv.get("shed", {}))
            twin.inventories[p] = [dict(d) for d in priv.get(
                "inventories", [])]
            farm = cur[p]["observation"]["farms"][p]
            acc = twin.shed_access
            twin.unit_at_shed[p] = (
                [tuple(farm["farmer"]) in acc]
                + [tuple(h) in acc for h in farm.get("hands", [])])
            twin.hires_today[p] = farm.get("hires_today", 0)
            twin.n_extra_land[p] = len(farm.get("unlocked_quadrants",
                                                ["NW"])) - 1
        twin.step_turn(market_queue(steps[i + 1][0]),
                       market_queue(steps[i + 1][1]), i, shops)

        nprices = (nxt.get("market") or {}).get("prices") or {}
        nfarms = nxt.get("farms") or []
        for it in PRODUCTS:
            if twin.prices[it] != nprices.get(it):
                price_bad += 1
                if first_err is None:
                    first_err = f"step{i} {it}"
        for p in range(2):
            truth = nfarms[p]["money"]
            if abs(twin.money[p] - truth) > 1e-6:
                money_bad += 1
                if first_err is None:
                    first_err = f"step{i} p{p} twin={twin.money[p]:.0f} " \
                                f"true={truth:.0f}"
    status = "PARAMS_OVERRIDE" if override else ""
    return price_bad, money_bad, (status + (" " + first_err if first_err
                                            else "")).strip()


def main():
    args = sys.argv[1:]
    files = args if args else sorted(
        glob.glob(os.path.join(ROOT, "episode-*-replay.json")))
    if not files:
        print("No replays found.")
        return

    print(f"REPLAY LAB — sell-policy sweep over {len(files)} replay(s)")
    print(f"policies: {', '.join(POLICIES)}")
    print("=" * 78)
    summary = {p: {"tb": 0, "mb": 0} for p in POLICIES}
    per_pol = {p: {} for p in POLICIES}

    for fn in files:
        ep = os.path.basename(fn).split("-")[1]
        best = None
        best_key = None
        for pol in POLICIES:
            pb, mb, msg = run_policy(fn, pol)
            summary[pol]["tb"] += pb
            summary[pol]["mb"] += mb
            per_pol[pol][ep] = (pb, mb)
            # rank primarily on money mismatch (the direct observable for sells)
            key = (mb, pb)
            if best is None or key < best:
                best = key
                best_key = pol
        print(f"{ep}: best={best_key}  "
              + "  ".join(f"{p}(m{per_pol[p][ep][1]}/p{per_pol[p][ep][0]})"
                          for p in POLICIES))

    print("=" * 78)
    print(f"{'policy':<12}{'price_bad':>10}{'money_bad':>10}{'total':>8}")
    for pol in POLICIES:
        s = summary[pol]
        print(f"{pol:<12}{s['tb']:>10}{s['mb']:>10}{s['tb']+s['mb']:>8}")
    winner = min(POLICIES, key=lambda p: (summary[p]["mb"], summary[p]["tb"]))
    print("-" * 78)
    print(f"BEST SELL POLICY: {winner}  "
          f"(money_bad={summary[winner]['mb']})")


if __name__ == "__main__":
    main()