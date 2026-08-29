"""kaggriculture replay forensic extractor.
Usage: python tools/kg_replay_forensic.py <replay.json>
Per-day behavior ledger for BOTH agents + totals + price path. Read-only.
"""
import json, sys, io
from collections import Counter, defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
PATH = sys.argv[1]

with open(PATH, "r", encoding="utf-8") as f:
    d = json.load(f)

steps = d["steps"]
cfg = d["configuration"]
tpd = cfg.get("turnsPerDay", 24)
teams = d["info"]["TeamNames"]
finals = d.get("rewards") or [a.get("reward") for a in steps[-1]]
print(f"EPISODE {d['info']['EpisodeId']}  TEAMS {teams}  SEED {d['info'].get('seed')}")
print(f"steps={len(steps)} days={len(steps)//tpd}  FINAL rewards={finals}  status={d['statuses']}")

FIELD_OPS = {"WATER", "HARVEST", "FERTILIZE", "CARE", "FEED", "COLLECT_FERTILIZER",
             "BUILD_PASTURE", "BUILD_COOP", "DIG", "PLACE", "PICKUP"}


def parse_market(orders, agg):
    for o in orders:
        if not o:
            continue
        op = o[0]
        if op == "HIRE":
            agg["hire"] += 1
        elif op == "BUY_SEED" and len(o) >= 3:
            agg["seed:" + str(o[1])] += int(o[2])
        elif op == "BUY_PRODUCT" and len(o) >= 3:
            agg["prodbuy:" + str(o[1])] += int(o[2])
        elif op == "BUY_ANIMAL" and len(o) >= 3:
            agg["animal:" + str(o[1])] += int(o[2])
        elif op == "SELL" and len(o) >= 3:
            agg["SELL:" + str(o[1])] += int(o[2])
        elif op == "BUY_LAND":
            agg["buyl"] += 1


def parse_field(ops_list, agg):
    for o in ops_list:
        if not o:
            continue
        op = o[0]
        if op == "PLANT" and len(o) >= 2:
            agg["plant:" + str(o[1])] += 1
        elif op in FIELD_OPS:
            agg[op.lower()] += 1


def locked_count(tiles):
    return sum(1 for row in tiles for t in row if t == "LOCKED")


ndays = len(steps) // tpd
per = [defaultdict(Counter) for _ in range(2)]
money = [dict() for _ in range(2)]
unlocked = [dict() for _ in range(2)]
shedtot = [dict() for _ in range(2)]

for t, row in enumerate(steps):
    day = t // tpd
    for p, ag in enumerate(row):
        a = ag.get("action") or {}
        agg = per[p][day]
        parse_market(a.get("market") or [], agg)
        parse_field([a.get("farmer")] if a.get("farmer") else [], agg)
        parse_field(a.get("hands") or [], agg)
        if (t + 1) % tpd == 0 or t == len(steps) - 1:
            obs = ag.get("observation") or {}
            farms = obs.get("farms") or [None, None]
            if farms[p]:
                money[p][day] = farms[p].get("money")
                tiles = farms[p].get("tiles") or []
                if tiles:
                    unlocked[p][day] = 100 - locked_count(tiles)
            priv = obs.get("private") or {}
            sh = priv.get("shed")
            if isinstance(sh, dict):
                shedtot[p][day] = sum(v for v in sh.values() if isinstance(v, (int, float)))
            elif isinstance(sh, list):
                shedtot[p][day] = sum(
                    it.get("count", 1) if isinstance(it, dict) else 1 for it in sh)

# ---- per-day table ----
for p in range(2):
    print("\n===== AGENT %d : %s =====" % (p, teams[p]))
    print("day |    money | unlock | shed | hire | plants                    | field ops                        | market buys/sells")
    for day in range(ndays):
        agg = per[p].get(day, {})
        m = money[p].get(day, "")
        ul = unlocked[p].get(day, "")
        st = shedtot[p].get(day, "")
        plants = " ".join("%s:%d" % (k.split(":", 1)[1], v) for k, v in sorted(agg.items()) if k.startswith("plant:"))
        field = " ".join("%s:%d" % (k, v) for k, v in sorted(agg.items())
                         if not k.startswith(("plant:", "seed:", "prodbuy:", "animal:", "SELL:")))
        mkt = " ".join("%s:%d" % (k, v) for k, v in sorted(agg.items())
                       if k.startswith(("seed:", "prodbuy:", "animal:", "SELL:")))
        st = shedtot[p].get(day, "")
        print("%3d | %8s | %4s/%3s | %4s | %-25s | %-32s | %s" % (
            day, m, ul, st if st != "" else "-",
            agg.get("hire", 0), plants[:25], field[:32], mkt))

# ---- totals ----
print("\n===== TOTALS (30 days) =====")
for p in range(2):
    tot = Counter()
    for day in range(ndays):
        tot.update(per[p].get(day, {}))
    print("\nAGENT %d %s  finalMoney=%s  finalReward=%s" % (p, teams[p], money[p].get(ndays - 1), finals[p]))
    print("  HIRE total=%d  BUY_LAND total=%d" % (tot.get("hire", 0), tot.get("buyl", 0)))
    for pre, label in (("seed:", "seeds"), ("animal:", "animals"), ("prodbuy:", "prod-buys"), ("SELL:", "sells")):
        items = {k.split(":", 1)[1]: v for k, v in tot.items() if k.startswith(pre)}
        print("  %s: %s" % (label, items))
    for op in ("water", "harvest", "fertilize", "care", "feed", "collect_fertilizer",
               "build_pasture", "build_coop", "dig", "place", "pickup"):
        if tot.get(op):
            print("  %s = %d" % (op, tot[op]))

# ---- price path key days ----
print("\n===== MARKET PRICES / SHOPS (day-start) =====")
for day in (0, 6, 12, 18, 24, 29):
    row = steps[day * tpd][1].get("observation") or {}
    m = row.get("market", {})
    town = (row.get("town") or {}).get("unlocked_shops")
    print(" day%2d shops=%s prices=%s" % (day, town, json.dumps(m.get("prices", {}))[:400]))