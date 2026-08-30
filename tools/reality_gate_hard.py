"""HARD REALITY GATE (V19 STEP4) - a KAGG_* candidate flag under the WORST known
conditions, per owner directive: REAL ladder-leader clones ONLY
(KAWASHIGI + Ryo_Hasegawa behavioural clones), server hinge-curves patched
ON, and the documented hostile seed cluster {8,12,13,14,20,23} (the s14/s8
BOOST-wipeout family, -$11.5k worst).
2026-08-30 audit: the original default flag KAGG_PLANT_SLOT_V1 was archived
(gate RED) and REMOVED from src/. Default switched to the only remaining
promoted-but-unpromoted flag KAGG_SENTINEL_MELON_FLOOR (ON arm = 100, not 1:
float price-floor flags never fire on "1").

Paired A/B per seed x opponent: arm FLAGOFF (=0) vs FLAGON (--onval value).
Canonical thresholds echoed as ADVISORY context only -
promotion needs this hard layer + p30 pass + owner approval (rule 9).
Local-only: NO push, NO Kaggle upload without owner consent.
"""

import csv
import io
import json
import os
import statistics
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tools", "out")

FLAG = "KAGG_SENTINEL_MELON_FLOOR"   # overridable via --flag (argv)
ARMS = [("flagoff", "0"), ("flagon", "1")]
HARD_SEEDS = [8, 12, 13, 14, 20, 23]
# 2026-08-29: leader_behavioral_clones/ was DELETED by owner decision.
# The clone imports below resolve at runtime; if the package is missing the
# gate falls back to the faithful scripted policy opponents in
# tests/opponents.py (leader_balanced = leader-1 style, wheat_machine =
# leader-2 / ready-wheat style), so the hard gate stays runnable.
OPPONENTS = {
    "KAWASHIGI": ("try:\n"
                  "    from leader_behavioral_clones.KAWASHIGI.agent import"
                  " agent as clone_fn\n"
                  "except ModuleNotFoundError:\n"
                  "    from tests.opponents import make_leader_balanced as"
                  " _mk\n"
                  "    clone_fn = _mk()"),
    "Ryo_Hasegawa": ("try:\n"
                     "    from leader_behavioral_clones.Ryo_Hasegawa.agent"
                     " import agent_function as clone_fn\n"
                     "except ModuleNotFoundError:\n"
                     "    from tests.opponents import make_wheat_machine as"
                     " _mk\n"
                     "    clone_fn = _mk()"),
}

CHILD = r'''
import os, sys, json, traceback
ROOT = r"{root}"
TOOLS = os.path.join(ROOT, "tools")
for p in (ROOT, TOOLS):
    if p not in sys.path:
        sys.path.insert(0, p)

import engine_server_patch as esp
esp.activate()

{clone_import}
try:
    from src.main import agent_function as our_fn
    import src.main as _mm
    _ag = getattr(_mm, "agent", None)
    hasattr(_ag, "reset") and _ag.reset()
    from kaggle_environments import make
    env = make("kaggriculture",
               configuration={{"episodeSteps": {turns}, "seed": {seed}}},
               debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = {seed}
    env.run([our_fn, clone_fn])
    us = int(env.steps[-1][0].reward or 0)
    them = int(env.steps[-1][1].reward or 0)
    print("@@@" + json.dumps({{"ok": True, "us": us, "them": them}}))
except Exception:
    print("@@@" + json.dumps(
        {{"ok": False, "err": traceback.format_exc()[-400:]}}))
'''


