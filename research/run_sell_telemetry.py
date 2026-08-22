"""
run_sell_telemetry.py - Phase 5B Gap-2: executed-SELL telemetry parity re-run
(READ-ONLY instrumentation; zero behavior change; no src/tests modifications;
no Phase 7 work; no correction inference).

For seeds {6,12,15,17}: runs the production agent PLAIN, then INSTRUMENTED,
and requires exact parity (reward, hourly money curve, EOD snapshots, plus
equality with the stored 5B.6 rewards). Instrumentation wraps, in-memory:

  - src.economy.MarketEngine.build_orders : pure tap -> SUBMITTED market
    orders of our seat (player 0) per turn (exact, includes SELL qty).
  - env _process_market                   : entry/exit snapshot -> per-turn
    P0 money deltas + shed start; captures P0 private-object identity;
    counts calls for alignment with agent calls.
  - env _commit_unit                      : pure tap -> per-UNIT SELL outcome
    for our seat: executed (ok) vs rejected (no stock), EXACT quoted price
    per unit (pre-commit inventory price), plus BUY_* spend for the
    money-reconciliation check. Order-cap rejections are derived offline:
    submitted orders at index >= maxMarketOrdersPerTurn (10) are silently
    dropped by queues[:max_orders] and never reach _commit_unit.
  - env _drop_inventories_to_shed         : pure tap -> end-of-day shed
    inflow from hand inventories and overflow beyond shedCapacity (100).

Every wrapper calls the original and returns its result unmodified.
All wrappers restored in finally; identity asserts; COORD_* gates asserted
False before and after every game.

Out: research/output/sell_telemetry_results.json   (incremental, resume-safe)
Log: research/output/sell_tel_run.log
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402
import kaggle_environments.envs.kaggriculture.kaggriculture as ENV  # noqa: E402

import src.main as main_mod  # noqa: E402
import src.economy as econ  # noqa: E402
import src.coord.config as coord_cfg  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "output")
RESULTS = os.path.join(OUT_DIR, "sell_telemetry_results.json")
TURNS = 720
STORED = {6: 80705, 12: 76742, 15: 76664, 17: 58883}


def assert_gates_off():
    assert coord_cfg.COORD_LAYER is False, "COORD_LAYER must stay False"
    assert coord_cfg.COORD_SELL is False, "COORD_SELL must stay False"
    assert coord_cfg.COORD_BUY is False, "COORD_BUY must stay False"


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
        "shed": {k: v for k, v in (priv.get("shed", {}) or {}).items()},
        "crops": crops,
        "animals": animals,
        "unfed": unfed,
        "hands": len(me.get("hands") or []),
    }


class Ctx:
    """Per-game instrumentation context (pure observational state)."""

    def __init__(self):
        self.p0_private = None          # live dict identity of our seat
        self.process_calls = 0          # 1-based turn counter
        self.turn_sell_rev = 0.0        # per-turn accumulators (reconciliation)
        self.turn_buy_spend = 0.0


def run_game(seed, instrumented):
    """Run one game; returns (reward, data). All wrappers restored."""
    assert_gates_off()
    orig_process = ENV._process_market
    orig_commit = ENV._commit_unit
    orig_drop = ENV._drop_inventories_to_shed
    cur_build = econ.MarketEngine.build_orders

    ctx = Ctx()
    data = {
        "instrumented": bool(instrumented),
        "steps": [],        # [day, hour, money] every hour, our seat
        "prices0": {},      # day -> {item: price} at hour 0
        "eod": {},          # day -> snapshot at hour 23
        "submitted": [],    # per our-agent call: [[op,item,qty], ...]
        "agent_days": [],   # per our-agent call: [day, hour]
        "turn_meta": [],    # per market call: [day, hour]
        "turn_deltas": [],  # per market call: reconciliation record
        "sell_units": {},   # turn(str) -> item -> {ok, rej, rev}
        "overflow": [],     # per drop call (P0): shed/hands/discarded
        "process_calls": 0,
    }

    def recording_agent(obs):
        act = main_mod.agent_function(obs)
        d, h = obs.get("day", 0), obs.get("hour", 0)
        me = obs.get("farms", [{}, {}])[0]
        data["steps"].append([d, h, me.get("money", 0)])
        data["agent_days"].append([d, h])
        if h == 0:
            data["prices0"][str(d)] = dict(
                obs.get("market", {}).get("prices", {}) or {})
        if h == 23:
            data["eod"][str(d)] = eod_snapshot(obs)
        return act

    undo = []
    try:
        if instrumented:
            undo.extend(build_wrappers(ctx, data, cur_build,
                                       orig_process, orig_commit, orig_drop))

        env = make("kaggriculture",
                   configuration={"episodeSteps": TURNS, "seed": seed},
                   debug=False)
        env.run([recording_agent, "starter"])
        final = env.steps[-1][0].reward
        reward = final if final is not None else 0
        data["process_calls"] = ctx.process_calls
    finally:
        for fn in reversed(undo):
            fn()
        assert econ.MarketEngine.build_orders is cur_build, "build_orders leak"
        assert ENV._process_market is orig_process, "_process_market leak"
        assert ENV._commit_unit is orig_commit, "_commit_unit leak"
        assert ENV._drop_inventories_to_shed is orig_drop, "_drop leak"
        assert_gates_off()

    return reward, data


def build_wrappers(ctx, data, cur_build, orig_process, orig_commit, orig_drop):
    """Install pure pass-through wrappers; return undo list."""

    def tap_build(inner):
        def tap(self, *a, **k):
            out = inner(self, *a, **k)
            data["submitted"].append([list(o) for o in out])
            return out
        return tap

    def w_process(state, env):
        ctx.process_calls += 1
        ctx.turn_sell_rev = 0.0
        ctx.turn_buy_spend = 0.0
        priv0 = state[0].observation.private
        ctx.p0_private = priv0     # refresh to this step's live object
        farm0 = state[0].observation.farms[0]
        pre_money = farm0["money"]
        shed_start = sum(priv0["shed"].values())
        out = orig_process(state, env)
        d_money = farm0["money"] - pre_money
        idx = ctx.process_calls - 1
        dh = (data["agent_days"][idx]
              if idx < len(data["agent_days"]) else [None, None])
        sub = data["submitted"][idx] if idx < len(data["submitted"]) else []
        flags = sorted({o[0] for o in sub
                        if o and o[0] in ("HIRE", "BUY_LAND")})
        data["turn_meta"].append(list(dh))
        data["turn_deltas"].append({
            "t": ctx.process_calls,
            "day": dh[0], "hour": dh[1],
            "d_money": round(float(d_money), 6),
            "sell_rev": round(ctx.turn_sell_rev, 6),
            "buy_spend": round(ctx.turn_buy_spend, 6),
            "atomic": flags,
            "n_submitted": len(sub),
            "shed_start": shed_start,
        })
        return out

    def w_commit(op, item, price, farm, private, market, shed_capacity=100):
        ok = orig_commit(op, item, price, farm, private, market, shed_capacity)
        mine = private is ctx.p0_private
        if op == "SELL":
            if not mine:
                return ok  # opponent's unit; ignore
            t = str(ctx.process_calls)
            e = data["sell_units"].setdefault(t, {}).setdefault(
                item, {"ok": 0, "rej": 0, "rev": 0.0})
            if ok:
                e["ok"] += 1
                e["rev"] = round(e["rev"] + float(price), 6)
                ctx.turn_sell_rev += float(price)
            else:
                e["rej"] += 1
        elif op in ("BUY_PRODUCT", "BUY_SEED", "BUY_ANIMAL"):
            if mine and ok:
                ctx.turn_buy_spend += float(price)
        return ok

    def w_drop(private, shed_cap):
        pre_shed = sum(private.get("shed", {}).values())
        hands = sum(sum(inv.values())
                    for inv in private.get("inventories", []) or [])
        out = orig_drop(private, shed_cap)
        if private is ctx.p0_private:
            post_shed = sum(private.get("shed", {}).values())
            data["overflow"].append({
                "t": ctx.process_calls,
                "shed_pre": pre_shed, "hands": hands,
                "shed_post": post_shed,
                "discarded": max(0, pre_shed + hands - post_shed),
            })
        return out

    econ.MarketEngine.build_orders = tap_build(cur_build)
    ENV._process_market = w_process
    ENV._commit_unit = w_commit
    ENV._drop_inventories_to_shed = w_drop
    return [
        lambda: setattr(econ.MarketEngine, "build_orders", cur_build),
        lambda: setattr(ENV, "_process_market", orig_process),
        lambda: setattr(ENV, "_commit_unit", orig_commit),
        lambda: setattr(ENV, "_drop_inventories_to_shed", orig_drop),
    ]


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
    ap.add_argument("--seeds", default="6,12,15,17")
    args = ap.parse_args()
    seeds = [int(s) for s in args.seeds.split(",")]
    os.makedirs(OUT_DIR, exist_ok=True)
    res = load_results()

    for seed in seeds:
        if res.get(str(seed), {}).get("parity", {}).get("complete"):
            print(f"seed {seed:>2} SKIP (cached)", flush=True)
            continue
        print(f"seed {seed:>2} PLAIN run...", flush=True)
        rp, dp = run_game(seed, instrumented=False)
        print(f"seed {seed:>2} plain reward {rp}", flush=True)
        print(f"seed {seed:>2} INSTRUMENTED run...", flush=True)
        ri, di = run_game(seed, instrumented=True)
        print(f"seed {seed:>2} instrumented reward {ri}", flush=True)

        parity = {
            "reward_eq": rp == ri,
            "stored_eq": bool(rp == STORED.get(seed)
                              and ri == STORED.get(seed)),
            "steps_eq": bool(dp["steps"] == di["steps"]),
            "eod_eq": bool(dp["eod"] == di["eod"]),
        }
        parity["complete"] = all(parity.values())
        res[str(seed)] = {"plain": {"reward": rp, "data": dp},
                          "inst": {"reward": ri, "data": di},
                          "parity": parity}
        save_results(res)
        print(f"seed {seed:>2} parity {parity}", flush=True)

    print("\nsell-telemetry runs finished ->", RESULTS, flush=True)


if __name__ == "__main__":
    main()
