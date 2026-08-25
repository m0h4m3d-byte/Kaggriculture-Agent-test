"""
test_navigation_parity.py - Verification tests for src/navigation.py.

navigation.py is considered COMPLETE (ported from the v11 monolith era).
This file verifies every function against a brute-force reference
implementation on synthetic boards, plus hand-computed cases.

Tie-breaking notes:
  * find_nearest_weed / _plant_with_yield / _animal scan row-major with
    strict comparisons, so they match an identical reference EXACTLY.
  * find_nearest_empty expands CHEBYSHEV squares (ring r includes diagonals,
    so a diagonal at Manhattan distance 2 is found at ring 1), scanning
    dx from -r..r then dy from -r..r, capped at radius 7 (Manhattan <= 14).
    It is pinned against an exact reference of that same spec.

Pinned findings (documented behavior):
  * find_nearest_empty's ring cap of 7 (navigation.py:23) misses far corner
    tiles only for farmers near board edges (e.g. farmer (0,0) -> tile
    (9,9), Manhattan 18). The monolith does NOT use nearest-empty at all
    (it plants row-major, monolith_ref.py:285-303), so this only matters for the
    WIP planner, not for deployed parity.
  * get_direction moves along the LARGER axis first; the monolith's _step
    (monolith_ref.py:388-395) moves along X first whenever dx != 0. They agree when
    |dx| >= |dy| and differ when |dx| < |dy| (both still shortest-path).

Usage:
    python tests/test_navigation_parity.py
"""

import os
import sys
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.gamestate import GameState, Tile
from src.constants import (
    TILE_EMPTY, TILE_PLANT, TILE_WEED, TILE_COOP, TILE_PASTURE,
)
from src.navigation import (
    find_nearest_empty, find_nearest_weed, find_nearest_plant_with_yield,
    find_nearest_animal, get_direction,
)
import tests.monolith_ref as monolith

def check(name, got, expected):
    """Assert immediately (see test_strategy_parity.py: the old FAILURES
    accumulation reported green under pytest despite real mismatches)."""
    assert got == expected, f"{name}: got {got!r}, expected {expected!r}"


def make_board(farmer=(4, 4), size=10):
    tiles = [[Tile(x=x, y=y, kind=TILE_EMPTY) for x in range(size)] for y in range(size)]
    return GameState(
        player=0, day=0, hour=0, step=0, money=3000,
        farmer_pos=farmer, tiles=tiles, seeds={}, shed={}, prices={},
        unlocked_quadrants=[], hires_today=0,
    )


def set_tile(state, x, y, kind, **kw):
    state.tiles[y][x] = Tile(x=x, y=y, kind=kind, **kw)


def fill_all(state, kind, **kw):
    for y, row in enumerate(state.tiles):
        for x in range(len(row)):
            state.tiles[y][x] = Tile(x=x, y=y, kind=kind, **kw)


# ---------------- reference implementations ----------------

def ref_nearest(state, kind, pred):
    """Row-major scan, strict '<' - matches weed/yield/animal exactly."""
    fx, fy = state.farmer_pos
    best, best_dist = None, float("inf")
    for y, row in enumerate(state.tiles):
        for x, t in enumerate(row):
            if t.kind == kind and pred(t):
                d = abs(x - fx) + abs(y - fy)
                if d < best_dist:
                    best_dist, best = d, (x, y)
    return best


def ref_nearest_weed(state):
    return ref_nearest(state, TILE_WEED, lambda t: True)


def ref_nearest_empty_full(state):
    """Brute-force nearest empty (any distance, row-major)."""
    return ref_nearest(state, TILE_EMPTY, lambda t: True)


def ref_nearest_yield(state):
    return ref_nearest(state, TILE_PLANT, lambda t: t.yield_units > 0)


def ref_nearest_animal(state):
    """Reference copy of find_nearest_animal's scoring rule."""
    fx, fy = state.farmer_pos
    best, best_score = None, -999
    for y, row in enumerate(state.tiles):
        for x, t in enumerate(row):
            if t.is_animal:
                score = 0
                if not t.fed_today:
                    score += 100
                if not t.cared_today:
                    score += 50
                if t.yield_units > 0:
                    score += 25
                if t.fertilizer_available:
                    score += 10
                score -= (abs(x - fx) + abs(y - fy)) * 2
                if score > best_score:
                    best_score, best = score, (x, y)
    return best


