"""Paired smoke A/B core for the V18 promotion (SENTINEL_MILK_PEAK ON).

Imported by zero-argument wrappers _smoke_arm0.py (baseline, flag OFF) and
_smoke_arm1.py (candidate, shipped default). Runs seeds 1..6 vs STARTER.
Expect bit-identical scores across arms on local seeds = no-harm proof.
"""
import os
import sys

sys.path.insert(0, ".")


def run(arm: str, log_path: str):
    os.environ["KAGG_SENTINEL_MILK_PEAK"] = arm
    import src.economy as econ  # noqa: E402  (imports AFTER the env pin)

    assert econ.SENTINEL_MILK_PEAK == (arm != "0"), "arm wiring broken"

    from kaggle_environments import make  # noqa: E402
    import src.main as mm  # noqa: E402

    out = open(log_path, "w", encoding="utf-8")

    def P(*a):
        print(*a)
        print(*a, file=out)
        out.flush()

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

    line = f"{arm}|{','.join(str(scores[s]) for s in sorted(scores))}"
    with open(os.path.join("tools", "out", "_smoke_scores.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")
    P("done")
    out.close()
