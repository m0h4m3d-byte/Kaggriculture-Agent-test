"""
run_veto_shadow_validation.py - Phase 5B.7 per-veto shadow validation
(READ-ONLY research; closes the causal bridge evidence gap).

For the four harmful-veto seeds (6/12/15/17) this harness re-runs the PLAIN
agent and, at h0 of days 10..30, replays the EXACT production advisory flow
of src/main.py (registry already recorded inside agent_function; here we only
build state/projection again and call candidate_set + evaluate_action +
_derive_effects BY CALL) and serializes the full valuations.

ZERO behavior change: COORD_BUY/LAYER/SELL stay False (asserted); everything
recorded is read-only advisory output that production itself computes every
h0 anyway. Parity gate: final reward must equal the recorded plain reward
from Phase 5B.6 (wh_seed{S}_plain.json).

No future leakage: all predictions come from the h0 observation primitives
through the unmodified production functions.

Output: research/output/veto_shadow_seed{S}.json
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402

import src.main as main_mod  # noqa: E402
import src.coord.config as coord_cfg  # noqa: E402
import src.coord.evaluation as ev  # noqa: E402
from src.coord.state import build_economic_state, get_registry  # noqa: E402
from src.coord.projection import build_projection  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "output")
TURNS = 720
SEEDS = (6, 12, 15, 17)


def assert_gates_off():
    assert coord_cfg.COORD_LAYER is False, "COORD_LAYER must stay False"
    assert coord_cfg.COORD_SELL is False, "COORD_SELL must stay False"
    assert coord_cfg.COORD_BUY is False, "COORD_BUY must stay False"


def ser_val(v):
    cand = {"kind": v.candidate.kind, "item": v.candidate.item,
            "qty": getattr(v.candidate, "qty", None)}
    return {"candidate": cand, "legal": v.legal,
            "recommend": v.recommend, "reason": v.reason,
            "net_value": v.net_value, "risk_band": v.risk_band,
            "branch_buy": v.branch_buy, "branch_nothing": v.branch_nothing,
            "branch_diff": v.branch_diff,
            "direct_cost": v.direct_cost, "capital_cost": v.capital_cost,
            "labor_cost": v.labor_cost, "capacity_cost": v.capacity_cost,
            "downstream_effects": v.downstream_effects}


def ser_effects(e):
    return {"production": [list(p) for p in e.production],
            "labor_steps_total": e.labor_steps_total,
            "labor_steps_per_day": e.labor_steps_per_day,
            "shed_units": e.shed_units, "direct_cost": e.direct_cost}


def make_agent(store):
    """Wrap the production agent; after it returns, replay the advisory
    computation read-only and record it. No orders are ever altered."""

    def shadow_agent(obs):
        orders = main_mod.agent_function(obs)
        try:
            d, h = obs.get("day", 0), obs.get("hour", 0)
            if h == 0 and 10 <= d <= 31:
                reg = get_registry()
                # Production already ran record_action+record inside
                # agent_function; we deliberately do NOT record again.
                state = build_economic_state(obs, reg)
                proj = build_projection(state, reg)
                cands = ev.candidate_set(state, reg, proj)
                vals = []
                for c in cands:
                    v = ev.evaluate_action(state, reg, proj, c)
                    eff = ev._derive_effects(state, reg, c)
                    row = ser_val(v)
                    row["effects"] = ser_effects(eff)
                    vals.append(row)
                store.append({
                    "day": d,
                    "money": state.money.value,
                    "shed": {k: t.value for k, t in state.shed.items()},
                    "seeds": {k: t.value for k, t in state.seeds.items()},
                    "placed_herd": {k: t.value for k, t
                                    in state.placed_herd.items()},
                    "market_prices": {k: t.value for k, t
                                      in state.market_prices.items()},
                    "n_crop_tiles": len(state.crop_tiles),
                    "candidates": vals,
                })
        except Exception as e:  # never let instrumentation touch gameplay
            store.append({"day": obs.get("day", 0), "error": repr(e)})
        return orders

    return shadow_agent


def run_seed(seed):
    assert_gates_off()
    get_registry().reset()
    store = []
    env = make("kaggriculture",
               configuration={"episodeSteps": TURNS, "seed": seed},
               debug=False)
    env.run([make_agent(store), "starter"])
    final = env.steps[-1][0].reward
    return (final if final is not None else 0), store


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for s in SEEDS:
        with open(os.path.join(OUT_DIR, f"wh_seed{s}_plain.json")) as f:
            plain_reward = json.load(f)["reward"]
        reward, store = run_seed(s)
        errs = [r for r in store if "error" in r]
        parity = (reward == plain_reward) and not errs
        with open(os.path.join(
                OUT_DIR, f"veto_shadow_seed{s}.json"), "w") as f:
            json.dump({"reward": reward, "plain_reward": plain_reward,
                       "parity": parity, "errors": errs, "days": store},
                      f, indent=1)
        print(f"seed {s:>2} shadow reward {reward} plain {plain_reward} "
              f"parity {parity} eval_errors {len(errs)} "
              f"days {len([r for r in store if 'error' not in r])}",
              flush=True)
        if not parity:
            print(f"FATAL: parity broken on seed {s}", flush=True)
            sys.exit(1)
    print("ALL PARITY OK", flush=True)


if __name__ == "__main__":
    main()
