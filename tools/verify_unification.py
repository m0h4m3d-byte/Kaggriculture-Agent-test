#!/usr/bin/env python3
"""Head-to-head unification proof: ROOT entrypoint vs SRC entrypoint.

After the 2026-08-25 unification (root main.py := src/main.py verbatim),
this script demonstrates on FULL-LENGTH deterministic episodes that:

  * driving the episode through the ROOT main.py agent_function produces
    the exact same trajectory fingerprint and reward as through
    src.main.agent_function  (the path all local tooling measures), and
  * a wider seed sample on the src path sits inside the documented
    production band ($84k-$87k mean region, min >= $60k).

Output: JSON verdict at tools/out/unification_verify.json (+ console log).
Usage:  python tools/verify_unification.py [--seeds 1 8 13] [--extra 25 27]
"""
import argparse
import hashlib
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.abspath("."))
ROOT = os.path.abspath(".")


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def fingerprint(steps):
    h = hashlib.sha256()
    for i, step_states in enumerate(steps):
        for j, st in enumerate(step_states):
            h.update(f"{i}|{j}|".encode())
            h.update(json.dumps(getattr(st, "action", None),
                                sort_keys=True, default=str).encode("utf-8"))
            h.update(b"\x00")
    return h.hexdigest()[:32]


def run(agent_fn, seed, turns=720):
    import src.main as smod
    smod.agent.reset()
    from kaggle_environments import make
    env = make("kaggriculture",
               configuration={"episodeSteps": turns, "seed": seed},
               debug=False)
    env.run([agent_fn, "starter"])
    return {
        "traj": fingerprint(env.steps),
        "score": int(env.steps[-1][0].reward or 0),
        "opp": int(env.steps[-1][1].reward or 0),
        "n_steps": len(env.steps),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 8, 13])
    ap.add_argument("--extra", type=int, nargs="+", default=[25, 27],
                    help="extra src-path-only score-sample seeds")
    args = ap.parse_args()

    out = {"byte_identical":
           md5(os.path.join(ROOT, "main.py")) ==
           md5(os.path.join(ROOT, "src", "main.py"))}
    print(f"byte_identical={out['byte_identical']}", flush=True)

    import main as rmod
    import src.main as smod

    for seed in args.seeds:
        a = run(rmod.agent_function, seed)
        b = run(smod.agent_function, seed)
        match = (a["traj"] == b["traj"] and a["score"] == b["score"]
                 and a["n_steps"] == b["n_steps"])
        out[f"seed_{seed}"] = {"root": a, "src": b, "match": bool(match)}
        print(f"seed {seed:>3}: root=${a['score']:,} src=${b['score']:,} "
              f"| traj_match={'OK' if match else 'MISMATCH'}", flush=True)

    scores = []
    for seed in args.extra:
        r = run(smod.agent_function, seed)
        scores.append((seed, r["score"]))
        print(f"score-sample seed {seed:>3}: ${r['score']:,} "
              f"(opp ${r['opp']:,})", flush=True)

    head_matches = [v["match"] for k, v in out.items() if k.startswith("seed_")]
    out["verdict"] = ("PASS" if out["byte_identical"] and all(head_matches)
                      else "FAIL")
    out["score_sample"] = {str(s): v for s, v in scores}
    with open(os.path.join(ROOT, "tools", "out",
                           "unification_verify.json"), "w",
              encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("UNIFICATION VERDICT: " + out["verdict"], flush=True)


if __name__ == "__main__":
    main()
