"""
main.py - Kaggriculture agent: thin wiring layer over the modular port.

Production agent modules:
    src/constants.py - game constants + board layout
    src/economy.py   - MarketEngine (all market orders) + tunables
    src/strategy.py  - day-phase gates
    src/planner.py   - FarmPlanner (job queue + per-unit dispatch)

Equivalence with the proven baseline behavior is enforced at runtime by the
parity suites in tests/ (frozen oracle: tests/monolith_ref.py):
    market, strategy, navigation, and the full-pipeline planner replay.
Any drift of the modules vs the oracle fails those tests loudly.

Kaggle packaging: a single-file submission needs this module's logic
bundled with its src/ package (see docs/overview/AGENTS.md).
"""

import os

# BATCH-T5c PROMOTION (v17 candidate): fractional seed pocket + late wheat
# stop become the SHIPPED default through this entrypoint (30-pair gate:
# +$3,054 mean, W/L 30/0). Set BEFORE src.economy import - its tunables are
# read at import time. Opt-out for GB-parity harnesses: KAGG_T5C_PROMO=0.
if os.environ.get("KAGG_T5C_PROMO", "1").strip().lower() not in ("0", "false", "off", "no"):
    os.environ.setdefault("KAGG_T5C_BUFFER_FRAC", "0.5")
    os.environ.setdefault("KAGG_T5B_WHEAT_D24", "1")

from src.decision_engine import ENGINE_ENABLED, DecisionEngine
from src.economy import MarketEngine
from src.planner import FarmPlanner


class Agent:
    """Parses observations and delegates to the modular engines."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = 0
        self.hour = 0
        self.market = MarketEngine()
        self.planner = FarmPlanner()
        # BATCH-V19 STEP 3: default-OFF governor. With KAGG_ENGINE_MODE unset
        # ENGINE_ENABLED is False and self.engine stays None -> the legacy
        # code path below is allocation-free and byte-exact (all parity
        # suites pin this). When enabled the engine SIGNS OFF on every
        # returned action dict (see end of __call__).
        self.engine = DecisionEngine() if ENGINE_ENABLED else None

    # Live views kept for introspection / regression tests.
    @property
    def ordered_today(self):
        return self.market.ordered_today

    @property
    def sold_today(self):
        return self.market.sold_today

    @property
    def animals_ordered(self):
        return self.market.animals_ordered

    @property
    def unit_task(self):
        return self.planner.unit_task

    def __call__(self, obs):
        if obs.get("step", 0) == 0:
            self.reset()
        day = obs.get("day", 0)
        self.hour = obs.get("hour", 0)
        player = obs["player"]
        me = obs["farms"][player]
        private = obs["private"]
        market = obs["market"]
        money = me["money"]
        prices = market["prices"]
        shed = private["shed"]
        seeds = private["seeds"]
        tiles = me["tiles"]
        units = [list(me["farmer"])] + [list(h) for h in me["hands"]]
        invs = private["inventories"]

        orders = self.market.build_orders(day, self.hour, me, shed, seeds, prices, money, invs,
                                          unlocked_shops=list((obs.get("town") or {}).get("unlocked_shops") or []))
        self.planner.on_day(day)
        jobs = self.planner.collect_jobs(day, tiles, shed, seeds, invs,
                                         self.market.animals_ordered)
        actions = []
        used_jobs = set()
        for u_idx, pos in enumerate(units):
            inv = invs[u_idx] if u_idx < len(invs) else {}
            actions.append(self.planner.unit_action(pos, u_idx, jobs, used_jobs, inv, shed))
        # Sign-off through the governor when enabled; otherwise the exact
        # legacy return (byte-parity pinned by tests/test_entrypoint_parity.py).
        if self.engine is not None:
            return self.engine.decide(
                day, self.hour, obs,
                {"farmer": actions[0], "hands": actions[1:], "market": orders})
        return {"farmer": actions[0], "hands": actions[1:], "market": orders}


agent = Agent()


def agent_function(obs):
    return agent(obs)