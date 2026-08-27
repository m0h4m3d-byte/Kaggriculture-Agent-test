"""
run_vs_wool_mock.py - V19 STEP-0 paired gate: OUR production agent vs the
synthetic WOOL_INDUSTRIAL mock opponent (tests/opponents.py).

STATUS (2026-08-25): the WOOL_INDUSTRIAL mock is a FAILED experiment
(weak/broke vs starter; see tests/opponents.py header + AI_CONTEXT V19).
Keep this harness for future REAL clones only - do not trust its margins
against the current mock.

Purpose
-------
Size the local gap against the ladder pain archetype before implementing the
KAGG_WOOL_HERD_BOOST scaler (AI_CONTEXT.md - V19 CANDIDATE). Run once on the
stock agent to record BASE margins, then re-run with the boost flag ON (env)
and compare paired per-seed deltas against the VALIDATION BAR.

Local-only by default: NO push / NO Kaggle upload without owner approval
(AI_CONTEXT.md NON-NEGOTIABLE rule 9).

Usage
-----
python tools/run_vs_wool_mock.py                     # seeds 1..8, stock curve
python tools/run_vs_wool_mock.py --seeds 12 --start 1 --csv out.csv
python tools/run_vs_wool_mock.py --server-curve      # opt-in engine parity
"""

import argparse
import csv
import io
import os
import statistics
import sys

sys.path.insert(0, ".")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=8,
                    help="number of consecutive seeds to play")
    ap.add_argument("--start", type=int, default=1, help="first seed")
    ap.add_argument("--turns", type=int, default=720)
    ap.add_argument("--csv", default="", help="optional CSV output path")
    ap.add_argument("--server-curve", action="store_true",
                    help="opt-in server pricing patch (tools/engine_server_patch)")
    args = ap.parse_args()

    if args.server_curve:
        import tools.engine_server_patch as esp
        esp.activate()
        print("engine_server_patch ACTIVE (server pricing curves)")

    from kaggle_environments import make
    import src.main as mm
    from src.main import agent_function
    from tests.opponents import make_wool_industrial

    rows = []
    wins = 0
    for seed in range(args.start, args.start + args.seeds):
        mm.agent.reset()
        mock = make_wool_industrial()
        env = make("kaggriculture",
                   configuration={"episodeSteps": args.turns, "seed": seed},
                   debug=False)
        if hasattr(env, "info"):
            env.info["seed"] = seed
        env.run([agent_function, mock])
        ours = int(env.steps[-1][0].reward or 0)
        foe = int(env.steps[-1][1].reward or 0)
        won = ours > foe
        wins += won
        rows.append({"seed": seed, "ours": ours, "mock": foe,
                     "margin": ours - foe, "win": int(won)})
        print(f"seed {seed:>3}: ours ${ours:>8,} | mock ${foe:>8,} "
              f"| margin ${ours - foe:>+9,} [{'W' if won else 'L'}]")

    margins = [r["margin"] for r in rows]
    print("\n=== SUMMARY ===")
    print(f"wins            : {wins}/{len(rows)}")
    print(f"mean margin     : ${statistics.mean(margins):+,.0f}")
    print(f"median margin   : ${statistics.median(margins):+,.0f}")
    print(f"worst margin    : ${min(margins):+,}")
    print(f"best margin     : ${max(margins):+,}")
    print(f"our mean money  : ${statistics.mean(r['ours'] for r in rows):,.0f}")
    print(f"mock mean money : ${statistics.mean(r['mock'] for r in rows):,.0f}")

    if args.csv:
        os.makedirs(os.path.dirname(os.path.abspath(args.csv)), exist_ok=True)
        with io.open(args.csv, "w", newline="", encoding="utf-8") as fh:
            wtr = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            wtr.writeheader()
            wtr.writerows(rows)
        print(f"CSV written: {args.csv}")


if __name__ == "__main__":
    main()
