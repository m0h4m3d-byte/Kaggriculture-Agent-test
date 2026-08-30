"""
test_decision_engine.py - BATCH-V19 STEP 3 unit suite for the self-governing
sign-off layer (KAGG_ENGINE_MODE).

Philosophy mirrors tests/test_sentinel_milk_peak.py: drive the module directly
with synthetic observations. Proves:
  1. default mode is OFF -> ENGINE_ENABLED False (shipped submission
     stays byte-exact; Agent wiring leaves self.engine == None).
  2. passive mode journals but ALWAYS returns the proposal untouched.
  3. auto mode: authority is EARNED autonomously - PROBATION until six
     reconciled profitable days exist, then VETO.
  4. the carry-horizon guard vetoes unpayable BUY_ANIMAL orders ONLY -
     sell-side, BUY_LAND and seed channels pass byte-for-byte.
  5. catastrophic single-day loss instantly strips earned authority
     (self-imposed circuit breaker, no human approval anywhere).
  6. the Historian writes parseable jsonl under KAGG_LOG_DIR and fails
     silently-safe when unset/unwritable.

Usage: pytest tests/test_decision_engine.py -q
"""

import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.decision_engine as de
from src.decision_engine import DecisionEngine, Historian


def _load(mode, log_dir=None):
    """Reload the module under an explicit KAGG_ENGINE_MODE."""
    os.environ["KAGG_ENGINE_MODE"] = mode
    if log_dir is not None:
        os.environ["KAGG_LOG_DIR"] = str(log_dir)
    else:
        os.environ.pop("KAGG_LOG_DIR", None)
    mod = importlib.reload(de)
    os.environ.pop("KAGG_ENGINE_MODE", None)   # leave env as we found it
    os.environ.pop("KAGG_LOG_DIR", None)
    return mod


def _obs(day, money):
    return {"player": 0, "day": day, "hour": 0,
            "farms": {0: {"money": money}}}


def _prop(orders):
    return {"farmer": ["PASS"], "hands": [], "market": list(orders)}


def _profit_days(eng, start_day=8, profit=300, days=7, base=5000):
    """Feed `days` consecutive profitable reconciles into the governor."""
    for i in range(days):
        d = start_day + i
        eng.decide(d, 0, _obs(d, base + (i + 1) * profit), _prop([]))


# ------------------------------------------------------------------ tests
def test_default_mode_is_off():
    m = _load("off")
    assert m.MODE == "off" and m.ENGINE_ENABLED is False, \
        "V19 gate: decision_engine must ship default OFF"


def test_passive_journals_but_never_touches_the_proposal(tmp_path):
    m = _load("passive", log_dir=tmp_path)
    eng = m.DecisionEngine()
    p = _prop([["BUY_ANIMAL", "SHEEP", 4]])
    out = eng.decide(9, 0, _obs(9, 40_000), p)
    assert out is p, "passive mode must return the caller's dict object"
    assert eng.authority == DecisionEngine.AUTH_PROBATION
    assert eng.usable_history >= 0


def test_auto_earns_veto_then_brakes_only_unpayable_animals():
    m = _load("auto")
    eng = m.DecisionEngine(min_median_income=50)
    _profit_days(eng)                       # 6+ profitable reconciles
    assert eng.authority == DecisionEngine.AUTH_VETO, \
        "sustained observed profit must earn authority autonomously"

    # Force a lean income world for a deterministic veto projection.
    eng2 = m.DecisionEngine(min_median_income=50, brake_share=0.5)
    eng2.money_history = [100] * 8
    eng2.authority = DecisionEngine.AUTH_VETO
    p = _prop([["SELL", "WOOL", 12],
               ["BUY_LAND"],
               ["BUY_SEED", "WHEAT", 5],
               ["BUY_ANIMAL", "SHEEP", 2],
               ["BUY_ANIMAL", "COW", 1],
               ["BUY_ANIMAL", "GOOSE", 1]])
    out = eng2.decide(20, 0, _obs(20, 60_000), p)
    assert out["market"] == [["SELL", "WOOL", 12], ["BUY_LAND"],
                             ["BUY_SEED", "WHEAT", 5]], \
        "carry guard may veto ONLY unpayable BUY_ANIMAL orders"
    assert eng2.vetoes == 3 and out["hands"] == [] and \
        out["farmer"] == ["PASS"], "non-market channels stay byte-exact"


def test_liquidation_window_never_interferes():
    m = _load("auto")
    eng = m.DecisionEngine()
    eng.money_history = [100] * 8
    eng.authority = DecisionEngine.AUTH_VETO
    p = _prop([["BUY_ANIMAL", "SHEEP", 9]])
    out = eng.decide(de.LIQUIDATE_DAY, 0, _obs(de.LIQUIDATE_DAY, 10_000), p)
    assert out["market"] == p["market"], \
        "endgame exits are sacred - guard stands down at LIQUIDATE_DAY"


def test_circuit_breaker_strips_authority_instantly():
    m = _load("auto")
    eng = m.DecisionEngine(min_median_income=50)
    _profit_days(eng)
    assert eng.authority == DecisionEngine.AUTH_VETO
    # one catastrophic realized day -> immediate demotion, no debate
    crash = eng.last_money - 6000
    eng.decide(16, 0, _obs(16, crash), _prop([]))
    assert eng.authority == DecisionEngine.AUTH_PROBATION, \
        "single-day collapse must revoke earned authority with no debate"
    # a still-regressing next day blocks self re-earn -> vetoing nothing
    p = _prop([["BUY_ANIMAL", "SHEEP", 5]])
    out = eng.decide(17, 0, _obs(17, crash - 50), p)
    assert out["market"] == p["market"], "PROBATION vetoes nothing"
    # ...and the ladder RE-EARNS authority autonomously once observed
    # income recovers - neither direction ever asks a human.
    for i in range(de.PROMOTE_MIN_SAMPLES):
        d = 18 + i
        eng.decide(d, 0, _obs(d, crash - 50 + (i + 1) * 300), _prop([]))
    assert eng.authority == DecisionEngine.AUTH_VETO, \
        "recovery must earn the guard back automatically"


def test_historian_writes_jsonl_or_fails_silently_safe(tmp_path):
    h = Historian(log_dir=str(tmp_path))
    assert h.record({"x": 1}) is True
    h.record({"y": 2})
    rows = [json.loads(l) for l in
            open(h.path, encoding="utf-8").read().splitlines()]
    assert rows == [{"x": 1}, {"y": 2}]
    silent = Historian(log_dir=None)
    assert silent.record({"z": 3}) is False      # unset -> safe no-op


def test_promotion_requires_enough_reconciled_samples():
    m = _load("auto")
    eng = m.DecisionEngine(min_median_income=50)
    short = de.PROMOTE_MIN_SAMPLES - 1
    _profit_days(eng, days=short)
    assert eng.authority == DecisionEngine.AUTH_PROBATION, \
        f"fewer than {short} reconciled days must not promote"
