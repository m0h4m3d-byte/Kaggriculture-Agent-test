#!/usr/bin/env python3
"""SEED DEEP DIVE: full-game forensics for one seed (GOLDEN_BASELINE arm).

Records, per game day:
  * market price snapshot at h0 for every tradable item
  * every market ORDER we emitted (SELL / BUY_SEED / BUY_PRODUCT / ...)
  * field-work verb histogram (PLANT / WATER / HARVEST / ...)
  * money at day start/end, shed inventory at h0
Outputs JSON per seed + Markdown side-by-side for two seeds.
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))


def norm_unit(u):
    if isinstance(u, str):
        return (u,)
    if isinstance(u, (list, tuple)):
        return tuple(u)
    return ()


def unit_verb(u):
    parts = norm_unit(u)
    for p in parts:
        if isinstance(p, str):
            return p
    return None


def run_game(seed, turns=720):
    sys.path.insert(0, ROOT)
    from src.main import agent_function
    from kaggle_environments import make
    env = make("kaggriculture",
               configuration={"episodeSteps": turns, "seed": seed},
               debug=False)
    env.run([agent_function, "starter"])
    return env


def parse_steps(env):
    days = {}
    for t, st in enumerate(env.steps):
        ours = st[0]
        obs = ours.observation
        try:
            day = int(obs["day"])
            hour = int(obs["hour"])
            money = float(obs["farms"][0]["money"])
            prices = dict(obs["market"]["prices"])
            shed = dict(obs["private"]["shed"])
        except Exception:
            continue

        rec = days.setdefault(day, {
            "day": day, "h0_prices": None, "h0_money": None,
            "eod_money": None, "h0_shed": None,
            "orders": Counter(), "sell_qty": Counter(),
            "field_verbs": Counter(), "sell_events": [],
        })
        if rec["h0_prices"] is None:
            rec["h0_prices"] = {k: round(float(v), 2)
                                for k, v in prices.items()}
            rec["h0_money"] = money
            rec["h0_shed"] = {k: int(v) for k, v in shed.items()}
        if money is not None:
            rec["eod_money"] = money

        act = getattr(ours, "action", None) or {}
        for order in (act.get("market") or []):
            try:
                verb = order[0]
                rec["orders"][verb] += 1
                if verb == "SELL":
                    item, qty = order[1], int(order[2])
                    rec["sell_qty"][item] += qty
                    rec["sell_events"].append(
                        {"t": t, "hour": hour, "item": item, "qty": qty})
                elif verb in ("BUY_PRODUCT", "BUY_SEED", "BUY_ANIMAL"):
                    rec["orders"][f"{verb}:{order[1]}"] += int(order[2])
            except Exception:
                continue

        units = list(act.get("farmer") or []) + list(act.get("hands") or [])
        for u in units:
            v = unit_verb(u)
            if v:
                rec["field_verbs"][v] += 1

    return {
        "days": [days[d] for d in sorted(days)],
        "final_money": env.steps[-1][0].reward,
        "opp_final_money": env.steps[-1][1].reward,
    }


def summarize(game):
    tot_sell, tot_orders, tot_field = Counter(), Counter(), Counter()
    for d in game["days"]:
        tot_sell.update(d["sell_qty"])
        tot_orders.update(d["orders"])
        tot_field.update(d["field_verbs"])
    rev = defaultdict(float)
    for d in game["days"]:
        p = d["h0_prices"]
        for item, q in d["sell_qty"].items():
            rev[item] += q * float(p.get(item, 0))
    return {
        "total_sell_units": dict(tot_sell),
        "est_revenue_by_item": {k: round(v) for k, v in rev.items()},
        "est_total_revenue": sum(round(v) for v in rev.values()),
        "top_products": dict(sorted(rev.items(), key=lambda kv: -kv[1])),
        "orders_totals": dict(tot_orders),
        "field_totals": dict(tot_field),
        "money_path": [(d["day"], round(d["h0_money"]),
                        round(d["eod_money"])) for d in game["days"]],
    }


def md_table(tag, g, s):
    L = [f"## {tag}",
         f"- final money: **${g['final_money']:,}**",
         f"- est. sales revenue (qty x day-h0 price): "
         f"**${s['est_total_revenue']:,}**",
         f"- est. revenue by product: {s['top_products']}",
         f"- units sold: {s['total_sell_units']}",
         f"- market orders: {s['orders_totals']}",
         f"- field verbs: {s['field_totals']}", "",
         "| day | $@h0 | $@eod | WHEAT | CARROT | TOMATO | STRAW | MELON"
         " | EGG | MILK | WOOL | sold today |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for d in g["days"]:
        p = d["h0_prices"]
        sells = ",".join(f"{k}:{v}" for k, v in
                         sorted(d["sell_qty"].items())) or "-"
        L.append(
            f"| {d['day']} | ${d['h0_money']:,.0f} | ${d['eod_money']:,.0f} "
            f"| ${p.get('WHEAT',0)} | ${p.get('CARROT',0)} "
            f"| ${p.get('TOMATO',0)} | ${p.get('STRAWBERRY',0)} "
            f"| ${p.get('MELON',0)} | ${p.get('EGG',0)} "
            f"| ${p.get('MILK',0)} | ${p.get('WOOL',0)} | {sells} |")
    L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", required=True)
    ap.add_argument("--turns", type=int, default=720)
    ap.add_argument("--out-prefix", default="deepdive")
    args = ap.parse_args()

    seeds = [int(s) for s in args.seeds.split(",")]
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    results = {}

    for sd in seeds:
        env = run_game(sd, args.turns)
        game = parse_steps(env)
        summ = summarize(game)
        results[sd] = {"game": game, "summary": summ}
        print(f"seed {sd}: final=${game['final_money']:,} "
              f"sold={summ['total_sell_units']} "
              f"est_rev=${summ['est_total_revenue']:,.0f} "
              f"top={list(summ['top_products'].items())[:4]}", flush=True)
        with open(os.path.join(HERE, "out",
                               f"{args.out_prefix}_seed{sd}.json"),
                  "w", encoding="utf-8") as f:
            json.dump(results[sd], f, indent=1, default=str)

    if len(seeds) == 2:
        a, b = seeds
        rep = ("# Deep dive: seed %d ($%s) vs seed %d ($%s)\n\n%s\n%s" % (
            a, f"{results[a]['game']['final_money']:,}",
            b, f"{results[b]['game']['final_money']:,}",
            md_table(f"seed {a}", results[a]["game"], results[a]["summary"]),
            md_table(f"seed {b}", results[b]["game"],
                     results[b]["summary"])))
        path = os.path.join(HERE, "out",
                            f"{args.out_prefix}_{a}_vs_{b}.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(rep)
        print("md written: " + path, flush=True)


if __name__ == "__main__":
    main()

