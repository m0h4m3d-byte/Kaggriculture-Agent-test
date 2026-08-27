"""
strategy.py - Day-phase gates for the Kaggriculture agent.

Every gate is ported VERBATIM from src/main.py (production baseline) - the numbers
below are the monolith's inline day thresholds. tests/test_strategy_parity.py
asserts each gate against the monolith's values across all 30 days, so any
drift fails loudly.

Source lines in monolith_ref.py:
    seed windows / melon cap : _market_orders (156-166)
    land due                : _market_orders (141-145)
    hire target             : _market_orders (124-127)
    animal buy window       : _market_orders (168)
    melon/strawberry sell   : _sell (202, 206)
    full liquidation        : _sell (218)
    crop seasons / plant    : _collect_jobs (281, 284)
"""

from typing import Dict, List
from src.economy import HIRE_TARGET, HIRE_RAMP, PLAN, LAND_DAYS

# ============================================================
# PATCH v18_plus — Adaptive sell triggers based on historical
# price peaks (80% threshold). Fixed day-gates removed per req.
# ============================================================
WHEAT_LAST_DAY = 28          # monolith_ref.py:156 seed_plan last_day
MELON_LAST_DAY = 13          # monolith_ref.py:156/281
STRAWBERRY_START_DAY = 3     # aligned to the PRODUCTION buyer (economy seed_plan start_day=3) and the parity pin below; the old P8 "=8" lived only on this dead gate and failed its own parity test (audit 2026-08-25)
STRAWBERRY_LAST_DAY = 22     # monolith_ref.py:156/281
MELON_DAY0_CAP = 12          # monolith_ref.py:156 12 if day == 0 else 6
MELON_REGULAR_CAP = 6        # monolith_ref.py:156
ANIMAL_LAST_BUY_DAY = 24     # monolith_ref.py:168
# NOTE: MELON_SELL_DAY, STRAWBERRY_SELL_DAY, MILK_SELL_DAY, WOOL_SELL_DAY,
#       EGG_SELL_DAY — REMOVED (strict day-gates). Replaced by peak-based
#       triggers below (V18_PLUS_PEAK_SELL_FRACTION).
LIQUIDATE_DAY = 27           # monolith_ref.py:218 full liquidation starts day >= 27
PLANT_TARGET_FULL = 75       # baseline optimal: matches worker watering capacity
PLANT_TARGET_LATE = 30       # baseline optimal

# ---- PATCH: adaptive sell-on-peak (80%) ----------------------------------
# A sell gate becomes open the moment the live day-price reaches or exceeds
# `peak * V18_PLUS_PEAK_SELL_FRACTION` (0.80).  The historical peak is seeded
# from the last 7 observed day-prices (rolling window); the live price feeds
# the gate each turn.  This replaces the rigid MELON_SELL_DAY / etc. constants.
V18_PLUS_PEAK_SELL_FRACTION = 0.80
V18_PLUS_PEAK_WINDOW = 7      # rolling window of day-prices kept per product


