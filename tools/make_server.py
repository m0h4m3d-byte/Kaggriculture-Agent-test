"""SERVER-CURVE make() helper (step-0, OPT-IN).

Wraps kaggle_environments.make() with the server pricing patch so a local-gate
harness can opt into server-faithful price curves WITHOUT touching the default
behaviour of the existing 30-seed gates:

    from make_server import make_server
    env = make_server("kaggriculture", configuration={...})

Activation is decided by one flag:
   * KAGG_ENGINE_SERVER=1  -> patch activated (server hinge curves)
   * unset/0              -> stock local engine (historical baselines)

Historic 30-seed baselines were measured on the OLD curves; flipping the flag
re-baselines every number. Treat the two regimes as different measurement
spaces until a re-baseline is committed.
"""
import os


def make_server(env_id, configuration=None, debug=False):
    import kaggle_environments as KE
    if os.environ.get("KAGG_ENGINE_SERVER", "") == "1":
        import engine_server_patch as esp
        esp.activate()
    return KE.make(env_id, configuration=configuration or {}, debug=debug)


if __name__ == "__main__":
    import os
    os.environ.setdefault("KAGG_ENGINE_SERVER", "1")
    k = __import__("kaggle_environments.envs.kaggriculture.kaggriculture",
                   fromlist=["x"])
    import engine_server_patch as esp
    esp.activate()
    print("CARROT below_func =", k.MARKET_PARAMS["CARROT"]["below_func"])