"""
validate_projection.py - PHASE 6 Stage 1 acceptance: projection accuracy.

Stage 1 criterion (agreed): the projection's h0 occupancy forecast for
days 10-15 (horizon 1..HORIZON_DAYS) must stay within MAE < 6 units of the
ACTUAL h0 shed occupancy, measured over 20 replays.

The projection built at h0 of day d predicts the shed at h0 of day d+h
(h=1..HORIZON_DAYS) via the EOD-drop timing model; the actuals come from
the registry's measured h0 snapshots.

Also measured here (reported, not gated):
  * ON/OFF action-stream identity on seeds 1-3 (the Stage 1 no-behavior-
    change contract; a regression here fails the run)
  * per-step CPU overhead of the coord layer (ON vs OFF)
  * a full projection accuracy table (per day x horizon)

Usage:
    python tests/validate_projection.py [--games 20] [--seed0 1]

Exit code 0 = Stage 1 acceptance passed; 1 = failed.
"""

import os
import sys
import json
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse

from kaggle_environments import make

from src.coord.config import HORIZON_DAYS
import src.coord.config as coord_cfg

CRIT_DAYS = range(10, 15)  # h0 days 10..14 (forecasts land on days 11..19)


def _run_game(seed, collect_actions=False, timing=False):
    from src.main import agent_function
    actions = []
    timings = []

    def wrapped(obs):
        t0 = time.perf_counter()
        action = agent_function(obs)
        timings.append(time.perf_counter() - t0)
        if collect_actions:
            actions.append((obs.get("day", 0), obs.get("hour", 0), action))
        return action

    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    env.run([wrapped, "starter"])
    return actions, timings, env


def _errors_per_game(registry):
    """{(d, h): abs(predicted - actual)} for the critical window."""
    errs = {}
    for d in CRIT_DAYS:
        proj = registry.h0_projections.get(d)
        if proj is None:
            continue
        for h in range(1, HORIZON_DAYS + 1):
            actual_day = d + h
            actual_shed = registry.h0_shed.get(actual_day)
            if actual_shed is None:
                continue
            pred = proj.days[h - 1].occupancy
            actual = sum(actual_shed.values())
            errs[(d, h)] = abs(pred - actual)
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--seed0", type=int, default=1)
    args = ap.parse_args()

    coord_cfg.COORD_LAYER = True
    from src.coord.state import get_registry

    all_errs = {}
    per_step_on = []
    wins = 0
    for g in range(args.games):
        seed = args.seed0 + g
        registry = get_registry()
        registry.reset()
        _, timings, env = _run_game(seed)
        per_step_on += timings
        for k, v in _errors_per_game(registry).items():
            all_errs.setdefault(k, []).append(v)
        if env.steps[-1][0]["status"] == "DONE" \
                and env.steps[-1][0]["reward"] > env.steps[-1][1]["reward"]:
            wins += 1
        print(f"game {g + 1}/{args.games} (seed {seed}) done")

    # ---- identity: ON vs OFF action streams (seeds 1-3) ----
    off_streams = {}
    coord_cfg.COORD_LAYER = False
    for seed in range(1, 4):
        actions, _, _ = _run_game(seed, collect_actions=True)
        off_streams[seed] = actions
    on_streams = {}
    coord_cfg.COORD_LAYER = True
    for seed in range(1, 4):
        actions, _, _ = _run_game(seed, collect_actions=True)
        on_streams[seed] = actions
    identity = True
    for seed in range(1, 4):
        on = on_streams[seed]
        off = off_streams[seed]
        if len(on) != len(off):
            identity = False
            continue
        diffs = [i for i, (a, b) in enumerate(zip(on, off)) if a != b]
        if diffs:
            identity = False
            print(f"  identity FAIL seed {seed}: {len(diffs)} differing steps, "
                  f"first at {on[diffs[0]][:2]}")
    print(f"identity (seeds 1-3, ON vs OFF): {'OK' if identity else 'FAIL'}")

    # ---- timing overhead ----
    per_step_off = []
    coord_cfg.COORD_LAYER = False
    for seed in range(1, 4):
        _, timings, _ = _run_game(seed)
        per_step_off += timings
    coord_cfg.COORD_LAYER = True
    avg_on = sum(per_step_on) / len(per_step_on)
    avg_off = sum(per_step_off) / len(per_step_off)
    overhead = (avg_on - avg_off) / avg_off if avg_off else float("nan")

    # ---- accuracy table ----
    table = {}
    for (d, h), errs in sorted(all_errs.items()):
        table[f"d{d}+{h}"] = round(sum(errs) / len(errs), 2)
    overall = [v for vs in all_errs.values() for v in vs]
    overall_mae = sum(overall) / len(overall) if overall else float("inf")
    worst_cell = max(all_errs.items(), key=lambda kv: sum(kv[1]) / len(kv[1])) \
        if all_errs else None

    report = {
        "games": args.games,
        "wins": wins,
        "horizon": HORIZON_DAYS,
        "overall_mae": round(overall_mae, 2),
        "worst_cell": (f"day {worst_cell[0][0]} +{worst_cell[0][1]}",
                       round(sum(worst_cell[1]) / len(worst_cell[1]), 2)) if worst_cell else None,
        "table": table,
        "identity_on_off": identity,
        "avg_step_us_on": round(avg_on * 1e6, 1),
        "avg_step_us_off": round(avg_off * 1e6, 1),
        "coord_overhead_pct": round(overhead * 100, 1) if overhead == overhead else None,
        "criterion": "MAE < 6 at h0 days 10-15 over 20 replays",
    }
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            f"proj_summary_{datetime.now():%Y%m%d_%H%M%S}.json")
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2)

    print()
    print(f"overall MAE: {overall_mae:.2f} (criterion < 6.00)   -> "
          f"{'PASS' if overall_mae < 6 else 'FAIL'}")
    if worst_cell:
        print(f"worst cell: day {worst_cell[0][0]} +{worst_cell[0][1]} "
              f"MAE {sum(worst_cell[1]) / len(worst_cell[1]):.2f}")
    print("per-cell MAE:")
    for k, v in table.items():
        print(f"  {k}: {v}")
    print(f"identity: {'OK' if identity else 'FAIL'}")
    print(f"coord overhead: {overhead * 100:.1f}% "
          f"({avg_on * 1e6:.1f} us vs {avg_off * 1e6:.1f} us per step)")
    print(f"summary: {out_path}")

    ok = overall_mae < 6 and identity
    if not ok:
        print("VALIDATION FAILED")
        sys.exit(1)
    print("VALIDATION PASSED - Stage 1 acceptance met.")


if __name__ == "__main__":
    main()