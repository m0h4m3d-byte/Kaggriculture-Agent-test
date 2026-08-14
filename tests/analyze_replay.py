"""
analyze_replay.py - Compact strategic digest of Kaggriculture replay JSON files.

Unlike a raw JSON dump, this prints only an aggregated per-day summary
(farmer actions, market orders, money, hires, field buildout) plus an
end-of-match totals block.  Use it on large `kaggle competitions replay`
files without burning through context tokens.

Usage:
    python analyze_replay.py replays/*.json
    python analyze_replay.py replays/win.json replays/loss.json --totals-only
"""

import glob
import json
import os
import sys
from collections import Counter, defaultdict

# Order types we care about aggregating.
SELL_OPS = {"SELL"}
BUY_SEED_OPS = {"BUY_SEED"}
BUY_ANIM_OPS = {"BUY_ANIMAL"}
BUY_PROD_OPS = {"BUY_PRODUCT"}

def _fmt_counter(counter, cap=8):
    """Counter -> 'KEY=n,KEY=n' (top `cap`, skipping zeros), or ''."""
    items = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:cap]
    return ",".join(f"{k}={v}" for k, v in items if v)


MOVE_OPS = {"NORTH", "SOUTH", "EAST", "WEST"}
OP_ALIAS = {"COLLECT_FERTILIZER": "COLLF", "BUILD_COOP": "COOP",
            "BUILD_PASTURE": "PAST"}
MOVE_GROUP = "MOVE"


def _compact_actions(counter, cap=8):
    """Compact action summary like 'HARV=12,WATER=9,MOVE=30'."""
    moves = sum(counter.get(op, 0) for op in MOVE_OPS)
    out = counter.copy()
    for op in MOVE_OPS:
        out.pop(op, None)
    grouped = {}
    for k, v in out.items():
        if v:
            grouped[OP_ALIAS.get(k, k[:4].upper())] = v
    if moves:
        grouped[MOVE_GROUP] = moves
    parts = [f"{k}={v}" for k, v in
             sorted(grouped.items(), key=lambda kv: (-kv[1], kv[0]))[:cap]]
    return ",".join(parts)


def _parse_step(st):
    """Extract observation/action dicts from one step entry."""
    obs = (st or {}).get("observation") or {}
    act = (st or {}).get("action") or {}
    return obs, act