def ref_ring_empty(state):
    """Exact reference of find_nearest_empty's spec: expanding Chebyshev
    squares (|dx|==r or |dy|==r), dx then dy scan order, radius 1..7,
    first in-bounds EMPTY tile wins."""
    fx, fy = state.farmer_pos
    h, w = len(state.tiles), len(state.tiles[0])
    for radius in range(1, 8):
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if abs(dx) != radius and abs(dy) != radius:
                    continue
                x, y = fx + dx, fy + dy
                if 0 <= x < w and 0 <= y < h and state.tiles[y][x].kind == TILE_EMPTY:
                    return (x, y)
    return None


def check_empty(state, tag):
    """find_nearest_empty must match the ring-spec reference exactly."""
    check(f"{tag} empty ring", find_nearest_empty(state), ref_ring_empty(state))
    got = find_nearest_empty(state)
    if got is not None:
        gx, gy = got
        check(f"{tag} empty is empty", state.tiles[gy][gx].kind, TILE_EMPTY)


# ---------------- deterministic hand-computed cases ----------------

def test_hand_cases():
    s = make_board(farmer=(4, 4))
    set_tile(s, 4, 6, TILE_WEED)                      # dist 2
    set_tile(s, 2, 4, TILE_WEED)                      # dist 2 - row-major first wins
    set_tile(s, 9, 9, TILE_WEED)                      # dist 10
    check("weed nearest (row-major tie)", find_nearest_weed(s), (2, 4))
    check("weed nearest ref", find_nearest_weed(s), ref_nearest_weed(s))

    s_pl = make_board(farmer=(4, 4))
    set_tile(s_pl, 5, 4, TILE_PLANT, yield_units=0)   # not ready
    set_tile(s_pl, 5, 5, TILE_PLANT, yield_units=2)   # dist 2
    set_tile(s_pl, 4, 4, TILE_PLANT, yield_units=3)   # dist 0 (farmer on it)
    check("yield nearest", find_nearest_plant_with_yield(s_pl), (4, 4))
    check("yield nearest ref", find_nearest_plant_with_yield(s_pl), ref_nearest_yield(s_pl))

    s_e = make_board(farmer=(0, 0))
    fill_all(s_e, TILE_WEED)
    set_tile(s_e, 1, 1, TILE_EMPTY)                   # the only empty, dist 2
    check_empty(s_e, "only empty at dist 2")
    check("empty exactly (1,1)", find_nearest_empty(s_e), (1, 1))

    s_a1 = make_board(farmer=(4, 4))
    set_tile(s_a1, 5, 4, TILE_COOP, animal="GOOSE", fed_today=False, cared_today=False)
    set_tile(s_a1, 6, 4, TILE_COOP, animal="GOOSE", fed_today=True, cared_today=False)
    check("animal priority unfed-first", find_nearest_animal(s_a1), (5, 4))
    check("animal ref", find_nearest_animal(s_a1), ref_nearest_animal(s_a1))

    s_none = make_board(farmer=(4, 4))
    check("none weed", find_nearest_weed(s_none), None)
    check("none yield", find_nearest_plant_with_yield(s_none), None)
    check("none animal", find_nearest_animal(s_none), None)
    check_empty(s_none, "all-empty board")


def test_ring_radius_limit():
    """Pinned: find_nearest_empty covers Chebyshev radius 7 (Manhattan 14).
    From an edge farmer (0,0) the corner (9,9) is at Manhattan 18 -> None."""
    s = make_board(farmer=(0, 0))
    fill_all(s, TILE_WEED)
    set_tile(s, 9, 9, TILE_EMPTY)                     # dist 18 > 14
    check("empty beyond ring coverage", find_nearest_empty(s), None)
    check("brute force still finds it", ref_nearest_empty_full(s), (9, 9))

    s2 = make_board(farmer=(0, 0))
    fill_all(s2, TILE_WEED)
    set_tile(s2, 6, 0, TILE_EMPTY)                    # Chebyshev ring 6
    check("empty at ring 6", find_nearest_empty(s2), (6, 0))

    s3 = make_board(farmer=(4, 4))
    fill_all(s3, TILE_WEED)
    set_tile(s3, 9, 9, TILE_EMPTY)                    # dist 10 <= 14, covered
    check("empty (9,9) covered from (4,4)", find_nearest_empty(s3), (9, 9))


