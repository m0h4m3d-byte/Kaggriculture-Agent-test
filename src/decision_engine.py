"""
decision_engine.py - Self-governing sign-off layer (BATCH-V19 STEP 3).

PHILOSOPHY (design session 2026-08-26):
The simulator's declared purpose is one DEFERRED number - bank coins at
turn 720 vs the opponent (docs/overview/overview.txt:48). It never grades a
decision when it is made, and Kaggle has NO human in the loop during an
episode (the submission tarball is frozen at upload). Continuous dynamic
governance therefore must live INSIDE the agent as a closed loop:

    PLAN -> ACT -> OBSERVE(realized money) -> RECONCILE -> REWEIGHT

When enabled, this module OWNS the final return value of Agent.__call__
(src/main.py routes the proposal through decide(), so nothing bypasses
the engine - the engine signs the episode output).

DESIGN LAW (repo doctrine):
  1. NOT a second brain. planner/economy/strategy keep proposing exactly
     as before; this layer emits no movement or production jobs. Its ONE
     power is vetoing BUY_ANIMAL orders (the measured s14/s8 BOOST
     failure class) whose cost cannot pay back from the farm's OWN
     OBSERVED income inside the remaining season (carry-horizon guard).
     Land and every sell-side order are NEVER touched.
  2. Authority is EARNED/REVOKED autonomously per episode from realized
     data - never from human approvals mid-run. Promotion requires
     sustained observed profit; any catastrophic single-day drop strips
     authority instantly (self-imposed circuit breaker).
  3. Default OFF -> legacy path taken without constructing this class,
     keeping all parity suites bit-exact until its own p30 gate passes.

ENV CONTRACT (read at import time, T5c style):
  KAGG_ENGINE_MODE   off(default) | passive | auto | sovereign
      passive : journal decisions, always return proposal untouched
      auto    : authority ladder live (PROBATION -> VETO)
      sovereign : reserved alias of auto pending full-policy gates
  KAGG_LOG_DIR   dir for decision_engine.jsonl (unset/unwritable ->
                 silent no-op, Kaggle-safe)
  KAGG_BRAKE_SHARE / KAGG_MIN_MEDIAN : float/int tunables below
"""

import json
import os
from statistics import median

_raw = os.environ.get("KAGG_ENGINE_MODE", "off").strip().lower()
MODE = _raw if _raw in ("passive", "auto", "sovereign") else "off"
ENGINE_ENABLED = MODE != "off"
PASSIVE_ONLY = MODE == "passive"
SOVEREIGN_LABEL = MODE == "sovereign"   # telemetry distinction only

SEASON_DAYS = 30                        # docs/overview/overview.txt: 30-day season
LIQUIDATE_DAY = 27                      # strategy.LIQUIDATE_DAY mirror

# Governor policy constants (observed-data thresholds, NOT approvals)
PROMOTE_MIN_SAMPLES = 6          # reconcile samples before earning VETO
DEFAULT_MIN_MEDIAN_INCOME = 150  # $/day median proving sustainability
DEFAULT_BRAKE_SHARE = 1.0        # cost cap vs projected free income
DEMOTE_ON_SINGLE_DAY_LOSS = 5000  # instant circuit breaker

# Capital channel of the v1 guard. Values verbatim-shared with
# tools/econ_twin.py ANIMAL_COSTS (tools/ is not shipped; table lives here).
ANIMAL_COSTS = {"GOOSE": 300, "COW": 400, "SHEEP": 500}

LOG_NAME = "decision_engine.jsonl"


class Historian:
    """Append-only intent/outcome journal. Exception-guarded everywhere so
    logging can never break the leaderboard agent."""

    def __init__(self, log_dir=None):
        d = log_dir if log_dir is not None else os.environ.get("KAGG_LOG_DIR")
        self.path = None
        if d:
            try:
                os.makedirs(d, exist_ok=True)
                self.path = os.path.join(d, LOG_NAME)
            except OSError:
                self.path = None

    def record(self, entry):
        if not self.path:
            return False
        try:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, sort_keys=True) + "\n")
            return True
        except OSError:
            self.path = None           # fail closed, stop retrying
            return False