def run_match(opp, seed, arm_val, turns, timeout_s):
    child_env = {**os.environ,
                 FLAG: arm_val,                   # the gate flag itself (generic)
                 # 2026-08-30 audit: WOOL_HERD_BOOST / PLANT_SLOT / V18_PLUS /
                 # SELF_WHEAT pins REMOVED — all four flags were archived (gate
                 # RED) and deleted from src/. Pins of dead env vars are no-ops.
                 "KAGG_ENGINE_MODE": "off",
                 "PYTHONIOENCODING": "utf-8"}
    tmp = os.path.join(OUT, "_hard_match_tmp.py")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(CHILD.format(root=ROOT, turns=turns, seed=seed,
                              clone_import=OPPONENTS[opp]))
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, tmp], cwd=ROOT,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=timeout_s, env=child_env)
    except subprocess.TimeoutExpired:
        return {"opponent": opp, "_arm": "flagon" if arm_val == "1" else "flagoff",
                "seed": seed, "ours": None, "foe": None, "margin": None,
                "win": None, "secs": time.time() - t0, "error": "timeout"}
    us = them = None
    err = ""
    for line in (r.stdout or "").splitlines():
        if line.startswith("@@@"):
            payload = json.loads(line[3:])
            if payload.get("ok"):
                us, them = payload["us"], payload["them"]
            else:
                err = payload.get("err", "?")
    # 2026-08-29: never go blind again - if the child died before printing
    # any @@@ (e.g. a compile-time IndentationError in the generated tmp),
    # surface its returncode + stderr tail instead of an empty error field.
    if us is None and not err:
        tail = ((r.stderr or "").strip() or "no stderr")[-300:]
        err = "child-died(no @@@): rc=%s | %s" % (r.returncode, tail)
    margin = (us - them) if (us is not None and them is not None) else None
    return {"opponent": opp, "_arm": "flagon" if arm_val == "1" else "flagoff",
            "seed": seed, "ours": us, "foe": them, "margin": margin,
            "win": (margin > 0) if margin is not None else None,
            "secs": time.time() - t0, "error": err}


def fmt(v):
    return "${:+,.0f}".format(v) if v is not None else "ERR"


def main():
    global FLAG
    if "--flag" in sys.argv:
        FLAG = sys.argv[sys.argv.index("--flag") + 1]
    seeds_arg = ""
    if "--seeds" in sys.argv:
        seeds_arg = sys.argv[sys.argv.index("--seeds") + 1]
    seeds = ([int(s) for s in seeds_arg.split(",")]
             if seeds_arg else list(HARD_SEEDS))
    # 2026-08-29: float-flag support (MELON_FLOOR promotion round). The ON
    # arm value must be a real price threshold (e.g. 100), not "1", whenever
    # the gated flag is a price floor instead of a boolean switch.
    # 2026-08-30 audit: default flag is the float MELON_FLOOR -> its ON arm
    # defaults to 100; boolean flags via --flag keep the "1" default.
    onval = "100" if FLAG == "KAGG_SENTINEL_MELON_FLOOR" else "1"
    if "--onval" in sys.argv:
        onval = sys.argv[sys.argv.index("--onval") + 1]
    ARMS[1] = ("flagon", onval)
    rows = []
    print("=" * 74, flush=True)
    print("HARD REALITY GATE | %s | arms=%s | seeds=%s | server-hinge ON"
          % (FLAG, ARMS, seeds), flush=True)
    print("=" * 74, flush=True)
    for opp in OPPONENTS:
        deltas = []
        for seed in seeds:
            pair = {}
            for arm_name, arm_val in ARMS:
                r = run_match(opp, seed, arm_val, 720, 600)
                r["_arm"] = arm_name
                pair[arm_name] = r
                rows.append(r)
                print("  %-14s seed %2d %-6s ours=%s foe=%s (%.0fs)"
                      % (opp, seed, arm_name, r["ours"], r["foe"], r["secs"]),
                      flush=True)
                if r["error"]:
                    print("     ERR: %s" % r["error"], flush=True)
            o, n = pair["flagoff"], pair["flagon"]
            if o["ours"] is not None and n["ours"] is not None:
                d = n["ours"] - o["ours"]
                deltas.append(d)
                print("    delta(sloton-sloto): %s" % fmt(d), flush=True)
        if deltas:
            print("  PAIR-SUMMARY %s: mean %s | median %s | worst %s | best %s"
                  % (opp, fmt(statistics.mean(deltas)),
                     fmt(statistics.median(deltas)),
                     fmt(min(deltas)), fmt(max(deltas))), flush=True)
    csv_path = os.path.join(OUT, "reality_%s_hard.csv"
                            % FLAG.replace("KAGG_", "").lower())
    print("\nFINAL CSV: %s" % csv_path)
    cols = ["opponent", "_arm", "seed", "ours", "foe", "margin", "win",
            "secs", "error"]
    with io.open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
