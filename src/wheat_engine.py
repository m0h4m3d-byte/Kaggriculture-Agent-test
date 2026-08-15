"""
wheat_engine.py - Wheat Engine experiment (2026-08).

Single-variable isolation: from day WHEAT_ENGINE_DAY the reserved zone
is a wheat field. The leaders of both reference replays run exactly
this pattern (Artem: 17 -> 33 wheat plants from ~d14; Kawashigi:
~23-33 plants, melon tile replanted with wheat at d11). Everything
else - melon timing, animal mix, feeding, strawberry, hiring,
fertilizer policy, sell gates - stays untouched.

The zone is Q2 (x >= 5, y < 5) minus the shed tile (5,4) and the
pasture positions (5,2), (5,3), (6,4): 21 tiles. Q2 unlocks with the
first land buy (day 6, LAND_ORDER NE), so the field is reliably
available from day 14 (the SE quadrant unlocks last and its land buy
can be delayed by tight cash, starving the field).

ENABLED is read at call time so the harness can run a matched baseline
in the same process without touching any other gate.

83-game verdict (2026-08-15): REJECTED. avg 65,952 vs baseline 72,202
(-6,250). The zone reservation displaced the d6-13 strawberry/melon
field (strawberry peak 41 -> 33, melon 14 -> 8, milk -3.2k) and the
field plateaued at 13-15 plants with ~1.6-2 units/plant (no local
fertilizer: the FERTILIZE@5 idle-fill never dispatches). Wheat revenue
rose only +1.3k. Every percentile regressed. Kept off by default so
the planner gates stay inactive (baseline parity).
"""

ENABLED = False

WHEAT_ENGINE_DAY = 14

_WHEAT_ZONE = [(x, y) for y in range(0, 5) for x in range(5, 10)
               if (x, y) not in ((5, 4), (5, 2), (5, 3), (6, 4))]
WHEAT_ZONE = tuple(_WHEAT_ZONE)
WHEAT_ZONE_SET = set(WHEAT_ZONE)