def analyze(path, totals_only=False):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    cfg = data.get("configuration", {})
    steps = data.get("steps") or []
    rewards = data.get("rewards") or []
    statuses = data.get("statuses") or []
    n = len(rewards)

    print("=" * 110)
    print(f"FILE : {os.path.basename(path)}   id={data.get('id')!r}")
    print(f"title: {data.get('title')}   steps={len(steps)}   n_players={n}")
    print(f"cfg  : board={cfg.get('boardSize')} tpd={cfg.get('turnsPerDay')} "
          f"steps={cfg.get('episodeSteps')} startMoney={cfg.get('startingMoney')} "
          f"townCenter={cfg.get('townCenterSellInterval')} shopEvery={cfg.get('townShopSellInterval')} "
          f"shopUnlock={cfg.get('townShopUnlockInterval')} shedCap={cfg.get('shedCapacity')} "
          f"weedChance={cfg.get('weedSpawnChance')}")
    print(f"final: rewards={['%s' % int(r) if isinstance(r, (int, float)) else r for r in rewards]} "
          f"statuses={statuses}")
    if n == 0:
        return

    # ---- Market price series (shared): first / last / min / max per product ----
    price_first, price_last, price_min, price_max = {}, {}, {}, {}
    for st in steps:
        if not st:
            continue
        obs = (st[0] or {}).get("observation") or {}
        prices = (obs.get("market") or {}).get("prices") or {}
        for prod, price in prices.items():
            price_first.setdefault(prod, price)
            price_last[prod] = price
            price_min[prod] = min(price_min.get(prod, price), price)
            price_max[prod] = max(price_max.get(prod, price), price)
    print("prices (first->last, min, max):")
    for prod in sorted(price_first):
        print(f"   {prod:<12} {price_first[prod]:>4} -> {price_last.get(prod):>4}"
              f"   [min {price_min.get(prod)}, max {price_max.get(prod)}]")

    if PRICE_TRACE:
        day_prices = defaultdict(dict)  # day -> product -> price (first seen)
        for st in steps:
            if not st:
                continue
            obs = (st[0] or {}).get("observation") or {}
            day = obs.get("day", 0) or 0
            prices = (obs.get("market") or {}).get("prices") or {}
            for prod, price in prices.items():
                if prod in PRICE_TRACE and prod not in day_prices[day]:
                    day_prices[day][prod] = price
        print(f"price trace per day ({', '.join(PRICE_TRACE)}):")
        for d in sorted(day_prices):
            row = " ".join(f"{prod}={day_prices[d].get(prod)}" for prod in PRICE_TRACE)
            print(f"   d{d:02d} {row}")

    for p in range(n):
        day_orders = defaultdict(Counter)   # day -> Counter of aggregated orders
        day_actions = defaultdict(Counter)  # day -> Counter of unit ops
        day_money = {}                       # day -> money at hour 0
        day_hands = {}                       # day -> # hands
        day_quads = {}                       # day -> unlocked quadrants
        day_crops = {}                       # day -> Counter of planted crop tiles
        day_animals = {}                     # day -> Counter of animal tiles
        day_empty = {}                       # day -> count of None tiles
        last_money = 0

        tot_sell = Counter()
        tot_seed = Counter()
        tot_anim = Counter()
        tot_prod = Counter()
        tot_hires = 0
        tot_land = 0
        sell_rev = 0.0

        for st in steps:
            if not st:
                continue
            obs, act = _parse_step(st[p] if p < len(st) else None)
            day = obs.get("day", 0) or 0
            hour = obs.get("hour", 0) or 0
            farms = obs.get("farms") or []
            me = farms[p] if p < len(farms) else {}

            if hour == 0:
                day_money[day] = me.get("money", last_money)
                day_hands[day] = len(me.get("hands") or [])
                day_quads[day] = len(me.get("unlocked_quadrants") or [])
                # tile census at the start of each day
                tiles_raw = me.get("tiles") or []
                crop_c = Counter()
                anim_c = Counter()
                empty = 0
                for row in tiles_raw:
                    for t in row:
                        if isinstance(t, dict):
                            kind = t.get("kind")
                            if kind == "PLANT":
                                crop_c[t.get("crop")] += 1
                            elif "animal" in t and t.get("animal"):
                                anim_c[t.get("animal")] += 1
                        elif t is None:
                            empty += 1
                if crop_c or anim_c or empty:
                    day_crops[day] = crop_c
                    day_animals[day] = anim_c
                    day_empty[day] = empty

            act_market = act.get("market") or []
            for o in act_market:
                if not isinstance(o, list) or not o:
                    continue
                op = o[0]
                qty = o[2] if len(o) >= 3 else 1
                if op in SELL_OPS:
                    tag = f"S:{o[1]}"
                    day_orders[day][tag] += qty
                    tot_sell[o[1]] += qty
                    prices = (obs.get("market") or {}).get("prices") or {}
                    sell_rev += qty * prices.get(o[1], 0)
                elif op in BUY_SEED_OPS:
                    tag = f"SEED:{o[1]}"
                    day_orders[day][tag] += qty
                    tot_seed[o[1]] += qty
                elif op in BUY_ANIM_OPS:
                    tag = f"AN:{o[1]}"
                    day_orders[day][tag] += qty
                    tot_anim[o[1]] += qty
                elif op in BUY_PROD_OPS:
                    tag = f"BUY:{o[1]}"
                    day_orders[day][tag] += qty
                    tot_prod[o[1]] += qty
                elif op == "HIRE":
                    day_orders[day]["HIRE"] += 1
                    tot_hires += 1
                elif op == "BUY_LAND":
                    day_orders[day]["LAND"] += 1
                    tot_land += 1
                else:
                    day_orders[day][op] += 1

            unit_actions = ([act.get("farmer")] if act.get("farmer") else []) + \
                           [h for h in (act.get("hands") or [])]
            for ua in unit_actions:
                if isinstance(ua, list) and ua:
                    day_actions[day][ua[0]] += 1

            last_money = me.get("money", last_money)

        # ---------------- per-day table ----------------
        print(f"\n--- PLAYER {p}  (end money {last_money:.0f}) "
              f"hires_total={tot_hires} land={tot_land} ---")
        if totals_only:
            print(_summary_block(tot_seed, tot_anim, tot_prod, tot_sell, sell_rev))
            continue
        for d in range(max(30, max((day_money or {0: 0}).keys()) + 1)):
            acts = _compact_actions(day_actions.get(d, Counter()))
            orders = _fmt_counter(day_orders.get(d, Counter()))
            crops = _fmt_counter(day_crops.get(d, Counter()))
            animals = _fmt_counter(day_animals.get(d, Counter()))
            bits = [f"d{d:02d}",
                    f"${int(day_money.get(d, 0)):>5d}",
                    f"H{day_hands.get(d, 0)}",
                    f"Q{day_quads.get(d, 0)}"]
            if crops:
                bits.append(f"[{crops}]")
            if animals:
                bits.append(f"anim{{{animals}}}")
            if acts:
                bits.append(f"act{{{acts}}}")
            if orders:
                bits.append(f"mkt{{{orders}}}")
            if len(bits) > 4 or turns_of_interest(d):
                print(" ".join(bits))
        print(_summary_block(tot_seed, tot_anim, tot_prod, tot_sell, sell_rev))


