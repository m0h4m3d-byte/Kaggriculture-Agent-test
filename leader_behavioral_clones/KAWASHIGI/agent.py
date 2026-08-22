"""KAWASHIGI behavioral clone -- agent entry point.

Interface: agent(obs) -> {"farmer": [op, ...], "hands": [[op, ...], ...],
"market": [[op, item, qty], ...]}

The agent is a pure behavioral clone of the KAWASHIGI player from
replays/LEADER DATA/0KAWASHIGI.json (seat P0) and
replays/LEADER DATA/1KAWASHIGI.json (seat P1). It contains nothing from
any other source; see README.md for the full provenance report.
"""

from .state.farm_state import FarmState
from .policy.decisions import plan_day
from .actions.encoder import Encoder

# Per-episode context: the active day plan + the hourly encoder.
_ctx = {"day": None, "plan": None, "encoder": None}


def agent(obs):
    if not obs or not obs.get("farms"):
        return {"farmer": ["PASS"], "hands": [], "market": []}

    state = FarmState(obs)

    # A new day starts at hour 0: recompute the day plan and the job queues.
    if _ctx["day"] != state.day or state.hour == 0:
        _ctx["day"] = state.day
        _ctx["plan"] = plan_day(state)
        _ctx["encoder"] = Encoder(_ctx["plan"], state)

    return _ctx["encoder"].encode(state)


def reset():
    _ctx["day"] = None
    _ctx["plan"] = None
    _ctx["encoder"] = None
