"""CANONICAL P30 PAIRED A/B GATE (generic KAGG_* flag).

2026-08-30 audit cleanup: this gate was originally built for the BATCH-V19
candidate KAGG_WOOL_HERD_BOOST, which was archived (gate RED) and REMOVED from
src/economy.py. The harness survives as the GENERAL paired gate: pick any
live KAGG_* flag via --flag (default: KAGG_SENTINEL_MELON_FLOOR, the only
remaining promoted but still gated flag).

Executed exactly in the repo-proven p12_full_30seed.py world (stock LOCAL
engine curves, starter bot opponent, seeds 1..30) but made PAIRED: every seed
plays twice - BASE (flag=0) and ON (flag=--onval) - each in an isolated
subprocess.

PASS conditions (both required):
  * paired mean delta (ON-BASE) >= +$500
  * paired worst-seed delta      >= -$2k

Stock-engine rationale (measured, AI_CONTEXT server-curve section): the 30-seed
starter gate is provably hinge-insensitive (server-curve re-run was bit-equal),
so local canonical numbers stay comparable to the historical baselines.

Local-only. NO push, NO Kaggle upload without owner approval (rule 9).
"""

import argparse
import csv
import io
import json
import os
import statistics
import subprocess
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 2026-08-29: generalized flag injection (MELON_FLOOR promotion round).
# FLAG_NAME lets any KAGG_* flag be gated via --flag; --onval carries the
# ON-arm value because float flags (KAGG_SENTINEL_MELON_FLOOR) need a real
# price threshold (documented value: 100), not the boolean "1".
# 2026-08-30 audit: default switched from the archived WOOL_HERD_BOOST
# (gate RED, removed from src/economy.py) to the only remaining promoted
# flag we still gate: KAGG_SENTINEL_MELON_FLOOR (ON-arm value 100).
FLAG_NAME = "KAGG_SENTINEL_MELON_FLOOR"

ARMS = [("base", "0"), ("boost", "100")]

CHILD = r'''
import sys, json, traceback
sys.path.insert(0, r"{root}")
try:
    from src.main import agent_function as fn
    import src.main as mm
    _ag = getattr(mm, "agent", None)
    hasattr(_ag, "reset") and _ag.reset()
    from kaggle_environments import make
    env = make("kaggriculture",
               configuration={{"episodeSteps": {turns}, "seed": {seed}}},
               debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = {seed}
    env.run([fn, "starter"])
    us = int(env.steps[-1][0].reward or 0)
    them = int(env.steps[-1][1].reward or 0)
    print("@@@" + json.dumps({{"ok": True, "us": us, "them": them}}))
except Exception:
    print("@@@" + json.dumps(
        {{"ok": False, "err": traceback.format_exc()[-400:]}}))
'''


