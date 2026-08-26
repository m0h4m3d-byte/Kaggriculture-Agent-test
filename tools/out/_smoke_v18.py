"""Paired smoke A/B for the V18 promotion (SENTINEL_MILK_PEAK default ON).

Usage:
    python tools/out/_smoke_v18.py 0 <out_log>     # baseline arm (flag OFF)
    python tools/out/_smoke_v18.py 1 <out_log>     # candidate arm (default ON)
Runs seeds 1..6 vs STARTER; prints per-seed rewards. Expect bit-identical
scores across arms on local seeds (no crash regimes locally) = no-harm proof.
"""
import os
import sys

sys.path.insert(0, ".")
os.environ["KAGG_SENTINEL_MILK_PEAK"] = sys.argv[1]
log_path = sys.argv[2]

import src.economy as econ  # noqa: E402  (imports AFTER the env pin)

assert econ.SENTINEL_MILK_PEAK == (sys.argv[1] not in ("0", "")), "arm wiring broken"

from kaggle_environments import make  # noqa: E402
import src.main as mm  # noqa: E402

out = open(log_path, "w", encoding="utf-8")


def P(*a):
    print(*a)
    print(*a, file=out)


P(f"ARM SENTINEL={econ.SENTINEL_MILK_PEAK}")
scores = {}
for seed in range(1, 7):
    mm.agent.reset()
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([mm.agent_function, "starter"])
    r = int(env.steps[-1][0].reward or 0)
    scores[seed] = r
    P(f"seed {seed}: {r:,}")

identical_tag = ""
base_file = os.path.join("tools", "out", "_smoke_base_scores.txt")
with open(base_file, "a", encoding="utf-8") as f:
    f.write(f"{sys.argv[1]}|{','.join(str(scores[s]) for s in sorted(scores))}\n")
P("done")
out.close()
