"""
test_coord_projection.py - PHASE 6 Stage 1: projection structure + invariants.

On a real replay (coord layer ON) the projection must satisfy:
  * horizon day sequence today+1 .. today+HORIZON_DAYS (h0-boundary timing)
  * the ledger identity per day:
        net_delta == (arrivals + in_transit + buys) - (feed + committed
        + policy sales) - discarded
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

        expected_day = day + 1
        prev_occ = sum(registry.h0_shed[day].values()) if day in registry.h0_shed else 0
        for flow in proj.days:
            check(f"d{day} flow day sequence", flow.day, expected_day)
            expected_day += 1

            inflows = (sum(flow.crop_arrivals.values())
                       + sum(flow.animal_production.values())
                       + flow.fert_collected
                       + sum(flow.in_transit_drop.values())
                       + flow.wheat_bought + flow.fert_bought)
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
            check(f"d{flow.day} force_dump <-> sellable >= {SHED_DUMP_AT}",
                  flow.force_dump, flow.sellable >= SHED_DUMP_AT)
            for p in SELLABLE:
                if p in flow.policy_sales:
                    check(f"d{flow.day} policy sale amount sane ({p})",
                          flow.policy_sales[p] >= 0, True)
        base = prev_occ
    return timings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=1)
    args = ap.parse_args()

    coord_cfg.COORD_LAYER = True
    timings = []
    for seed in range(1, args.games + 1):
        timings += _verify(seed)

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