def run_one(seed, arm_value, turns, timeout_s):
    """One isolated subprocess match vs the starter bot."""
    env_child = {**os.environ,
                 FLAG_NAME: arm_value,
                 "PYTHONIOENCODING": "utf-8"}
    tmp = os.path.join(ROOT, "_p30_match_tmp.py")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(CHILD.format(root=ROOT, turns=turns, seed=seed))
    t0 = time.time()
    us = them = None
    err = ""
    try:
        r = subprocess.run([sys.executable, tmp], cwd=ROOT,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=timeout_s, env=env_child)
        for line in (r.stdout or "").splitlines():
            if line.startswith("@@@"):
                payload = json.loads(line[3:])
                if payload.get("ok"):
                    us, them = payload["us"], payload["them"]
                else:
                    err = payload.get("err", "?")
        if us is None and not err:
            err = ((r.stderr or "")[-300:] or "no @@ marker")
    except subprocess.TimeoutExpired:
        err = "timeout>%ds" % timeout_s
    except Exception:  # noqa: BLE001
        err = traceback.format_exc()[-300:]
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    dt = round(time.time() - t0, 1)
    tag = "%-5s" % ("BASE" if arm_value == "0" else "BOOST")
    if us is None:
        print("seed %3d %s: ERROR %s (%.0fs)" % (seed, tag, err[:70], dt),
              flush=True)
    else:
        print("seed %3d %s: $%8s [%s] (%.0fs)"
              % (seed, tag, f"{us:,}",
                 "W" if us > them else "L", dt), flush=True)
    return {"seed": seed, "ours": us, "foe": them, "secs": dt,
            "error": err}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--turns", type=int, default=720)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--csv", default="")
    ap.add_argument("--flag", default="KAGG_SENTINEL_MELON_FLOOR",
                    help="KAGG_* env flag to gate (paired A/B)")
    ap.add_argument("--onval", default="1",
                    help="flag-ON arm value; float flags need a real "
                         "threshold (e.g. 100 for KAGG_SENTINEL_MELON_FLOOR)")
    args = ap.parse_args()
    global FLAG_NAME
    FLAG_NAME = args.flag
    ARMS[1] = ("boost", args.onval)
    seeds = list(range(args.start, args.start + args.seeds))

    print("=" * 70, flush=True)
    print("CANONICAL P30 PAIRED A/B | %s | "
          "seeds %d..%d | stock engine | starter opponent"
          % (FLAG_NAME, args.start, args.start + args.seeds - 1), flush=True)
    print("=" * 70, flush=True)

    table = {"base": {}, "boost": {}}
    for arm_name, arm_val in ARMS:
        print("-- arm %s (flag=%s)" % (arm_name.upper(), arm_val), flush=True)
        for seed in seeds:
            row = run_one(seed, arm_val, args.turns, args.timeout)
            table[arm_name][seed] = row

    deltas = []
    n_err = 0
    print("\n-- PAIRED DELTAS (BOOST - BASE)", flush=True)
    for seed in seeds:
        b = table["base"][seed]
        c = table["boost"][seed]
        if b["ours"] is None or c["ours"] is None:
            n_err += 1
            continue
        d = c["ours"] - b["ours"]
        deltas.append(d)
        print("seed %3d: %8s -> %8s  delta %+6d  %s"
              % (seed, f"{b['ours']:,}", f"{c['ours']:,}", d,
                 "*" if d else "="), flush=True)

    print("\n" + "=" * 70, flush=True)
    if deltas:
        moved = sum(1 for d in deltas if d)
        mean_d = statistics.mean(deltas)
        med_d = statistics.median(deltas)
        worst_d = min(deltas)
        best_d = max(deltas)
        base_mean = statistics.mean(table["base"][s]["ours"]
                                    for s in seeds
                                    if table["base"][s]["ours"] is not None)
        boost_mean = statistics.mean(table["boost"][s]["ours"]
                                     for s in seeds
                                     if table["boost"][s]["ours"] is not None)
        base_wins = sum(1 for s in seeds
                        if table["base"][s]["ours"] is not None
                        and table["base"][s]["ours"] > table["base"][s]["foe"])
        boost_wins = sum(1 for s in seeds
                         if table["boost"][s]["ours"] is not None
                         and table["boost"][s]["ours"]
                         > table["boost"][s]["foe"])
        cond_mean = mean_d >= 500
        cond_worst = worst_d >= -2000
        cond_wins = (base_wins == len(seeds) and boost_wins == len(seeds))
        for line in (
            f"pairs complete : {len(deltas)}/{len(seeds)}"
            + ("" if n_err == 0 else f"  ({n_err} ERRORED)"),
            f"paired mean    : ${mean_d:+,.0f}   (bar >= +$500) -> "
            + ("PASS" if cond_mean else "FAIL"),
            f"paired median  : ${med_d:+,.0f}",
            f"paired worst   : ${worst_d:+,}   (bar >= -$2k) -> "
            + ("PASS" if cond_worst else "FAIL"),
            f"paired best    : ${best_d:+,}",
            f"seeds moved    : {moved}/{len(deltas)}",
            f"BASE  vs starter: mean ${base_mean:,.0f} | wins "
            f"{base_wins}/{len(seeds)}",
            f"BOOST vs starter: mean ${boost_mean:,.0f} | wins "
            f"{boost_wins}/{len(seeds)}",
        ):

            print(line, flush=True)
        verdict = ("GREEN" if (cond_mean and cond_worst and cond_wins
                               and n_err == 0) else "RED")
        print("VERDICT: %s" % verdict, flush=True)

        if args.csv:
            os.makedirs(os.path.dirname(os.path.abspath(args.csv)),
                        exist_ok=True)
            cols = ["arm", "seed", "ours", "foe", "secs", "error"]
            rows = []
            for arm_name, _ in ARMS:
                for s in seeds:
                    r = dict(arm=arm_name, **table[arm_name][s])
                    rows.append(r)
            with io.open(args.csv, "w", newline="",
                         encoding="utf-8") as fh:
                wtr = csv.DictWriter(fh, fieldnames=cols,
                                     extrasaction="ignore")
                wtr.writeheader()
                wtr.writerows(rows)
            print("CSV written: %s" % args.csv, flush=True)
    else:
        print("NO COMPLETE PAIRS - see per-seed errors above", flush=True)


if __name__ == "__main__":
    main()

