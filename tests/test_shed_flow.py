"""
test_shed_flow.py - unit pins for KAGG_SHED_FLOW (shed-run dedup).

Completes the 2026-08-30 full-coverage movement audit's dispatch-driven
waste bucket: several units race the SAME shed item in one tick (FEED
wheat / FERTILIZE / PLACE animals), re-approach the contested shed tile
and ping-pong around it (~300 phantom arrivals + ~320 ping-pongs/game).

The 2026-08-30 first cut was broken (uncommitted): the claim never
released and blocked the CLAIMANT itself from its own pickup; the
blocked-unit stepper returned targets without committing them. These
pins lock the corrected design:
  * OFF (default) = bit-identical legacy: every unit walks its own shed
    run (the audit-proven baseline behaviour);
  * ON = one claimant per shed item per tick, claimant passes its OWN
    claim, claim releases at PICKUP, and a blocked unit takes a
    PRODUCTIVE detour (committed job) or holds ground - never re-floods
    the shed tile.

Usage: pytest tests/test_shed_flow.py -q
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import src.planner as pl
from src.planner import FarmPlanner


def _planner():
    p = FarmPlanner()
    p.reset()
    return p


def _flag(on):
    def deco(fn):
        def wrapper():
            old = pl.SHED_FLOW
            try:
                pl.SHED_FLOW = on
                fn()
            finally:
                pl.SHED_FLOW = old
        wrapper.__name__ = fn.__name__
        return wrapper
    return deco


# ------------------------------------------------------------------
# default tripwire + OFF parity
# ------------------------------------------------------------------

def test_default_is_off():
    """Ship default: flag OFF -> bit-identical production path until the
    canonical gates (gate_ab_p30 + reality_gate_hard) decide promotion."""
    assert pl.SHED_FLOW is False


@_flag(False)
def test_off_every_unit_walks_own_shed_run():
    """OFF: both units race to the shed exactly like the legacy path."""
    p = _planner()
    jobs = [((2, 2), "FEED", 0)]
    a = p.unit_action([0, 0], 0, jobs, set(), {}, {"WHEAT": 10})
    b = p.unit_action([9, 9], 1, jobs, set(), {}, {"WHEAT": 10})
    # x-first stepper: (0,0)->(4,4) starts EAST; (9,9)->(5,5) starts WEST
    assert a == ["EAST"]
    assert b == ["WEST"]


@_flag(False)
def test_off_ignores_shed_claim_registry():
    """OFF: no claim is ever recorded - the registry stays empty."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    assert p._shed_claim == {}


# ------------------------------------------------------------------
# ON: claim lifecycle
# ------------------------------------------------------------------

@_flag(True)
def test_on_claimant_passes_own_claim_and_releases_at_pickup():
    """The claimant is never blocked by its own claim; arriving on the
    shed tile PICKUPs and releases the claim (first-cut bug pin)."""
    p = _planner()
    jobs = [((2, 2), "FEED", 0)]
    step = p.unit_action([0, 0], 0, jobs, set(), {}, {"WHEAT": 10})
    assert step == ["EAST"]
    assert p._shed_claim == {"WHEAT": 0}
    pickup = p.unit_action([4, 4], 0, jobs, set(), {}, {"WHEAT": 10})
    assert pickup == ["PICKUP", "WHEAT", 6]
    assert p._shed_claim == {}, "claim must release at PICKUP"


@_flag(True)
def test_on_released_claim_reopens_the_shed_for_next_unit():
    """After the claimant PICKUPs, the next unit may start its own run."""
    p = _planner()
    jobs = [((2, 2), "FEED", 0)]
    p.unit_action([0, 0], 0, jobs, set(), {}, {"WHEAT": 10})
    p.unit_action([4, 4], 0, jobs, set(), {}, {"WHEAT": 10})
    assert p._shed_claim == {}
    second = p.unit_action([9, 9], 1, jobs, set(), {}, {"WHEAT": 10})
    assert second == ["WEST"], "released claim must not block the next unit"
    assert p._shed_claim == {"WHEAT": 1}


# ------------------------------------------------------------------
# ON: blocked-unit behaviour (productive detour / hold ground)
# ------------------------------------------------------------------

@_flag(True)
def test_on_blocked_unit_takes_committed_detour():
    """Blocked from the wheat run, the unit commits to the nearest
    executable non-shed job (used_jobs + movement), instead of orbiting
    the shed tile."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    assert p._shed_claim == {"WHEAT": 0}
    used = set()
    jobs = [((2, 2), "FEED", 0), ((8, 8), "WATER", 2)]
    detour = p.unit_action([9, 9], 1, jobs, used, {}, {"WHEAT": 10})
    assert detour == ["WEST"], "x-first step toward the WATER job at (8,8)"
    assert (8, 8) in used, "detour job must be committed via used_jobs"


@_flag(True)
def test_on_blocked_unit_executes_detour_job_when_standing_on_it():
    """A blocked unit already standing on an executable job WORKS it
    (WATER), it does not idle on top of a waterable tile."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    used = set()
    jobs = [((2, 2), "FEED", 0), ((8, 8), "WATER", 2)]
    assert p.unit_action([8, 8], 1, jobs, used, {}, {"WHEAT": 10}) == ["WATER"]
    assert (8, 8) in used


