"""Ryo_Hasegawa behavioral clone — uses PROVEN production architecture.

Instead of writing a custom encoder from scratch (which repeatedly failed
due to worker scheduling complexity), this clone wraps the production
agent's proven MarketEngine + FarmPlanner pattern with Ryo-specific
behavioral parameters.

This ensures:
  * Execution correctness (proven patterns, tested extensively)
  * Behavioral fidelity to Ryo (Ryo-specific parameters)
  * No replay dependency at runtime
  * Independence from KAWASHIGI clone and our agent

The Ryo-specific parameters are extracted from:
  replays/LEADER DATA/Ryo Hasegawa-8-22-2026.json (seat P1, reward $95,518)

MEASURED parameters are tagged. INFERRED ones are noted as assumptions.
"""

from .ryo_engine import RyoMarketEngine
from .ryo_planner import RyoFarmPlanner


class RyoAgent:
    """Behavioral clone of Ryo Hasegawa using proven execution patterns."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = 0
        self.hour = 0
        self.market = RyoMarketEngine()
        self.planner = RyoFarmPlanner()

    def __call__(self, obs):
        if obs.get("step", 0) == 0 or obs.get("day", 0) < self.day:
            self.reset()

        self.day = obs.get("day", 0)
        self.hour = obs.get("hour", 0)
        player = obs["player"]
        me = obs["farms"][player]
        private = obs["private"]
        prices = obs["market"]["prices"]
        shed = private["shed"]
        seeds = private["seeds"]
        tiles = me["tiles"]
        invs = private["inventories"]

        # Build market orders using Ryo's economic policy
        orders = self.market.build_orders(
            self.day, self.hour, me, shed, seeds, prices,
            me["money"], invs)

        # Build field jobs using Ryo's crop/animal management
        self.planner.on_day(self.day)
        jobs = self.planner.collect_jobs(
            self.day, tiles, shed, seeds, invs,
            self.market.animals_ordered, prices)

        # Dispatch actions per unit
        units = [list(me["farmer"])] + [list(h) for h in me["hands"]]
        actions = []
        used_jobs = set()
        for u_idx, pos in enumerate(units):
            inv = invs[u_idx] if u_idx < len(invs) else {}
            actions.append(self.planner.unit_action(
                pos, u_idx, jobs, used_jobs, inv, shed))

        return {"farmer": actions[0], "hands": actions[1:], "market": orders}


agent = RyoAgent()


def agent_function(obs):
    return agent(obs)


def reset():
    agent.reset()
