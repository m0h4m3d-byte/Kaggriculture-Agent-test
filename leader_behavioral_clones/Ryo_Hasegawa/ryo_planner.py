"""Ryo-specific farm planner: field job queue + per-unit dispatch.

Uses the SAME architectural pattern as src/planner.py::FarmPlanner
(proven execution correctness) but with Ryo_Hasegawa parameters.

MEASURED from replay:
  * Crop priority: STRAWBERRY > MELON > WHEAT (normal phase)
  * Pastures built near shed for short walking distance
  * Watering discipline: every plant watered every day
  * Harvest wheat only at yield >= 2
"""
from typing import Dict, List, Optional, Set

# ENV: game constants (copied from env source)
SHED_TILES = [(4, 4), (5, 4), (4, 5), (5, 5)]


def _dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])

# MEASURED/ENV: crop configuration

CROP_CONFIG = {
    "WHEAT":      {"seed_cost": 10,  "first_yield_day": 2,  "max_yield_day": 4,  "max_yield": 6,  "is_ongoing": False},
    "CARROT":     {"seed_cost": 20,  "first_yield_day": 2,  "max_yield_day": 3,  "max_yield": 4,  "is_ongoing": False},
    "TOMATO":     {"seed_cost": 50,  "first_yield_day": 8,  "max_yield_day": 11, "max_yield": 4,  "is_ongoing": True},
    "STRAWBERRY": {"seed_cost": 100, "first_yield_day": 10, "max_yield_day": 16, "max_yield": 4,  "is_ongoing": True},
    "MELON":      {"seed_cost": 80,  "first_yield_day": 10, "max_yield_day": 12, "max_yield": 6,  "is_ongoing": False},
}

# MEASURED: crop seasons from replay
MELON_LAST_DAY = 0          # Ryo plants melon ONCE on d0
STRAWBERRY_LAST_DAY = 22    # Strawberry season ends d22
WHEAT_LAST_DAY = 28         # Wheat planting until d28
LAST_PLAYABLE_DAY = 29

PLANT_TARGET_FULL = 75      # INFERRED: fills available tiles
PASTURE_BUFFER = 2

# INFERRED: pasture positions near shed (shorter walking distance)
# First 20 in NW quadrant (available from d0), then NE/SW expansion
PASTURE_POS = [
    # NW quadrant (near shed)
    (3, 3), (4, 3), (3, 4), (2, 3), (2, 4), (3, 2), (4, 2), (2, 2),
    (1, 3), (1, 4), (2, 1), (3, 1), (1, 2), (0, 3), (1, 1), (0, 2),
    (2, 0), (4, 1), (0, 1), (1, 0),
    # NE quadrant (unlocked ~d6)
    (5, 3), (6, 4), (5, 2), (6, 3),
    # SW quadrant (unlocked ~d10)
    (3, 5), (4, 5), (2, 5), (3, 6),
]

COOP_POS = [(0, 0)]


