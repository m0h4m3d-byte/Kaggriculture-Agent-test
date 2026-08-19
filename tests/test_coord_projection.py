"""
test_coord_projection.py - PHASE 6 Stage 1: projection structure + invariants.

On a real replay (coord layer ON) the projection must satisfy:
  * horizon day sequence today+1 .. today+HORIZON_DAYS (h0-boundary timing)
  * the ledger identity per day:
        net_delta == (arrivals + in_transit + buys) - (feed + committed
        + policy sales) - discarded
    (buys includes the animal purchases the env lands in the shed, B4)
    and flow.occupancy == previous occupancy + net_delta
  * every quantity non-negative; occupancy <= SHED_CAPACITY (capacity
    clamp, overflow reported as discarded)
  * force_dump <=> sellable >= SHED_DUMP_AT (mirrors economy._sell)
  * interpretability: built_day/hour + non-empty notes
  * the parity contract: COORD_LAYER ON vs OFF produce byte-identical
    action streams on the same seeds (the layer never changes decisions)

Usage:
    python tests/test_coord_projection.py [--games N]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
import time

from kaggle_environments import make

from src.coord.state import build_economic_state, get_registry
from src.coord.projection import build_projection
from src.coord.config import HORIZON_DAYS
from src.economy import SHED_CAPACITY, SHED_DUMP_AT, SELLABLE
import src.coord.config as coord_cfg

FAILURES = []


def check(name, got, expected):
    if got != expected:
        FAILURES.append(f"{name}: got {got!r}, expected {expected!r}")


def _run_game(seed, collect_actions=False):
    """Run one game with the current COORD_LAYER value; return (actions, end)."""
    from src.main import agent_function
    actions = []
    timings = []

    def wrapped(obs):
        t0 = time.perf_counter()
        action = agent_function(obs)
        timings.append(time.perf_counter() - t0)
        if collect_actions:
            actions.append((obs.get("day", 0), obs.get("hour", 0), action))
        return action

    env = make("kaggriculture",
               configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    env.run([wrapped, "starter"])
    return actions, timings, env


def _verify(seed):
    registry = get_registry()
    registry.reset()
    actions, timings, env = _run_game(seed)

    base = None
    for day in sorted(registry.h0_projections):
        proj = registry.h0_projections[day]
        check(f"d{day} built_day", proj.built_day, day)
        check(f"d{day} built_hour", proj.built_hour, 0)
        check(f"d{day} horizon", proj.horizon, HORIZON_DAYS)
        check(f"d{day} notes", len(proj.notes) > 0, True)
        check(f"d{day} peak >= last occupancy",
              proj.peak_occupancy >= proj.days[-1].occupancy, True)
        check(f"d{day} Q6: h0 shed total recorded",
              registry.h0_shed_totals.get(day)
              == sum(registry.h0_shed[day].values()), True)
        check(f"d{day} Q6: projected discard totals recorded",
              registry.projected_discards.get(day)
              == sum(getattr(f, "discarded", 0) for f in proj.days), True)

        expected_day = day + 1
        prev_occ = sum(registry.h0_shed[day].values()) if day in registry.h0_shed else 0
        for flow in proj.days:
            check(f"d{day} flow day sequence", flow.day, expected_day)
            expected_day += 1

            inflows = (sum(flow.crop_arrivals.values())
                       + sum(flow.animal_production.values())
                       + flow.fert_collected
                       + sum(flow.in_transit_drop.values())
                       + flow.wheat_bought + flow.fert_bought
                       + flow.animal_bought)
            outflows = (flow.feed_consumption
                        + sum(flow.committed_removed.values())
                        + sum(flow.policy_sales.values()))
            expected_delta = inflows - outflows - flow.discarded
            check(f"d{day}->d{flow.day} net_delta identity",
                  flow.net_delta, expected_delta)

            check(f"d{flow.day} occupancy = prev + net_delta",
                  flow.occupancy, prev_occ + flow.net_delta)
            prev_occ = flow.occupancy

            for v in (flow.fert_collected, flow.wheat_bought, flow.fert_bought,
                      flow.animal_bought, flow.feed_consumption,
                      flow.discarded):
                check(f"d{flow.day} non-negative quantity", v >= 0, True)
            check(f"d{flow.day} occupancy <= capacity",
                  flow.occupancy <= SHED_CAPACITY, True)
            check(f"d{flow.day} raw occupancy = clamped + discarded "
                  "(the overflow stays visible to the coordination)",
                  flow.raw_occupancy == flow.occupancy + flow.discarded,
                  True)
            check(f"d{flow.day} force_dump <-> sellable >= {SHED_DUMP_AT}",
                  flow.force_dump, flow.sellable >= SHED_DUMP_AT)
            for p in SELLABLE:
                if p in flow.policy_sales:
                    check(f"d{flow.day} policy sale amount sane ({p})",
                          flow.policy_sales[p] >= 0, True)
        base = prev_occ
    return timings


def _check_gate_units():
    """X2b gate unit semantics: the boundary of the live-field mix rule."""
    import types
    from src.coord.projection import _wheat_planting_stopped

    class _C:
        def __init__(self, v):
            self.value = v

    class _T:
        def __init__(self, v):
            self.crop = _C(v)

    def mk(straw, wheat):
        tiles = [_T("STRAWBERRY") for _ in range(straw)] \
            + [_T("WHEAT") for _ in range(wheat)]
        return types.SimpleNamespace(crop_tiles=tiles)

    check("boundary: equal mix activates", _wheat_planting_stopped(mk(3, 3)), True)
    check("boundary: berry-majority activates", _wheat_planting_stopped(mk(5, 3)), True)
    check("non-activation: wheat-majority", _wheat_planting_stopped(mk(3, 5)), False)
    check("non-activation: wheat only", _wheat_planting_stopped(mk(0, 4)), False)
    check("empty field activates (benign: the registry rate is 0 with "
          "no plantings)", _wheat_planting_stopped(mk(0, 0)), True)


def _verify_x2b_gate(seed):
    """X2b gate semantics on a real replay:
      * the live-field flip (strawberries >= wheat) activates the gate at a
        build BEFORE the registry's recorded series shows the wheat stop
        (record() runs AFTER each build, so the registry lags one day)
      * gate-on vs gate-off projections differ ONLY in the wheat
        extrapolation cells (p_day > today); every other item is identical
      * pre-flip builds keep the extrapolation (gate inactive)
    """
    import src.coord.projection as proj_mod
    from src.coord.projection import _wheat_planting_stopped

    captured = {}
    orig = proj_mod.build_projection

    def wrapped(state, registry=None, horizon=None):
        if 8 <= state.day.value <= 17:
            captured[state.day.value] = state
        if horizon is not None:
            return orig(state, registry, horizon)
        return orig(state, registry)

    proj_mod.build_projection = wrapped
    try:
        _run_game(seed)
    finally:
        proj_mod.build_projection = orig

    days = sorted(captured)
    flip = None
    for d in days:
        gate = _wheat_planting_stopped(captured[d])
        if flip is None and gate:
            flip = d
        if d >= 13:
            check(f"seed {seed} d{d}: gate active from B13 on", gate, True)
    check(f"seed {seed}: first gate-active build found in [10, 15]",
          flip is not None, True)
    if flip is not None:
        check(f"seed {seed}: first gate-active build <= B14 (the registry "
              "only sees the wheat stop at B14+)", flip <= 14, True)
        reg = get_registry()
        visible = [k for k in reg.planted_by_day
                   if k <= flip - 2
                   and reg.planted_by_day[k].get("WHEAT", 0) > 0]
        last_wheat = max(visible) if visible else None
        check(f"seed {seed}: at the flip build the registry still sees wheat "
              "in its 3-day window (the gate fires before the registry update)",
              last_wheat is not None and flip - last_wheat <= 3, True)

    for d in (flip, flip - 1):
        if d not in captured:
            continue
        st = captured[d]
        reg = get_registry()
        on = orig(st, reg)
        proj_mod._wheat_planting_stopped = lambda state: False
        try:
            off = orig(st, reg)
        finally:
            proj_mod._wheat_planting_stopped = _wheat_planting_stopped
        for f_on, f_off in zip(on.days, off.days):
            for item in ("STRAWBERRY", "MELON", "CARROT", "TOMATO"):
                check(f"seed {seed} d{d}: {item} arrivals identical on/off",
                      f_on.crop_arrivals.get(item), f_off.crop_arrivals.get(item))
            if f_on.day - 3 > st.day.value:
                check(f"seed {seed} d{d}: wheat extrapolation cell gate-on <= off",
                      f_on.crop_arrivals.get("WHEAT", 0)
                      <= f_off.crop_arrivals.get("WHEAT", 0), True)
            else:
                check(f"seed {seed} d{d}: wheat schedule cell identical on/off",
                      f_on.crop_arrivals.get("WHEAT"),
                      f_off.crop_arrivals.get("WHEAT"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=1)
    args = ap.parse_args()

    coord_cfg.COORD_LAYER = True
    timings = []
    for seed in range(1, args.games + 1):
        timings += _verify(seed)
    _check_gate_units()
    for seed in range(1, 4):
        _verify_x2b_gate(seed)

    # ---- parity: ON vs OFF action streams on the same seeds ----
    off_streams = {}
    coord_cfg.COORD_LAYER = False
    for seed in range(1, 4):
        actions, _, _ = _run_game(seed, collect_actions=True)
        off_streams[seed] = actions
    on_streams = {}
    coord_cfg.COORD_LAYER = True
    for seed in range(1, 4):
        actions, _, _ = _run_game(seed, collect_actions=True)
        on_streams[seed] = actions
    for seed in range(1, 4):
        off = off_streams[seed]
        on = on_streams[seed]
        check(f"seed {seed}: action stream length identical", len(on), len(off))
        if len(on) == len(off):
            diffs = [i for i, (a, b) in enumerate(zip(on, off)) if a != b]
            check(f"seed {seed}: zero differing steps", len(diffs), 0)
            if diffs:
                for i in diffs[:3]:
                    print(f"  step {i}: ON={on[i]!r} OFF={off[i]!r}")
    coord_cfg.COORD_LAYER = True  # leave ON for the validate script

    if timings:
        print(f"mean coord-layer step time: {sum(timings) / len(timings) * 1e6:.1f} us "
              f"({len(timings)} steps)")
    if FAILURES:
        print(f"FAILURES: {len(FAILURES)}")
        for f in FAILURES[:20]:
            print("  ", f)
        sys.exit(1)
    print("PROJECTION OK - ledger identity, capacity clamp, force-dump gate, "
          "and ON/OFF parity all hold.")


if __name__ == "__main__":
    main()