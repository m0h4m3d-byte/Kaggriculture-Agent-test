"""
run_m1_wheat_shadow.py - Phase 5D: M1 WHEAT decision-impact shadow validation
(READ-ONLY research; NO production change, NO priorities, NO COORD_BUY).

Question: does fixing ONLY the missing base yield unit (env kaggriculture.py
L210: PLANT gives one-time crops yield_units=1, ongoing 0) flip the 16 Phase-5C
WHEAT DO_NOTHING vetoes into profitable buys, and how much of the $5,475
ceiling is PROVABLY recoverable against realized environment outcomes?

Shadow construction (in-memory source patch; src/ never modified):
  exactly TWO literals patched, both hypothetical CROP-tile constructions
  ('yield_units': 0 -> env-faithful rule 0-if-ongoing-else-1):
    - _do_state_derived_planting_day   (evaluation.py L376) branch-sim planting
    - _derive_effects BUY_SEED         (evaluation.py L429) candidate projection
  The ANIMAL literal (L606) stays 0 (correct: animals start at 0).
  Prices/labor/risk-policy/planting-schedule/priorities: UNTOUCHED.
  _plant_schedule window arithmetic: UNTOUCHED (wheat window is genuinely
  empty; measured 278/278 tiles = exactly 1u confirms no bonus materialized).

Parity gate: re-runs the plain agent per seed; final reward must equal the
Phase-5B.6 recorded plain reward; instrumentation errors must be zero.

Realized-outcome basis (per case): measured invariant wheat == 1u/tile
(278/278 whole-season) x ACTUAL market price at harvest day (d+2, captured
h0 same run) - direct seed cost. Classified:
  CONFIRMED_ACTIONABLE : shadow says BUY + feasible + realized marginal > 0
  VALUATION_ONLY       : decision unchanged, or flip without provable profit
  STILL_AMBIGUOUS      : shadow verdict AMBIGUOUS
Outputs: research/output/m1_wheat_shadow_seed{S}.json (+_summary.json).
"""

import inspect
import json
import os
import sys
import types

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
UPPER_BOUND_5C = 5475.1

# The 16 Phase-5C WHEAT DN cases (land-feasible, maturity-feasible, net<0)
CASES = {(6, 13), (6, 14), (12, 15), (15, 14), (15, 25), (15, 26), (15, 27),
         (17, 13), (17, 14), (17, 16), (17, 17), (17, 18), (17, 19), (17, 20),
         (17, 21), (17, 22)}

A_OLD = """            crop_tiles.append({
                'crop': crop, 'planted_day': day,
                'yield_units': 0, 'fertilized_until_day': -1,
                'watered_today': False, 'unwatered_days': 0, 'fertilized': False
            })"""
A_NEW = """            crop_tiles.append({
                'crop': crop, 'planted_day': day,
                'yield_units': (0 if ENV_CROPS[crop]['ongoing'] else 1),
                'fertilized_until_day': -1,
                'watered_today': False, 'unwatered_days': 0, 'fertilized': False
            })"""
B_OLD = """                tile = {'crop': crop, 'planted_day': p_day,
                        'yield_units': 0, 'fertilized_until_day': -1}"""
B_NEW = """                tile = {'crop': crop, 'planted_day': p_day,
                        'yield_units': (0 if ENV_CROPS[crop]['ongoing']
                                        else 1),
                        'fertilized_until_day': -1}"""


def assert_gates_off():
    assert coord_cfg.COORD_LAYER is False, "COORD_LAYER must stay False"
    assert coord_cfg.COORD_SELL is False, "COORD_SELL must stay False"
    assert coord_cfg.COORD_BUY is False, "COORD_BUY must stay False"


def build_shadow_module():
    """Fresh evaluation module identical to production EXCEPT the two
    documented literals. Hard-fails unless the patch is exactly scoped.
    Reads the source file directly (inspect.getsource is unreliable once
    kaggle_environments has been imported)."""
    with open(ev.__file__, "r", encoding="utf-8") as f:
        src = f.read()
    assert src.count(A_OLD) == 1, "anchor A not unique"
    assert src.count(B_OLD) == 1, "anchor B not unique"
    patched = src.replace(A_OLD, A_NEW).replace(B_OLD, B_NEW)
    assert patched.count("'yield_units': 0") == 1, \
        "only the ANIMAL literal may remain"
    mod = types.ModuleType("m1_shadow_evaluation")
    mod.__file__ = ev.__file__ + "<m1-shadow-in-memory>"
    exec(compile(patched, "<m1-shadow>", "exec"), mod.__dict__)
    return mod


