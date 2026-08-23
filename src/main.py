"""
main.py - Kaggriculture agent: thin wiring layer over the modular port.

The v11 monolith logic now lives in the src/ modules:
    src/constants.py - game constants + board layout
    src/economy.py   - MarketEngine (all market orders) + tunables
    src/strategy.py  - day-phase gates
    src/planner.py   - FarmPlanner (job queue + per-unit dispatch)

Equivalence with the proven v11 behavior is enforced at runtime by the
parity suites in tests/ (frozen oracle: tests/monolith_ref.py):
    market, strategy, navigation, and the full-pipeline planner replay.
Any drift of the modules vs the oracle fails those tests loudly.

Kaggle packaging: a single-file submission needs this module's logic
bundled with its src/ package (see docs/AGENTS.md).
"""

from src.economy import MarketEngine
from src.planner import FarmPlanner
import src.coord.config as coord_cfg


class Agent:
    """Parses observations and delegates to the modular engines."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = 0
        self.hour = 0
        self.market = MarketEngine()
        self.planner = FarmPlanner()
        self.last_decision = None
        self.economic_decision = None
        self.economic_decision_day = -1
        if coord_cfg.COORD_LAYER:
            from src.coord.state import get_registry
            get_registry().reset()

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

        orders = self.market.build_orders(day, self.hour, me, shed, seeds, prices, money, invs)
        self.planner.on_day(day)
        jobs = self.planner.collect_jobs(day, tiles, shed, seeds, invs,
                                         self.market.animals_ordered, prices)
        if coord_cfg.COORD_LAYER:
            # PHASE 6 Stage 1: advisory read-side only. The layer observes
            # the state, projects the shed's horizon, and records history -
            # it never alters the orders/jobs/actions below (parity guard).
            # Orders are recorded BEFORE the read so the projection knows
            # today's committed sells (market orders execute same-step).
            # R4: the state/projection/record are built ONCE per day at h0
            # (the projection is an h0 snapshot by construction); the sell
            # orders keep accumulating every step for the measured series.
            from src.coord.state import build_economic_state, get_registry
            from src.coord.projection import build_projection
            registry = get_registry()
            registry.record_action(orders, obs.get("day", 0))
            if obs.get("hour", 0) == 0:
                state = build_economic_state(obs, registry)
                projection = build_projection(state, registry)
                registry.record(obs, state, projection)
                # Stage 2 (Valuation): advisory, read-only. Ranks the
                # shed/arrival pool by expected marginal value (mechanism
                # in src/coord/valuation.py); never alters the orders/jobs
                # below and nothing reads it in the action path (parity
                # guard).
                from src.coord.valuation import value_flows
                registry.last_valuation = value_flows(state, registry,
                                                      projection)
                registry.h0_valuations[state.day.value] = \
                    registry.last_valuation
                # Stage 3 (Allocation): advisory, read-only by default.
                # Ranks the pool by marginal value against the shed's
                # shadow price and emits HOLD/EXIT directives (mechanism
                # in src/coord/allocation.py). COORD_SELL=False (default):
                # built and traced, never executed (parity guard).
                # COORD_SELL=True: the exit directives are appended to the
                # h0 market orders, RECONCILED with the owner: the legacy
                # (src/economy's gates) owns the decisions in Stage 3 -
                # coordination executes only the units the owner did NOT
                # already sell in this step (execution_cap on the ACTUAL
                # orders), so the final quantity per item is
                # owner_sells + coord_exits over DISJOINT unit sets -
                # no double action by construction. The Conflict Ledger
                # (allocation.conflicts) records the tensions, evidence
                # only, no override.
                from src.coord.allocation import allocate, execution_cap
                registry.last_allocation = allocate(
                    state, registry.last_valuation, projection)
                registry.h0_allocations[state.day.value] = \
                    registry.last_allocation
                # Stage 4 (BUY-side refinement): advisory, read-only. The
                # evaluator (src/coord/evaluation.py) ranks the day's
                # candidate purchases by expected marginal value
                # (BUY/DO_NOTHING/AMBIGUOUS with the full reason trace). It
                # emits NO orders, mutates nothing, and never alters the
                # orders/jobs/actions below - the legacy buy gates keep full
                # ownership (parity guard). COORD_BUY=False (default): never
                # built. COORD_BUY=True: built and traced at h0 only.
                if coord_cfg.COORD_BUY:
                    from src.coord.evaluation import candidate_set, evaluate_action
                    buy_evals = []
                    for cand in candidate_set(state, registry, projection):
                        buy_evals.append(evaluate_action(
                            state, registry, projection, cand))
                    registry.h0_buy_evaluations[state.day.value] = buy_evals
                    registry.last_buy_evaluation = buy_evals
                if coord_cfg.COORD_SELL:
                    day = state.day.value
                    owner_orders = {}
                    for o in orders:
                        if len(o) >= 3 and o[0] == "SELL":
                            owner_orders[o[1]] = owner_orders.get(o[1], 0) + o[2]
                    directive_orders = []
                    for dv in registry.last_allocation.directives:
                        qty = execution_cap(dv.qty, dv.item, shed, owner_orders)
                        if qty > 0:
                            directive_orders.append(["SELL", dv.item, qty])
                    if directive_orders:
                        orders.extend(directive_orders)
                        # record the executed sells so the measured arrival
                        # reconciliation (record/current_arrivals) adds
                        # them back to the day's implied arrivals.
                        registry.record_action(directive_orders, day)
                        ex = registry.executed_directives.setdefault(day, {})
                        for o in directive_orders:
                            ex[o[1]] = ex.get(o[1], 0) + o[2]
        # Phase 7 Decision Engine — advisory at hour 0 + Decision-to-Execution Integration (HOLD/PLANT/SELL subset)
        if obs.get("hour", 0) == 0:
            try:
                from src.decision_engine import decide_from_obs
                self.last_decision = decide_from_obs(obs)
                # Store for day-long execution (decision per day, executed all 24h)
                self.economic_decision = self.last_decision.get("selected") if self.last_decision else None
                self.economic_decision_day = day
            except Exception as e:
                self.last_decision = {"error": str(e), "hour": obs.get("hour", 0)}
                self.economic_decision = None
        # Adapter: Decision → Action Intent → Existing Executor (minimal, HOLD/PLANT/SELL only)
        # Keep WATER/HARVEST/FEED/CARE/MOVE on current path
        # Phase 7.4: conservative fallback if confidence low
        econ_sel = getattr(self, "economic_decision", None)
        confidence = self.last_decision.get("confidence", "high") if self.last_decision else "high"
        if econ_sel and getattr(self, "economic_decision_day", None) == day and confidence == "high":
            sel_type = econ_sel.get("type")
            sel_action = econ_sel.get("action", "")
            # HOLD: conservative — do not suppress PLANT/SELL, fallback to baseline safe path
            # (M2.1 HOLD vs PLANT is uncertain 7/23, so HOLD should not block planting)
            if sel_type == "HOLD":
                pass  # no filtering, let baseline handle
            elif sel_type == "PLANT":
                crop = econ_sel.get("crop", "WHEAT")
                # Keep only PLANT jobs for selected crop, remove other PLANT types
                # Jobs are tuples: ((x,y), "PLANT", prio, crop)
                filtered_jobs = []
                for j in jobs:
                    if isinstance(j, (list, tuple)) and len(j) > 1 and j[1] == "PLANT":
                        # j[3] is crop if present
                        job_crop = j[3] if len(j) > 3 else None
                        if job_crop and job_crop != crop:
                            continue
                    filtered_jobs.append(j)
                jobs = filtered_jobs
            elif sel_type == "SELL":
                # SELL: conservative — do not filter to single item, let baseline handle all SELLs
                # (B1 mechanics: order matters, but baseline already handles priority)
                pass

        actions = []
        used_jobs = set()
        for u_idx, pos in enumerate(units):
            inv = invs[u_idx] if u_idx < len(invs) else {}
            actions.append(self.planner.unit_action(pos, u_idx, jobs, used_jobs, inv, shed))
        return {"farmer": actions[0], "hands": actions[1:], "market": orders}


agent = Agent()


def agent_function(obs):
    return agent(obs)