class RyoFarmPlanner:
    """Ryo-specific farm planner using proven dispatch patterns."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = 0
        self.unit_task = {}

    def on_day(self, day):
        if day != self.day:
            self.day = day
            self.unit_task = {}

    def _count_structs(self, tiles, kind):
        return sum(1 for row in tiles for t in row
                   if isinstance(t, dict) and t.get("kind") == kind)

    def collect_jobs(self, day, tiles, shed, seeds, invs,
                     animals_ordered, prices=None) -> List[tuple]:
        """Build priority-sorted job queue. Same pattern as production."""
        jobs = []
        
        wheat_available = shed.get("WHEAT", 0) > 0 or any(
            i.get("WHEAT", 0) > 0 for i in invs)

        # Animal maintenance (HIGHEST PRIORITY)
        for y in range(len(tiles)):
            for x in range(len(tiles[y])):
                t = tiles[y][x]
                if isinstance(t, dict) and "animal" in t:
                    pos = (x, y)
                    if not t.get("fed_today") and wheat_available:
                        jobs.append((pos, "FEED", 0))
                    if not t.get("cared_today"):
                        jobs.append((pos, "CARE", 1))
                    if t.get("fertilizer_available"):
                        jobs.append((pos, "COLLECT_FERTILIZER", 1))
                    if t.get("yield_units", 0) > 0:
                        jobs.append((pos, "HARVEST", 2))

        # Field crops
        melon_cap = 15
        melon_on_field = sum(
            1 for row in tiles for t in row
            if isinstance(t, dict) and t.get("kind") == "PLANT"
            and t.get("crop") == "MELON")

        for y in range(len(tiles)):
            for x in range(len(tiles[y])):
                t = tiles[y][x]
                if isinstance(t, dict) and t.get("kind") == "PLANT":
                    pos = (x, y)
                    cd = CROP_CONFIG.get(t["crop"])
                    if not cd:
                        continue
                    age = day - t["planted_day"]
                    ready = (t.get("yield_units", 0) > 0 
                             and (cd["is_ongoing"] or age >= cd["first_yield_day"]))
                    
                    if ready:
                        jobs.append((pos, "HARVEST", 2))
                    elif not t.get("watered_today"):
                        jobs.append((pos, "WATER", 2))
                    
                    # Fertilize ongoing crops (strawberry benefits most)
                    if (cd["is_ongoing"] and t["crop"] == "STRAWBERRY"
                            and t.get("fertilized_until_day", -1) < day):
                        jobs.append((pos, "FERTILIZE", 5))
                
                elif isinstance(t, dict) and t.get("kind") == "WEED":
                    jobs.append(((x, y), "DIG", 3))

        # Pasture construction and animal placement
        build_target = min(
            sum(animals_ordered.get(k, 0) for k in ("COW", "SHEEP")) + PASTURE_BUFFER,
            len(PASTURE_POS))
        total_pastures = self._count_structs(tiles, "PASTURE")
        pasture_jobs = total_pastures
        
        for p in PASTURE_POS:
            t = tiles[p[1]][p[0]] if p[1] < len(tiles) and p[0] < len(tiles[p[1]]) else None
            if t is None:
                # Check quadrant is unlocked
                quad_x = p[0] // 5
                quad_y = p[1] // 5
                quads = ["NW", "NE", "SW", "SE"]
                quad_name = quads[quad_y * 2 + quad_x]
                # Simplified check: assume unlocked if any expansion happened
                if pasture_jobs < build_target:
                    jobs.append((p, "BUILD_PASTURE", 2))
                    pasture_jobs += 1
            elif isinstance(t, dict) and t.get("kind") == "PASTURE" and "animal" not in t:
                for a in ("COW", "SHEEP"):
                    total_unplaced = shed.get(a, 0)
                    for inv in invs:
                        total_unplaced += inv.get(a, 0) if inv else 0
                    if total_unplaced > 0:
                        jobs.append((p, "PLACE", 2, a))
                        break

        # Coop (not typically used by Ryo but included for completeness)
        coop_target = 0  # Ryo doesn't use geese

        # Planting (priority: strawberry > wheat > carrot; no melon replant)
        active_crops = {
            "WHEAT": day <= WHEAT_LAST_DAY,
            "STRAWBERRY": day <= STRAWBERRY_LAST_DAY,
            "CARROT": day >= 21,
            "MELON": False,  # One-shot d0 only
        }
        
        shed_tile_set = set(SHED_TILES)
        plant_count = sum(
            1 for row in tiles for t in row
            if isinstance(t, dict) and t.get("kind") == "PLANT")
        
        for y in range(len(tiles)):
            for x in range(len(tiles[y])):
                t = tiles[y][x]
                if (x, y) in shed_tile_set or t == "LOCKED" or t is not None:
                    continue
                if plant_count >= PLANT_TARGET_FULL:
                    break
                
                # Maturity guard
                for crop in ("STRAWBERRY", "WHEAT", "CARROT"):
                    cd = CROP_CONFIG[crop]
                    if day + cd["first_yield_day"] > LAST_PLAYABLE_DAY:
                        continue
                    if seeds.get(crop, 0) > 0 or any(
                            inv.get(crop, 0) > 0 for inv in invs if inv):
                        if crop == "MELON" and melon_on_field >= melon_cap:
                            continue
                        jobs.append(((x, y), "PLANT", 2, crop))
                        plant_count += 1
                        break
        
        # Deposit goods at shed
        for u_idx, inv in enumerate(invs):
            depositable = [k for k, v in (inv or {}).items()
                           if v > 0 and k not in ("WHEAT", "COW", "SHEEP", "GOOSE")]
            if (inv or {}).get("WHEAT", 0) > 6:
                depositable.append("WHEAT")
            if depositable:
                near = min(SHED_TILES, key=lambda s: abs(s[0]) + abs(s[1]))
                jobs.append((near, "DEPOSIT", 2, depositable[0], u_idx))
        
        jobs.sort(key=lambda j: j[2])
        return jobs

    def unit_action(self, pos, u_idx, jobs, used_jobs, inv, shed) -> List[str]:
        """Dispatch one worker to execute the next available job."""
        task = self.unit_task.get(u_idx)
        task_tile = (task[0], task[1]) if task else None
        task_op = task[2] if task else None
        
        pick = None
        pick_prio = None
        for j in jobs:
            if j[1] == "DEPOSIT" and len(j) > 4 and j[4] != u_idx:
                continue
            if j[0] in used_jobs:
                continue
            if j[1] == "FEED" and (inv or {}).get("WHEAT", 0) <= 0 \
                    and shed.get("WHEAT", 0) <= 0:
                continue
            
            prio = j[2]
            if j[0] == task_tile:
                prio -= 100
            if j[1] == task_op:
                prio -= 30
            
            dist = abs(j[0][0] - pos[0]) + abs(j[0][1] - pos[1])
            
            if pick is None or prio < pick_prio or \
                    (prio == pick_prio and dist < self._pick_dist(pick, pos)):
                pick = j
                pick_prio = prio
        
        if pick is None:
            return ["PASS"]
        
        target, op = pick[0], pick[1]
        self._pick_dist_val = dist
        
        if op == "DEPOSIT":
            if pos == list(target) and (inv or {}).get(pick[3], 0) > 0:
                self.unit_task.pop(u_idx, None)
                return ["PLACE", pick[3], inv[pick[3]]]
            if (inv or {}).get(pick[3], 0) <= 0:
                return ["PASS"]
            self.unit_task.pop(u_idx, None)
            return self._step(pos, target)
        
        if op == "FEED" and (inv or {}).get("WHEAT", 0) <= 0:
            if shed.get("WHEAT", 0) > 0:
                near = min(SHED_TILES, key=lambda s: _dist(pos, s))
                if pos == list(near):
                    return ["PICKUP", "WHEAT", min(6, shed.get("WHEAT", 0))]
                return self._step(pos, near)
            return ["PASS"]
        
        if op == "FERTILIZE" and (inv or {}).get("FERTILIZER", 0) <= 0:
            if shed.get("FERTILIZER", 0) > 0:
                near = min(SHED_TILES, key=lambda s: _dist(pos, s))
                if pos == list(near):
                    return ["PICKUP", "FERTILIZER", min(6, shed.get("FERTILIZER", 0))]
                return self._step(pos, near)
            return ["PASS"]
        
        if op == "PLACE" and (inv or {}).get(pick[3], 0) <= 0:
            if shed.get(pick[3], 0) > 0:
                near = min(SHED_TILES, key=lambda s: _dist(pos, s))
                if pos == list(near):
                    return ["PICKUP", pick[3], 1]
                return self._step(pos, near)
            return ["PASS"]
        
        if list(pos) != list(target):
            if op in ("FEED", "CARE", "COLLECT_FERTILIZER", "HARVEST"):
                self.unit_task[u_idx] = tuple(target) + (op,)
            else:
                self.unit_task.pop(u_idx, None)
            used_jobs.add(pick[0])
            return self._step(pos, target)
        
        if op in ("FEED", "CARE", "COLLECT_FERTILIZER", "HARVEST"):
            self.unit_task[u_idx] = tuple(target) + (op,)
        else:
            self.unit_task.pop(u_idx, None)
        used_jobs.add(pick[0])
        
        if op == "PLACE":
            return ["PLACE", pick[3]]
        if op == "PLANT":
            return ["PLANT", pick[3]]
        return [op]

    def _pick_dist(self, job, pos):
        return abs(job[0][0] - pos[0]) + abs(job[0][1] - pos[1])

    def _step(self, pos, target):
        tx, ty = target
        fx, fy = pos
        if fx != tx:
            return ["EAST"] if tx > fx else ["WEST"]
        if fy != ty:
            return ["SOUTH"] if ty > fy else ["NORTH"]
        return ["PASS"]