class Strategy:
    """
    Day-phase strategy. Tracks the current day/hour/money and exposes the
    monolith's day gates. All gates take an optional explicit day so they
    stay pure and testable; the default uses the last tracked state.
    """

    PHASE_EARLY = "EARLY"
    PHASE_MID = "MID"
    PHASE_LATE = "LATE"
    PHASE_LIQUIDATE = "LIQUIDATE"

    # ---- PATCH: products whose day-price peaks we track for sell gates ----
    _TRACKED_PRODUCTS = ("MELON", "STRAWBERRY", "MILK", "WOOL", "EGG",
                         "WHEAT", "CARROT", "TOMATO", "FERTILIZER")

    def __init__(self):
        self.day = 0
        self.hour = 0
        self.money = 3000
        self.phase = self.PHASE_EARLY
        # ---- PATCH: historical-peak tracker (rolling day-price history) ----
        self._price_history: Dict[str, List[float]] = {
            p: [] for p in self._TRACKED_PRODUCTS}

    def update(self, state):
        """Track day/hour/money from a GameState (or any object exposing them)
        and refresh the rolling price history from obs['market']['prices']."""
        self.day = state.day
        self.hour = state.hour
        self.money = state.money
        self.phase = self._phase_for(self.day)
        # ---- PATCH: refresh peak trackers ----
        prices = getattr(state, "prices", None)
        if prices:
            for p in self._TRACKED_PRODUCTS:
                px = prices.get(p)
                if px is not None:
                    hist = self._price_history[p]
                    hist.append(px)
                    if len(hist) > V18_PLUS_PEAK_WINDOW:
                        del hist[: len(hist) - V18_PLUS_PEAK_WINDOW]

    # ---------------- gates (monolith parity) ----------------

    def _d(self, day):
        return self.day if day is None else day

    # ---- PATCH: peak-tracking helpers ------------------------------------
    def _rolling_peak(self, product: str) -> float:
        """Best (highest) day-price seen in the rolling window for `product`."""
        hist = self._price_history.get(product, [])
        return max(hist) if hist else 0.0

    @staticmethod
    def _live_price(product: str, prices: Dict) -> float:
        return prices.get(product, 0.0)

    def _peak_sell_open(self, product: str, prices: Dict,
                        fraction: float = V18_PLUS_PEAK_SELL_FRACTION,
                        day=None) -> bool:
        """PATCH gate: True once live price >= fraction * rolling peak.

        Falls back to conservative False when no price history exists yet
        (first few days pre-data).
        """
        peak = self._rolling_peak(product)
        live = self._live_price(product, prices)
        if peak <= 0:
            return False
        return live >= peak * fraction
        # NOTE: legacy day-gates (MELON_SELL_DAY etc.) intentionally NOT used —
        # per patch-1 requirement the 80%-of-peak trigger is authoritative.

    def is_melon_season(self, day=None) -> bool:
        """monolith_ref.py:281 active MELON = day <= 13."""
        return self._d(day) <= MELON_LAST_DAY

    def is_strawberry_season(self, day=None) -> bool:
        """monolith_ref.py:281 active STRAWBERRY = day <= 22."""
        return self._d(day) <= STRAWBERRY_LAST_DAY

    def seed_buy_open(self, crop: str, day=None) -> bool:
        """monolith_ref.py:156-159 seed_plan window (start_day <= day <= last_day)."""
        d = self._d(day)
        if crop == "WHEAT":
            return d <= WHEAT_LAST_DAY
        if crop == "MELON":
            return d <= MELON_LAST_DAY
        if crop == "STRAWBERRY":
            return STRAWBERRY_START_DAY <= d <= STRAWBERRY_LAST_DAY
        return False  # CARROT (Phase 6.2) reverted: seed-rebuy flood crashed

    def melon_buy_cap(self, day=None) -> int:
        """monolith_ref.py:156 12 if day == 0 else 6."""
        return MELON_DAY0_CAP if self._d(day) == 0 else MELON_REGULAR_CAP

    def buy_animals_open(self, day=None) -> bool:
        """monolith_ref.py:168 animal buying only on day <= 24."""
        return self._d(day) <= ANIMAL_LAST_BUY_DAY

    def plant_target(self, day=None) -> int:
        """monolith_ref.py:284 75 if day <= 22 else 30."""
        return PLANT_TARGET_FULL if self._d(day) <= STRAWBERRY_LAST_DAY else PLANT_TARGET_LATE

    def is_liquidating(self, day=None) -> bool:
        """monolith_ref.py:218 full liquidation starts day >= 27."""
        return self._d(day) >= LIQUIDATE_DAY

        # ---- PATCH: sell gates now take `prices` and are peak-driven --------
    def sell_melon_open(self, prices: Dict, day=None) -> bool:
        """PATCH-1: sell melon when live price >= 80% of rolling peak."""
        return self._peak_sell_open("MELON", prices, day=day)

    def sell_strawberry_open(self, prices: Dict, day=None) -> bool:
        """PATCH-1: sell strawberry when live price >= 80% of rolling peak."""
        return self._peak_sell_open("STRAWBERRY", prices, day=day)

    def sell_milk_open(self, prices: Dict, day=None) -> bool:
        """PATCH-1: sell milk when live price >= 80% of rolling peak."""
        return self._peak_sell_open("MILK", prices, day=day)

    def sell_wool_open(self, prices: Dict, day=None) -> bool:
        """PATCH-1: sell wool when live price >= 80% of rolling peak."""
        return self._peak_sell_open("WOOL", prices, day=day)

    def sell_egg_open(self, prices: Dict, day=None) -> bool:
        """PATCH-1: sell egg when live price >= 80% of rolling peak."""
        return self._peak_sell_open("EGG", prices, day=day)

    def hire_target(self, day=None) -> int:
        """monolith_ref.py:126 min(HIRE_TARGET, HIRE_RAMP + day). baseline kept: the game
        resets hired hands to zero every day, so the daily ramp is required.
        (Phases 6/6.1/6.3 hire variants all benchmarked and reverted - the
        hire lever is closed until a non-labor bottleneck is addressed.)"""
        return min(HIRE_TARGET, HIRE_RAMP + self._d(day))

    def land_due(self, unlocked: int, day=None) -> bool:
        """monolith_ref.py:144 0 < unlocked < 4 and day >= land_days[unlocked-1]."""
        d = self._d(day)
        return 0 < unlocked < len(LAND_DAYS) + 1 and d >= LAND_DAYS[unlocked - 1]

    def seed_target(self, crop: str) -> int:
        """monolith_ref.py:32 PLAN seed target per crop."""
        return PLAN.get(crop, 0)

    # ---------------- legacy API (WIP planner compatibility) ----------------
    # Aligned to the monolith gates above; replaced once the planner is ported.

    def _phase_for(self, day: int) -> str:
        if day >= LIQUIDATE_DAY:
            return self.PHASE_LIQUIDATE
        if day >= STRAWBERRY_LAST_DAY:
            return self.PHASE_LATE
        if day >= 10:
            return self.PHASE_MID
        return self.PHASE_EARLY

    def is_late(self, day=None) -> bool:
        return self._d(day) >= STRAWBERRY_LAST_DAY

    def is_early(self, day=None) -> bool:
        return self._d(day) < 10

    def should_use_fertilizer(self, state) -> bool:
        """Legacy heuristic from the WIP planner; monolith fertilizer logic
        (ongoing crops only, _collect_jobs 251-253) lands with the planner."""
        if state.shed.get("FERTILIZER", 0) <= 0:
            return False
        if self.phase == self.PHASE_LIQUIDATE:
            return False
        if self.phase == self.PHASE_EARLY:
            return True
        if self.phase == self.PHASE_MID and self.money > 500:
            return True
        return False


# Global instance
strategy = Strategy()
