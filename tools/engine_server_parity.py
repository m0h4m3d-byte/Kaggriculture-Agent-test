"""ENGINE SERVER PARITY GATE (step-0) — prove patched local pricing == SERVER.

For every downloaded ladder replay, at each turn k we take the recorded market
inventory at step k-1 (the pre-commit snapshot the server quoted from) and
recompute the price for every product under two arms:
   * PATCHED — local engine module with server params/hinge (engine_server_patch)
   * OLD     — original installed engine params/shapes (linear/log etc.)
then compare against the ACTUAL recorded server price at step k.

Worlds whose obs carry an explicit `market.params` override are priced with
that dict directly (it is the server's own truth for that game).

A cell is a single (turn, product) price comparison. The gate reports:
   * per-episode mismatch counts for PATCHED vs OLD
   * per-product mismatch counts on the three hinge products
     (CARROT/TOMATO/EGG) and a non-hinge control (WHEAT, MILK)
   * a summary line with the PATCHED cell-accuracy rate.

Run:  python tools/engine_server_parity.py
"""
import glob
import json
import os
import sys

ROOT = os.path.join("tools", "out", "replays_v16")
PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
            "EGG", "MILK", "WOOL", "FERTILIZER"]
HINGE_PRODUCTS = ["CARROT", "TOMATO", "EGG"]


def _silent_import():
    """Import the engine module with OpenSpiel stderr noise suppressed."""
    devnull = os.open(os.devnull, os.O_WRONLY)
    saved = os.dup(2)
    os.dup2(devnull, 2)
    try:
        import kaggle_environments.envs.kaggriculture.kaggriculture as k
    finally:
        os.dup2(saved, 2)
        os.close(devnull)
    return k


def main():
    k = _silent_import()
    import engine_server_patch as esp

    files = sorted(glob.glob(os.path.join(ROOT, "episode-*-replay.json")))
    print(f"ENGINE SERVER PARITY — {len(files)} replays, {len(PRODUCTS)} "
          f"products, patched vs OLD pricing")
    print("=" * 84)

    # capture OLD arms BEFORE activating the patch
    orig_params = dict(k.MARKET_PARAMS)
    orig_price = k.market_price
    esp.activate()

    tot_patched = tot_old = tot_cells = 0
    per_prod = {it: {"patched": 0, "old": 0, "n": 0} for it in PRODUCTS}

    for fn in files:
        ep = os.path.basename(fn).split("-")[1]
        data = json.load(open(fn, encoding="utf-8"))
        steps = data.get("steps") or []
        if len(steps) < 2:
            continue
        obs0 = steps[0][0].get("observation") or {}
        mkt0 = obs0.get("market") or {}
        world_params = mkt0.get("params")

        p_bad = o_bad = 0
        for i in range(1, len(steps)):
            prev_mkt = (steps[i - 1][0].get("observation") or {}).get(
                "market") or {}
            inv = prev_mkt.get("inventory") or {}
            truth_mkt = (steps[i][0].get("observation") or {}).get(
                "market") or {}
            truth_prices = truth_mkt.get("prices") or {}
            for it in PRODUCTS:
                inv_n = inv.get(it, 0)
                t_price = truth_prices.get(it)
                if t_price is None:
                    continue
                tot_cells += 1
                per_prod[it]["n"] += 1
                # PATCHED arm (server curves; obs override wins when present)
                p_price = k.market_price(it, inv_n, world_params)
                if p_price != t_price:
                    p_bad += 1
                    per_prod[it]["patched"] += 1
                # OLD arm (installed engine params/shapes)
                o_price = orig_price(it, inv_n, orig_params)
                if o_price != t_price:
                    o_bad += 1
                    per_prod[it]["old"] += 1

        tot_patched += p_bad
        tot_old += o_bad
        tag = "override" if world_params else "default"
        print(f"{ep} [{tag:<8}] patched_bad={p_bad:>5}  old_bad={o_bad:>5}")

    esp.deactivate()
    print("=" * 84)
    print(f"{'product':<11}{'cells':>8}{'patched_bad':>13}{'old_bad':>10}")
    for it in PRODUCTS:
        s = per_prod[it]
        star = " *" if it in HINGE_PRODUCTS else ""
        print(f"{it:<11}{s['n']:>8}{s['patched']:>13}{s['old']:>10}{star}")
    print("-" * 84)
    pct = (1.0 - tot_patched / tot_cells) * 100 if tot_cells else 0
    pct_old = (1.0 - tot_old / tot_cells) * 100 if tot_cells else 0
    print(f"CELLS={tot_cells}  PATCHED_accuracy={pct:.2f}%  "
          f"OLD_accuracy={pct_old:.2f}%")
    print("(* = hinge product: CARROT/TOMATO/EGG — the server-only shape)")


if __name__ == "__main__":
    main()