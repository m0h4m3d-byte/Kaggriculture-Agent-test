"""FORENSIC V18_PLUS s8/s20 DISSECTION (local-only, rule-9 safe).

Paired per-day attribution for the two hostile losses found by the hard gate:
  s8  x KAWASHIGI    delta -$9,050
  s20 x Ryo_Hasegawa delta -$10,388

Hypotheses under test (static analysis, economy.py:821-833 + planner.py:237):
  H-bull : V18_PLUS peak-gate breaks the MILK_BULL d12-20 hold -> sells the
           bull run continuously and floods the reactive market.
  H-end  : planner d25-29 filter drops WATER / COLLECT_FERTILIZER / PLANT /
           BUILD_PASTURE / PLACE while ANIMAL_LAST_BUY_DAY=24 still buys.
  H-land : economy land-buy block d16+ (probably tiny: lands due d6/9/12).

Modes:
  python tools/forensic_v18_plus_s8s20.py CHILD <seed> <arm 0|1> <KAWA|Ryo>
  python tools/forensic_v18_plus_s8s20.py --run   (parent: 4 matches + diff)

Output: tools/out/_forensic_plus.txt (+ _forensic_plus.csv).
"""
import csv
import io
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tools", "out")

CHILD = r'''
import json, os, sys, traceback
ROOT = r"__ROOT__"
for p in (ROOT, os.path.join(ROOT, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
seed, arm, opp = int(sys.argv[2]), sys.argv[3], sys.argv[4]

import engine_server_patch as esp
esp.activate()

PRICE_KEYS = ("WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
              "EGG", "MILK", "WOOL", "FERTILIZER")
WORK_OPS = ("WATER", "HARVEST", "PLANT", "BUILD_PASTURE", "PLACE",
            "COLLECT_FERTILIZER", "CARE", "FEED", "DIG", "FERTILIZE")
daily = {}

def rec(day):
    return daily.setdefault(day, {
        "sold": {}, "hire": 0, "land": 0, "buy_seed": 0, "buy_animal": {},
        "money": None, "money_foe": None, "prices": {}, "shed": {},
        "shops": [], "ops": {}})

def wrap(fn):
    def inner(obs):
        try:
            me = obs["farms"][obs["player"]]
            foe = obs["farms"][1 - obs["player"]]
            day = obs.get("day", 0)
            hour = obs.get("hour", 0)
            d = rec(day)
            if hour == 0 or d["money"] is None:
                d["money"] = round(float(me.get("money", 0)))
                d["money_foe"] = round(float(foe.get("money", 0)))
                pr = obs.get("market", {}).get("prices") or {}
                d["prices"] = {k: pr[k] for k in PRICE_KEYS if k in pr}
                shed = (obs.get("private") or {}).get("shed") or {}
                d["shed"] = {k: v for k, v in shed.items()
                             if isinstance(v, (int, float)) and v}
                d["shops"] = list((obs.get("town") or {}).get(
                    "unlocked_shops") or [])
        except Exception:
            pass
        act = fn(obs)
        try:
            day = obs.get("day", 0)
            d = rec(day)
            for o in ((act or {}).get("market") or []):
                op = o[0]
                if op == "SELL":
                    d["sold"][o[1]] = d["sold"].get(o[1], 0) + int(o[2])
                elif op == "HIRE":
                    d["hire"] += 1
                elif op == "BUY_LAND":
                    d["land"] += 1
                elif op == "BUY_SEED":
                    d["buy_seed"] += int(o[2])
                elif op == "BUY_ANIMAL":
                    d["buy_animal"][o[1]] = d["buy_animal"].get(o[1], 0) + int(o[2])
            for grp in ("farmer", "hands"):
                for a in ((act or {}).get(grp) or []):
                    if isinstance(a, list) and a and a[0] in WORK_OPS:
                        k = a[0]
                        d["ops"][k] = d["ops"].get(k, 0) + 1
        except Exception:
            pass
        return act
    return inner

try:
    os.environ["KAGG_V18_PLUS"] = "1" if arm == "1" else "0"
    import src.main as _mm
    from kaggle_environments import make
    # NOTE 2026-08-29: leader_behavioral_clones/ deleted by owner decision;
    # archived tool - needs clones re-derived from replays (or swap in
    # tests/opponents.py scripted stand-ins) before it can run again.
    if opp == "KAWA":
        from leader_behavioral_clones.KAWASHIGI.agent import agent as clone_fn
    else:
        from leader_behavioral_clones.Ryo_Hasegawa.agent import (
            agent_function as clone_fn)
    _ag = getattr(_mm, "agent", None)
    hasattr(_ag, "reset") and _ag.reset()
    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": seed},
               debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([wrap(_mm.agent_function), clone_fn])
    us = int(env.steps[-1][0].reward or 0)
    them = int(env.steps[-1][1].reward or 0)
    print("@@@" + json.dumps({"ok": True, "seed": seed, "arm": arm,
          "opp": opp, "us": us, "them": them, "days": daily}), flush=True)
except Exception:
    print("@@@" + json.dumps({"ok": False,
          "err": traceback.format_exc()[-500:]}), flush=True)
'''
def run_child(seed, arm, opp, timeout_s=600):
    child_env = {**os.environ,
                 "KAGG_WOOL_HERD_BOOST": "0",
                 "KAGG_PLANT_SLOT_V1": "0",
                 "KAGG_ENGINE_MODE": "off",
                 "PYTHONIOENCODING": "utf-8"}
    tmp = os.path.join(OUT, "_forensic_plus_child.py")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(CHILD.replace("__ROOT__", ROOT))
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, tmp, "CHILD", str(seed), arm, opp],
                           cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=timeout_s, env=child_env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "err": "timeout"}
    for line in (r.stdout or "").splitlines():
        if line.startswith("@@@"):
            payload = json.loads(line[3:])
            payload["secs"] = round(time.time() - t0)
            return payload
    return {"ok": False, "err": (r.stderr or "no @@@ line")[-400:]}


