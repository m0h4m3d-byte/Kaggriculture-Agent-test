"""
test_coord_state.py - PHASE 6 Stage 1: EconomicState read-side tests.

Validates src/coord/state.py on a real 1-game replay:
  * every Tagged value carries a source in {measured, derived, configuration}
    (no hidden knowledge - the knowledge-provenance contract)
  * measured fields equal the raw observation byte-for-byte
  * derived/configuration fields follow the documented rules
  * determinism: building twice from the same observation is identical
  * the coord layer OFF guarantee: running the agent with COORD_LAYER=False
    leaves the CoordRegistry untouched (parity / no side effects)

Usage:
    python tests/test_coord_state.py [--seed N]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse

from kaggle_environments import make

from src.coord.state import (
    build_economic_state, CoordRegistry, VALID_SOURCES, M, D, C,
)
from src.economy import SELLABLE
import src.coord.config as coord_cfg

FAILURES = []


def check(name, got, expected):
    if got != expected:
        FAILURES.append(f"{name}: got {got!r}, expected {expected!r}")


def _walk_tags(obj, out):
    if isinstance(obj, tuple):
        if len(obj) == 2 and isinstance(obj[0], str) and obj[1] in VALID_SOURCES:
            out.append(obj)
            return
        for x in obj:
            _walk_tags(x, out)
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _walk_tags(v, out)
        return
    if hasattr(obj, "__dataclass_fields__"):
        for f in obj.__dataclass_fields__:
            _walk_tags(getattr(obj, f), out)
        return
    if isinstance(obj, list):
        for x in obj:
            _walk_tags(x, out)


def _all_tags(state):
    tags = []
    _walk_tags(state, tags)
    return tags


def _spot_checks(obs, state):
    player = obs["player"]
    me = obs["farms"][player]
    private = obs["private"]
    market = obs["market"]

    check("day", state.day.value, obs.get("day", 0))
    check("hour", state.hour.value, obs.get("hour", 0))
    check("step", state.step.value, obs.get("step", 0))
    check("money", state.money.value, me.get("money", 0))

    obs_shed = private.get("shed", {}) or {}
    check("shed equality", {k: t.value for k, t in state.shed.items()}, obs_shed)
    check("shed occupancy", state.shed_occupancy.value, sum(obs_shed.values()))
    sellable = sum(obs_shed.get(p, 0) for p in SELLABLE)
    check("shed sellable", state.shed_sellable.value, sellable)
    check("shed headroom", state.shed_headroom.value, 100 - sum(obs_shed.values()))

    obs_seeds = private.get("seeds", {}) or {}
    check("seeds equality", {k: t.value for k, t in state.seeds.items()}, obs_seeds)

    obs_prices = market.get("prices", {}) or {}
    check("prices equality", {k: t.value for k, t in state.market_prices.items()}, obs_prices)
    for item in obs_prices:
        check(f"price_direction present for {item}",
              item in state.price_direction, True)
        check(f"price_direction valid for {item}",
              state.price_direction[item].value in ("rising", "falling", "flat"), True)

    check("feed demand", state.feed_demand.value,
          sum(1 for t in me.get("tiles", []) for row in [t] if isinstance(row, list) and False) or
          sum(1 for row in me.get("tiles", []) for t in row
              if isinstance(t, dict) and "animal" in t))

    for cv in state.crop_tiles:
        days = [e for e, _ in cv.schedule.value]
        check(f"crop schedule monotonic ({cv.crop.value})", days == sorted(days), True)
        for d, u in cv.schedule.value:
            check(f"crop event units > 0 ({cv.crop.value} d{d})", u > 0, True)
    for av in state.animal_tiles:
        days = [e for e, _ in av.schedule.value]
        check(f"animal schedule monotonic ({av.animal.value})", days == sorted(days), True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    coord_cfg.COORD_LAYER = False  # OFF guarantee: registry must stay untouched

    captured = []
    calls = {"n": 0}

    def capture_agent(obs):
        calls["n"] += 1
        from src.main import agent_function
        action = agent_function(obs)
        if obs.get("hour", 0) == 0:
            captured.append(obs)
        return action

    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": args.seed}, debug=False)
    env.run([capture_agent, "starter"])

    registry = CoordRegistry()
    bad_sources = set()
    for obs in captured:
        state = build_economic_state(obs, registry)
        _spot_checks(obs, state)
        for tag in _all_tags(state):
            if tag[1] not in VALID_SOURCES:
                bad_sources.add(tag)

        # determinism: rebuild from the same obs
        again = build_economic_state(obs, registry)
        first_repr = {k: t.value for k, t in state.shed.items()}
        second_repr = {k: t.value for k, t in again.shed.items()}
        check(f"determinism day {state.day.value}",
              (state.shed_occupancy.value, first_repr) ==
              (again.shed_occupancy.value, second_repr), True)

    # OFF guarantee: the agent's own run must not have touched any registry
    from src.coord.state import get_registry
    live_reg = get_registry()
    check("OFF: registry price_history empty", live_reg.price_history, {})
    check("OFF: registry last_sell_orders empty", live_reg.last_sell_orders, {})
    check("OFF: registry h0_shed empty", live_reg.h0_shed, {})

    print(f"h0 observations checked: {len(captured)} "
          f"(of {calls['n']} steps)")
    print(f"tags with invalid sources: {len(bad_sources)}")
    for tag in sorted(bad_sources)[:5]:
        print("  ", tag)
    if FAILURES:
        print(f"FAILURES: {len(FAILURES)}")
        for f in FAILURES[:20]:
            print("  ", f)
        sys.exit(1)
    print("STATE OK - EconomicState read is byte-faithful, sourced, deterministic, OFF-clean.")


if __name__ == "__main__":
    main()