@_flag(True)
def test_on_blocked_unit_skips_unexecutable_detours():
    """FEED/FERTILIZE/PLACE/DEPOSIT and shed-tile jobs are never detours
    for a unit that lacks the item - it would just relocate the idling."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    jobs = [((2, 2), "FEED", 0), ((6, 6), "FERTILIZE", 5),
            ((7, 7), "PLACE", 2, "SHEEP"), ((5, 5), "DEPOSIT", 2, "MELON", 1)]
    used = set()
    assert p.unit_action([9, 9], 1, jobs, used, {}, {"WHEAT": 10}) == ["PASS"]
    assert used == set()


@_flag(True)
def test_on_blocked_unit_never_reapproaches_contested_shed_tile():
    """With only shed-bound jobs left, the blocked unit holds ground -
    the legacy behaviour (re-approach) is the ping-pong this flag kills."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    jobs = [((2, 2), "FEED", 0), ((5, 5), "DEPOSIT", 2, "MELON", 1)]
    assert p.unit_action([9, 9], 1, jobs, set(), {}, {"WHEAT": 10}) == ["PASS"]


@_flag(True)
def test_on_detour_excludes_other_units_deposit():
    """DEPOSIT jobs are per-unit (job[4] owner); another unit's deposit is
    never a detour candidate (it targets a shed tile anyway)."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    jobs = [((2, 2), "FEED", 0), ((5, 5), "DEPOSIT", 2, "MELON", 0),
            ((8, 8), "WATER", 2)]
    used = set()
    assert p.unit_action([9, 9], 1, jobs, used, {}, {"WHEAT": 10}) == ["WEST"]
    assert (8, 8) in used


# ------------------------------------------------------------------
# ON: lifecycle hygiene
# ------------------------------------------------------------------

@_flag(True)
def test_on_day_rollover_clears_claims():
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    assert p._shed_claim == {"WHEAT": 0}
    p.on_day(1)
    assert p._shed_claim == {}


@_flag(True)
def test_on_different_items_claim_independently():
    """The wheat claim must not block an independent fertilizer run."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    # unit 1 wants FERTILIZER: picks its own FERTILIZE job, claims
    # FERTILIZER (not blocked by the WHEAT claim) and walks to the shed
    out = p.unit_action([9, 9], 1, [((6, 6), "FERTILIZE", 5)],
                        set(), {}, {"WHEAT": 10, "FERTILIZER": 4})
    assert out == ["WEST"]
    assert p._shed_claim == {"WHEAT": 0, "FERTILIZER": 1}

# ------------------------------------------------------------------
# ON v2 (2026-08-31): STICKY detour commitments
# ------------------------------------------------------------------

@_flag(True)
def test_on_different_items_claim_independently():
    """The wheat claim must not block an independent fertilizer run."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    # unit 1 wants FERTILIZER: picks its own FERTILIZE job, claims
    # FERTILIZER (not blocked by the WHEAT claim) and walks to the shed
    out = p.unit_action([9, 9], 1, [((6, 6), "FERTILIZE", 5)],
                        set(), {}, {"WHEAT": 10, "FERTILIZER": 4})
    assert out == ["WEST"]
    assert p._shed_claim == {"WHEAT": 0, "FERTILIZER": 1}


@_flag(True)
def test_on_v2_detour_task_persists_for_water():
    """v2: the detour commitment is STICKY for EVERY op. The first cut
    popped unit_task for WATER/PLANT detours, so the blocked unit
    re-rolled to FEED every tick (shed block -> new detour -> churn:
    idle_pass 292->569, tile_ops -206 on the 3-seed measurement)."""
    p = _planner()
    p.unit_action([0, 0], 0, [((2, 2), "FEED", 0)], set(), {}, {"WHEAT": 10})
    used = set()
    p.unit_action([9, 9], 1, [((2, 2), "FEED", 0), ((8, 8), "WATER", 2)],
                  used, {}, {"WHEAT": 10})
    assert p.unit_task.get(1) == (8, 8, "WATER"), \
        "the WATER detour must persist unit_task (sticky v2)"


@_flag(True)
def test_on_v2_persisted_task_wins_next_dispatch():
    """The persisted task feeds the -100 tile affinity in the next
    dispatch: the unit FINISHES its detour even with FEED in the pool."""
    p = _planner()
    p.unit_task[1] = (8, 8, "WATER")
    jobs = [((2, 2), "FEED", 0), ((8, 8), "WATER", 2)]
    # standing on the task tile: the WATER job (prio 2 - 100 = -98)
    # must beat FEED (prio 0) and execute on the spot
    assert p.unit_action([8, 8], 1, jobs, set(), {}, {"WHEAT": 10}) == ["WATER"]
