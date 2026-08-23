"""
run_p7_counterfactuals.py - Phase 7 hypothesis counterfactual validation
(READ-ONLY research; Phase 5B stays frozen; no src/tests modifications).

Paired single-knob arms over the SAME deterministic sim used by 5B.6
(kaggle_environments.make("kaggriculture", seed=S), opponent "starter",
720 steps). Every arm differs from baseline by EXACTLY ONE pre-registered
knob applied in-memory for one game and RESTORED afterwards
(identity-verified). COORD_LAYER / COORD_SELL / COORD_BUY asserted False.

Arms:
  base      unmodified production path (paired anchor; must reproduce the
            stored 5B.6 rewards on seeds 6/12/15/17 -> parity check).
  h45conv   H4+H5 transition: from day 13 rewrite BUY_SEED STRAWBERRY ->
            BUY_SEED WHEAT (same order slot). Everything else untouched.
  h8feed    H8 knob: existing FEED_FULL_NEED toggle (economy.py) = buy up to
            full daily feed need under its built-in guards (shed budget 70,
            cash floor 600). Sell side untouched.
  h6export  H6 knob: strip policy SELL FERTILIZER orders; sell the ENTIRE
            shed fert stock as first order every turn. Fert buys untouched.
  h3oneshot H3 plant-side: drop BUY_SEED MELON for day > 0 (one-shot d0).
  h3exit    H3 harvest-side: existing MELON_EARLY_EXIT toggle (planner.py):
            ready melons harvest at prio 1 while price >= 200. Sell gate
            untouched (baseline sells melon on sight while price >= 30).

Telemetry: hourly [day,hour,money], hour-0 prices, submitted market orders
(upper bounds; env executes <=10 orders/turn), EOD {shed,crops,herd,unfed}.

Usage: python research/run_p7_counterfactuals.py --seeds 3 --arms base
Out:   research/output/p7_cf_results.json (incremental, resume-safe).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402

import src.main as main_mod  # noqa: E402
import src.economy as econ  # noqa: E402
import src.planner as planner_mod  # noqa: E402
import src.coord.config as coord_cfg  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "output")
RESULTS = os.path.join(OUT_DIR, "p7_cf_results.json")
TURNS = 720
ALL_ARMS = ("base", "h45conv", "h8feed", "h6export", "h3oneshot", "h3exit")
H45_DAY = 13


def assert_gates_off():
    assert coord_cfg.COORD_LAYER is False, "COORD_LAYER must stay False"
    assert coord_cfg.COORD_SELL is False, "COORD_SELL must stay False"
    assert coord_cfg.COORD_BUY is False, "COORD_BUY must stay False"


def _order_wrapper_patch(arm):
    """Single-knob patches that post-process build_orders output."""
    orig = econ.MarketEngine.build_orders

    if arm == "h45conv":
        def wrapped(self, day, hour, me, shed, seeds, prices, money, invs):
            orders = orig(self, day, hour, me, shed, seeds, prices, money, invs)
            if day >= H45_DAY:
                for i, o in enumerate(orders):
                    if o[0] == "BUY_SEED" and o[1] == "STRAWBERRY":
                        orders[i] = ["BUY_SEED", "WHEAT", o[2]]
            return orders
    elif arm == "h6export":
        def wrapped(self, day, hour, me, shed, seeds, prices, money, invs):
            orders = orig(self, day, hour, me, shed, seeds, prices, money, invs)
            fert = int(shed.get("FERTILIZER", 0))
            orders = [o for o in orders
                      if not (o[0] == "SELL" and o[1] == "FERTILIZER")]
            if fert > 0:
                orders.insert(0, ["SELL", "FERTILIZER", fert])
            return orders
    else:  # h3oneshot
        def wrapped(self, day, hour, me, shed, seeds, prices, money, invs):
            orders = orig(self, day, hour, me, shed, seeds, prices, money, invs)
            if day > 0:
                orders = [o for o in orders
                          if not (o[0] == "BUY_SEED" and o[1] == "MELON")]
            return orders

    def apply():
        econ.MarketEngine.build_orders = wrapped
        return [lambda: setattr(econ.MarketEngine, "build_orders", orig)]

    def check():
        assert econ.MarketEngine.build_orders is orig, f"{arm} leaked"

    return apply, check


def eod_snapshot(obs):
    me = obs.get("farms", [{}, {}])[0]
    priv = obs.get("private", {}) or {}
    crops = {}
    animals = 0
    unfed = 0
    for row in me.get("tiles", []) or []:
        for t in row or []:
            if not isinstance(t, dict):
                continue
            if t.get("kind") == "PLANT":
                c = t.get("crop")
                crops[c] = crops.get(c, 0) + 1
            elif "animal" in t:
                animals += 1
                if int(t.get("consecutive_unfed", 0) or 0) > 0:
                    unfed += 1
    return {
        "shed": dict(priv.get("shed", {}) or {}),
        "crops": crops,
        "animals": animals,
        "unfed": unfed,
        "hands": len(me.get("hands") or []),
    }


def run_game(seed, arm):
    """Run one game; returns (reward, telemetry). Restores every knob."""
    assert_gates_off()
    apply_fn, restore_check = build_patch(arm)
    undo = apply_fn()
    orders_log = []
    steps = []
    eod = {}
    prices0 = {}
    cur_build = econ.MarketEngine.build_orders

    def tapped(inner):
        def tap(self, *a, **k):
            out = inner(self, *a, **k)
            orders_log.append([list(o) for o in out])
            return out
        return tap

    def recording_agent(obs):
        act = main_mod.agent_function(obs)
        d, h = obs.get("day", 0), obs.get("hour", 0)
        me = obs.get("farms", [{}, {}])[0]
        steps.append([d, h, me.get("money", 0)])
        if h == 0:
            prices0[str(d)] = dict(
                obs.get("market", {}).get("prices", {}) or {})
        if h == 23:
            eod[str(d)] = eod_snapshot(obs)
        return act

    try:
        econ.MarketEngine.build_orders = tapped(cur_build)
        env = make("kaggriculture",
                   configuration={"episodeSteps": TURNS, "seed": seed},
                   debug=False)
        env.run([recording_agent, "starter"])
        final = env.steps[-1][0].reward
        reward = final if final is not None else 0
    finally:
        econ.MarketEngine.build_orders = cur_build
        for fn in reversed(undo):
            fn()
        restore_check()
        assert_gates_off()
    tel = {"steps": steps, "orders": orders_log,
           "eod": eod, "prices0": prices0}
    return reward, tel


def load_results():
    if os.path.exists(RESULTS):
        with open(RESULTS, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_results(res):
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(res, f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="3,6,12,15,17,21")
    ap.add_argument("--arms", default=",".join(ALL_ARMS))
    args = ap.parse_args()
    seeds = [int(s) for s in args.seeds.split(",")]
    arms = args.arms.split(",")
    os.makedirs(OUT_DIR, exist_ok=True)
    res = load_results()

    for seed in seeds:
        res.setdefault(str(seed), {})
        for arm in arms:
            if "reward" in res[str(seed)].get(arm, {}):
                print(f"seed {seed:>2} arm {arm:<9} SKIP (cached)", flush=True)
                continue
            reward, tel = run_game(seed, arm)
            res[str(seed)][arm] = {"reward": reward,
                                   "steps": tel["steps"],
                                   "orders": tel["orders"],
                                   "eod": tel["eod"],
                                   "prices0": tel["prices0"]}
            save_results(res)
            print(f"seed {seed:>2} arm {arm:<9} reward {reward}", flush=True)

    print("\n=== PAIRED DELTAS (arm - base) ===")
    for arm in ALL_ARMS:
        if arm == "base":
            continue
        deltas = []
        cells = []
        for s in seeds:
            g = res.get(str(s), {})
            if arm in g and "base" in g:
                d = g[arm]["reward"] - g["base"]["reward"]
                deltas.append(d)
                cells.append(f"{d:+8.0f}")
            else:
                cells.append("       -")
        mean = (sum(deltas) / len(deltas)) if deltas else float("nan")
        pos = sum(1 for d in deltas if d > 0)
        print(f"{arm:<10}" + "".join(cells) + f"  mean={mean:+.0f} pos={pos}/{len(deltas)}")

    stored = {6: 80705, 12: 76742, 15: 76664, 17: 58883}
    parity = []
    for s, r in stored.items():
        got = res.get(str(s), {}).get("base", {}).get("reward")
        if got is not None:
            parity.append((s, got == r))
    print(f"\nparity base==5B.6 stored: {parity}")


def build_patch(arm):
    """Return (apply_fn, restore_check) for one single-knob arm."""
    if arm == "base":
        return (lambda: [], lambda: None)

    if arm in ("h45conv", "h6export", "h3oneshot"):
        return _order_wrapper_patch(arm)

    if arm == "h8feed":
        def apply():
            old = econ.FEED_FULL_NEED
            econ.FEED_FULL_NEED = True
            return [lambda: setattr(econ, "FEED_FULL_NEED", old)]

        def check():
            assert econ.FEED_FULL_NEED is False, "h8feed leaked"

        return apply, check

    if arm == "h3exit":
        def apply():
            old = planner_mod.MELON_EARLY_EXIT
            planner_mod.MELON_EARLY_EXIT = True
            return [lambda: setattr(planner_mod, "MELON_EARLY_EXIT", old)]

        def check():
            assert planner_mod.MELON_EARLY_EXIT is False, "h3exit leaked"

        return apply, check

    raise ValueError(f"unknown arm {arm}")


if __name__ == "__main__":
    main()
