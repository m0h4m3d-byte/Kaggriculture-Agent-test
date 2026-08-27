"""MINI decisive probe: ~30-step episodes, starter vs starter.

Compares observed EGG/CARROT/TOMATO prices between stock and patched engines.
Runs in seconds instead of full games.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

STEPS = 31


def run_one(use_patch):
    if use_patch:
        import engine_server_patch as esp
        esp.activate()
    from kaggle_environments import make
    env = make("kaggriculture", configuration={"episodeSteps": STEPS}, debug=False)
    maxp = {"EGG": 0, "CARROT": 0, "TOMATO": 0}
    for s in env.run(["starter", "starter"]):
        try:
            pr = s[0]["observation"]["market"]["prices"]
            for k in maxp:
                v = pr.get(k)
                if isinstance(v, (int, float)):
                    maxp[k] = max(maxp[k], int(v))
        except Exception:
            pass
    return maxp


if __name__ == "__main__":
    import kaggle_environments.envs.kaggriculture.kaggriculture as K
    import engine_server_patch as esp

    print("module:", K.__file__)
    print("stock CARROT T entry below_func:", K.MARKET_PARAMS["CARROT"]["below_func"])
    off = run_one(False)
    print("STOCK 30-steps:", off)
    esp.activate()
    print("patched flag:", getattr(K, "_KAGG_SP_PATCHED", False),
          "| module market_price is server fn:",
          K.market_price is esp.market_price_server)
    on = run_one(True)
    print("SERVER 30-steps:", on)
    print("DELTAS:", {k: on[k] - off[k] for k in off})