def sum_units(effects):
    return sum(u for _e, _c, u in effects.production)


def make_agent(store, shadow, prices_by_day):
    """Wrap the production agent; replay advisory read-only; on the 16 target
    (seed, day) h0 moments evaluate the WHEAT candidate under BOTH modules."""

    def shadow_agent(obs):
        orders = main_mod.agent_function(obs)
        try:
            d, h = obs.get("day", 0), obs.get("hour", 0)
            if h == 0 and 10 <= d <= 31:
                reg = get_registry()
                state = build_economic_state(obs, reg)
                proj = build_projection(state, reg)
                prices_by_day[d] = {k: t.value
                                    for k, t in state.market_prices.items()}
                cur = int(os.environ.get("M1_CURRENT_SEED", "-1"))
                if (cur, d) in CASES:
                    for c in ev.candidate_set(state, reg, proj):
                        if c.kind == "BUY_SEED" and c.item == "WHEAT":
                            v_o = ev.evaluate_action(state, reg, proj, c)
                            v_s = shadow.evaluate_action(state, reg, proj, c)
                            e_o = ev._derive_effects(state, reg, c)
                            e_s = shadow._derive_effects(state, reg, c)
                            store.append({
                                "seed": cur, "day": d, "qty": c.qty,
                                "rec_o": v_o.recommend,
                                "rec_s": v_s.recommend,
                                "net_o": v_o.net_value,
                                "net_s": v_s.net_value,
                                "band_o": v_o.risk_band,
                                "band_s": v_s.risk_band,
                                "bdiff_o": v_o.branch_diff,
                                "bdiff_s": v_s.branch_diff,
                                "direct_o": v_o.direct_cost,
                                "direct_s": v_s.direct_cost,
                                "capital_o": v_o.capital_cost,
                                "capital_s": v_s.capital_cost,
                                "labor_o": v_o.labor_cost,
                                "labor_s": v_s.labor_cost,
                                "cap_o": v_o.capacity_cost,
                                "cap_s": v_s.capacity_cost,
                                "down_o": v_o.downstream_effects,
                                "down_s": v_s.downstream_effects,
                                "units_o": sum_units(e_o),
                                "units_s": sum_units(e_s),
                                "events_o": [list(x) for x in e_o.production],
                                "events_s": [list(x) for x in e_s.production],
                                "steps_o": e_o.labor_steps_total,
                                "steps_s": e_s.labor_steps_total,
                                "legal_o": v_o.legal, "legal_s": v_s.legal,
                            })
                            break
        except Exception as e:  # never let instrumentation touch gameplay
            store.append({"day": obs.get("day", 0), "error": repr(e)})
        return orders

    return shadow_agent


def run_seed(seed, shadow):
    assert_gates_off()
    get_registry().reset()
    store, prices_by_day = [], {}
    os.environ["M1_CURRENT_SEED"] = str(seed)
    env = make("kaggriculture",
               configuration={"episodeSteps": TURNS, "seed": seed},
               debug=False)
    env.run([make_agent(store, shadow, prices_by_day), "starter"])
    os.environ.pop("M1_CURRENT_SEED", None)
    final = env.steps[-1][0].reward
    return (final if final is not None else 0), store, prices_by_day


