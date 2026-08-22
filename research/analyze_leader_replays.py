"""
analyze_leader_replays.py - Phase 6B: cross-leader replay quantification.
(READ-ONLY research; no production change.)

Quantifies every replay in replays/{LEADER DATA,OUR DATA} into per-day,
per-seat timelines so leader policies can be compared against each other and
against our baseline agent on IDENTICAL metrics:

  money curve, hires/hands, market orders (seeds/animals/products/sells/land),
  field ops (plant/water/harvest/fertilize/dig/build/care/collect),
  labor split (moves vs productive), crop portfolio, herd size,
  shed wheat feed-coverage, estimated sale revenue, unlock timing.

Seat selection: '<seat><Name>.json' pins the seat; otherwise higher reward.
Outputs: research/output/p6_metrics.json + p6_digest.log.
"""

import json
import os
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "output")

MOVES = {"NORTH", "SOUTH", "EAST", "WEST"}
PHASES = [(0, 5), (6, 11), (12, 19), (20, 29)]

FILES = [
    ("KAWA#0", "replays/LEADER DATA/0KAWASHIGI.json", 0),
    ("KAWA#1", "replays/LEADER DATA/1KAWASHIGI.json", 1),
    ("KAWA#2", "replays/LEADER DATA/2KAWASHIGI.json", None),
    ("ARMAN", "replays/LEADER DATA/Arman Tuganbaev.json", None),
    ("RYO#a", "replays/LEADER DATA/Ryo Hasegawa.json", None),
    ("RYO#b", "replays/LEADER DATA/Ryo Hasegawa-8-22-2026.json", None),
    ("TETSUYA", "replays/LEADER DATA/tetsuya.json", None),
    ("OURS#0", "replays/OUR DATA/0M0h4m3d-Byte.json", 0),
    ("OURS#1", "replays/OUR DATA/1M0h4m3d-Byte.json", 0),
]


def op_name(op):
    return op[0] if isinstance(op, (list, tuple)) and op else str(op)


def op_args(op):
    if isinstance(op, (list, tuple)) and len(op) > 1:
        return [str(x) for x in op[1:]]
    return []


def analyze_file(tag, relpath, pinned_seat):
    with open(os.path.join(ROOT, relpath), encoding="utf-8") as fh:
        data = json.load(fh)
    steps = data.get("steps") or []
    rewards = data.get("rewards") or []
    n_players = len(rewards)
    if pinned_seat is None:
        seat = max(range(n_players),
                   key=lambda i: rewards[i] if isinstance(rewards[i], (int, float)) else -1)
    else:
        seat = pinned_seat
    days = defaultdict(lambda: {
        "money_last": None, "money_first": None, "hires": 0,
        "hands_n": 0, "farmer_ops": Counter(), "hand_ops": Counter(),
        "market": Counter(), "sell_qty": Counter(), "plants": Counter(),
        "animals_end": Counter(), "unlocked": 0, "shed_wheat_last": None,
        "seeds_last": {}, "prices": {},
    })
    for st in steps:
        ent = st[seat] if seat < len(st) else None
        if not ent:
            continue
        obs = ent.get("observation") or {}
        act = ent.get("action") or {}
        if not isinstance(act, dict):
            act = {}
        d = int(obs.get("day", 0))
        row = days[d]
        farms = obs.get("farms") or []
        mine = farms[seat] if seat < len(farms) else {}
        money = mine.get("money")
        if money is not None:
            if row["money_first"] is None:
                row["money_first"] = money
            row["money_last"] = money
        row["hires"] = max(row["hires"], mine.get("hires_today", 0) or 0)
        row["hands_n"] = max(row["hands_n"], len(mine.get("hands") or []))
        row["unlocked"] = len(mine.get("unlocked_quadrants") or [])
        crops = Counter()
        animals = Counter()
        for trow in mine.get("tiles") or []:
            if not isinstance(trow, list):
                continue
            for tile in trow:
                if not isinstance(tile, dict):
                    continue  # None / 'LOCKED'
                if "crop" in tile:
                    crops[tile["crop"]] += 1
                elif "animal" in tile:
                    animals[tile["animal"]] += 1
        row["plants"] = crops
        row["animals_end"] = animals
        priv = obs.get("private") or {}
        if not isinstance(priv, dict):
            priv = {}
        shed = priv.get("shed") or {}
        if not isinstance(shed, dict):
            shed = {}
        row["shed_wheat_last"] = shed.get("WHEAT", 0)
        seeds_priv = priv.get("seeds") or {}
        if not isinstance(seeds_priv, dict):
            seeds_priv = {}
        row["seeds_last"] = dict(seeds_priv)
        prices = ((obs.get("market") or {}).get("prices")) or {}
        for k, v in prices.items():
            row["prices"].setdefault(k, v)
        for op in act.get("farmer") or []:
            row["farmer_ops"][op_name(op)] += 1
        for hand in act.get("hands") or []:
            for op in hand or []:
                row["hand_ops"][op_name(op)] += 1
        for order in act.get("market") or []:
            name = op_name(order)
            args = op_args(order)
            row["market"][name] += 1
            if name == "SELL" and args:
                q = int(args[1]) if len(args) > 1 and \
                    str(args[1]).lstrip('-').isdigit() else 1
                row["sell_qty"][args[0]] += q
            if name in ("BUY_SEED", "BUY_ANIMAL", "BUY_PRODUCT") and args:
                row["market"][name + ":" + args[0]] += 1
    out_days = {}
    for d, row in sorted(days.items()):
        rev = sum(q * row["prices"].get(item, 0)
                  for item, q in row["sell_qty"].items())
        out_days[d] = {
            "money_first": row["money_first"], "money_last": row["money_last"],
            "hires": row["hires"], "hands_n": row["hands_n"],
            "unlocked": row["unlocked"],
            "farmer_ops": dict(row["farmer_ops"]),
            "hand_ops": dict(row["hand_ops"]),
            "market": dict(row["market"]),
            "sell_qty": dict(row["sell_qty"]),
            "sell_revenue_est": round(rev, 1),
            "plants_end": dict(row["plants"]),
            "animals_end": dict(row["animals_end"]),
            "shed_wheat_last": row["shed_wheat_last"],
            "seeds_last": row["seeds_last"],
            "prices": row["prices"],
        }
    return {"tag": tag, "file": relpath, "seat": seat, "rewards": rewards,
            "days": out_days}