def test_direction():
    check("at target", get_direction(4, 4, 4, 4), None)
    check("east (dx>=dy)", get_direction(4, 4, 6, 4), "EAST")
    check("west", get_direction(4, 4, 2, 4), "WEST")
    check("south dominant", get_direction(4, 4, 4, 6), "SOUTH")
    check("north dominant", get_direction(4, 4, 4, 2), "NORTH")
    check("x-first on tie |dx|==|dy|", get_direction(4, 4, 6, 6), "EAST")
    check("y-first when |dy|>|dx|", get_direction(4, 4, 5, 7), "SOUTH")

    # Monotone: the suggested step must strictly reduce distance to target.
    for _ in range(200):
        fx, fy = random.randint(0, 9), random.randint(0, 9)
        tx, ty = random.randint(0, 9), random.randint(0, 9)
        if (fx, fy) == (tx, ty):
            continue
        d = get_direction(fx, fy, tx, ty)
        check("direction not None", d is not None, True)
        nf, nfy = fx, fy
        if d == "EAST":
            nf += 1
        elif d == "WEST":
            nf -= 1
        elif d == "SOUTH":
            nfy += 1
        elif d == "NORTH":
            nfy -= 1
        check(
            f"step reduces dist ({fx},{fy})->({tx},{ty}) via {d}",
            abs(nf - tx) + abs(nfy - ty) < abs(fx - tx) + abs(fy - ty),
            True,
        )

    # Parity note vs monolith _step: agree when |dx| >= |dy|, differ otherwise.
    agent = monolith.Agent()
    agree = differ = 0
    for _ in range(300):
        fx, fy = random.randint(0, 9), random.randint(0, 9)
        tx, ty = random.randint(0, 9), random.randint(0, 9)
        if (fx, fy) == (tx, ty):
            continue
        mine = get_direction(fx, fy, tx, ty)
        theirs = agent._step([fx, fy], (tx, ty))[0]
        if abs(tx - fx) >= abs(ty - fy):
            check(f"monolith agree dx>=dy ({fx},{fy})->({tx},{ty})", mine == theirs, True)
            agree += 1
        else:
            differ += 1
    print(f"  direction: {agree} agree / {differ} differ (|dx|<|dy|, y-first vs x-first)")


def test_random_boards():
    random.seed(1234)
    for trial in range(30):
        s = make_board(farmer=(random.randint(0, 9), random.randint(0, 9)))
        for _ in range(random.randint(1, 20)):
            x, y = random.randint(0, 9), random.randint(0, 9)
            kind = random.choice([TILE_WEED, TILE_PLANT, TILE_COOP, TILE_PASTURE])
            if kind == TILE_WEED:
                set_tile(s, x, y, kind)
            elif kind == TILE_PLANT:
                set_tile(s, x, y, kind, yield_units=random.choice([0, 1, 2, 3]))
            else:
                set_tile(s, x, y, kind,
                         animal=random.choice(["GOOSE", "COW", "SHEEP"]),
                         fed_today=random.choice([True, False]),
                         cared_today=random.choice([True, False]),
                         yield_units=random.choice([0, 2]),
                         fertilizer_available=random.choice([True, False]))

        check_empty(s, f"t{trial}")
        check(f"t{trial} weed", find_nearest_weed(s), ref_nearest_weed(s))
        check(f"t{trial} yield", find_nearest_plant_with_yield(s), ref_nearest_yield(s))
        check(f"t{trial} animal", find_nearest_animal(s), ref_nearest_animal(s))


def main():
    random.seed(99)
    test_hand_cases()
    test_ring_radius_limit()
    test_direction()
    test_random_boards()

    # All asserts already passed if we reach this line.
    print("NAVIGATION PARITY OK - all functions match reference behavior.")


if __name__ == "__main__":
    main()