def turns_of_interest(d):
    return False


def _summary_block(tot_seed, tot_anim, tot_prod, tot_sell, sell_rev):
    parts = []
    if tot_seed:
        parts.append("SEEDS  " + ", ".join(f"{k}*{v}" for k, v in tot_seed.items()))
    if tot_anim:
        parts.append("ANIMALS " + ", ".join(f"{k}*{v}" for k, v in tot_anim.items()))
    if tot_prod:
        parts.append("BUY-PRODUCT " + ", ".join(f"{k}*{v}" for k, v in tot_prod.items()))
    if tot_sell:
        parts.append("SOLD " + ", ".join(f"{k}*{v}" for k, v in tot_sell.items()))
    if sell_rev:
        parts.append(f"~REVENUE(current prices)={int(sell_rev)}")
    return "   TOTALS | " + " | ".join(parts) if parts else "   TOTALS | (no trade)"


def _cleanup_replays(keep_last: int):
    """Delete all replay JSONs in replays/ except the newest `keep_last`.
    Old ladder replays go stale - rotate them periodically so analysis
    always reflects the current opponent pool (user rule)."""
    pattern = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "replays", "*.json")
    files = sorted(glob.glob(pattern))
    deleted = 0
    for f in files[:-keep_last] if len(files) > keep_last else []:
        try:
            os.remove(f)
            deleted += 1
            print(f"🗑️  Deleted stale replay: {os.path.basename(f)}")
        except Exception:
            pass
    if deleted:
        print(f"🧹 Replay rotation: {deleted} old file(s) removed, "
              f"keeping the newest {min(keep_last, len(files))}.")
    return deleted


PRICE_TRACE = []  # set via --prices P1,P2,.. ; prints shared market price per day


def main(argv):
    if "--clean" in argv:
        n = int(argv[argv.index("--clean") + 1]) if len(argv) > argv.index("--clean") + 1 else 2
        _cleanup_replays(n)
    global PRICE_TRACE
    if "--prices" in argv:
        idx = argv.index("--prices")
        if len(argv) > idx + 1:
            PRICE_TRACE = [p.strip() for p in argv[idx + 1].split(",") if p.strip()]
    globs = [g for a in argv for g in glob.glob(a) if not a.startswith("--")]
    totals_only = "--totals-only" in argv
    if not globs:
        sys.stderr.write("no replay files matched\nusage: python analyze_replay.py replays/*.json [--totals-only]\n")
        return 1
    for i, path in enumerate(sorted(set(globs))):
        try:
            analyze(path, totals_only=totals_only)
        except Exception as exc:  # keep going across files
            print(f"\n!! failed on {path}: {exc!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))