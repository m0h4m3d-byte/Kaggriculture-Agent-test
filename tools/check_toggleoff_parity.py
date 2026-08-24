#!/usr/bin/env python3
"""TOGGLE-OFF PARITY CHECK (reusable gate for every V15 batch).

Compares a candidate G0-parity verdict JSON against the recorded
pristine-baseline verdict (g0_parity_golden.json from Phase-0).
PASS requires, for EVERY seed:
    identical trajectory fingerprint AND identical final score.
Usage:
    python tools/check_toggleoff_parity.py \
        --baseline tools/out/g0_parity_golden.json \
        --candidate tools/out/p3_parity.json
"""
import argparse
import json


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--candidate", required=True)
    args = ap.parse_args()

    base = {r["seed"]: r["run_a"] for r in load(args.baseline)["rows"]}
    cand = load(args.candidate)["rows"]

    ok = True
    for r in cand:
        b = base.get(r["seed"])
        c = r["run_a"]
        if b is None:
            print(f"seed {r['seed']}: NO BASELINE RECORD")
            ok = False
            continue
        same_traj = b["traj"] == c["traj"]
        same_score = b["score"] == c["score"]
        ok &= same_traj and same_score
        print(f"seed {r['seed']:>3}: "
              f"traj {'OK' if same_traj else 'DIFF'} "
              f"(${b['score']:,} vs ${c['score']:,}) "
              f"score {'OK' if same_score else 'DIFF'}")

    print("TOGGLE-OFF VERDICT: " +
          ("PASS — bit-exact vs pristine baseline"
           if ok else "FAIL — behaviour drifted"))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
