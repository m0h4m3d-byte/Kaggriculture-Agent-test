"""Marker probe: pin down WHERE replay stores the action for a transition.

Local engine, both agents scripted:
  turn t==3: p0 sends BUY_SEED WHEAT x1 (-$10)
Then print, for each step index i: the recorded action of p0 and money trail.
Whichever steps[k] carries the marker tells us the storage convention
(k==3 => action stored at SOURCE index; k==4 => stored at DESTINATION index).
"""
import json
import sys

sys.path.insert(0, ".")
from kaggle_environments import make  # noqa: E402

MARKET_AT = {3: [["BUY_SEED", "WHEAT", 1]]}


def scripted(obs):
    p = obs["player"]
    t = obs.get("step", 0)
    m = MARKET_AT.get(t, []) if p == 0 else []
    return {"farmer": ["PASS"], "hands": [], "market": m}


env = make("kaggriculture", debug=True)
env.reset(num_agents=2)
env.run([scripted, scripted])
for i, st in enumerate(env.steps):
    a0 = st[0].get("action")
    money0 = st[0]["observation"]["farms"][0]["money"]
    seeds0 = st[0]["observation"].get("private", {}).get("seeds", {})
    print(f"step{i}: act0={json.dumps(a0)} money0={money0} seedsW={seeds0.get('WHEAT')}")

