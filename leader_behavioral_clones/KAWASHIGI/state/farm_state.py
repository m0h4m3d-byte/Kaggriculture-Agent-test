"""FarmState: a read-only adapter over one observation step.

The clone keeps no private memory of its own; every decision is computed
from the observation (tiles, shed, seeds, money, market prices). This makes
the clone stateless and trivially replayable for validation.
"""


class FarmState:
    def __init__(self, obs):
        self.obs = obs
        self.me = int(obs["player"])
        self.day = int(obs["day"])
        self.step = int(obs.get("step", obs.get("hour", 0)))
        self.hour = self.step % 24
        self.farm = obs["farms"][self.me]
        self.private = obs["private"] or {}
        self.market = obs.get("market") or {}

    # -- farm ---------------------------------------------------------------
    def money(self):
        return self.farm["money"]

    def tiles(self):
        return self.farm["tiles"]

    def unlocked(self):
        return set(self.farm["unlocked_quadrants"])

    def hands(self):
        return self.farm["hands"]

    def farmer_pos(self):
        return tuple(self.farm["farmer"])

    # -- private --------------------------------------------------------------
    def shed(self):
        return self.private.get("shed") or {}

    def seeds(self):
        return self.private.get("seeds") or {}

    def inventories(self):
        return self.private.get("inventories") or []

    def shed_total(self):
        return sum(self.shed().values())

    def stock(self, item):
        """Shed + all unit inventories (what can be dropped and then sold)."""
        n = self.shed().get(item, 0)
        for inv in self.inventories():
            n += inv.get(item, 0)
        return n

    # -- market ---------------------------------------------------------------
    def price(self, item):
        return self.market.get("prices", {}).get(item)

    # -- board queries ---------------------------------------------------------
    def iter_tiles(self):
        tiles = self.tiles()
        for y in range(len(tiles)):
            for x in range(len(tiles[y])):
                yield x, y, tiles[y][x]

    def plants(self):
        counts = {}
        for _x, _y, tile in self.iter_tiles():
            if isinstance(tile, dict) and tile.get("kind") == "PLANT":
                c = tile["crop"]
                counts[c] = counts.get(c, 0) + 1
        return counts

    def animals(self):
        out = []
        for x, y, tile in self.iter_tiles():
            if isinstance(tile, dict) and "animal" in tile:
                out.append((x, y, tile))
        return out

    def herd_size(self):
        return len(self.animals())

    def animals_by_kind(self):
        counts = {}
        for _x, _y, tile in self.animals():
            a = tile["animal"]
            counts[a] = counts.get(a, 0) + 1
        return counts

    def free_tiles(self):
        out = []
        for x, y, tile in self.iter_tiles():
            if tile is None:
                out.append((x, y))
        return out

    def weeds(self):
        out = []
        for x, y, tile in self.iter_tiles():
            if isinstance(tile, dict) and tile.get("kind") == "WEED":
                out.append((x, y))
        return out

    def unwatered_plants(self):
        out = []
        for x, y, tile in self.iter_tiles():
            if isinstance(tile, dict) and tile.get("kind") == "PLANT" and not tile["watered_today"]:
                out.append((x, y, tile))
        return out

    def ready_harvest_plants(self):
        out = []
        for x, y, tile in self.iter_tiles():
            if isinstance(tile, dict) and tile.get("kind") == "PLANT" and tile.get("yield_units", 0) > 0:
                out.append((x, y, tile))
        return out

    def ready_harvest_animals(self):
        out = []
        for x, y, tile in self.animals():
            if tile.get("yield_units", 0) > 0:
                out.append((x, y, tile))
        return out

    def unfertilized_strawberries(self):
        out = []
        for x, y, tile in self.iter_tiles():
            if (
                isinstance(tile, dict)
                and tile.get("kind") == "PLANT"
                and tile.get("crop") == "STRAWBERRY"
                and tile.get("fertilized_until_day", -1) < self.day
            ):
                out.append((x, y))
        return out
