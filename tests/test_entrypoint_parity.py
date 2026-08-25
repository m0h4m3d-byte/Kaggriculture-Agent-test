"""
test_entrypoint_parity.py - Guarantees the two agent entrypoints never diverge.

HISTORY (the defect this suite pins shut): the repo-root main.py is the file
Kaggle actually executes from the submission tarball, while all local tooling
imports src.main.agent_function. Root main.py silently lost the
`unlocked_shops` argument that src/main.py passes to
MarketEngine.build_orders - so the promoted V2A advisory (YARN_STORE signal)
never fired on the shipped path even though every local benchmark measured it.

This suite enforces:
  1. byte-identical main.py == src/main.py   (structural anti-drift pin)
  2. both modules expose a callable agent_function
  3. a real kaggle_environments episode driven through EACH entrypoint on a
     fixed seed produces bit-identical action-trajectory fingerprints and
     final reward (wiring-level parity, catches import-context breakage).

Usage:
    python -m pytest tests/test_entrypoint_parity.py -q
"""

import hashlib
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def _fingerprint(steps):
    """sha256 chain over every (step, agent-index, action) - mirrors tools/g0_parity.py."""
    h = hashlib.sha256()
    for i, step_states in enumerate(steps):
        for j, st in enumerate(step_states):
            h.update(f"{i}|{j}|".encode())
            h.update(json.dumps(getattr(st, "action", None), sort_keys=True,
                                default=str).encode("utf-8"))
            h.update(b"\x00")
    return h.hexdigest()[:32]


def test_entrypoints_are_byte_identical():
    assert _md5(os.path.join(ROOT, "main.py")) == \
        _md5(os.path.join(ROOT, "src", "main.py")), (
        "root main.py drifted from src/main.py - this is exactly how the V2A "
        "promotion was lost from the shipped agent. Copy one onto the other.")


def test_both_entrypoints_define_callable_agent_function():
    rmod = importlib.import_module("main")
    smod = importlib.import_module("src.main")
    assert callable(rmod.agent_function)
    assert callable(smod.agent_function)


def test_episode_trajectory_parity_root_vs_src():
    from kaggle_environments import make

    import main as rmod
    import src.main as smod

    cfg = {"episodeSteps": 240, "seed": 13}

    rmod.agent.reset()
    env_r = make("kaggriculture", configuration=cfg, debug=False)
    env_r.run([rmod.agent_function, "starter"])

    smod.agent.reset()
    env_s = make("kaggriculture", configuration=cfg, debug=False)
    env_s.run([smod.agent_function, "starter"])

    fp_r, fp_s = _fingerprint(env_r.steps), _fingerprint(env_s.steps)
    assert fp_r == fp_s, f"trajectory mismatch root={fp_r} src={fp_s}"
    assert env_r.steps[-1][0].reward == env_s.steps[-1][0].reward, \
        "final reward differs between entrypoints"
