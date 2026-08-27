"""
test_wool_herd_boost.py - Focused unit tests for the BATCH-V19 CANDIDATE:
KAGG_WOOL_HERD_BOOST (default OFF until it passes its p30 paired gate).

Drives MarketEngine.build_orders directly with synthetic observations
(same philosophy as tests/test_sentinel_milk_peak.py):

  1. default is OFF; OFF path builds no streak state.
  2. latch forms exactly on the Nth consecutive hot day-start inside
     the d4..d10 window (target lifts 8 -> 12 in a no-yarn world).
  3. a non-hot day inside the window resets the streak (cool-down).
  4. window closes hard at d10; late-hot-only worlds never latch.
  5. YARN worlds are exempt: sighting pins/reset the latch, and the
     live check suppresses an already-latched lift.
  6. expansion units (beyond the shipped 8-cap) respect the standard
     RESERVE cash floor: flush cash buys them, thin cash does not.

Usage: pytest tests/test_wool_herd_boost.py -q
"""

import sys
import os

sys.path.insert(0, ".")

import src.economy as econ
from src.economy import MarketEngine


# ---------------------------------------------------------------- helpers
def _me(n_sheep=0, money=50_000, hires_today=0):
    """Minimal obs.farms[player]-shaped slice for build_orders."""
    tiles = []
    remaining = n_sheep
    for _ in range(6):
        row = []
        for _ in range(6):
            if remaining > 0:
                row.append({"animal": "SHEEP"})
                remaining -= 1
            else:
                row.append(None)
        tiles.append(row)
    return {"tiles": tiles, "money": money,
            "hires_today": hires_today, "unlocked_quadrants": []}


def _day(env_boost, day, n_sheep=8, prices=None, shops=None, money=50_000,
         eng=None):
    """Run ONE build_orders call on a given day; return (orders, engine)."""
    old = econ.WOOL_HERD_BOOST
    econ.WOOL_HERD_BOOST = env_boost
    try:
        eng = eng or MarketEngine()
        orders = eng.build_orders(
            day, 0, _me(n_sheep=n_sheep, money=money), {}, {},
            prices if prices is not None else {"WOOL": 210, "MILK": 160},
            money, [{}], unlocked_shops=shops if shops is not None else {"SEED"})
        return orders, eng
    finally:
        econ.WOOL_HERD_BOOST = old


def _sheep_orders(orders):
    return [o for o in orders if o[0] == "BUY_ANIMAL" and o[1] == "SHEEP"]


HOT = {"WOOL": 215, "MILK": 160}   # >= trigger 200
COLD = {"WOOL": 90, "MILK": 160}   # below trigger


# ------------------------------------------------------------------ tests
def test_default_is_off():
    assert econ.WOOL_HERD_BOOST is False, \
        "V19 gate: WOOL_HERD_BOOST must ship default OFF"


def test_flag_off_builds_no_streak_state():
    _, eng = _day(False, 6, prices=HOT)
    assert eng.boost_streak == 0 and eng.boost_latched is False


def test_flag_on_cold_world_matches_off():
    """Cold world: ON build must equal OFF build on the animal channel."""
    off, _ = _day(False, 6, prices=COLD)
    on, _ = _day(True, 6, prices=COLD)
    assert _sheep_orders(off) == _sheep_orders(on)


def test_latch_exactly_on_third_consecutive_hot_day():
    eng = MarketEngine()
    o4, eng = _day(True, 4, prices=HOT, eng=eng)
    assert not eng.boost_latched and eng.boost_streak == 1
    o5, eng = _day(True, 5, prices=HOT, eng=eng)
    assert not eng.boost_latched and eng.boost_streak == 2
    o6, eng = _day(True, 6, prices=HOT, eng=eng)
    assert eng.boost_latched and eng.boost_streak == 3, \
        "latch must form exactly on the 3rd consecutive hot day"
    # hot no-yarn world, 8 sheep placed -> the lifted unit shows up and
    # carries the RESERVE floor at the buy layer (emitted under flush cash)
    assert _sheep_orders(o6), "flush-cash latched world must order the 9th ewe"


def test_cool_down_resets_streak():
    eng = MarketEngine()
    _, eng = _day(True, 4, prices=HOT, eng=eng)
    _, eng = _day(True, 5, prices=HOT, eng=eng)
    _, eng = _day(True, 6, prices=COLD, eng=eng)
    assert eng.boost_streak == 0 and not eng.boost_latched, \
        "a cold day inside the window must revert the streak"


def test_window_closes_hard_at_d10():
    eng = MarketEngine()
    for d in (8, 9, 10):
        _, eng = _day(True, d, prices=HOT, eng=eng)
    assert eng.boost_latched, "hot d8/d9/d10 must latch at d10"
    # a purely-late hot spell cannot latch
    late = MarketEngine()
    for d in (11, 12, 13):
        _, late = _day(True, d, prices=HOT, eng=late)
    assert not late.boost_latched


def test_yarn_world_exempt_and_live_suppressed():
    eng = MarketEngine()
    for d in (4, 5, 6):
        _, eng = _day(True, d, prices=HOT, eng=eng,
                      shops={"YARN_STORE", "SEED"})
    assert not eng.boost_latched and eng.boost_streak == 0, \
        "a yarn world must never accumulate streak / latch"
    # Interference-free pin: an ALREADY-LATCHED engine meeting yarn on a
    # same-day repeat (tick inert -> exercises the LIVE lift check) must
    # stay byte-identical to the OFF engine on the yarn path (the yarn
    # baseline itself plans the full herd, so equality isolates our hook).
    yarn_shops = {"YARN_STORE", "SEED"}
    off, _ = _day(False, 7, n_sheep=8, prices=HOT, shops=yarn_shops)
    live = MarketEngine()
    live.boost_latched = True     # force the armed state
    live.boost_streak = 9
    live.boost_day_seen = 7       # same-day -> tick early-returns
    on, live = _day(True, 7, n_sheep=8, prices=HOT, shops=yarn_shops, eng=live)
    assert on == off, "armed+latched must not disturb the yarn path at all"


def test_expansion_units_respect_cash_floor_direction():
    """Latched + 8 owned: thin cash -> no ewe order; flush cash -> order."""
    def _warm(money):
        """Latch honestly across d4-d6 (hot, no-yarn), then d7 requests."""
        e = MarketEngine()
        for d in (4, 5, 6):
            _, e = _day(True, d, prices=HOT, eng=e, money=money)
        return e

    broke = _warm(300)          # far below RESERVE + any sheep cost
    flush = _warm(50_000)
    ob, engb = _day(True, 7, n_sheep=8, prices=HOT, money=300, eng=broke)
    assert engb.boost_latched, \
        "precondition: latch state is independent of cash"
    assert not _sheep_orders(ob), \
        "thin cash must NOT emit the RESERVE-fenced expansion unit"
    of_, engf = _day(True, 7, n_sheep=8, prices=HOT, money=50_000, eng=flush)
    assert engf.boost_latched and _sheep_orders(of_), \
        "flush cash must emit the expansion unit"
