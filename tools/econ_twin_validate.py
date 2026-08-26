"""ECON TWIN VALIDATION (D0 gate) — prove bit-exact reproduction on REAL replays.

For every downloaded replay: drive EconTwin with BOTH players' recorded market
order streams (+ recorded town shop unlocks; shed contents re-synced each turn
since production isn't modeled yet), then require EXACT equality against the
recorded ground truth for:
    * all 9 product prices, every turn
    * both players' money trails, every turn
Any mismatch => the kernel port is wrong OR the replay used custom config.
Run:  python tools/econ_twin_validate.py
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from econ_twin import EconTwin, PRODUCTS  # noqa: E402

ROOT = os.path.join("tools", "out", "replays_v16")
OUT = open("tools/out/_econ_twin_val.txt", "w", encoding="utf-8")


def P(*a):
    print(*a)
    print(*a, file=OUT)
    OUT.flush()



def market_queue(entry):
    act = entry.get("action") or {}
    m = act.get("market") if isinstance(act, dict) else None
    return m if isinstance(m, list) else []


def validate_file(fn):
    with open(fn, encoding="utf-8") as fh:
        data = json.load(fh)
    steps = data.get("steps") or []
    ep = os.path.basename(fn).split("-")[1]
    if len(steps) < 2:
        return ep, 0, 0, 0, "TOO_SHORT"

    obs0 = steps[0][0].get("observation") or {}
    mkt0 = obs0.get("market") or {}
    farms0 = obs0.get("farms") or []

    override = mkt0.get("params") is not None
    twin = EconTwin()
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

    checked = price_bad = money_bad = 0
    first_err = None
    for i in range(len(steps) - 1):
        cur = steps[i]
        nxt = steps[i + 1][0].get("observation") or {}
        shops = ((cur[0].get("observation") or {}).get("town") or {}).get(
            "unlocked_shops") or []
        # validation mode: re-sync private pools from truth (production
        # unmodeled). SELL draws from shed + hand inventories on the server,
        # and requires ANY own unit on a shed-access tile.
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
            # observable-state sync (both counters are visible in real obs,
            # so production MPC hydrates them the same way)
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
                    first_err = f"step{i} {it} twin={twin.prices[it]} true={nprices.get(it)}"
        for p in range(2):
            truth = nfarms[p]["money"]
            if abs(twin.money[p] - truth) > 1e-6:
                money_bad += 1
                if first_err is None:
                    first_err = (f"step{i} p{p} twin={twin.money[p]:.0f} "
                                 f"true={truth:.0f}")
        checked += 1
    status = "PASS" if (price_bad == 0 and money_bad == 0) else (
        "PARAMS_OVERRIDE" if override else "FAIL")
    return ep, checked, price_bad, money_bad, (status if first_err is None
                                               else f"{status} | {first_err}")


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "episode-*-replay.json")))
    P(f"ECON TWIN VALIDATION — {len(files)} replays")
    P("=" * 72)
    tot_c = tot_pb = tot_mb = 0
    npass = 0
    for fn in files:
        ep, c, pb, mb, msg = validate_file(fn)
        tot_c += c
        tot_pb += pb
        tot_mb += mb
        npass += msg.startswith("PASS")
        P(f"{ep}: checked={c:>4} price_mismatch={pb:<4} "
          f"money_mismatch={mb:<4} {msg}")
    P("-" * 72)
    P(f"EPISODES PASS={npass}/{len(files)}  turns={tot_c}  "
      f"price_checks_failed={tot_pb}  money_checks_failed={tot_mb}")
    verdict = ("KERNEL VALIDATED BIT-EXACT"
               if npass == len(files) and tot_pb == tot_mb == 0
               else "KERNEL HAS DIVERGENCES — see lines above")
    P("VERDICT: " + verdict)


if __name__ == "__main__":
    main()
