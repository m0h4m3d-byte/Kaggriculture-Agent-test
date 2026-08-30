"""EXPERIMENT: en-route opportunistic actions (user-requested 'scan then decide').

Hypothesis: hands commuting over their job pool waste future round-trips when
the tile they currently OCCUPY hosts a ready unclaimed instant job (harvest /
care / fertilizer). Acting on it now costs 1 turn instead of a later k-step
return trip. Gated hard to avoid the 6 documented revert causes:

  * NEVER touches FEED (prio 0) -> no starvation risk.
  * Never re-targets mid-approach: we only act on the CURRENT tile, then the
    original commute resumes untouched next turn (approach affinity intact).
  * Eligible priorities <= OPP_PRIO_MAX (default 2).
  * Only when remaining commute > MIN_TARGET_DIST steps (no close-range churn).

Game-rule note (docs/overview/overview.txt): plant/crop/animal ops apply to the tile the
unit STANDS ON - so interception is only valid here, never on adjacent tiles.

Run:  python tools/exp_local_aware.py [n_seeds]
Baseline reference: p12 rerun 2026-08-25 -> mean $86,355, min $60,011, 30/30 W.

VERDICT (2026-08-25, seeds 1..30, wiring bug fixed via module-level function):
  MEAN $77,686 | MEDIAN $80,309 | MIN $39,605 | MAX $97,892 | 30/30 W
  => -$8,669 vs baseline -> NO PROMOTION (7th documented local-behavior loss).
  Reading: every intercepted action spends a turn the priority pool had
  budgeted for a deadline job (watering = 2-day weed death), and overwriting
  unit_task affinity pins causes dispatch drift. Tail risk doubled
  (min $60,011 -> $39,605). Reactive local opportunism loses even when gated.

"""
import statistics
import sys

sys.path.insert(0, ".")

from src.economy import MarketEngine  # noqa: E402
from src.planner import FarmPlanner  # noqa: E402

OPP_PRIO_MAX = 2       # highest job priority eligible for interception
MIN_TARGET_DIST = 2    # only intercept when remaining commute > this many steps


def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


class LocalAwarePlanner(FarmPlanner):
    """FarmPlanner + stand-on-tile interception inside unit_action."""

    def unit_action(self, pos, u_idx, jobs, used_jobs, inv, shed):
        base_action = super().unit_action(pos, u_idx, jobs, used_jobs, inv, shed)
        # Only intercept pure MOVES (single direction token).
        if len(base_action) != 1 or base_action[0] not in ("NORTH", "SOUTH", "EAST", "WEST"):
            return base_action

        task = self.unit_task.get(u_idx)
        if task and manhattan(pos, (task[0], task[1])) <= MIN_TARGET_DIST:
            return base_action  # almost there - finish the commute cleanly

        p = tuple(pos)
        best = None
        best_key = None
        for j in jobs:
            if tuple(j[0]) != p or j[0] in used_jobs or len(j) < 3:
                continue
            op = j[1]
            prio = j[2]
            # FEED explicitly banned: a walking hand carrying wheat must not
            # burn it on an incidental animal (docstring safety gate #1).
            if prio > OPP_PRIO_MAX or op in ("FEED", "DEPOSIT", "PLACE"):
                continue
            key = (prio, op)
            if best is None or key < best_key:
                best, best_key = j, key
        if best is None:
            return base_action

        op = best[1]
        used_jobs.add(best[0])
        if op in ("CARE", "COLLECT_FERTILIZER", "HARVEST"):
            self.unit_task[u_idx] = (p[0], p[1], op)
        return [op]


class ExpAgent:
    """Mirror of main.Agent wiring, swapped to the experimental planner."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.day = 0
        self.hour = 0
        self.market = MarketEngine()
        self.planner = LocalAwarePlanner()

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
        market_obs = obs["market"]
        money = me["money"]
        prices = market_obs["prices"]
        shed = private["shed"]
        seeds = private["seeds"]
        tiles = me["tiles"]
        units = [list(me["farmer"])] + [list(h) for h in me["hands"]]
        invs = private["inventories"]

        orders = self.market.build_orders(
            day, self.hour, me, shed, seeds, prices, money, invs,
            unlocked_shops=list((obs.get("town") or {}).get("unlocked_shops") or []),
        )
        self.planner.on_day(day)
        jobs = self.planner.collect_jobs(day, tiles, shed, seeds, invs,
                                         self.market.animals_ordered)
        actions = []
        used_jobs = set()
        for u_idx, pos in enumerate(units):
            inv = invs[u_idx] if u_idx < len(invs) else {}
            actions.append(self.planner.unit_action(pos, u_idx, jobs, used_jobs, inv, shed))
        return {"farmer": actions[0], "hands": actions[1:], "market": orders}


exp_agent = ExpAgent()


def exp_agent_function(obs):
    """Module-level callable wrapper.

    kaggle_environments resolves plain FUNCTIONS reliably; passing a raw
    instance gets silently dropped to a no-op agent (measured: flat $3,000,
    0/30 on 2026-08-25). Every working harness in this repo uses this shape.
    """
    return exp_agent(obs)


def main():
    n_seeds = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 30
    from kaggle_environments import make

    results = {}
    wins = 0
    for seed in range(1, n_seeds + 1):
        exp_agent.reset()
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
        if hasattr(env, "info"):
            env.info["seed"] = seed
        env.run([exp_agent_function, "starter"])
        r = int(env.steps[-1][0].reward or 0)
        opp = int(env.steps[-1][1].reward or 0)
        results[seed] = r
        wins += 1 if r > opp else 0
        print(f"seed {seed:>3}: ${r:>8,} [{'W' if r > opp else 'L'}]", flush=True)

    scores = list(results.values())
    mean = statistics.mean(scores)
    print(f"\nMEAN=${mean:,.0f}  MEDIAN=${statistics.median(scores):,.0f} "
          f"MIN=${min(scores):,}  MAX=${max(scores):,}  WINS={wins}/{len(scores)}")
    base = 86355
    delta = mean - base
    verdict = "PROMOTE CANDIDATE" if delta > 500 else "NO PROMOTION"
    print(f"vs BASELINE ${base:,}: {'+' if delta >= 0 else ''}{delta:,.0f}  -> {verdict}")


if __name__ == "__main__":
    main()