class DecisionEngine:
    """Per-episode governor implementing the closed loop. See docstring."""

    AUTH_PROBATION = "PROBATION"
    AUTH_VETO = "VETO"

    def __init__(self, season_days=SEASON_DAYS, min_median_income=None,
                 brake_share=None):
        self.season_days = season_days
        self.min_median_income = (
            DEFAULT_MIN_MEDIAN_INCOME if min_median_income is None
            else min_median_income)
        self.brake_share = DEFAULT_BRAKE_SHARE if brake_share is None \
            else brake_share
        self.reset()

    def reset(self):
        """Fresh per-episode state; called by Agent.reset every episode."""
        self.day_seen = -1
        self.authority = self.AUTH_PROBATION
        self.money_history = []        # realized day-to-day money deltas
        self.last_money = None
        self.vetoes = 0                # episode counters
        self.records = 0
        self.hist = Historian()

    @property
    def usable_history(self):
        return len(self.money_history)

    def _projected_free_income(self):
        """Observed daily income estimate = median of realized deltas;
        0.0 until two or more samples exist (honest cold-start)."""
        if len(self.money_history) < 2:
            return 0.0
        return max(0.0, median(self.money_history))

    def _promote_or_demote(self, day):
        h = self.money_history
        if not h:
            return
        if h[-1] <= -DEMOTE_ON_SINGLE_DAY_LOSS:
            if self.authority != self.AUTH_PROBATION:
                self._journal(day, event="DEMOTED",
                              reason="single_day_loss", extra=h[-1])
            self.authority = self.AUTH_PROBATION
            return
        if self.authority == self.AUTH_VETO or PASSIVE_ONLY:
            return
        # Earned authority: enough reconciled days AND sustainable observed
        # profit AND today did not regress. No human sign-off anywhere.
        if (len(h) >= PROMOTE_MIN_SAMPLES
                and median(h) >= self.min_median_income and h[-1] >= 0):
            self.authority = self.AUTH_VETO
            self._journal(day, event="PROMOTED", reason="calibration_earned",
                          extra={"samples": len(h), "median": median(h)})

    def _capital_brake(self, orders, day):
        """Carry-horizon guard over BUY_ANIMAL (the measured failure class).
        Veto drops the order BEFORE it reaches the server; sell-side orders
        are never touched."""
        if self.authority != self.AUTH_VETO:
            return orders, []
        days_left = max(0, self.season_days - day)
        if day >= LIQUIDATE_DAY or days_left <= 0:
            return orders, []          # endgame exits are sacred
        proj = self.brake_share * self._projected_free_income()
        vetoes, kept = [], []
        for o in orders:
            if (isinstance(o, (list, tuple)) and o
                    and o[0] == "BUY_ANIMAL" and len(o) >= 2
                    and o[1] in ANIMAL_COSTS):
                cost = ANIMAL_COSTS[o[1]]
                if proj <= 0 or cost > proj:
                    vetoes.append({"order": list(o), "cost": cost,
                                   "projected": round(proj, 2)})
                    continue
            kept.append(o)
        if vetoes:
            self.vetoes += len(vetoes)
            self._journal(day, event="CAPITAL_BRAKE", extra=vetoes)
        return kept, vetoes

    def decide(self, day, hour, obs, proposal):
        """THE sign-off point: proposal in -> episode action out. Same dict
        shape as the legacy Agent return, so wiring stays drop-in."""
        money = obs["farms"][obs["player"]]["money"]

        # reconcile yesterday's realized outcome (closed-loop step 4)
        if self.day_seen != day and self.last_money is not None:
            self.money_history.append(money - self.last_money)
            self._promote_or_demote(day)
        if self.day_seen != day:
            self.day_seen = day
            self.records += 1
        self.last_money = money

        orders = proposal["market"]
        if PASSIVE_ONLY or self.authority != self.AUTH_VETO:
            self._journal(day, hour=hour, money=money,
                          orders=len(orders), authority=self.authority)
            return proposal
        kept, vetoes = self._capital_brake(orders, day)
        out = dict(proposal)
        out["market"] = kept
        self._journal(day, hour=hour, money=money, orders_in=len(orders),
                      orders_out=len(kept),
                      vetoes=[v["order"] for v in vetoes],
                      authority=self.authority)
        return out

    def _journal(self, day, **kw):
        rec = {"mode": "sovereign" if SOVEREIGN_LABEL else MODE,
               "authority": self.authority, "day": day}
        rec.update(kw)
        self.hist.record(rec)


# Module-level notes: constructed by src.main ONLY when ENGINE_ENABLED, so
# KAGG_ENGINE_MODE=off keeps the legacy path allocation-free and byte-exact.

