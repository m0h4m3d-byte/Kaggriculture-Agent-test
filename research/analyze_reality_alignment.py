"""
analyze_reality_alignment.py - Phase 5C: Evaluator Reality Alignment
(READ-ONLY offline forensics; no production change, no game re-run).

Inputs (all existing artifacts):
  research/output/veto_shadow_seed{S}.json      h0 advisory replays d10-31
  research/output/wh_seed{S}_trace.json         per-tile realized lifecycles
  research/output/wh_seed{S}_trace_traces.json  hourly ground truth

Environment truth anchors (kaggriculture.py, site-packages):
  L210 PLANT:  yield_units = 0 if ongoing else 1   <- base unit
  L418 WATER:  one-time +1 (+2 fert) on window ages [ws..myd], immediate
  L433 HARVEST:yields ALL accumulated yu (drains), needs age>=fy
  L776 ongoing:+1/event, +2 iff watered AND fertilized; standing cap 4
  L788 after production_count==max_yield -> lifespan ends next_day+1
  L809 animal: +1 + banked care per event while fed; escape at 2 unfed

Model side (src/coord):
  evaluation.py:428 candidate tile yield_units=0  <- base unit omitted
  state.py:484  bonus loop range(max(day,p+ws), p+fy) -> empty when ws>=fy
  state.py:494  ongoing events k in range(max_yield) flat 1u (+2 fert k==0)

Outputs: research/output/reality_alignment_report.json + console ranking.
"""

import json
import os
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
SEEDS = (6, 12, 15, 17)

# ENV constants (verified from kaggriculture.py L12-16)
CROPS = {"WHEAT": dict(fy=2, myd=4, mx=6, ongoing=False, seed=10),
         "CARROT": dict(fy=2, myd=3, mx=4, ongoing=False, seed=20),
         "TOMATO": dict(fy=8, myd=8, mx=4, ongoing=True, seed=50),
         "STRAWBERRY": dict(fy=10, myd=10, mx=4, ongoing=True, seed=100),
         "MELON": dict(fy=10, myd=12, mx=6, ongoing=False, seed=80)}
ANIMALS = {"SHEEP": dict(fy=6, itv=3, product="WOOL"),
           "COW": dict(fy=8, itv=2, product="MILK"),
           "GOOSE": dict(fy=4, itv=1, product="EGG")}


def load_all():
    data = {}
    for s in SEEDS:
        with open(os.path.join(OUT, f"wh_seed{s}_trace_traces.json")) as f:
            rec = json.load(f)
        with open(os.path.join(OUT, f"wh_seed{s}_trace.json")) as f:
            summ = json.load(f)
        with open(os.path.join(OUT, f"veto_shadow_seed{s}.json")) as f:
            shad = json.load(f)
        data[s] = (rec, summ, shad)
    return data


def parse_tile(label):
    pos, rest = label.split(":")
    crop, pd = rest.split("@d")
    return pos, crop, int(pd)


def env_truth_tables(data):
    """Measured per-crop reality from all four summaries."""
    agg = defaultdict(lambda: {"n": 0, "fates": Counter(),
                               "units": Counter(), "unit_sum": 0,
                               "harv_n": 0, "price_sum": 0.0, "price_n": 0,
                               "deficit_units": 0})
    for s, (rec, summ, shad) in data.items():
        for t in summ["tiles"]:
            _pos, crop, _pd = parse_tile(t["tile"])
            a = agg[crop]
            a["n"] += 1
            a["fates"][t["fate"]] += 1
            if t["fate"] == "harvested":
                u = t.get("harvested_units", 0)
                a["units"][u] += 1
                a["unit_sum"] += u
                a["harv_n"] += 1
                p = t.get("price_at_ref") or 0
                if p:
                    a["price_sum"] += p
                    a["price_n"] += 1
            a["deficit_units"] += t.get("bonus_deficit_units", 0)
    out = {}
    for crop, a in agg.items():
        mean_u = a["unit_sum"] / a["harv_n"] if a["harv_n"] else None
        mean_p = a["price_sum"] / a["price_n"] if a["price_n"] else None
        out[crop] = {"tiles": a["n"], "fates": dict(a["fates"]),
                     "units_hist_harvested": {str(k): v for k, v
                                              in sorted(a["units"].items())},
                     "mean_units_harvested": (round(mean_u, 2)
                                              if mean_u is not None else None),
                     "mean_price_at_ref": (round(mean_p, 1)
                                           if mean_p is not None else None),
                     "value_per_tile": (round(mean_u * mean_p, 1)
                                        if mean_u and mean_p else None),
                     "bonus_deficit_units": a["deficit_units"]}
    return out


