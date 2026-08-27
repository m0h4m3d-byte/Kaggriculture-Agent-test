"""DECISIVE probe: does the server-curve patch actually change game OUTPUTS?

Run seed S twice in one process: once with stock engine, once with the server
patch active, and compare (a) final money, (b) max observed EGG market price
(the product whose curve hinge drastically changes).

If money AND EGG prices are identical under both arms, the patch is NOT
propagating into make() — a mechanism failure the 30-seed 'coincidence' above
flagged. If prices differ but money matches, the agent is simply prie-insensitive
to EGG (also a critical finding for re-baselining).

    python tools/probe_patch_effect.py 5
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 5


def run_one(use_patch):
    import src.main as mm
    mm.agent.reset()
    if use_patch:
        import engine_server_patch as esp
        esp.activate()
    from kaggle_environments import make
    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": SEED}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = SEED
    max_egg = 0
    for s in env.run([mm.agent_function, "starter"]):
        try:
            m = s[0]["observation"]["market"]["prices"]["EGG"]
            if isinstance(m, (int, float)):
                max_egg = max(max_egg, m)
        except Exception:
            pass
    money = int(env.steps[-1][0].reward or 0)
    return money, max_egg


if __name__ == "__main__":
    import engine_server_patch as esp
    esp.deactivate()  # ensure clean initial stock state
    m_off, e_off = run_one(False)
    esp.deactivate()
    m_on, e_on = run_one(True)
    esp.deactivate()
    print(f"seed {SEED}")
    print(f"  stock (:old curves)  money={m_off:>8,}  max_EGG_price={e_off}")
    print(f"  server (:hinge)       money={m_on:>8,}  max_EGG_price={e_on}")
    print("  money_delta =", m_on - m_off, " egg_delta =", e_on - e_off)