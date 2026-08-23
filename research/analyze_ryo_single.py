"""
analyze_ryo_single.py - ISOLATED single-replay strategic analysis.
(READ-ONLY research; no production change.)

Analyzes EXACTLY ONE replay and nothing else:
    replays/LEADER DATA/Ryo Hasegawa-8-22-2026.json

No other replay is loaded; no cross-file comparison is computed here.
Outputs (research-only):
    research/output/ryo822_metrics.json
    research/output/ryo822_digest.log
"""

import json
import os
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "output")

REPLAY = os.path.join(ROOT, "replays", "LEADER DATA",
                      "Ryo Hasegawa-8-22-2026.json")

MOVES = {"NORTH", "SOUTH", "EAST", "WEST"}
SNAP_DAYS = [0, 2, 5, 8, 9, 10, 11, 12, 15, 19, 22, 25, 27, 29]
PRICE_ITEMS = ["MELON", "WHEAT", "STRAWBERRY", "MILK", "WOOL",
               "FERTILIZER", "EGG", "TOMATO", "CARROT"]


def op_name(op):
    return op[0] if isinstance(op, (list, tuple)) and op else str(op)


def op_args(op):
    if isinstance(op, (list, tuple)) and len(op) > 1:
        return [str(x) for x in op[1:]]
    return []


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(REPLAY, encoding="utf-8") as fh:
        data = json.load(fh)

    steps = data.get("steps") or []
    rewards = data.get("rewards") or []
    n_players = len(rewards)
    ryo_seat = max(range(n_players), key=lambda i: rewards[i]
                   if isinstance(rewards[i], (int, float)) else -1)
    opp_seat = 1 - ryo_seat if n_players == 2 else None

    L = []
    L.append("=" * 100)
    L.append(f"ISOLATED ANALYSIS -> {os.path.basename(REPLAY)}")
    L.append(f"steps={len(steps)} players={n_players} rewards={rewards} "
             f"RYO_SEAT={ryo_seat}")

    days = defaultdict(lambda: {
        "money_first": None, "money_last": None, "money_min": None,
        "money_max": None, "hires": 0, "hands_n": 0, "unlocked": [],
        "farmer_ops": Counter(), "hand_ops": Counter(), "market": Counter(),
        "sell_qty": Counter(), "sell_rev": defaultdict(float),
        "plants_end": Counter(), "animals_end": Counter(),
        "fert_tiles_last": 0, "plants_total_last": 0,
        "shed_last": {}, "seeds_last": {}, "prices": {},
        "opp_money_last": None, "watered_last": 0, "thirsty_last": 0,
    })
    hourly_market = []
    hourly_hand = Counter()
    sell_events = []
    day0_seq = []
    melon_window = []

    for t, st in enumerate(steps):
        ent = st[ryo_seat] if ryo_seat < len(st) else None
        if not ent:
            continue
        obs = ent.get("observation") or {}
        act = ent.get("action") or {}
        if not isinstance(act, dict):
            act = {}
        d = int(obs.get("day", 0))
        h = int(obs.get("hour", t % 24))
        row = days[d]
        farms = obs.get("farms") or []
        mine = farms[ryo_seat] if ryo_seat < len(farms) else {}
        money = mine.get("money")
        if money is not None:
            if row["money_first"] is None:
                row["money_first"] = money
            row["money_last"] = money
            if row["money_min"] is None or money < row["money_min"]:
                row["money_min"] = money
            if row["money_max"] is None or money > row["money_max"]:
                row["money_max"] = money
        if opp_seat is not None and opp_seat < len(farms):
            om = farms[opp_seat].get("money")
            if om is not None:
                row["opp_money_last"] = om
        row["hires"] = max(row["hires"], mine.get("hires_today", 0) or 0)
        row["hands_n"] = max(row["hands_n"], len(mine.get("hands") or []))
        row["unlocked"] = list(mine.get("unlocked_quadrants") or [])

        crops = Counter()
        animals = Counter()
        fert_tiles = 0
        watered = thirsty = 0
        for qrow in mine.get("tiles") or []:
            if not isinstance(qrow, list):
                continue
            for tile in qrow:
                if not isinstance(tile, dict):
                    continue
                if "crop" in tile:
                    crops[tile["crop"]] += 1
                    if tile.get("fertilized_until_day", -1) >= d:
                        fert_tiles += 1
                    if tile.get("watered_today"):
                        watered += 1
                    else:
                        thirsty += 1
                elif "animal" in tile:
                    animals[tile["animal"]] += 1
        row["plants_end"] = crops
        row["plants_total_last"] = sum(crops.values())
        row["animals_end"] = animals
        row["fert_tiles_last"] = fert_tiles
        row["watered_last"] = watered
        row["thirsty_last"] = thirsty

        priv = obs.get("private") or {}
        shed = priv.get("shed") or {}
        if isinstance(shed, dict):
            row["shed_last"] = dict(shed)
        seeds_priv = priv.get("seeds") or {}
        if isinstance(seeds_priv, dict):
            row["seeds_last"] = dict(seeds_priv)
        prices = ((obs.get("market") or {}).get("prices")) or {}
        for k, v in prices.items():
            row["prices"].setdefault(k, v)

        for order in act.get("market") or []:
            name = op_name(order)
            args = op_args(order)
            row["market"][name] += 1
            hourly_market.append((d, h, name, tuple(args)))
            if name == "SELL" and args:
                q = int(args[1]) if len(args) > 1 and \
                    str(args[1]).lstrip('-').isdigit() else 1
                item = args[0]
                row["sell_qty"][item] += q
                p = prices.get(item)
                if p is not None:
                    row["sell_rev"][item] += q * p
                sell_events.append((d, h, item, q, p))
                if item == "MELON" and 8 <= d <= 13:
                    melon_window.append((d, h, q, p))
            if name in ("BUY_SEED", "BUY_ANIMAL", "BUY_PRODUCT") and args:
                row["market"][name + ":" + args[0]] += 1
            if d == 0:
                day0_seq.append((h, name, ",".join(args)))
        for hand in act.get("hands") or []:
            for op in hand or []:
                nm = op_name(op)
                row["hand_ops"][nm] += 1
                hourly_hand[nm] += 1
        for op in act.get("farmer") or []:
            nm = op_name(op)
            row["farmer_ops"][nm] += 1
            hourly_hand[nm] += 1

    def tl(dd):
        return " ".join(f"d{k}={v}" for k, v in sorted(dd.items()) if v)

    def cc(counter, cap=14):
        return ",".join(f"{k}:{v}" for k, v in
                        sorted(counter.items(), key=lambda kv: (-kv[1],
                               kv[0]))[:cap] if v)

    money = {d: (r["money_last"] or 0) for d, r in days.items()}
    L.append("")
    L.append("== MONEY ==")
    L.append("EOD money:   " + " ".join(f"d{d}:{int(money[d])}"
                                        for d in sorted(money)))
    if opp_seat is not None:
        om = {d: (days[d]["opp_money_last"] or 0) for d in days}
        L.append("OPP eod:     " + " ".join(f"d{d}:{int(om[d])}"
                                            for d in sorted(om)))
    L.append("money-min:   " + tl({d: int(days[d]["money_min"])
                                   for d in days}))
    L.append("")
    L.append("== LABOR & LAND ==")
    L.append("hires/day:   " + tl({d: days[d]["hires"] for d in days}))
    L.append("hands-max:   " + tl({d: days[d]["hands_n"] for d in days}))
    moves = work_h = work_f = 0
    for d in days:
        ho, fo = days[d]["hand_ops"], days[d]["farmer_ops"]
        moves += sum(v for k, v in ho.items() if k in MOVES) + \
            sum(v for k, v in fo.items() if k in MOVES)
        work_h += sum(v for k, v in ho.items() if k not in MOVES)
        work_f += sum(v for k, v in fo.items() if k not in MOVES)
    tot = (moves + work_h + work_f) or 1
    L.append(f"labor split: moves={moves} ({100*moves/tot:.0f}%) "
             f"hand-work={work_h} farmer-work={work_f}")
    L.append("land-days:   " + str(sorted(
        {d for d in days for k in days[d]["market"] if "LAND" in k})))
    L.append("unlocked@last: " +
             str(days[max(days)]["unlocked"]))

    seed_t = {d: sum(v for k, v in days[d]["market"].items()
                     if k.startswith("BUY_SEED:")) for d in days}
    seed_mix = Counter()
    anim_mix = Counter()
    feed_mix = Counter()
    for d in days:
        for k, v in days[d]["market"].items():
            if k.startswith("BUY_SEED:"):
                seed_mix[k.split(":")[1]] += v
            elif k.startswith("BUY_ANIMAL:"):
                anim_mix[k.split(":")[1]] += v
            elif k.startswith("BUY_PRODUCT:"):
                feed_mix[k.split(":")[1]] += v
    L.append("")
    L.append("== MARKET ORDERS ==")
    L.append("seed-buys/day: " + tl(seed_t))
    L.append("seed mix:      " + cc(seed_mix))
    L.append("anim-buys/day: " + tl({d: sum(v for k, v in
                                         days[d]["market"].items()
                                         if k.startswith("BUY_ANIMAL:"))
                                    for d in days}))
    L.append("anim mix:      " + cc(anim_mix))
    L.append("feed-buys/day: " + tl({d: sum(v for k, v in
                                         days[d]["market"].items()
                                         if k.startswith("BUY_PRODUCT:"))
                                    for d in days}))
    L.append("feed mix:      " + cc(feed_mix))

    L.append("")
    L.append("== FIELD OPS (per day) ==")
    for op in ("PLANT", "WATER", "HARVEST", "FERTILIZE", "DIG",
               "COLLECT_FERTILIZER", "CARE", "FEED"):
        series = {}
        for d in days:
            n = days[d]["farmer_ops"].get(op, 0) + \
                days[d]["hand_ops"].get(op, 0)
            if n:
                series[d] = n
        if series:
            L.append(f"{op:20s}: " + tl(series))
    all_fops = Counter()
    all_hops = Counter()
    for d in days:
        all_fops.update(days[d]["farmer_ops"])
        all_hops.update(days[d]["hand_ops"])
    L.append("ALL farmer ops: " + str(dict(all_fops)))
    L.append("ALL hand ops:   " + str(dict(all_hops)))

    L.append("")
    L.append("== PORTFOLIO SNAPSHOTS (end-of-day) ==")
    for d in SNAP_DAYS:
        if d not in days:
            continue
        r = days[d]
        herd = sum(r["animals_end"].values())
        sw = r["shed_last"].get("WHEAT", 0)
        cov = round(sw / herd, 2) if herd else None
        L.append(f"@d{d}: plants={cc(r['plants_end'])} "
                 f"tot={r['plants_total_last']} "
                 f"animals={cc(r['animals_end'])} herd={herd} "
                 f"shedWHEAT={sw} cov={cov} "
                 f"fertTiles={r['fert_tiles_last']} "
                 f"w/t={r['watered_last']}/{r['thirsty_last']} "
                 f"hands={r['hands_n']}")
    L.append("seeds-inventory@last: " +
             cc(Counter(days[max(days)]["seeds_last"]), cap=12))
    L.append("shed@last: " + str(days[max(days)]["shed_last"]))

    L.append("")
    L.append("== PRICES (first-seen each day) ==")
    for item in PRICE_ITEMS:
        ser = {d: days[d]["prices"].get(item) for d in days
               if days[d]["prices"].get(item) is not None}
        L.append(f"{item:11s}: " + " ".join(f"d{d}:{p}" for d, p
                                            in sorted(ser.items())))

    L.append("")
    L.append("== SELLS (submitted qty x price-at-sale) ==")
    tot_rev_items = defaultdict(float)
    tot_qty_items = Counter()
    for d in days:
        for item, q in days[d]["sell_qty"].items():
            tot_qty_items[item] += q
        for item, rv in days[d]["sell_rev"].items():
            tot_rev_items[item] += rv
    grand = sum(tot_rev_items.values()) or 1
    for item, rv in sorted(tot_rev_items.items(), key=lambda kv: -kv[1]):
        L.append(f"{item:11s}: qty={tot_qty_items[item]:5d} "
                 f"rev~={int(rv):7d} ({100*rv/grand:.1f}%) "
                 f"avgPx={rv/max(tot_qty_items[item],1):.1f}")
    L.append(f"TOTAL est revenue ~ {int(grand)}")
    sell_days = {}
    for d in days:
        items = [k for k in days[d]["sell_qty"]]
        if items:
            sell_days[d] = ",".join(
                f"{k}:{days[d]['sell_qty'][k]}" for k in sorted(items))
    L.append("sell-lines/day: " + "; ".join(f"d{d}[{v}]"
                                            for d, v in
                                            sorted(sell_days.items())))

    L.append("")
    L.append("== HOUR-OF-DAY PATTERNS ==")
    hs = Counter()
    hb = Counter()
    for (d, h, name, args) in hourly_market:
        if name == "SELL":
            hs[h] += 1
        elif name.startswith(("BUY", "HIRE")) or "LAND" in name:
            hb[h] += 1
    L.append("SELL hours:   " + " ".join(f"h{h}:{c}" for h, c
                                         in sorted(hs.items())))
    L.append("BUY/HIRE hrs: " + " ".join(f"h{h}:{c}" for h, c
                                         in sorted(hb.items())))

    L.append("")
    L.append("== DAY-0 OPENER (market orders by hour) ==")
    d0m = defaultdict(list)
    for (d, h, name, args) in hourly_market:
        if d == 0:
            d0m[h].append(name + ("(" + ",".join(args) + ")"
                                  if args and name != "HIRE" else ""))
    for h in sorted(d0m):
        cnt = Counter(d0m[h])
        L.append(f"h{h}: " + str(dict(cnt)))

    L.append("")
    L.append("== MELON WINDOW DETAIL (d8-d13 sells: hour:qty@price) ==")
    mw = defaultdict(list)
    for (d, h, q, p) in melon_window:
        mw[d].append(f"h{h}:{q}@{p}")
    for d in sorted(mw):
        L.append(f"d{d}: " + " ".join(mw[d]))

    L.append("")
    L.append("== FINAL DAY (d29) DETAIL ==")
    if 29 in days:
        r = days[29]
        L.append("market: " + str(dict(r["market"])))
        L.append("sell lines: " + "; ".join(
            f"{k}:{v}" for k, v in sorted(r["sell_qty"].items())))
        L.append("hand ops: " + str(dict(r["hand_ops"])))
        L.append("farmer ops: " + str(dict(r["farmer_ops"])))
        L.append(f"hands@eod29={r['hands_n']} hires29={r['hires']}")

    with open(os.path.join(OUT, "ryo822_digest.log"), "w",
              encoding="utf-8") as fh:
        fh.write("\n".join(L))
    metrics = {
        "file": REPLAY, "seat": ryo_seat, "rewards": rewards,
        "days": {str(d): {
            "money_first": days[d]["money_first"],
            "money_last": days[d]["money_last"],
            "money_min": days[d]["money_min"],
            "money_max": days[d]["money_max"],
            "hires": days[d]["hires"], "hands_n": days[d]["hands_n"],
            "unlocked": days[d]["unlocked"],
            "farmer_ops": dict(days[d]["farmer_ops"]),
            "hand_ops": dict(days[d]["hand_ops"]),
            "market": dict(days[d]["market"]),
            "sell_qty": dict(days[d]["sell_qty"]),
            "sell_rev_est": {k: round(v, 1) for k, v in
                             days[d]["sell_rev"].items()},
            "plants_end": dict(days[d]["plants_end"]),
            "animals_end": dict(days[d]["animals_end"]),
            "fert_tiles_last": days[d]["fert_tiles_last"],
            "shed_last": days[d]["shed_last"],
            "seeds_last": days[d]["seeds_last"],
            "prices_first": days[d]["prices"],
        } for d in days},
    }
    with open(os.path.join(OUT, "ryo822_metrics.json"), "w",
              encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=1)
    print("written:", os.path.join(OUT, "ryo822_digest.log"))


if __name__ == "__main__":
    main()



