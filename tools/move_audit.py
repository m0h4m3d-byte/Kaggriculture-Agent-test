"""move_audit.py - FULL-coverage worker-movement audit (all units, all turns).

Closes the disclosed gap in the 2026-08-24 NAV_ASSESSMENT (its per-worker
metrics pinned `workers` to the FIRST observation - at turn 0 that is the
farmer alone, so hired hands were never measured; its 16-29 oscillations/game
bound is therefore a farmer-only lower bound). This probe:

  * wraps FarmPlanner.unit_action/_step/_go_to_shed_and_pickup IN-MEMORY
    (pass-through-only, restored in `finally`) to log, for EVERY unit
    (farmer + every hired hand, every turn): position, chosen action, the
    movement TARGET the planner stepped toward, and the persisted unit_task;
  * replays env.steps to get pre/post positions per turn (teleports across
    day boundaries are excluded from movement math);
  * detects: stuck moves, strict reversals, mid-approach target switches
    (with abandoned-approach distance), arrive-without-acting, phantom
    arrivals (stepped onto target then left without the op), shed
    ping-pong, idle PASS with jobs available, and convoy waste
    (>=2 units targeting the same tile the same day);
  * writes a JSON dump + a readable report per seed.

Read-only wrt src/: the patches are restored before returning. Run:
    python tools/move_audit.py --seeds 1,8,13
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

MOVES = {"NORTH", "SOUTH", "EAST", "WEST"}
OPP = {"NORTH": "SOUTH", "SOUTH": "NORTH", "EAST": "WEST", "WEST": "EAST"}
TILE_OPS = {"PLANT", "WATER", "HARVEST", "FERTILIZE", "DIG", "FEED", "CARE",
            "COLLECT_FERTILIZER", "BUILD_COOP", "BUILD_PASTURE", "PLACE",
            "DROP", "PICKUP"}


def man(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def run_seed(seed: int, out_dir: str) -> dict:
    import src.main as mm
    from src.planner import FarmPlanner

    mm.agent.reset()
    LOG = []          # one record per unit_action call (turn-contiguous)
    FRAMES = []       # one per agent call: turn/day/hour + LOG slice bounds
    cur = {"i": -1}

    orig_ua = FarmPlanner.unit_action
    orig_step = FarmPlanner._step
    orig_gts = FarmPlanner._go_to_shed_and_pickup

    def ua(self, pos, u_idx, jobs, used_jobs, inv, shed):
        rec = {"u": int(u_idx), "pos": [int(pos[0]), int(pos[1])],
               "njobs": len(jobs),
               "task_in": list(self.unit_task[u_idx]) if u_idx in self.unit_task else None}
        LOG.append(rec)
        cur["i"] = len(LOG) - 1
        act = orig_ua(self, pos, u_idx, jobs, used_jobs, inv, shed)
        rec["act"] = list(act) if act else ["PASS"]
        rec["task_out"] = list(self.unit_task[u_idx]) if u_idx in self.unit_task else None
        return act

    def stp(self, pos, target):
        i = cur["i"]
        if 0 <= i < len(LOG):
            LOG[i]["target"] = [int(target[0]), int(target[1])]
        return orig_step(self, pos, target)

    def gts(self, pos, item, n, used_jobs=None, u_idx=None):
        i = cur["i"]
        if 0 <= i < len(LOG):
            LOG[i]["intent"] = "SHED_PICKUP"
        return orig_gts(self, pos, item, n, used_jobs, u_idx)

    FarmPlanner.unit_action = ua
    FarmPlanner._step = stp
    FarmPlanner._go_to_shed_and_pickup = gts

    def audit_agent(obs):
        frame = {"turn": int(obs.get("step", len(FRAMES))),
                 "day": int(obs.get("day", 0)), "hour": int(obs.get("hour", 0)),
                 "start": len(LOG)}
        FRAMES.append(frame)
        act = mm.agent_function(obs)
        frame["end"] = len(LOG)
        return act

    t0 = time.time()
    try:
        from kaggle_environments import make
        env = make("kaggriculture",
                   configuration={"episodeSteps": 720, "seed": seed},
                   debug=False)
        if hasattr(env, "info"):
            env.info["seed"] = seed
        for _ in env.run([audit_agent, "starter"]):
            pass
    finally:
        FarmPlanner.unit_action = orig_ua
        FarmPlanner._step = orig_step
        FarmPlanner._go_to_shed_and_pickup = orig_gts
    elapsed = time.time() - t0
    score = int(env.steps[-1][0].reward or 0)

    # ---------------- replay reconstruction ----------------
    # CALIBRATED STORAGE LAW (tools/out/_calib_probe.py, 11/11 turns):
    # steps[k].action is the action CHOSEN by agent-call k-1 (from the state
    # the agent saw), and its effect is the movement obs[k-1] -> obs[k].
    # The k=0 slot holds a dummy. So event k pairs:
    #   op=steps[k+1].action, pos_before=obs[k], pos_after=obs[k+1],
    #   intent/target=LOG frame k (the call that chose it).
    # Two self-check counters validate the law on every seed.
    events = {}   # (day, u) -> [event dicts]
    totals = {"actions": 0, "moves": 0, "tile_ops": 0, "pass": 0,
              "stuck_moves": 0, "reversals": 0, "switches": 0,
              "abandoned_steps": 0, "arrive_noact": 0, "phantom_arrivals": 0,
              "shed_pingpong": 0, "idle_pass_with_jobs": 0, "convoy_waste": 0,
              "convoy_groups": 0, "align_move_violation": 0,
              "align_frame_pos_mismatch": 0}
    DELTA = {"NORTH": (0, -1), "SOUTH": (0, 1), "EAST": (1, 0), "WEST": (-1, 0)}
    samples = {"reversals": [], "switches": [], "arrive_noact": [],
               "phantom_arrivals": [], "shed_pingpong": [],
               "idle_pass_with_jobs": [], "convoy": []}

    for k, frame in enumerate(FRAMES):
        t = k + 1
        if t >= len(env.steps):
            break
        obs0 = env.steps[t - 1][0].observation
        obs1 = env.steps[t][0].observation
        if obs0.get("day") != obs1.get("day"):
            continue  # EOD teleport boundary - not movement
        farm0 = obs0["farms"][0]
        farm1 = obs1["farms"][0]
        units0 = [tuple(farm0["farmer"])] + [tuple(h) for h in farm0["hands"]]
        units1 = [tuple(farm1["farmer"])] + [tuple(h) for h in farm1["hands"]]
        act = env.steps[t][0].action or {}
        ops = [list(act.get("farmer") or ["PASS"])] + \
              [list(h) for h in (act.get("hands") or [])]
        sl = LOG[frame["start"]:frame["end"]]
        day = frame["day"]
        for u, pos0 in enumerate(units0):
            if u >= len(units1):
                continue
            pos1 = tuple(units1[u])
            op = (ops[u][0] if u < len(ops) and ops[u] else "PASS") or "PASS"
            rec = sl[u] if u < len(sl) else {}
            ev = {"t": frame["turn"], "hour": frame["hour"],
                  "pos0": list(pos0), "pos1": list(pos1), "op": op,
                  "target": rec.get("target"),
                  "intent": rec.get("intent"),
                  "njobs": rec.get("njobs", 0)}
            if u == 0:
                rp = rec.get("pos")
                if rp and (abs(rp[0] - pos0[0]) + abs(rp[1] - pos0[1])) > 0:
                    totals["align_frame_pos_mismatch"] += 1
            events.setdefault((day, u), []).append(ev)
            totals["actions"] += 1
            if op in MOVES:
                totals["moves"] += 1
                d = DELTA[op]
                if pos1 != (pos0[0] + d[0], pos0[1] + d[1]):
                    totals["align_move_violation"] += 1
                    totals["stuck_moves"] += 1
            elif op in TILE_OPS:
                totals["tile_ops"] += 1
            elif op == "PASS":
                totals["pass"] += 1

    # ---------------- per unit-day sequence detectors ----------------
    for (day, u), seq in sorted(events.items()):
        for i, ev in enumerate(seq):
            if ev["op"] == "PASS" and ev["njobs"] > 0:
                totals["idle_pass_with_jobs"] += 1
                if len(samples["idle_pass_with_jobs"]) < 12:
                    samples["idle_pass_with_jobs"].append(
                        {"seed": seed, "day": day, "u": u, **ev})
            # strict reversal: pure move then pure opposite move
            if (i + 1 < len(seq) and ev["op"] in MOVES
                    and seq[i + 1]["op"] == OPP.get(ev["op"])):
                totals["reversals"] += 1
                if len(samples["reversals"]) < 12:
                    samples["reversals"].append(
                        {"seed": seed, "day": day, "u": u, "t": ev["t"],
                         "a": ev["op"], "b": seq[i + 1]["op"],
                         "pos": ev["pos0"]})
            # mid-approach target switch (both pure moves, different targets)
            if (i + 1 < len(seq) and ev["op"] in MOVES and ev["target"]
                    and seq[i + 1]["op"] in MOVES
                    and seq[i + 1]["target"]
                    and seq[i + 1]["target"] != ev["target"]):
                abandoned = man(seq[i + 1]["pos0"], ev["target"])
                totals["switches"] += 1
                totals["abandoned_steps"] += abandoned
                if abandoned >= 2 and len(samples["switches"]) < 12:
                    samples["switches"].append(
                        {"seed": seed, "day": day, "u": u, "t": ev["t"],
                         "from": ev["target"], "to": seq[i + 1]["target"],
                         "abandoned": abandoned})
            # standing ON the target but not performing the op
            if (ev["target"] and ev["pos0"] == ev["target"]
                    and ev["intent"] != "SHED_PICKUP"
                    and (ev["op"] in MOVES or ev["op"] == "PASS")):
                totals["arrive_noact"] += 1
                if len(samples["arrive_noact"]) < 12:
                    samples["arrive_noact"].append(
                        {"seed": seed, "day": day, "u": u, **ev})
            # phantom arrival: stepped ONTO the target, then left w/o the op
            if (i + 1 < len(seq) and ev["op"] in MOVES and ev["target"]
                    and tuple(ev["pos1"]) == tuple(ev["target"])
                    and seq[i + 1]["target"] != ev["target"]
                    and seq[i + 1]["op"] in (MOVES | {"PASS"})):
                totals["phantom_arrivals"] += 1
                if len(samples["phantom_arrivals"]) < 12:
                    samples["phantom_arrivals"].append(
                        {"seed": seed, "day": day, "u": u, **ev})
        # shed ping-pong: two SHED_PICKUP approaches, no tile-op between
        pick_idx = [i for i, ev in enumerate(seq)
                    if ev["intent"] == "SHED_PICKUP"]
        for a, b in zip(pick_idx, pick_idx[1:]):
            between_ops = [ev["op"] for ev in seq[a + 1:b]
                           if ev["op"] in TILE_OPS and ev["op"] != "PICKUP"]
            if not between_ops:
                totals["shed_pingpong"] += 1
                if len(samples["shed_pingpong"]) < 12:
                    samples["shed_pingpong"].append(
                        {"seed": seed, "day": day, "u": u,
                         "t1": seq[a]["t"], "t2": seq[b]["t"]})

    # ---------------- convoy detector ----------------
    # (day, tile) with >=2 distinct units targeting it; SHED TILES EXCLUDED
    # (all pickup/deposit trips legitimately converge there and units cannot
    # block each other). Waste = per-unit first-approach distance summed over
    # every unit that did NOT perform an op on that tile that day (upper
    # bound: cross-op targeting on the same tile is unavoidable in the
    # baseline's shared pool).
    SHED = {(4, 4), (5, 4), (4, 5), (5, 5)}
    by_tile = {}
    for (day, u), seq in events.items():
        for ev in seq:
            if ev["op"] in MOVES and ev["target"] \
                    and tuple(ev["target"]) not in SHED:
                by_tile.setdefault((day, tuple(ev["target"])), []).append((u, ev))
    for (day, tile), lst in by_tile.items():
        units_here = {u for u, _ in lst}
        if len(units_here) < 2:
            continue
        acted = any(ev["op"] in TILE_OPS and tuple(ev["pos0"]) == tile
                    for _, ev in lst)
        first = {}
        for u, ev in lst:
            if u not in first:
                first[u] = man(ev["pos0"], tile)
        actor = None
        if acted:
            for u, ev in lst:
                if ev["op"] in TILE_OPS and tuple(ev["pos0"]) == tile:
                    actor = u
                    break
        totals["convoy_waste"] += sum(d for u, d in first.items()
                                      if u != actor)
        totals["convoy_groups"] += 1
        if len(samples["convoy"]) < 12:
            samples["convoy"].append(
                {"seed": seed, "day": day, "tile": list(tile),
                 "units": sorted(units_here), "acted": acted})

    result = {"seed": seed, "score": score, "elapsed_s": round(elapsed, 1),
              "totals": totals,
              "move_ratio": round(totals["moves"] / max(1, totals["actions"]), 3),
              "samples": samples}
    with open(os.path.join(out_dir, f"move_audit_{seed}.json"), "w",
              encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="1,8,13")
    ap.add_argument("--out", default=os.path.join(ROOT, "tools", "out"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    lines = []
    for seed in seeds:
        r = run_seed(seed, args.out)
        t = r["totals"]
        lines.append("=" * 74)
        lines.append(f"SEED {seed}  score=${r['score']:,}  ({r['elapsed_s']}s)")
        lines.append(
            f"actions={t['actions']}  moves={t['moves']} "
            f"({r['move_ratio']:.1%})  tile_ops={t['tile_ops']}  pass={t['pass']}")
        lines.append(
            f"WASTE: stuck={t['stuck_moves']}  reversals={t['reversals']}  "
            f"switches={t['switches']} (abandoned {t['abandoned_steps']} steps)  "
            f"arrive_noact={t['arrive_noact']}  phantom={t['phantom_arrivals']}")
        lines.append(
            f"       align: move_violations={t['align_move_violation']}  "
            f"frame_pos_mismatch={t['align_frame_pos_mismatch']}  "
            f"shed_pingpong={t['shed_pingpong']}  "
            f"idle_pass_with_jobs={t['idle_pass_with_jobs']}  "
            f"convoy_groups={t['convoy_groups']}  "
            f"convoy_waste={t['convoy_waste']} steps (upper bound)")
        for k, v in r["samples"].items():
            if v:
                lines.append(f"  sample[{k}]: " + json.dumps(v[:3]))
    report = "\n".join(lines)
    with open(os.path.join(args.out, "move_audit_report.txt"), "w",
              encoding="utf-8") as fh:
        fh.write(report + "\n")
    print(report)


if __name__ == "__main__":
    main()

