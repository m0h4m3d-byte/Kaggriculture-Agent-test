"""T5/T1 single-arm gate runner.

Usage:  python tools/exp_t51_gate.py [baseline|treatment] [n_seeds]

Runs src.main agent vs starter over seeds 1..N and reports BOTH reward and
end-of-game DEAD-SEED CAPITAL (sum private.seeds * SEED_COST), the direct
forensic metric behind T5/T1. Treatment arms are selected purely via env
vars read inside src/economy.py (KAGG_T5_FIELD_SEEDS / KAGG_T1_MELON_D0),
so baseline and treatment share byte-identical sources.
Writes tools/out/_t51_<arm>.json for the paired orchestrator.
"""
import json
import os
import statistics
import sys

sys.path.insert(0, ".")

ARM = sys.argv[1] if len(sys.argv) > 1 else "treatment"
N = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 30

ARM_FLAGS = {
    "baseline": {},
    "treatment": {"KAGG_T5_FIELD_SEEDS": "1", "KAGG_T1_MELON_D0": "1"},
    "lite": {"KAGG_T5B_WHEAT_D24": "1", "KAGG_T5B_BERRY_LATE": "1"},
    "t1": {"KAGG_T1_MELON_D0": "1"},
    "t5c": {"KAGG_T5C_BUFFER_FRAC": "0.5", "KAGG_T5B_WHEAT_D24": "1"},
}
if ARM not in ARM_FLAGS:
    raise SystemExit(f"unknown arm {ARM}; choose from {sorted(ARM_FLAGS)}")
for _k, _v in ARM_FLAGS[ARM].items():
    os.environ[_k] = _v

from kaggle_environments import make          # noqa: E402
import src.economy as econ                    # noqa: E402
import src.main as mm                         # noqa: E402

_expect = {
    "baseline": dict(T5=False, T1=False, W24=False, BERRY=False),
    "treatment": dict(T5=True, T1=True, W24=False, BERRY=False),
    "lite": dict(T5=False, T1=False, W24=True, BERRY=True),
    "t1": dict(T5=False, T1=True, W24=False, BERRY=False),
    "t5c": dict(T5=False, T1=False, W24=True, BERRY=False),
}[ARM]
assert econ.T5_FIELD_SEED_TARGETING == _expect["T5"], "flag wiring broken (T5)"
assert econ.T1_MELON_DAY0_ONLY == _expect["T1"], "flag wiring broken (T1)"
assert econ.T5B_WHEAT_D24_STOP == _expect["W24"], "flag wiring broken (W24)"
assert econ.T5B_BERRY_TAPER == _expect["BERRY"], "flag wiring broken (BERRY)"
if ARM == "t5c":
    assert abs(econ.T5C_BUFFER_FRAC - 0.5) < 1e-9, "flag wiring broken (FRAC)"
COST = econ.SEED_COST


def obs_private(cell):
    ob = cell.observation
    try:
        priv = ob.get("private")
        if priv is None:
            priv = getattr(ob, "private", None)
        return json.loads(json.dumps(priv)) or {}
    except Exception:
        return {}


results, dead_cap, wins = {}, {}, 0
for seed in range(1, N + 1):
    mm.agent.reset()
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([mm.agent_function, "starter"])
    r = int(env.steps[-1][0].reward or 0)
    opp = int(env.steps[-1][1].reward or 0)
    results[seed] = r
    priv = obs_private(env.steps[-1][0])
    seeds_left = priv.get("seeds") or {}
    dead = sum(int(n) * COST.get(c, 0) for c, n in seeds_left.items())
    dead_cap[seed] = dead
    won = "W" if r > opp else "L"
    wins += 1 if r > opp else 0
    print(f"[{ARM}] seed {seed:>3}: ${r:>8,} [{won}] dead_seeds=${dead:>6,} "
          f"(w{seeds_left.get('WHEAT', 0)}/s{seeds_left.get('STRAWBERRY', 0)}/m{seeds_left.get('MELON', 0)})",
          flush=True)

scores = list(results.values())
summary = {
    "arm": ARM, "n": N,
    "mean": statistics.mean(scores), "median": statistics.median(scores),
    "min": min(scores), "max": max(scores), "wins": wins,
    "dead_mean": statistics.mean(list(dead_cap.values())),
    "results": results, "dead_capital": dead_cap,
}
with open(f"tools/out/_t51_{ARM}.json", "w", encoding="utf-8") as fh:
    json.dump(summary, fh, indent=1)
print(f"\n[{ARM}] MEAN=${summary['mean']:,.0f} MED=${summary['median']:,.0f} "
      f"MIN=${summary['min']:,} MAX=${summary['max']:,} W={wins}/{N} "
      f"| DEAD-SEED MEAN=${summary['dead_mean']:,.0f}", flush=True)
