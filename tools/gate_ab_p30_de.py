"""P30 PAIRED A/B GATE - BATCH-V19 STEP 3 candidate KAGG_DECISION_ENGINE.

Clone of the canonical tools/gate_ab_p30.py protocol (stock LOCAL engine
curves, starter bot opponent, seeds 1..30, one isolated subprocess per
match). The two arms differ ONLY in KAGG_ENGINE_MODE: deoff vs deauto.
WOOL_HERD_BOOST stays at its default so the engine mode is the SOLE
manipulated variable.

PASS conditions (both required, identical to the house bar):
  * paired mean delta (AUTO - OFF) >= +$500
  * paired worst-seed delta        >= -$2k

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

ARMS = [("deoff", "off"), ("deauto", "auto")]
TAGS = {"deoff": "OFF", "deauto": "AUTO"}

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


def run_one(seed, arm_name, arm_value, turns, timeout_s):
    """One isolated subprocess match vs the starter bot."""
    env_child = {**os.environ,
                 "KAGG_ENGINE_MODE": arm_value,
                 "PYTHONIOENCODING": "utf-8"}
    tmp = os.path.join(ROOT, "_p30_de_match_tmp.py")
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
    if us is None:
        print("seed %3d %s: ERROR %s (%.0fs)"
              % (seed, TAGS[arm_name], err[:70], dt), flush=True)
    else:
        print("seed %3d %s: $%8s [%s] (%.0fs)"
              % (seed, TAGS[arm_name], f"{us:,}",
                 "W" if us > them else "L", dt), flush=True)
    return {"seed": seed, "ours": us, "foe": them, "secs": dt,
            "error": err}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--turns", type=int, default=720)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--csv", default=os.path.join(ROOT, "tools", "out",
                                                  "gate_ab_p30_de.csv"))
    args = ap.parse_args()
    seeds = list(range(args.start, args.start + args.seeds))

    print("=" * 70, flush=True)
    print("CANONICAL P30 PAIRED A/B | KAGG_ENGINE_MODE off-vs-auto | "
          "seeds %d..%d | stock engine | starter opponent"
          % (args.start, args.start + args.seeds - 1), flush=True)
    print("=" * 70, flush=True)

    table = {name: {} for name, _ in ARMS}
    for arm_name, arm_val in ARMS:
        print("-- arm %s (mode=%s)" % (arm_name.upper(), arm_val),
              flush=True)
        for seed in seeds:
            row = run_one(seed, arm_name, arm_val, args.turns, args.timeout)
            table[arm_name][seed] = row

    deltas = []
    n_err = 0
    print("\n-- PAIRED DELTAS (deauto - deoff)", flush=True)
    for seed in seeds:
        b = table["deoff"][seed]
        c = table["deauto"][seed]
        if b["ours"] is None or c["ours"] is None:
            n_err += 1
            continue
        d = c["ours"] - b["ours"]
        deltas.append(d)
        print("seed %3d: %8s -> %8s  delta %+6d  %s"
              % (seed, f"{b['ours']:,}", f"{c['ours']:,}", d,
                 "*" if d else "="), flush=True)

    print("\n" + "=" * 70, flush=True)
    if not deltas:
        print("NO COMPLETE PAIRS - see per-seed errors above", flush=True)
        return

    def mean_of(nm):
        vals = [table[nm][s]["ours"] for s in seeds
                if table[nm][s]["ours"] is not None]
        return statistics.mean(vals) if vals else 0

    def wins_of(nm):
        return sum(1 for s in seeds
                   if table[nm][s]["ours"] is not None
                   and table[nm][s]["ours"] > table[nm][s]["foe"])

    moved = sum(1 for d in deltas if d)
    mean_d = statistics.mean(deltas)
    med_d = statistics.median(deltas)
    worst_d = min(deltas)
    best_d = max(deltas)
    cond_mean = mean_d >= 500
    cond_worst = worst_d >= -2000
    cond_wins = all(wins_of(nm) == len(seeds) for nm, _ in ARMS)
    lines = (
        f"pairs complete : {len(deltas)}/{len(seeds)}"
        + ("" if n_err == 0 else f"  ({n_err} ERRORED)"),
        f"paired mean    : ${mean_d:+,.0f}   (bar >= +$500) -> "
        + ("PASS" if cond_mean else "FAIL"),
        f"paired median  : ${med_d:+,.0f}",
        f"paired worst   : ${worst_d:+,}   (bar >= -$2k) -> "
        + ("PASS" if cond_worst else "FAIL"),
        f"paired best    : ${best_d:+,}",
        f"seeds moved    : {moved}/{len(deltas)}",
    )
    for line in lines + tuple(
        f"{nm.upper()} vs starter: mean ${mean_of(nm):,.0f} | wins "
        f"{wins_of(nm)}/{len(seeds)}" for nm, _ in ARMS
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
                rows.append(dict(arm=arm_name, **table[arm_name][s]))
        with io.open(args.csv, "w", newline="", encoding="utf-8") as fh:
            wtr = csv.DictWriter(fh, fieldnames=cols,
                                 extrasaction="ignore")
            wtr.writeheader()
            wtr.writerows(rows)
        print("CSV written: %s" % args.csv, flush=True)


if __name__ == "__main__":
    main()