def iter_candidates(shad):
    for row in shad["days"]:
        if "error" in row:
            continue
        for c in row["candidates"]:
            yield row, c


def model_candidate_table(data):
    """Aggregate every advisory row by candidate type."""
    agg = defaultdict(lambda: {"n": 0, "recs": Counter(), "nets": [],
                               "pu": [], "days_by_seed": defaultdict(list)})
    for s, (rec, summ, shad) in data.items():
        for row, c in iter_candidates(shad):
            k = (c["candidate"]["kind"], c["candidate"]["item"])
            a = agg[k]
            a["n"] += 1
            a["recs"][c["recommend"]] += 1
            a["nets"].append(c["net_value"])
            pu = sum(u for _e, _cr, u in c.get("effects", {})
                     .get("production", []))
            a["pu"].append(pu)
            if pu > 0 or c["recommend"] != "BUY":
                a["days_by_seed"][s].append(row["day"])
    out = {}
    for k, a in agg.items():
        nets = a["nets"]
        out["%s|%s" % k] = {
            "n": a["n"], "recs": dict(a["recs"]),
            "net_min": round(min(nets), 1), "net_max": round(max(nets), 1),
            "pred_units_min": min(a["pu"]), "pred_units_max": max(a["pu"]),
            "days_by_seed": {str(s): v for s, v in a["days_by_seed"].items()},
        }
    return out


def wheat_flip_analysis(data):
    """Decision-flip bound: DN rows whose measured truth is positive.

    Truth (measured, 45/45 tiles): wheat yields exactly 1u/tile, harvested
    at age fy=2, so harvest day = eval_day+2. Conservative realized marginal
    = qty*1u*price(harvest_day) - direct_cost - model_labor_charge.
    Flip where truth > 0 > net_pred. Bound = sum(truth - net_pred)."""
    flips, bound, bound_nolabor = [], 0.0, 0.0
    for s, (rec, summ, shad) in data.items():
        price_by_day = {}
        for snap in rec:
            price_by_day.setdefault(snap["day"], snap["prices"])
        for row, c in iter_candidates(shad):
            if (c["candidate"]["kind"] != "BUY_SEED"
                    or c["candidate"]["item"] != "WHEAT"):
                continue
            if c["recommend"] != "DO_NOTHING" or not c["legal"]:
                continue
            if c["net_value"] >= 0:
                continue
            d = row["day"]
            qty = c["candidate"]["qty"]
            hd = d + 2
            if hd > 29:  # cannot mature inside season (LAST_PLAYABLE_DAY)
                continue
            eff = c.get("effects", {})
            if eff.get("labor_steps_total", 0) <= 0:
                continue  # scheduler found NO plantable land -> truth ~0 too
            price = price_by_day.get(hd, {}).get("WHEAT") or \
                row["market_prices"].get("WHEAT", 25)
            gross = qty * 1.0 * price
            labor = c.get("labor_cost", 0.0)
            truth = gross - c["direct_cost"] - labor
            truth_nl = gross - c["direct_cost"]
            if truth > 0:
                flips.append({"seed": s, "day": d, "qty": qty,
                              "net_pred": round(c["net_value"], 1),
                              "band": round(c["risk_band"], 1),
                              "price_h": price,
                              "truth_marginal": round(truth, 1)})
                bound += truth - c["net_value"]
                bound_nolabor += truth_nl - c["net_value"]
    return {"n_flip_instances": len(flips), "bound_labor_adj": round(bound, 1),
            "bound_gross_only": round(bound_nolabor, 1), "flips": flips}


def berry_pooling(data):
    """Ongoing-crop realized per-tile harvest totals vs model 4u/tile."""
    per_crop = defaultdict(list)
    for s, (rec, summ, shad) in data.items():
        life = {}
        for snap in rec:
            for p in snap["plants"]:
                life.setdefault((p["x"], p["y"], p["pd"], p["crop"]),
                                {})[snap["day"]] = p
        drops = defaultdict(int)
        for i in range(1, len(rec)):
            a, b = rec[i - 1], rec[i]
            amap = {(p["x"], p["y"], p["pd"]): p for p in a["plants"]}
            for p in b["plants"]:
                k = (p["x"], p["y"], p["pd"])
                if k in amap:
                    d = amap[k]["yu"] - p["yu"]
                    if d > 0:
                        drops[k] += d
        for (x, y, pd, crop), days in life.items():
            if crop in ("STRAWBERRY", "TOMATO"):
                per_crop[crop].append(drops.get((x, y, pd), 0))
    out = {}
    for crop, vals in per_crop.items():
        n = len(vals)
        out[crop] = {"n_tiles": n,
                     "mean_realized_units_per_tile": (round(sum(vals) / n, 2)
                                                      if n else None),
                     "hist": {str(k): v for k, v in
                              sorted(Counter(vals).items())}}
    return out


