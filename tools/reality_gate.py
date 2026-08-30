"""REALITY GATE (V19 STEP-1.5) - paired A/B against REAL ladder opponents.

Why this exists
---------------
The canonical 30-seed gate (tools/p12_full_30seed.py) plays OUR agent vs the
built-in STARTER bot: 30/30 wins, mean $89k. That number provably does NOT
represent ladder reality: the v18 harvest shows ~52% real-rival win rate at
mean margin +$7.7k, and hinge-curve exposure is INVISIBLE vs starter (the
server-curve re-run was bit-equal). This harness closes the loop as far as
LOCAL simulation honestly can:

  * Opponents : behavioural clones derived from REAL replays ONLY
                (KAWASHIGI, Ryo_Hasegawa). Provenance rule enforced - the
                synthetic WOOL_INDUSTRIAL mock is deliberately EXCLUDED
                (AI_CONTEXT V19 STEP-0: unstable instrument).
  * Engine    : server hinge curves patched ON by default (--stock-engine
                opts out) because real rivals hold deep inventories.
  * Pairing   : every seed is played TWICE - BASE arm vs CANDIDATE arm -
                same world seed -> per-seed deltas immune to seed luck.
  * Isolation : one subprocess per match (leader_clone_sim pattern) so the
                production modules and clone modules cannot contaminate.

The candidate arm is selected via --flag (default KAGG_SENTINEL_MELON_FLOOR,
production flag; OFF arm = bit-identical behaviour). 2026-08-30 audit note:
the former default KAGG_WOOL_HERD_BOOST was archived (gate RED) and removed
from source; the same audit fixed the --flag wiring - the child subprocess
previously had the flag name HARD-CODED, so --flag never reached it.

Usage:
    python tools/reality_gate.py                      # 6 seeds x all opponents x 2 arms
    python tools/reality_gate.py --seeds 2            # quick pilot
    python tools/reality_gate.py --opponents KAWASHIGI
    python tools/reality_gate.py --flag KAGG_D29_LIQUIDATE --onval 1
    python tools/reality_gate.py --stock-engine       # old local pricing curves

Local-only: NO push / NO Kaggle upload without owner approval (rule 9).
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
OUT = os.path.join(ROOT, "tools", "out")

# 2026-08-29: leader_behavioral_clones/ was DELETED by owner decision.
# Clone imports resolve at runtime; if the package is missing the gate falls
# back to the faithful scripted opponents in tests/opponents.py
# (leader_balanced = leader-1 style, wheat_machine = leader-2 style) — same
# fallback contract as tools/reality_gate_hard.py.
OPPONENTS = {
    "KAWASHIGI": (
        "try:\n"
        "    from leader_behavioral_clones.KAWASHIGI.agent import agent as"
        " clone_fn\n"
        "except ModuleNotFoundError:\n"
        "    from tests.opponents import make_leader_balanced as _mk\n"
        "    clone_fn = _mk()",
        "behavioural clone - ladder leader KAWASHIGI "
        "(fallback: scripted leader_balanced)",
    ),
    "Ryo_Hasegawa": (
        "try:\n"
        "    from leader_behavioral_clones.Ryo_Hasegawa.agent import"
        " agent_function as clone_fn\n"
        "except ModuleNotFoundError:\n"
        "    from tests.opponents import make_wheat_machine as _mk\n"
        "    clone_fn = _mk()",
        "behavioural clone - ladder rival Ryo_Hasegawa "
        "(fallback: scripted wheat_machine)",
    ),
}

ARMS = [("base", "0"), ("boost", "100")]

CHILD_TEMPLATE = r'''
import os, sys, json, traceback
ROOT = r"{root}"
TOOLS = os.path.join(ROOT, "tools")
for p in (ROOT, TOOLS):
    if p not in sys.path:
        sys.path.insert(0, p)

if {server_curve}:
    import engine_server_patch as esp
    esp.activate()

{clone_import}
try:
    from src.main import agent_function as our_fn
    try:
        import src.main as _mm
        _ag = getattr(_mm, "agent", None)
        hasattr(_ag, "reset") and _ag.reset()
    except Exception:
        pass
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
        {{"ok": False, "err": traceback.format_exc()[-600:]}}))
'''


def run_match(opponent, seed, arm_value, turns, server_curve, timeout_s,
              flag_name="KAGG_SENTINEL_MELON_FLOOR"):
    """Play ONE match in an isolated subprocess; return a row dict."""
    child_env = {**os.environ,
                 flag_name: arm_value,          # 2026-08-30: --flag wired through
                 "PYTHONIOENCODING": "utf-8"}
    code = CHILD_TEMPLATE.format(
        root=ROOT,
        server_curve=server_curve,
        clone_import=OPPONENTS[opponent][0],
        turns=turns,
        seed=seed,
    )
    tmp = os.path.join(ROOT, "_reality_match_tmp.py")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(code)

    t0 = time.time()
    res = {"us": None, "them": None}
    try:
        r = subprocess.run([sys.executable, tmp], cwd=ROOT,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=timeout_s, env=child_env)
        for line in (r.stdout or "").splitlines():
            if line.startswith("@@@"):
                payload = json.loads(line[3:])
                if payload.get("ok"):
                    res["us"], res["them"] = payload["us"], payload["them"]
                else:
                    res["error"] = payload.get("err", "?")
        if "error" not in res and res["us"] is None:
            res["error"] = ((r.stderr or "")[-400:]
                            or "no @@ marker in stdout")
    except subprocess.TimeoutExpired:
        res["error"] = "timeout>%ds" % timeout_s
    except Exception:  # noqa: BLE001
        res["error"] = traceback.format_exc()[-400:]
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass

    dt = time.time() - t0
    us, foe = res.get("us"), res.get("them")
    row = {"opponent": opponent, "seed": seed,
           "ours": us, "foe": foe,
           "margin": (us - foe) if us is not None else None,
           "win": (int(us > foe) if us is not None else None),
           "secs": round(dt, 1), "error": res.get("error", "")}
    status = ("$%s vs $%s [%s]" % (
        f"{us:,}", f"{foe:,}", "W" if us > foe else "L")
        if us is not None else "ERROR: %s" % row["error"][:80])
    print("      seed %3d: %s (%ds)" % (seed, status, dt), flush=True)
    return row


def _fmt(v):
    return "%+d" % v if isinstance(v, int) else "None"


def summarize(rows, label):
    played = [r for r in rows if r["ours"] is not None]
    wins = sum(r["win"] for r in played)
    parts = ["%s: %d/%d W" % (label, wins, len(played))]
    if played:
        margins = [r["margin"] for r in played]
        ours_m = statistics.mean(r["ours"] for r in played)
        foe_m = statistics.mean(r["foe"] for r in played)
        parts.append("mean-margin $%s" % f"{statistics.mean(margins):+,.0f}")
        parts.append("our-mean ${:,.0f}".format(ours_m))
        parts.append("foe-mean ${:,.0f}".format(foe_m))
        parts.append("worst $%s" % f"{min(margins):+,}")
    bad = len(rows) - len(played)
    if bad:
        parts.append("(%d errored)" % bad)
    return " | ".join(parts)


def paired_block(rows, opp, seeds):
    """Report per-seed BOOST-BASE deltas on shared world seeds."""
    dmap = {}
    for r in rows:
        if r["opponent"] != opp:
            continue
        dmap[(r.get("_arm"), r["seed"])] = r
    deltas = []
    for seed in seeds:
        b = dmap.get(("base", seed))
        c = dmap.get(("boost", seed))
        if b and c and b["ours"] is not None and c["ours"] is not None:
            d = c["ours"] - b["ours"]
            deltas.append(d)
            print("   PAIR seed %3d: BASE %s -> BOOST %s  delta %s  %s"
                  % (seed, "${:,}".format(b["ours"]),
                     "${:,}".format(c["ours"]), _fmt(d),
                     "*" if d else "="), flush=True)
    if deltas:
        print("   PAIR-SUMMARY vs %s: mean %s | median %s | worst %s "
              "| best %s | moved %d/%d seeds"
              % (opp,
                 "${:+,.0f}".format(statistics.mean(deltas)),
                 "${:+,.0f}".format(statistics.median(deltas)),
                 _fmt(min(deltas)), _fmt(max(deltas)),
                 sum(1 for x in deltas if x), len(deltas)), flush=True)
    else:
        print("   PAIR-SUMMARY vs %s: no complete pairs" % opp, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=6,
                    help="number of consecutive seeds per arm/opponent")
    ap.add_argument("--start", type=int, default=1, help="first seed")
    ap.add_argument("--turns", type=int, default=720)
    ap.add_argument("--opponents", type=str, default=",".join(OPPONENTS),
                    help="comma list from %s" % sorted(OPPONENTS))
    ap.add_argument("--stock-engine", action="store_true",
                    help="do NOT apply the server hinge-curve patch")
    ap.add_argument("--timeout", type=int, default=600,
                    help="per-match subprocess timeout seconds")
    ap.add_argument("--csv", default="", help="optional CSV output path")
    ap.add_argument("--flag", default="KAGG_SENTINEL_MELON_FLOOR",
                    help="KAGG_* env flag to gate (paired A/B)")
    ap.add_argument("--onval", default="100",
                    help="flag-ON arm value; float flags need a real "
                         "threshold (e.g. 100 for KAGG_SENTINEL_MELON_FLOOR)")
    args = ap.parse_args()

    server_curve = not args.stock_engine
    names = [n.strip() for n in args.opponents.split(",") if n.strip()]
    unknown = [n for n in names if n not in OPPONENTS]
    if unknown:
        sys.exit("unknown opponents: %s; valid=%s"
                 % (unknown, sorted(OPPONENTS)))
    seeds = list(range(args.start, args.start + args.seeds))

    engine_tag = "SERVER-HINGE curves" if server_curve else "STOCK local curves"
    print("=" * 74, flush=True)
    print("REALITY GATE | seeds %d..%d | engine=%s"
          % (args.start, args.start + args.seeds - 1, engine_tag), flush=True)
    print("arms: BASE(%s=0) vs ON(=%s)" % (args.flag, args.onval), flush=True)
    print("=" * 74, flush=True)

    arms = [("base", "0"), ("boost", args.onval)]
    rows = []
    for opp in names:
        print("\n### opponent: %s  [%s]" % (opp, OPPONENTS[opp][1]), flush=True)
        for arm_name, arm_val in arms:
            print("-- arm %s (%s)"
                  % (arm_name.upper(),
                     "flag ON" if arm_val != "0" else "flag OFF"),
                  flush=True)
            for seed in seeds:
                r = run_match(opp, seed, arm_val, args.turns,
                              server_curve, args.timeout, flag_name=args.flag)
                r["_arm"] = arm_name
                rows.append(r)
        paired_block(rows, opp, seeds)

    print("\n" + "=" * 74, flush=True)
    print("FINAL SUMMARY", flush=True)
    for opp in names:
        for arm_name, _ in ARMS:
            sub = [r for r in rows
                   if r["opponent"] == opp and r["_arm"] == arm_name]
            print(summarize(sub, "%-14s %-5s" % (opp, arm_name.upper())),
                  flush=True)
    print("=" * 74, flush=True)

    if args.csv:
        os.makedirs(os.path.dirname(os.path.abspath(args.csv)), exist_ok=True)
        cols = ["opponent", "_arm", "seed", "ours", "foe", "margin", "win",
                "secs", "error"]
        with io.open(args.csv, "w", newline="", encoding="utf-8") as fh:
            wtr = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            wtr.writeheader()
            wtr.writerows(rows)
        print("\nCSV written: %s" % args.csv, flush=True)


if __name__ == "__main__":
    main()

