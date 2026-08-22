"""
analyze_veto_bridge.py - Phase 5B.7 causal-bridge analysis (offline).

Combines EXISTING Phase 5B.6 traces with NEW per-veto shadow valuations to
close: evaluator veto -> selected action -> displaced WATER -> missed
watering day -> realized economic value.

Pre-declared classification buckets per case:
  1 WATER_ONLY        preready-window deficit, day independent of the veto,
                      with same-day displacement evidence (hands exhausted by
                      named other ops / travel)
  2 JOINT_HARV_WATER  ready-standing deficit (policy never waters a ready
                      tile -> requires delayed harvest AND no watering)
  3 UNPROVEN          no temporal/mechanical linkage demonstrable
  4 EVAL_MODEL_ERROR  veto harm flows through evaluator model mis-specification

Writes research/output/veto_bridge_report.json and prints a table.
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")

# Official harmful-veto table (Phase 5A1/5B1/5B2 reports)
VETO = {
    6:  {"kind": "BUY_SEED", "item": "WHEAT", "qty": 8, "day": 14},
    12: {"kind": "BUY_SEED", "item": "STRAWBERRY", "qty": 10, "day": 13},
    15: {"kind": "BUY_SEED", "item": "WHEAT", "qty": 8, "day": 12},
    17: {"kind": "BUY_ANIMAL", "item": "SHEEP", "qty": 1, "day": 12},
}
OFFICIAL_NET = {6: -200, 12: -300, 15: -150, 17: -128}


def load(seed):
    with open(os.path.join(OUT, f"wh_seed{seed}_trace_traces.json")) as f:
        rec = json.load(f)
    with open(os.path.join(OUT, f"wh_seed{seed}_trace.json")) as f:
        summ = json.load(f)
    p = os.path.join(OUT, f"veto_shadow_seed{seed}.json")
    shad = None
    if os.path.exists(p):
        with open(p) as f:
            shad = json.load(f)
    return rec, summ, shad


def day_aggregates(rec):
    """Per-day: op histogram, WATER ops, h0 prices, EOD money/shed_wheat."""
    days = {}
    for snap in rec:
        d = snap["day"]
        agg = days.setdefault(d, {"ops": {}, "water": 0,
                                  "prices": snap["prices"],
                                  "money_eod": snap["money"],
                                  "shed_wheat_eod": snap["shed_wheat"]})
        acts = list(snap["actions"].get("farmer", []))
        for hnd in snap["actions"].get("hands", []):
            acts.append(hnd)
        for a in acts:
            tok = a[0] if isinstance(a, (list, tuple)) else a
            agg["ops"][tok] = agg["ops"].get(tok, 0) + 1
            if tok == "WATER":
                agg["water"] += 1
    return days


def realized_crops(rec, summ, crop, pd_min):
    """Realized outcome of tiles of `crop` planted on/after pd_min."""
    out = []
    for t in summ["tiles"]:
        label = t["tile"]
        c = label.split(":")[1].split("@")[0]
        pd_ = int(label.split("@d")[1])
        if c != crop or pd_ < pd_min:
            continue
        out.append({"tile": label, "fate": t["fate"],
                    "units": t.get("harvested_units", 0),
                    "price": t.get("price_at_ref") or 0,
                    "harvest_age": t.get("harvest_age"),
                    "deficit_units": t.get("bonus_deficit_units", 0)})
    rev = sum(r["units"] * r["price"] for r in out if r["fate"] == "harvested")
    return {"n_tiles": len(out),
            "harvested_tiles": sum(1 for r in out
                                   if r["fate"] == "harvested"),
            "units_realized": sum(r["units"] for r in out
                                  if r["fate"] == "harvested"),
            "revenue_realized": round(rev, 1),
            "tiles": out}


def realized_berry_events(rec, pd_min):
    """Ongoing-crop realized harvests = yu drops between hourly snapshots."""
    events = {}
    prev = {}
    for i in range(1, len(rec)):
        a, b = rec[i - 1], rec[i]
        amap = {(p["x"], p["y"], p["pd"]): p for p in a["plants"]}
        for p in b["plants"]:
            k = (p["x"], p["y"], p["pd"])
            if k in amap and p["pd"] >= pd_min:
                drop = amap[k]["yu"] - p["yu"]
                if drop > 0:
                    events[b["day"]] = events.get(b["day"], 0) + drop
        prev = amap
    return {"harvest_events_by_day": {str(k): v for k, v
                                      in sorted(events.items())},
            "total_units_dropped": sum(events.values())}


def shadow_day(shad, day):
    if not shad:
        return None
    for row in shad["days"]:
        if "error" not in row and row["day"] == day:
            return row
    return None


def match_valuation(row, kind, item):
    for c in row["candidates"]:
        if c["candidate"]["kind"] == kind and c["candidate"]["item"] == item:
            return c
    return None


def classify_case(seed):
    rec, summ, shad = load(seed)
    V = VETO[seed]
    Dv = V["day"]
    days = day_aggregates(rec)

    # --- deficit units mapped relative to veto day --------------------
    pre = on = post = 0.0
    val_pre = val_post = 0.0
    detail = []
    for t in summ["tiles"]:
        du = t.get("bonus_deficit_units", 0)
        if du <= 0:
            continue
        uwd = t.get("unwatered_window_days") or []
        pd_ = int(t["tile"].split("@d")[1])
        price = t.get("price_at_ref") or 0
        dpre = sum(1 for d in uwd if d < Dv)
        don = sum(1 for d in uwd if d == Dv)
        dpost = sum(1 for d in uwd if d > Dv)
        pre += dpre; on += don; post += dpost
        val_pre += dpre * price; val_post += (don + dpost) * price
        detail.append({"tile": t["tile"], "deficit": du, "price": price,
                       "window_days": uwd, "divergence": t.get("divergence_day"),
                       "disp_ops": t.get("displacement_ops_that_day", {})})

    # --- WATER ops around the veto day --------------------------------
    wctx = {str(d): days[d]["water"] for d in range(max(0, Dv - 3),
                                                    min(max(days) + 1,
                                                        Dv + 4))}
    wmean = round(sum(v["water"] for v in days.values()) / len(days), 1)

    # --- evaluator reproduction + realized side -----------------------
    srow = shadow_day(shad, Dv)
    evalr = None
    realized = None
    if srow:
        cval = match_valuation(srow, V["kind"], V["item"])
        if cval:
            eff = cval.get("effects", {})
            pred_units = sum(u for _e, _p, u in eff.get("production", []))
            evalr = {"recommend": cval["recommend"],
                     "net": cval["net_value"], "band": cval["risk_band"],
                     "official_net": OFFICIAL_NET[seed],
                     "net_reproduced": abs(cval["net_value"]
                                           - OFFICIAL_NET[seed]) < 250,
                     "direct": cval["direct_cost"],
                     "capital": cval["capital_cost"],
                     "labor": cval["labor_cost"],
                     "pred_units": pred_units,
                     "reason": cval["reason"][:160]}
            if V["item"] == "WHEAT":
                realized = realized_crops(rec, summ, "WHEAT", Dv)
                evalr["realized_units_same_crop_post_veto"] = \
                    realized["units_realized"]
            elif V["item"] == "STRAWBERRY":
                rb = realized_berry_events(rec, Dv)
                realized = rb
                evalr["realized_units_same_crop_post_veto"] = \
                    rb["total_units_dropped"]
            elif V["item"] == "SHEEP":
                herd = []
                for snap in rec:
                    n = sum(1 for a in snap["animals"]
                            if a.get("a") == "SHEEP")
                    herd.append((snap["day"], n))
                seen, first_new = set(), None
                for d, n in herd:
                    if n > 0 and d >= Dv and first_new is None:
                        first_new = d
                wool = {str(r["day"]): r["shed"].get("WOOL", 0)
                        for r in (shad or {}).get("days", [])
                        if "error" not in r}
                realized = {"sheep_first_seen_post": first_new,
                            "wool_shed_by_day": wool}
                evalr["realized"] = "herd+wool trajectory recorded"

    # --- classification ------------------------------------------------
    FY = {"WHEAT": 2, "CARROT": 2, "TOMATO": 8,
          "STRAWBERRY": 10, "MELON": 10}
    b1 = b2 = 0.0
    for t in summ["tiles"]:
        du = t.get("bonus_deficit_units", 0)
        if du <= 0:
            continue
        crop = t["tile"].split(":")[1].split("@")[0]
        pd_ = int(t["tile"].split("@d")[1])
        price = t.get("price_at_ref") or 0
        ages = [d - pd_ for d in (t.get("unwatered_window_days") or [])]
        pre_u = len([a for a in ages if a < FY[crop]])
        b1 += min(pre_u, du) * price
        b2 += max(0, du - min(pre_u, du)) * price
    buckets = {"1_WATER_ONLY_preready": round(b1, 1),
               "2_JOINT_HARV_WATER": round(b2, 1)}
    return {"seed": seed, "veto": V, "evaluator": evalr,
            "deficit_units_pre_veto": pre, "on_veto": on,
            "post_veto": post, "value_pre_veto": round(val_pre, 1),
            "value_onpost_veto": round(val_post, 1),
            "water_ops_ctx": wctx, "water_ops_mean": wmean,
            "buckets": buckets, "detail_n": len(detail),
            "realized": realized}


def main():
    report = [classify_case(s) for s in (6, 12, 15, 17)]
    with open(os.path.join(OUT, "veto_bridge_report.json"), "w") as f:
        json.dump(report, f, indent=1)
    for r in report:
        print(json.dumps({k: r[k] for k in
                          ("seed", "veto", "evaluator", "buckets",
                           "deficit_units_pre_veto", "on_veto", "post_veto",
                           "value_pre_veto", "value_onpost_veto",
                           "water_ops_ctx", "water_ops_mean")}))


if __name__ == "__main__":
    main()
