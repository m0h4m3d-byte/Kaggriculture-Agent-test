"""ENGINE SERVER PATCH (step-0) — align the LOCAL kaggle_environments engine's
price curves with the Kaggle SERVER.

The installed site-packages kaggriculture engine ships the OLD pricing shapes
(CARROT/TOMATO/EGG use linear/log); the Kaggle server (and GitHub-master, see
tools/engines/kaggriculture_server.py) uses the `hinge` shape for those three.
Every local BATCH gate (30-seed A/B, T5c etc.) therefore optimised against
NON-server price curves. This module monkey-patches the loaded engine module's
   * MARKET_PARAMS   (server entries for CARROT/TOMATO/EGG)
   * _shape()        (hinge-aware, 3-arg server version)
   * market_price()  (calls _shape with T, exactly as the server port)
so subsequent `make("kaggriculture", ...)` episodes price like the server.

Usage:
    import tools.engine_server_patch as esp
    esp.activate()          # before make()
    ...
    esp.deactivate()        # restore original local behaviour

The patch is process-wide (module-level globals) and idempotent —
activate() may be called repeatedly; deactivate() restores the last original.

NOTE (honest scope): this aligns PRICING only. The server's SELL-from-hands
behaviour (shed_adj, proven in D0) is not in either engine copy; full
server-faithful SELL is modelled in tools/econ_twin.py and stays a separate
follow-up for the gate harness.
"""
import math

# --- server pricing (vendored from tools/engines/kaggriculture_server.py) ----

HINGE_GAIN = 8.0

MARKET_I0 = 10000

MARKET_PARAMS_SERVER = {
    "WHEAT":      {"base":  25, "I0": MARKET_I0, "T": 400, "below_func": "sqrt",   "below_target": 0.80, "above_func": "log",    "above_target": 0.20},
    "CARROT":     {"base":  35, "I0": MARKET_I0, "T": 450, "below_func": "hinge",  "below_target": 1.00, "above_func": "sqrt",   "above_target": 0.70},
    "TOMATO":     {"base":  60, "I0": MARKET_I0, "T": 200, "below_func": "hinge",  "below_target": 0.40, "above_func": "sqrt",   "above_target": 0.60},
    "STRAWBERRY": {"base": 120, "I0": MARKET_I0, "T": 100, "below_func": "sqrt",   "below_target": 0.70, "above_func": "linear", "above_target": 1.60},
    "MELON":      {"base": 250, "I0": MARKET_I0, "T": 300, "below_func": "log",    "below_target": 0.20, "above_func": "sq",     "above_target": 3.60},
    "EGG":        {"base":  50, "I0": MARKET_I0, "T": 332, "below_func": "hinge",  "below_target": 0.40, "above_func": "log",    "above_target": 0.20},
    "MILK":       {"base": 160, "I0": MARKET_I0, "T": 122, "below_func": "sqrt",   "below_target": 0.60, "above_func": "linear", "above_target": 1.60},
    "WOOL":       {"base": 200, "I0": MARKET_I0, "T": 105, "below_func": "log",    "below_target": 0.20, "above_func": "sq",     "above_target": 3.20},
    "FERTILIZER": {"base": 100, "I0": MARKET_I0, "T": 200, "below_func": "linear", "below_target": 0.40, "above_func": "linear", "above_target": 0.40},
}


def _shape_server(func, x, T=None):
    x = max(0.0, x)
    if func == "linear":
        return x
    if func == "sq":
        return x * x
    if func == "sqrt":
        return math.sqrt(x)
    if func == "log":
        return math.log(1.0 + x)
    if func == "log10":
        return math.log10(1.0 + x)
    if func == "hinge":
        if not T or T <= 0:
            return x
        u = x / T
        return u + HINGE_GAIN * max(0.0, u - 1.0) ** 2
    return x


def market_price_server(item, inventory, params=None):
    p = (params or MARKET_PARAMS_SERVER)[item]
    base = p["base"]
    I0 = p["I0"]
    T = p["T"]
    if inventory < I0:
        f = p["below_func"]
        amp = p["below_target"] * base / _shape_server(f, T, T)
        price = base + amp * _shape_server(f, I0 - inventory, T)
    else:
        f = p["above_func"]
        amp = p["above_target"] * base / _shape_server(f, T, T)
        price = base - amp * _shape_server(f, inventory - I0, T)
    return max(1, int(round(price)))


# --- activation bookkeeping ------------------------------------------------

def _originals(k):
    return (getattr(k, "_shape", None),
            getattr(k, "market_price", None),
            getattr(k, "MARKET_PARAMS", None))


def activate():
    """Swap the loaded engine module to server pricing. Idempotent."""
    import kaggle_environments.envs.kaggriculture.kaggriculture as k
    if getattr(k, "_KAGG_SP_PATCHED", False):
        return
    sh, mp, pm = _originals(k)
    k._KAGG_SP_ORIG_SHAPE = sh
    k._KAGG_SP_ORIG_PRICE = mp
    k._KAGG_SP_ORIG_PARAMS = pm
    k._shape = _shape_server
    k.market_price = market_price_server
    k.MARKET_PARAMS = dict(MARKET_PARAMS_SERVER)
    k._KAGG_SP_PATCHED = True


def deactivate():
    """Restore the original local engine pricing. Idempotent."""
    import kaggle_environments.envs.kaggriculture.kaggriculture as k
    if not getattr(k, "_KAGG_SP_PATCHED", False):
        return
    k._shape = k._KAGG_SP_ORIG_SHAPE
    k.market_price = k._KAGG_SP_ORIG_PRICE
    k.MARKET_PARAMS = k._KAGG_SP_ORIG_PARAMS
    del k._KAGG_SP_ORIG_SHAPE, k._KAGG_SP_ORIG_PRICE, k._KAGG_SP_ORIG_PARAMS
    del k._KAGG_SP_PATCHED


class server_pricing:
    """Context manager: server pricing active inside the block."""

    def __enter__(self):
        activate()
        return self

    def __exit__(self, *exc):
        deactivate()
        return False


if __name__ == "__main__":
    import kaggle_environments.envs.kaggriculture.kaggriculture as k
    print("BEFORE:", k.MARKET_PARAMS["CARROT"]["below_func"])
    activate()
    print("ACTIVE: ", k.MARKET_PARAMS["CARROT"]["below_func"])
    print("CARROT@20000 =", k.market_price("CARROT", 20000))
    deactivate()
    print("AFTER:  ", k.MARKET_PARAMS["CARROT"]["below_func"])