def classify(row, prices_by_day):
    d = row["day"]
    hd = d + 2
    price_h = prices_by_day.get(hd, {}).get("WHEAT")
    row["harvest_day"] = hd
    row["price_harvest"] = price_h
    feasible = bool(row["legal_s"]) and row["steps_o"] > 0 and hd <= 29 \
        and price_h is not None
    row["feasible"] = feasible
    rm = (row["qty"] * 1.0 * price_h - row["direct_s"]) \
        if price_h is not None else None
    row["realized_marginal"] = round(rm, 1) if rm is not None else None
    if row["rec_s"] == "BUY":
        if feasible and rm is not None and rm > 0:
            row["class"] = "CONFIRMED_ACTIONABLE"
        else:
            row["class"] = "VALUATION_ONLY"
    elif row["rec_s"] == "AMBIGUOUS":
        row["class"] = "STILL_AMBIGUOUS"
    else:
        row["class"] = "UNCHANGED_DN"
    return row


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    shadow = build_shadow_module()
    print("shadow module built (2 crop-tile literals patched)", flush=True)
    all_rows = []
    for s in SEEDS:
        with open(os.path.join(OUT_DIR, f"wh_seed{s}_plain.json")) as f:
            plain_reward = json.load(f)["reward"]
        reward, store, prices_by_day = run_seed(s, shadow)
        errs = [r for r in store if "error" in r]
        parity = (reward == plain_reward) and not errs
        # provenance: original module must reproduce the 5C recorded rows
        with open(os.path.join(OUT_DIR, f"veto_shadow_seed{s}.json")) as f:
            ref = {(r["day"], c["candidate"]["qty"]): c["net_value"]
                   for r in json.load(f)["days"] if "error" not in r
                   for c in r["candidates"]
                   if c["candidate"]["kind"] == "BUY_SEED"
                   and c["candidate"]["item"] == "WHEAT"}
        rows = []
        for row in store:
            if "error" in row or (row["seed"], row["day"]) not in CASES:
                continue
            key = (row["seed"], row["day"])
            ref_net = ref.get((row["day"], row["qty"]))
            row["provenance_ok"] = (ref_net is not None
                                    and abs(ref_net - row["net_o"]) <= 1e-6)
            rows.append(classify(row, prices_by_day))
        missing = CASES - {(r["seed"], r["day"]) for r in rows}
        with open(os.path.join(OUT_DIR, f"m1_wheat_shadow_seed{s}.json"),
                  "w") as f:
            json.dump({"reward": reward, "plain_reward": plain_reward,
                       "parity": parity, "errors": errs,
                       "missing_cases": sorted(missing),
                       "prices_by_day": {str(k): v for k, v
                                         in prices_by_day.items()},
                       "cases": rows}, f, indent=1)
        print(f"seed {s:>2} reward {reward} plain {plain_reward} "
              f"parity {parity} errs {len(errs)} cases {len(rows)}/16 "
              f"missing {sorted(missing)} prov_ok "
              f"{all(r['provenance_ok'] for r in rows)}", flush=True)
        for r in rows:
            print(f"  s{s} d{r['day']}: {r['rec_o']}({r['net_o']:.1f}) -> "
                  f"{r['rec_s']}({r['net_s']:.1f}) units {r['units_o']}->"
                  f"{r['units_s']} band {r['band_o']:.1f}->{r['band_s']:.1f} "
                  f"P(h)={r['price_harvest']} rm={r['realized_marginal']} "
                  f"=> {r['class']}", flush=True)
        all_rows.extend(rows)
    n_buy = sum(1 for r in all_rows if r["class"] == "CONFIRMED_ACTIONABLE")
    n_flip_all = sum(1 for r in all_rows if r["rec_s"] == "BUY")
    n_unchanged = sum(1 for r in all_rows if r["class"] == "UNCHANGED_DN")
    n_amb = sum(1 for r in all_rows if r["class"] == "STILL_AMBIGUOUS")
    n_valonly = sum(1 for r in all_rows if r["class"] == "VALUATION_ONLY")
    tot_corr = round(sum(r["net_s"] for r in all_rows if r["rec_s"] == "BUY"), 1)
    tot_rm_flip = round(sum(r["realized_marginal"] for r in all_rows
                            if r["rec_s"] == "BUY"
                            and r["realized_marginal"] is not None), 1)
    tot_rm_conf = round(sum(r["realized_marginal"] for r in all_rows
                            if r["class"] == "CONFIRMED_ACTIONABLE"), 1)
    summary = {
        "upper_bound_5c": UPPER_BOUND_5C,
        "n_cases": len(all_rows),
        "n_dn_to_buy_total": n_flip_all,
        "n_confirmed_actionable": n_buy,
        "n_valuation_only": n_valonly,
        "n_still_ambiguous": n_amb,
        "n_unchanged_dn": n_unchanged,
        "total_corrected_evaluator_value_flips": tot_corr,
        "total_realized_marginal_all_flips": tot_rm_flip,
        "total_realized_provable": tot_rm_conf,
        "cases": all_rows,
    }
    with open(os.path.join(OUT_DIR, "m1_wheat_shadow_summary.json"),
              "w") as f:
        json.dump(summary, f, indent=1)
    print(f"TOTALS: cases={len(all_rows)} DN->BUY={n_flip_all} "
          f"(confirmed={n_buy}, val_only={n_valonly}) ambiguous={n_amb} "
          f"unchanged_DN={n_unchanged} | corr_eval_val={tot_corr} "
          f"| realized_all_flips={tot_rm_flip} "
          f"| REALIZED_PROVABLE={tot_rm_conf} "
          f"(5C ceiling {UPPER_BOUND_5C})", flush=True)


if __name__ == "__main__":
    main()