def animal_alignment(data):
    """Realized product accumulation vs model event arithmetic per seed."""
    out = {}
    for s, (rec, summ, shad) in data.items():
        shed_by_day = {}
        for row in shad["days"]:
            if "error" not in row:
                shed_by_day[row["day"]] = row["shed"]
        herd_first = {}
        for snap in rec:
            for a in snap["animals"]:
                k = (a["x"], a["y"], a["a"])
                if k[2] and k not in herd_first:
                    herd_first[k] = snap["day"]
        realized = {}
        modeled = {}
        for prod in ("MILK", "WOOL"):
            days = sorted(d for d in shed_by_day if shed_by_day[d].get(prod)
                          is not None)
            if len(days) < 2:
                continue
            realized[prod] = max(shed_by_day[d][prod] for d in days) - \
                min(shed_by_day[d][prod] for d in days if d >= 11)
        # model: each placed animal yields 1/event from fs+fy while fed
        # (banking ignored -> lower bound), interval per ANIMALS
        prod_of = {"COW": "MILK", "SHEEP": "WOOL", "GOOSE": "EGG"}
        counts = defaultdict(int)
        for (x, y, a), fs in herd_first.items():
            counts[(a, fs)] += 1
        for (a, fs), n in counts.items():
            spec = ANIMALS[a]
            ev = fs + spec["fy"]
            while ev <= 29:
                modeled[prod_of[a]] = modeled.get(prod_of[a], 0) + n
                ev += spec["itv"]
        out[s] = {"placed_first_seen": {"%s@%s" % (k[0], k[1]): v
                                        for k, v in herd_first.items()},
                  "realized_shed_delta_d11plus": realized,
                  "model_lower_bound_events": modeled}
    return out


def fert_check(data):
    n_rows = 0
    pred_covered = []
    for s, (rec, summ, shad) in data.items():
        for row, c in iter_candidates(shad):
            if c["candidate"]["kind"] == "BUY_FERT":
                n_rows += 1
                pu = sum(u for _e, _cr, u in c.get("effects", {})
                         .get("production", []))
                pred_covered.append(pu)
    return {"fert_advisory_rows": n_rows,
            "pred_covered_units_minmax": ([min(pred_covered),
                                           max(pred_covered)]
                                          if pred_covered else None)}


def main():
    data = load_all()
    report = {
        "env_truth": env_truth_tables(data),
        "model_candidates": model_candidate_table(data),
        "wheat_flip": wheat_flip_analysis(data),
        "ongoing_pooling": berry_pooling(data),
        "animals": animal_alignment(data),
        "fert": fert_check(data),
    }
    with open(os.path.join(OUT, "reality_alignment_report.json"), "w") as f:
        json.dump(report, f, indent=1)

    print("=== ENV TRUTH (measured, all seeds) ===")
    for crop, t in report["env_truth"].items():
        print(f"{crop:<11} tiles={t['tiles']:<3} fates={t['fates']} "
              f"units_hist={t['units_hist_harvested']} "
              f"mean_u={t['mean_units_harvested']} "
              f"price~{t['mean_price_at_ref']} val/tile~{t['value_per_tile']}")
    print("=== MODEL CANDIDATES ===")
    for k, t in sorted(report["model_candidates"].items()):
        print(f"{k:<28} n={t['n']:<3} recs={t['recs']} "
              f"net=[{t['net_min']},{t['net_max']}] "
              f"pu=[{t['pred_units_min']},{t['pred_units_max']}]")
    w = report["wheat_flip"]
    print(f"=== WHEAT FLIP === instances={w['n_flip_instances']} "
          f"bound_labor_adj={w['bound_labor_adj']} "
          f"bound_gross_only={w['bound_gross_only']}")
    for f_ in w["flips"]:
        print("   ", f_)
    print("=== ONGOING POOLING ===", json.dumps(report["ongoing_pooling"]))
    print("=== ANIMALS ===", json.dumps(report["animals"]))
    print("=== FERT ===", json.dumps(report["fert"]))


if __name__ == "__main__":
    main()
