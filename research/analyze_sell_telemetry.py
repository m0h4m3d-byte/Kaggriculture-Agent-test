"""
analyze_sell_telemetry.py - Phase 5B Gap-2 facts-only aggregation.
Reads research/output/sell_telemetry_results.json, prints and writes
research/output/sell_telemetry_summary.json. NO reward inference, NO
recommendations, NO corrections: measured facts only.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "output", "sell_telemetry_results.json")
SUM = os.path.join(HERE, "output", "sell_telemetry_summary.json")


def analyze_seed(seed, block):
    inst = block["inst"]["data"]
    parity = block["parity"]
    out = {"seed": seed, "parity": parity,
           "reward_plain": block["plain"]["reward"],
           "reward_inst": block["inst"]["reward"]}

    # ---- submitted orders (our seat) -----------------------------------
    sub_sell = {}          # item -> submitted units (within cap window)
    cap_cut = {}           # item -> units on orders beyond index 9
    turns_over_cap = 0
    for orders in inst["submitted"]:
        sells = [o for o in orders if o and o[0] == "SELL"]
        if len(orders) > 10:
            turns_over_cap += 1
        for i, o in enumerate(sells):
            item, qty = o[1], int(o[2])
            if i >= 10:  # position among ALL orders >= cap -> never processed
                cap_cut[item] = cap_cut.get(item, 0) + qty
            else:
                sub_sell[item] = sub_sell.get(item, 0) + qty
    out["submitted_units"] = sub_sell
    out["cap_cut_units"] = cap_cut
    out["turns_over_cap"] = turns_over_cap

    # ---- executed vs rejected (per-unit ground truth) -------------------
    ex = {}
    for t, items in inst["sell_units"].items():
        for item, e in items.items():
            a = ex.setdefault(item, {"ok": 0, "rej": 0, "rev": 0.0})
            a["ok"] += e["ok"]
            a["rej"] += e["rej"]
            a["rev"] = round(a["rev"] + e["rev"], 6)
    for item, a in ex.items():
        a["avg_price"] = round(a["rev"] / a["ok"], 2) if a["ok"] else 0.0
    out["executed"] = ex

    # ---- price context for melon/wheat ---------------------------------
    p0 = inst["prices0"]
    melon_peak = max((float(v.get("MELON", 0)) for v in p0.values()),
                     default=0.0)
    out["melon_peak_price0"] = melon_peak
    if ex.get("MELON", {}).get("ok"):
        out["melon_avg_vs_peak"] = round(
            100.0 * ex["MELON"]["avg_price"] / melon_peak, 1)

    # ---- reconciliation (telemetry validity, not economics) -------------
    mism = 0
    checked = 0
    for td in inst["turn_deltas"]:
        if td["atomic"]:
            continue  # HIRE/BUY_LAND money effects are not unit-logged
        checked += 1
        lhs = td["d_money"]
        rhs = td["sell_rev"] - td["buy_spend"]
        if abs(lhs - rhs) > 1e-6:
            mism += 1
    out["recon_checked_turns"] = checked
    out["recon_mismatches"] = mism

    # ---- alignment & overflow -------------------------------------------
    out["agent_calls"] = len(inst["agent_days"])
    out["process_calls"] = inst["process_calls"]
    disc = [e for e in inst["overflow"] if e["discarded"] > 0]
    out["overflow_events"] = len(disc)
    out["overflow_units"] = sum(e["discarded"] for e in disc)

    # ---- daily sell profile (facts) --------------------------------------
    prof = {}
    for t, items in inst["sell_units"].items():
        day = None
        # turn index t (1-based) maps to agent_days[t-1]
        idx = int(t) - 1
        if 0 <= idx < len(inst["agent_days"]):
            day = inst["agent_days"][idx][0]
        d = prof.setdefault(str(day), {})
        for item, e in items.items():
            a = d.setdefault(item, {"ok": 0, "rev": 0.0})
            a["ok"] += e["ok"]
            a["rev"] = round(a["rev"] + e["rev"], 2)
    out["daily_sell_profile"] = prof
    return out


def main():
    with open(RES, encoding="utf-8") as f:
        res = json.load(f)
    summary = {"seeds": []}
    for seed in sorted(res, key=int):
        block = res[seed]
        s = analyze_seed(seed, block)
        summary["seeds"].append(s)
        print(f"\n=== seed {seed} ===")
        print(" parity:", s["parity"])
        print(f" rewards plain/inst: {s['reward_plain']} / {s['reward_inst']}")
        print(f" agent_calls {s['agent_calls']} vs process_calls "
              f"{s['process_calls']}")
        print(f" recon: checked {s['recon_checked_turns']}, mismatches "
              f"{s['recon_mismatches']}")
        print(" item:  submitted  cap_cut  executed  rejected  avg_price")
        items = set(s["submitted_units"]) | set(s["executed"]) \
            | set(s["cap_cut_units"])
        for item in sorted(items):
            sub = s["submitted_units"].get(item, 0)
            cut = s["cap_cut_units"].get(item, 0)
            e = s["executed"].get(item, {"ok": 0, "rej": 0,
                                         "avg_price": 0.0})
            print(f"  {item:<11} {sub:>8} {cut:>8} {e['ok']:>8} "
                  f"{e['rej']:>8} {e['avg_price']:>9}")
        print(f" turns over cap: {s['turns_over_cap']}; overflow events "
              f"{s['overflow_events']} units {s['overflow_units']}")
        if "melon_avg_vs_peak" in s:
            print(f" melon avg realized {s['executed']['MELON']['avg_price']} "
                  f"= {s['melon_avg_vs_peak']}% of peak {s['melon_peak_price0']}")
    with open(SUM, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)
    print("\nwrote", SUM)


if __name__ == "__main__":
    main()