def day_table(res):
    """day -> compact metrics (milk/wool px+sold, cash, land, endgame ops)."""
    rows = {}
    for dstr, d in (res.get("days") or {}).items():
        d0 = int(dstr)
        rows[d0] = {
            "milk_px": d["prices"].get("MILK"),
            "milk_sold": d["sold"].get("MILK", 0),
            "wool_px": d["prices"].get("WOOL"),
            "wool_sold": d["sold"].get("WOOL", 0),
            "cash": d["money"],
            "land": d["land"],
            "water": d["ops"].get("WATER", 0),
            "plant": d["ops"].get("PLANT", 0),
            "build": d["ops"].get("BUILD_PASTURE", 0),
            "place": d["ops"].get("PLACE", 0),
            "cfert": d["ops"].get("COLLECT_FERTILIZER", 0),
        }
    return rows


def main():
    log = io.open(os.path.join(OUT, "_forensic_plus.txt"), "w",
                  encoding="utf-8")
    csv_rows = []

    def P(*a):
        print(*a)
        print(*a, file=log)

    P("=" * 78)
    P("FORENSIC V18_PLUS | paired s8(KAWA) + s20(Ryo) | arm0=OFF arm1=ON")
    P("=" * 78)
    for seed, opp in ((8, "KAWA"), (20, "Ryo")):
        arms = {}
        for arm in ("0", "1"):
            r = run_child(seed, arm, opp)
            tag = "%s s%d arm%s" % (opp, seed, arm)
            if not r.get("ok"):
                P("!! %s FAILED: %s" % (tag, r.get("err")))
                continue
            arms[arm] = r
            P("%-16s ours=$%s foe=$%s (%ss)" % (
                tag, "{:,}".format(r["us"]), "{:,}".format(r["them"]),
                r["secs"]))
            rows = day_table(r)
            for d0 in sorted(rows):
                csv_rows.append({"opp": opp, "seed": seed, "arm": arm,
                                 "day": d0, **rows[d0]})
        if "0" in arms and "1" in arms:
            o, n = day_table(arms["0"]), day_table(arms["1"])
            P("-- milk stream (day: OFF px/sold | ON px/sold) ----------------")
            for d0 in sorted(set(o) | set(n)):
                a, b = o.get(d0, {}), n.get(d0, {})
                if (a.get("milk_sold") or b.get("milk_sold")
                        or d0 in (12, 13, 14, 15, 16, 19, 20)):
                    P("  d%02d  OFF %4s/%5d | ON %4s/%5d" % (
                        d0, a.get("milk_px"), a.get("milk_sold", 0),
                        b.get("milk_px"), b.get("milk_sold", 0)))
            P("-- endgame ops d25-29 (OFF vs ON) ---------------------------")
            for key in ("water", "plant", "build", "place", "cfert"):
                P("  %-6s OFF=%3d ON=%3d" % (
                    key, sum(o.get(d, {}).get(key, 0) for d in range(25, 30)),
                    sum(n.get(d, {}).get(key, 0) for d in range(25, 30))))
            P("-- land buys: OFF d%s | ON d%s" % (
                [d for d in sorted(o) if o[d]["land"]],
                [d for d in sorted(n) if n[d]["land"]]))
            P("-- DELTA (ON-OFF): %s" % "{:+,}".format(
                arms["1"]["us"] - arms["0"]["us"]))
            P("")
    with io.open(os.path.join(OUT, "_forensic_plus.csv"), "w", newline="",
                 encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(csv_rows[0].keys()))
        w.writeheader()
        w.writerows(csv_rows)
    P("CSV: tools/out/_forensic_plus.csv")
    P("DONE")
    log.close()


if __name__ == "__main__":
    main()