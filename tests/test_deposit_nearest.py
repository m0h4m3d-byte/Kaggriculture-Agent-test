"""
test_deposit_nearest.py - unit pins for BATCH-D-DEP (KAGG_DEPOSIT_NEAREST).

Found by the 2026-08-30 full-coverage movement audit (tools/move_audit.py):
the legacy DEPOSIT job targets the shed tile nearest to the ORIGIN
(abs(sx)+abs(sy), no pos term) so every depositor in every quadrant walks to
(4,4). The flag (default OFF = bit-identical) retargets the deposit to the
unit's OWN nearest shed tile at dispatch time.

Usage: pytest tests/test_deposit_nearest.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.planner as pl
from src.planner import FarmPlanner


def _act(flag_on):
    old = pl.DEPOSIT_NEAREST
    try:
        pl.DEPOSIT_NEAREST = flag_on
        planner = FarmPlanner()
        planner.reset()
        # unit at (5,9): origin-nearest shed tile = (4,4) (legacy) vs its own
        # nearest = (5,5) (fix); the x-first stepper makes the FIRST move
        # differ: WEST toward (4,4) vs SOUTH toward (5,5).
        jobs = [((4, 4), "DEPOSIT", 2, "MELON", 0)]
        return planner.unit_action([5, 9], 0, jobs, set(), {"MELON": 3}, {})
    finally:
        pl.DEPOSIT_NEAREST = old


def test_default_is_off():
    assert pl.DEPOSIT_NEAREST is False


def test_off_keeps_legacy_origin_nearest_target():
    assert _act(False) == ["WEST"], "OFF must walk toward (4,4) exactly as legacy"


def test_on_walks_to_own_nearest_shed_tile():
    # (5,5) is NORTH of (5,9) (y grows southward) -> first step NORTH.
    assert _act(True) == ["NORTH"], "ON must walk toward (5,5), the unit's own nearest shed tile"
