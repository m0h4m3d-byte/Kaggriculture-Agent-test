#!/usr/bin/env python3
"""Navigation-system assessment probe (batch-6 gate).

Wraps agent_function to record, per turn and per worker:
  * position before the action, action issued, wall-clock of the call
Post-processes into the metrics requested:
  1. recompute cost      : avg/max ms per agent call
  2. blocked moves       : direction issued but position unchanged next
                           turn (obstacle / locked-tile collisions)
  3. oscillation         : A->B->A position flips per worker
  4. shed convergence    : turns where >=2 idle-ish workers sit on the
                           same shed tile or step toward the same one
  5. travel ratio        : move-turns / total turns per worker
  6. long trips          : max consecutive move-run lengths
Seeds: 1, 8, 13, 25, 27 (regime mix incl. capped worlds).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402
from src.main import agent  # noqa: E402

SEEDS = [1, 8, 13, 25, 27]

DIRS = {"NORTH", "SOUTH", "EAST", "WEST"}
SHED = [(4, 4), (5, 4), (4, 5), (5, 5)]


def run_seed(seed):
    log = []          # per turn: {"positions":[(x,y)..], "actions":[[..]..], "ms":float}
    orig_call = agent.__class__.__call__

    def timed(self, obs):
        t0 = time.perf_counter()
        out = orig_call(self, obs)
        ms = (time.perf_counter() - t0) * 1000.0
        me = obs["farms"][obs["player"]]
        positions = [tuple(me["farmer"])] + [tuple(h) for h in me["hands"]]
        log.append({"positions": positions,
                    "actions": [out.get("farmer")] + list(out.get("hands", [])),
                    "ms": ms})
        return out

    agent.__class__.__call__ = timed
    try:
        env = make("kaggriculture",
                   configuration={"episodeSteps": 720, "seed": seed},
                   debug=False)
        env.run([agent_function_wrapper, "starter"])
    finally:
        agent.__class__.__call__ = orig_call

    # ---- metrics ----
    n_turns = len(log)
    ms_vals = [t["ms"] for t in log]
    workers = len(log[0]["positions"]) if log else 0

    blocked = [0] * workers
    moves = [0] * workers
    acts = [0] * workers
    passes = [0] * workers
    runs = [[] for _ in range(workers)]     # consecutive move-run lengths
    cur_run = [0] * workers
    osc = [0] * workers                     # A->B->A flips
    prev_prev = [None] * workers
    shed_clash_turns = 0

    for i in range(n_turns - 1):
        pos_now = log[i]["positions"]
        pos_next = log[i + 1]["positions"]
        clash_here = []
        for w in range(workers):
            a = log[i]["actions"][w]
            op = a[0] if isinstance(a, list) and a else "PASS"
            if op in DIRS:
                moves[w] += 1
                cur_run[w] += 1
                if pos_now[w] == pos_next[w]:
                    blocked[w] += 1
                if (prev_prev[w] is not None
                        and pos_now[w] != prev_prev[w]
                        and pos_next[w] == prev_prev[w]):
                    osc[w] += 1
                prev_prev[w] = pos_now[w]
            else:
                if cur_run[w]:
                    runs[w].append(cur_run[w])
                    cur_run[w] = 0
                if op == "PASS":
                    passes[w] += 1
                else:
                    acts[w] += 1
        for w in range(workers):
            a = log[i]["actions"][w]
            op = a[0] if isinstance(a, list) and a else "PASS"
            if op == "PICKUP" or (op in DIRS):
                if tuple(pos_now[w]) in SHED:
                    clash_here.append(w)
        if len(clash_here) >= 2:
            shed_clash_turns += 1

    total_moves = sum(moves)
    return {
        "seed": seed,
        "turns": n_turns,
        "workers": workers,
        "agent_ms_avg": round(sum(ms_vals) / max(1, len(ms_vals)), 3),
        "agent_ms_max": round(max(ms_vals), 3),
        "blocked_moves_total": sum(blocked),
        "blocked_by_worker": blocked,
        "oscillations_total": sum(osc),
        "move_ratio": round(total_moves / max(1, (n_turns - 1) * workers), 3),
        "pass_total": sum(passes),
        "longest_move_run": max((max(r) if r else 0) for r in runs),
        "shed_convergence_turns": shed_clash_turns,
    }


def agent_function_wrapper(obs):
    return agent(obs)


def main():
    out = []
    for seed in SEEDS:
        r = run_seed(seed)
        out.append(r)
        print(json.dumps(r), flush=True)
    json.dump(out, open("tools/out/nav_assessment.json", "w"), indent=1)
    print("WROTE tools/out/nav_assessment.json")


if __name__ == "__main__":
    main()
