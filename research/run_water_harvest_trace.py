"""
run_water_harvest_trace.py - Phase 5B.6 forensic probe (READ-ONLY research).

Closes the remaining WATER/HARVEST/unit_task observability gap identified in
BUY_SIDE_PHASE5B5_FINAL_RESIDUAL_GATE.md: per-hour tiles[y][x] ground truth
(watered_today / consecutive_unwatered / pending_care / unit_task ownership /
WATER-vs-HARVEST execution ordering) for the harmful-veto seeds 6,12,15,17.

PROOF-ONLY mandate:
  * No production file is modified. Production functions are REUSED BY CALL
    (_plant_schedule, ENV_CROPS) exactly like every previous research harness.
  * COORD_LAYER / COORD_SELL / COORD_BUY stay False (asserted at runtime);
    the evaluator machinery is never activated in the decision path.
  * Arms:
      plain      unmodified agent_function, no recording (inertness parity).
      trace      instrumented baseline: records per-step snapshots AFTER the
                 production call - zero behavior change.
      waterbias  ISOLATED control: class-level priority bias WATER prio -1
                 during this process only, restored afterwards. Generic
                 single-knob ordering rule: NO seed/crop/day/threshold logic
                 (anti-Class-6). Proves/disproves the causal chain
                 "WATER tie starvation -> missed watering day -> yield deficit
                 -> revenue loss" by removing the starvation generically.

Model assumption under test (src/coord/state.py:_plant_schedule docstring):
  "the planner waters every non-ready plant daily, so the bonus is locked"
  and _simulate_branch charges NO WATER labor at all. The counterfactual
  trajectory therefore assumes zero watering delays. This probe measures the
  actual delays from the real path and their marginal value (deficit units x
  price at harvest day) WITHOUT assuming them beforehand.

No future leakage: predictions are computed ONLY from the observation at
h0 of planted_day+1 (tile primitives available at that time).

Usage:
  python research/run_water_harvest_trace.py --seeds 6,12,15,17
Output:
  research/output/wh_seed{S}_{arm}.json   per-game summaries (+ traces)
  research/output/wh_causal_summary.json  cross-arm causal accounting
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402

import src.main as main_mod  # noqa: E402
import src.planner as planner_mod  # noqa: E402
import src.coord.config as coord_cfg  # noqa: E402
from src.coord.state import _plant_schedule  # noqa: E402  (reuse-by-call)
from src.coord.config import ENV_CROPS  # noqa: E402

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
TURNS = 720


def assert_gates_off():
    assert coord_cfg.COORD_LAYER is False, "COORD_LAYER must stay False"
    assert coord_cfg.COORD_SELL is False, "COORD_SELL must stay False"
    assert coord_cfg.COORD_BUY is False, "COORD_BUY must stay False"


def install_water_bias():
    """Generic ordering control: every WATER job gets priority -1 so it wins
    priority-2 ties against HARVEST/PLANT (still below CARE=1, FEED=0).
    Single mechanical knob - no seed/crop/day/threshold anywhere."""
    orig = planner_mod.FarmPlanner.collect_jobs

    def biased(self, day, tiles, shed, seeds, invs, animals_ordered, prices=None):
        jobs = orig(self, day, tiles, shed, seeds, invs, animals_ordered, prices)
        return [j[:2] + (j[2] - 1,) + tuple(j[3:]) if j[1] == "WATER" else j
                for j in jobs]

    planner_mod.FarmPlanner.collect_jobs = biased
    return orig


def snapshot(obs, act):
    me = obs.get("farms", [{}, {}])[0]
    priv = obs.get("private", {}) or {}
    plants, animals = [], []
    for y, row in enumerate(me.get("tiles", []) or []):
        for x, t in enumerate(row or []):
            if isinstance(t, dict) and t.get("kind") == "PLANT":
                plants.append({
                    "x": x, "y": y,
                    "crop": t.get("crop"),
                    "pd": t.get("planted_day", 0),
                    "yu": t.get("yield_units", 0),
                    "wt": bool(t.get("watered_today")),
                    "cu": t.get("consecutive_unwatered", 0),
                    "fert": t.get("fertilized_until_day", -1),
                })
            elif isinstance(t, dict) and t.get("kind") in ("COOP", "PASTURE"):
                animals.append({
                    "x": x, "y": y, "a": t.get("animal"),
                    "yu": t.get("yield_units", 0),
                    "fed": bool(t.get("fed_today")),
                    "care": bool(t.get("cared_today")),
                    "pend": t.get("pending_care_bonus", 0),
                    "cunf": t.get("consecutive_unfed", 0),
                })
    ag = main_mod.agent
    return {
        "day": obs.get("day", 0), "hour": obs.get("hour", 0),
        "money": me.get("money", 0),
        "prices": obs.get("market", {}).get("prices", {}) or {},
        "shed_wheat": (priv.get("shed", {}) or {}).get("WHEAT", 0),
        "plants": plants, "animals": animals,
        "unit_task": {str(k): v for k, v in
                      dict(getattr(ag.planner, "unit_task", {})).items()},
        "actions": {"farmer": act.get("farmer", []),
                    "hands": act.get("hands", [])},
        "pos": {"farmer": list(me.get("farmer") or []),
                "hands": [list(h) for h in (me.get("hands") or [])]},
    }


def run_game(seed, arm):
    """Run one game; returns (reward, traces-or-None)."""
    assert_gates_off()
    orig_collect = None
    rec = []
    if arm == "waterbias":
        orig_collect = install_water_bias()

    if arm == "trace":
        def traced_agent(obs):
            a = main_mod.agent_function(obs)
            rec.append(snapshot(obs, a))
            return a
        entry = traced_agent
    else:
        entry = main_mod.agent_function

    try:
        env = make("kaggriculture",
                   configuration={"episodeSteps": TURNS, "seed": seed},
                   debug=False)
        env.run([entry, "starter"])
        final = env.steps[-1][0].reward
        return (final if final is not None else 0), rec
    finally:
        if orig_collect is not None:
            planner_mod.FarmPlanner.collect_jobs = orig_collect


def analyze(rec):
    """Ground-truth per-tile lifecycle analysis from hourly traces.

    ENV mechanics verified from kaggriculture.py source:
      * planting starts consecutive_unwatered=1 -> an unwatered age-1 day
        kills the plant (cu>=2 -> WEED at rollover): TOTAL loss (seed+time).
      * WATER on window ages [ceil((myd+1)/2)..myd] adds +1 (+2 fert) to
        yield_units immediately (cap max_yield); only useful while standing.
      * non-ongoing crops never grow on their own - growth comes ONLY from
        watered window days before the (possibly delayed) harvest."""
    fy = {c: ENV_CROPS[c]["first_yield_day"] for c in ENV_CROPS}
    myd = {c: ENV_CROPS[c]["max_yield_day"] for c in ENV_CROPS}
    ws = {c: (myd[c] + 1) // 2 for c in ENV_CROPS}
    mx = {c: ENV_CROPS[c]["max_yield"] for c in ENV_CROPS}
    seed_cost = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50,
                 "STRAWBERRY": 100, "MELON": 80}
    life, order = {}, []
    for snap in rec:
        d = snap["day"]
        for p in snap["plants"]:
            key = (p["x"], p["y"], p["pd"], p["crop"])
            if key not in life:
                life[key] = {}
                order.append(key)
            life[key][d] = p  # later hours overwrite -> EOD state
    last_day_seen = {key: max(life[key].keys()) for key in order}
    final_day = rec[-1]["day"]
    tiles_out, deaths = [], []
    for key in order:
        days = life[key]
        crop = key[3]
        planted = key[2]
        eod_last = days[last_day_seen[key]]
        died_weed = eod_last["cu"] >= 2 and last_day_seen[key] < final_day
        harv_day, units_actual = None, 0
        if not died_weed:
            for i in range(1, len(rec)):
                prev, cur = rec[i - 1], rec[i]
                prev_map = {(p["x"], p["y"], p["pd"], p["crop"]): p
                            for p in prev["plants"]}
                cur_keys = {(p["x"], p["y"], p["pd"], p["crop"])
                            for p in cur["plants"]}
                if key in prev_map and key not in cur_keys:
                    harv_day = prev["day"]
                    units_actual = prev_map[key]["yu"]
                    break
        missed = sorted(d for d, p in days.items()
                        if (d - planted) < fy[crop] and not p["wt"])
        end_day = harv_day if harv_day is not None else (
            last_day_seen[key] + 1 if died_weed else None)
        usable_window = []
        if end_day is not None:
            for d in range(planted, end_day):
                a = d - planted
                if ws[crop] <= a <= myd[crop]:
                    usable_window.append(d)
        unwatered_window = [d for d in usable_window
                            if not days.get(d, {}).get("wt", False)]
        ctx = {}
        if missed:
            md = missed[0]
            acts = [s for s in rec if s["day"] == md]
            ops = {}
            for s in acts:
                for a in [s["actions"]["farmer"]] + list(s["actions"]["hands"]):
                    op = a[0] if isinstance(a, list) and a else "PASS"
                    ops[op] = ops.get(op, 0) + 1
            ctx = {"divergence_day": md,
                   "displacement_ops_that_day": ops,
                   "unit_task_eod": next((s["unit_task"] for s in reversed(acts)
                                          if s["unit_task"]), {})}
        ref_day = harv_day if harv_day is not None else last_day_seen[key]
        price_at_ref = None
        for s in rec:
            if s["day"] == ref_day:
                price_at_ref = s["prices"].get(crop)
                break
        bonus_deficit = min(len(unwatered_window),
                            max(0, mx[crop] - units_actual)) if harv_day else 0
        entry = {
            "tile": f"{key[0]},{key[1]}:{crop}@d{planted}",
            "fate": "weed_death" if died_weed else (
                "harvested" if harv_day is not None else "alive_eog"),
            "harvest_age": (harv_day - planted) if harv_day else None,
            "harvested_units": units_actual,
            "missed_water_days_preready": missed,
            "unwatered_window_days": unwatered_window,
            "bonus_deficit_units": bonus_deficit,
            "price_at_ref": price_at_ref,
            "value_loss_bonus": bonus_deficit * (price_at_ref or 0),
            **ctx,
        }
        tiles_out.append(entry)
        if died_weed:
            deaths.append({**entry,
                           "seed_cost_lost": seed_cost.get(crop, 0)})
    pend_final = rec[-1]["animals"]
    seed_lost = sum(d["seed_cost_lost"] for d in deaths)
    val_bonus = sum(t["value_loss_bonus"] for t in tiles_out)
    return {
        "tiles": tiles_out,
        "deaths": deaths,
        "totals": {
            "tiles_total": len(tiles_out),
            "weed_deaths": len(deaths),
            "seed_value_lost_deaths": seed_lost,
            "bonus_deficit_tiles": sum(1 for t in tiles_out
                                       if t["bonus_deficit_units"] > 0),
            "bonus_deficit_units": sum(t["bonus_deficit_units"]
                                       for t in tiles_out),
            "value_loss_bonus": val_bonus,
            "value_loss_water_total": val_bonus + seed_lost,
            "missed_water_days_total": sum(
                len(t["missed_water_days_preready"]) for t in tiles_out),
            "pending_care_eod": sum(a["pend"] for a in pend_final),
            "unfed_eod": sum(1 for a in pend_final if not a["fed"]),
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="6,12,15,17")
    args = ap.parse_args()
    seeds = [int(s) for s in args.seeds.split(",")]
    os.makedirs(OUT_DIR, exist_ok=True)

    summary = {"arms": ["plain", "trace", "waterbias"], "games": {}}
    for seed in seeds:
        summary["games"][seed] = {}
        for arm in ("plain", "trace", "waterbias"):
            reward, rec = run_game(seed, arm)
            entry = {"reward": reward}
            if arm == "trace":
                ana = analyze(rec)
                entry["analysis"] = ana["totals"]
                with open(os.path.join(
                        OUT_DIR, f"wh_seed{seed}_trace_traces.json"), "w") as f:
                    json.dump(rec, f)
                with open(os.path.join(
                        OUT_DIR, f"wh_seed{seed}_trace.json"), "w") as f:
                    json.dump({"reward": reward, "tiles": ana["tiles"],
                               "totals": ana["totals"]}, f, indent=1)
            else:
                with open(os.path.join(
                        OUT_DIR, f"wh_seed{seed}_{arm}.json"), "w") as f:
                    json.dump(entry, f)
            summary["games"][seed][arm] = entry
            print(f"seed {seed:>2} arm {arm:<9} reward {reward}", flush=True)

    rows = []
    for seed in seeds:
        g = summary["games"][seed]
        tr = g["trace"]
        rows.append({
            "seed": seed,
            "parity_plain_eq_trace": g["plain"]["reward"] == tr["reward"],
            "reward_trace": tr["reward"],
            "reward_waterbias": g["waterbias"]["reward"],
            "reward_delta_control": g["waterbias"]["reward"] - tr["reward"],
            "value_loss_water_total":
                tr["analysis"]["value_loss_water_total"],
            "weed_deaths": tr["analysis"]["weed_deaths"],
            "seed_value_lost_deaths":
                tr["analysis"]["seed_value_lost_deaths"],
            "bonus_deficit_tiles": tr["analysis"]["bonus_deficit_tiles"],
            "bonus_deficit_units": tr["analysis"]["bonus_deficit_units"],
            "value_loss_bonus": tr["analysis"]["value_loss_bonus"],
            "missed_water_days": tr["analysis"]["missed_water_days_total"],
        })
    with open(os.path.join(OUT_DIR, "wh_causal_summary.json"), "w") as f:
        json.dump(rows, f, indent=1)
    print("\n=== CAUSAL ACCOUNTING ===")
    for r in rows:
        print(json.dumps(r))


if __name__ == "__main__":
    main()

