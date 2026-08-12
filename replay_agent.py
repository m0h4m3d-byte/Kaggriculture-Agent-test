"""
replay_agent.py - Live opponent that replays the recorded actions of a chosen
player from a saved replay JSON, step by step.

Used to benchmark against the real playing style of a strong recorded agent
(the #1 player in no.1-plyer-win.json) instead of the built-in 'starter'.

Exposes:
    agent   -> replays player idx 1 (the winner in no.1-plyer-win.json)
    agent_p0 -> replays player idx 0 of the same file
"""

import json
import os

_REPLAY = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "replays", "no.1-plyer-win.json"
)

_actions = {}


def _load(player_idx):
    if player_idx in _actions:
        return _actions[player_idx]
    with open(_REPLAY, encoding="utf-8") as fh:
        data = json.load(fh)
    seq = []
    for st in data.get("steps") or []:
        if st and len(st) > player_idx and st[player_idx]:
            seq.append(st[player_idx].get("action") or {})
        else:
            seq.append(None)
    _actions[player_idx] = seq
    return seq


def _make(player_idx):
    seq = _load(player_idx)

    def repl_agent(obs, config=None):
        step = obs.get("step", 0)
        if step < len(seq) and seq[step]:
            return seq[step]
        return {"farmer": ["PASS"], "hands": [], "market": []}

    return repl_agent


agent = _make(1)
agent_p0 = _make(0)