def _compact(counter, cap=10):
    items = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:cap]
    return ",".join(f"{k}:{v}" for k, v in items if v)


def _timeline(day_dict):
    parts = []
    for d in sorted(day_dict):
        v = day_dict[d]
        if v:
            parts.append(f"d{d}={v}")
    return " ".join(parts)


def digest_file(res, lines):
    tag = res["tag"]
    days = res["days"]
    lines.append("=" * 100)
    lines.append(f"[{tag}] seat={res['seat']} rewards={res['rewards']} "
                 f"days_active={len(days)}")
    if not days:
        return
    money = {d: (v["money_last"] or 0) for d, v in days.items()}
    hire = {d: v["hires"] for d, v in days.items()}
    lines.append("money(eod): " + " ".join(
        f"d{d}:{int(money[d])}" for d in sorted(money)))
    lines.append("hires:         " + _timeline(hire))
    seeds_t = {d: sum(v for k, v in days[d]["market"].items()
                      if k.startswith("BUY_SEED:")) for d in days}
    seed_mix = Counter()
    anim_mix = Counter()
    for d in days:
        for k, v in days[d]["market"].items():
            if k.startswith("BUY_SEED:"):
                seed_mix[k.split(":")[1]] += v
            if k.startswith("BUY_ANIMAL:"):
                anim_mix[k.split(":")[1]] += v
    lines.append("seed-buys/day: " + _timeline(seeds_t))
    lines.append("seed mix: " + _compact(seed_mix))
    anim_t = {d: sum(v for k, v in days[d]["market"].items()
                     if k.startswith("BUY_ANIMAL:")) for d in days}
    lines.append("anim-buys/day: " + _timeline(anim_t))
    lines.append("anim mix: " + _compact(anim_mix))
    wheat_prod = {d: days[d]["market"].get("BUY_PRODUCT:WHEAT", 0)
                  for d in days}
    lines.append("wheat-feed-buys: " + _timeline(wheat_prod))
    sells = Counter()
    rev = 0.0
    for d in days:
        sells.update(days[d]["sell_qty"])
        rev += days[d]["sell_revenue_est"]
    lines.append("sells(qty): " + _compact(sells))
    land_days = sorted({d for d in days
                        for k in days[d]["market"] if "LAND" in k})
    fert_first = min([d for d in days
                      if days[d]["farmer_ops"].get("FERTILIZE")] or [-1])
    coll_first = min([d for d in days
                      if days[d]["hand_ops"].get("COLLECT_FERTILIZER")
                      or days[d]["farmer_ops"].get("COLLECT_FERTILIZER")]
                     or [-1])
    fert_sold = sum(days[d]["sell_qty"].get("FERTILIZER", 0) for d in days)
    melon_days = [d for d in days if days[d]["sell_qty"].get("MELON")]
    lines.append(f"land-days={land_days} fert-first={fert_first} "
                 f"collect-first={coll_first} fert-sold={fert_sold} "
                 f"melon-sell-days={melon_days}")
    lines.append(f"revenue-est={int(rev)} peak-money="
                 f"{int(max(money.values()))} final-money="
                 f"{int(money.get(max(days), 0))}")
    first_buy = {}
    for crop in ("MELON", "STRAWBERRY", "WHEAT", "CARROT"):
        ds = [d for d in days if days[d]["market"].get("BUY_SEED:" + crop)]
        first_buy[crop] = min(ds) if ds else None
    lines.append("seed-first-buy: " + str(first_buy))
    for probe in (0, 5, 11, 19, 25, 29):
        if probe in days:
            herd = sum(days[probe]["animals_end"].values())
            sw = days[probe]["shed_wheat_last"]
            lines.append(f"@d{probe}: plants=" +
                         _compact(Counter(days[probe]["plants_end"])) +
                         " animals=" +
                         _compact(Counter(days[probe]["animals_end"])) +
                         f" shedWHEAT={sw} herd={herd} "
                         f"feed-cov={(sw/herd if herd else None)}")
    moves = work_h = work_f = 0
    for d in days:
        ho = days[d]["hand_ops"]
        fo = days[d]["farmer_ops"]
        moves += sum(v for k, v in ho.items() if k in MOVES) + \
            sum(v for k, v in fo.items() if k in MOVES)
        work_h += sum(v for k, v in ho.items() if k not in MOVES)
        work_f += sum(v for k, v in fo.items() if k not in MOVES)
    tot = (moves + work_h + work_f) or 1
    lines.append(f"labor split: moves={moves} ({100*moves/tot:.0f}%) "
                 f"hand-work={work_h} farmer-work={work_f}")


def main():
    os.makedirs(OUT, exist_ok=True)
    results = []
    lines = []
    for tag, relpath, seat in FILES:
        try:
            res = analyze_file(tag, relpath, seat)
            results.append(res)
            digest_file(res, lines)
        except Exception as exc:
            lines.append(f"[{tag}] FAILED: {exc!r}")
    with open(os.path.join(OUT, "p6_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1)
    with open(os.path.join(OUT, "p6_digest.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
