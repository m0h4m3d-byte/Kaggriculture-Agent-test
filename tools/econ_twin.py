"""ECON TWIN (D0) — headless, bit-faithful replica of kaggriculture's ECONOMIC core.

Scope (validated kernel only — no movement/tiles/RNG):
  * market_price()    : exact port (pure function of inventory)
  * process_orders()  : exact per-unit LOCKSTEP port incl. HIRE/BUY_LAND atomics,
                        order caps, malformed-order drops, $1-sales supply rule
  * town_consume()    : shop instances + town-center drains (shops list is an
                        INPUT here — in real games it comes from obs/replay,
                        so no RNG is ever needed)
  * money effects     : SELL/BUY_*/HIRE(fib wages)/BUY_LAND — nothing else
                        touches money in the real engine.

Provenance: transcribed from site-packages kaggle_environments .../kaggriculture.py
(pricing model comments, _process_market, _commit_unit, _do_hire/_do_buy_land,
_town_consume). Any engine change must be mirrored here AND re-validated via
tools/econ_twin_validate.py (bit-exact price+money reproduction on real replays).
"""
import math

PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON",
            "EGG", "MILK", "WOOL", "FERTILIZER"]
CROPS = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50,
         "STRAWBERRY": 100, "MELON": 80}
ANIMAL_COSTS = {"GOOSE": 300, "COW": 400, "SHEEP": 500}
MARKET_I0 = 10000
PRICE_FLOOR = 1
MARKET_PARAMS = {
    "WHEAT":      {"base":  25, "I0": MARKET_I0, "T": 400, "below_func": "sqrt",   "below_target": 0.80, "above_func": "log",    "above_target": 0.20},
    "CARROT":     {"base":  35, "I0": MARKET_I0, "T": 450, "below_func": "hinge",  "below_target": 1.00, "above_func": "sqrt",   "above_target": 0.70},
    "TOMATO":     {"base":  60, "I0": MARKET_I0, "T": 200, "below_func": "hinge",  "below_target": 0.40, "above_func": "sqrt",   "above_target": 0.60},
    "STRAWBERRY": {"base": 120, "I0": MARKET_I0, "T": 100, "below_func": "sqrt",   "below_target": 0.70, "above_func": "linear", "above_target": 1.60},
    "MELON":      {"base": 250, "I0": MARKET_I0, "T": 300, "below_func": "log",    "below_target": 0.20, "above_func": "sq",     "above_target": 3.60},
    "EGG":        {"base":  50, "I0": MARKET_I0, "T": 332, "below_func": "hinge",  "below_target": 0.40, "above_func": "log",    "above_target": 0.20},
    "MILK":       {"base": 160, "I0": MARKET_I0, "T": 122, "below_func": "sqrt",   "below_target": 0.60, "above_func": "linear", "above_target": 1.60},
    "WOOL":       {"base": 200, "I0": MARKET_I0, "T": 105, "below_func": "log",    "below_target": 0.20, "above_func": "sq",     "above_target": 3.20},
    "FERTILIZER": {"base": 100, "I0": MARKET_I0, "T": 200, "below_func": "linear", "below_target": 0.40, "above_func": "linear", "above_target": 0.40},
}
SHOPS = {
    "BAKERY": ["EGG", "WHEAT"], "PIZZA_SHOP": ["MILK", "TOMATO", "WHEAT"],
    "BRUNCH_SPOT": ["EGG", "WHEAT", "STRAWBERRY"], "YARN_STORE": ["WOOL"],
    "ICE_CREAM_SHOP": ["STRAWBERRY", "MILK", "WHEAT"], "PET_CAFE": ["CARROT"],
    "SMOOTHIE_SHOP": ["STRAWBERRY", "MILK"],
    "FARMERS_MARKET": ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY"],
}
TOWN_CENTER_PRODUCTS = [p for p in PRODUCTS if p != "FERTILIZER"]
LAND_PRICES = [1000, 2000, 4000]


# SERVER (Kaggle ladder) engine == GitHub master: CARROT/TOMATO/EGG use the
# "hinge" scarcity shape (calm until T, then runaway). The local site-packages
# copy predates this — do NOT revert without re-running econ_twin_validate.py.
HINGE_GAIN = 8.0


def _shape(func, x, T=None):
    x = max(0.0, x)
    if func == "linear":
        return x
    if func == "sq":
        return x * x
    if func == "sqrt":
        return math.sqrt(x)
    if func == "log":
        return math.log(1.0 + x)
    if func == "log10":
        return math.log10(1.0 + x)
    if func == "hinge":
        if not T or T <= 0:          # degenerates to linear without T
            return x
        u = x / T
        return u + HINGE_GAIN * max(0.0, u - 1.0) ** 2
    return x


def market_price(item, inventory, params):
    p = params[item]
    base, I0, T = p["base"], p["I0"], p["T"]
    if inventory < I0:
        f = p["below_func"]
        amp = p["below_target"] * base / _shape(f, T, T)
        price = base + amp * _shape(f, I0 - inventory, T)
    else:
        f = p["above_func"]
        amp = p["above_target"] * base / _shape(f, T, T)
        price = base - amp * _shape(f, inventory - I0, T)
    return max(PRICE_FLOOR, int(round(price)))


class EconTwin:
    """Two-player economic state; all money values stay integral."""

    def __init__(self, params=None, shed_capacity=100, max_orders=10,
                 shop_interval=4, center_interval=24, hire_mult=1,
                 board_size=10):
        self.params = params or {k: dict(v) for k, v in MARKET_PARAMS.items()}
        self.inv = {it: self.params[it]["I0"] for it in PRODUCTS}
        self.prices = {it: self.params[it]["base"] for it in PRODUCTS}
        self.money = [0.0, 0.0]
        self.sheds = [{it: 0 for it in PRODUCTS} for _ in range(2)]
        # per-farmer hand inventories (list of dicts per player): SERVER engine
        # allows SELL to draw from these too (proven on replay 99659943 t140:
        # shed.FERT=0, hand.FERT=4, SELL 5 -> money+=~372, supply +4, hands
        # emptied). Deduction order: shed first, then hands in index order.
        self.inventories = [[], []]
        # per-unit "standing on a shed-access tile" flags (index0=farmer).
        # SERVER rule (proven, 592 sells, 0 violations): SELL draws from
        # shed + inventories of ADJACENT units ONLY.
        self.unit_at_shed = [[], []]
        half = board_size // 2
        self.shed_access = {(half - 1, half - 1), (half, half - 1),
                            (half - 1, half), (half, half)}
        self.hires_today = [0, 0]
        # kept for compatibility/telemetry
        self.units_adjacent = [False, False]
        self.n_extra_land = [0, 0]          # unlocked_quadrants - 1
        self.shed_capacity = shed_capacity
        self.max_orders = max_orders
        self.shop_interval = shop_interval
        self.center_interval = center_interval
        self.hire_mult = hire_mult
        # SELL sourcing policy (configurable for the replay-lab sweep):
        #  shed_adj (default) | shed_all | shed_main | main_only | adj_only
        self.sell_policy = "shed_adj"
        self.last_trades = []               # (pid, op, item, units, cash) telemetry

    def hydrate(self, inventory=None, prices=None, money=None, sheds=None,
                inventories=None, n_extra_land=None, hires_today=None,
                units_adjacent=None):
        """Load state from a real observation snapshot (mid-game rollouts)."""
        if inventory:
            self.inv = dict(inventory)
        if prices:
            self.prices = dict(prices)
        if money:
            self.money = [float(money[0]), float(money[1])]
        if sheds:
            self.sheds = [dict(s) for s in sheds]
        if inventories is not None:
            self.inventories = [[dict(d) for d in inv] for inv in inventories]
        if n_extra_land is not None:
            self.n_extra_land = list(n_extra_land)
        if hires_today is not None:
            self.hires_today = list(hires_today)
        if units_adjacent is not None:
            self.units_adjacent = list(units_adjacent)

    # ---------- engine primitives (verbatim semantics) ----------
    def _refresh_prices(self):
        for it in PRODUCTS:
            self.prices[it] = market_price(it, self.inv[it], self.params)

    @staticmethod
    def _fib(n):
        a, b = 1, 1
        for _ in range(n):
            a, b = b, a + b
        return a

    @staticmethod
    def _parse_order(order):
        if not isinstance(order, list) or not order:
            return None
        op = order[0]
        if op == "HIRE":
            return {"type": "HIRE"}
        if op == "BUY_LAND":
            return {"type": "BUY_LAND"}
        if op in ("BUY_SEED", "BUY_PRODUCT", "BUY_ANIMAL", "SELL"):
            if len(order) < 3:
                return None
            try:
                n = int(order[2])
            except (TypeError, ValueError):
                return None
            if n <= 0:
                return None
            return {"type": op, "item": order[1], "remaining": n}
        return None

    def _sell_pool(self, item, pid):
        """Return (avail, sources) per active sell_policy.

        Policies:
          shed_all  : shed + ALL hand inventories
          shed_adj  : shed + adjacent hands only      (default)
          shed_main : shed + main farmer inventory
          main_only : main farmer inventory only
          adj_only  : adjacent hands only, no shed
        sources: ordered list of ('shed'|hand_index) to drain from.
        """
        pol = self.sell_policy
        invs = self.inventories[pid]
        flags = self.unit_at_shed[pid]
        srcs = []
        if pol.startswith("shed"):
            srcs.append("shed")
        if pol == "shed_all":
            srcs.extend(range(len(invs)))
        elif pol in ("shed_adj", "adj_only"):
            srcs.extend(j for j in range(len(invs))
                        if j < len(flags) and flags[j])
        elif pol in ("shed_main", "main_only"):
            if len(invs) > 0:
                srcs.append(0)
        avail = self.sheds[pid].get(item, 0) if "shed" in [
            s for s in srcs if s == "shed"] else 0
        for j in srcs:
            if j != "shed":
                avail += invs[j].get(item, 0)
        return avail, srcs

    def _commit_unit(self, op, item, price, pid):
        if op == "SELL":
            avail, srcs = self._sell_pool(item, pid)
            if avail <= 0:
                return False
            if "shed" in srcs and self.sheds[pid].get(item, 0) > 0:
                self.sheds[pid][item] -= 1
            else:
                for j in srcs:
                    if j == "shed":
                        continue
                    inv = self.inventories[pid][j]
                    if inv.get(item, 0) > 0:
                        inv[item] -= 1
                        if inv[item] == 0:
                            del inv[item]
                        break
            self.money[pid] += price
            if price > 1:                     # $1 sales don't add supply
                self.inv[item] += 1
            return True
        if op == "BUY_PRODUCT":
            if self.money[pid] < price:
                return False
            if sum(self.sheds[pid].values()) >= self.shed_capacity:
                return False
            self.money[pid] -= price
            self.sheds[pid][item] = self.sheds[pid].get(item, 0) + 1
            self.inv[item] -= 1
            return True
        if op == "BUY_SEED":
            if self.money[pid] < price:
                return False
            self.money[pid] -= price
            return True
        if op == "BUY_ANIMAL":
            if self.money[pid] < price:
                return False
            if sum(self.sheds[pid].values()) >= self.shed_capacity:
                return False
            self.money[pid] -= price
            self.sheds[pid][item] = self.sheds[pid].get(item, 0) + 1
            return True
        return False

    def _do_hire(self, pid):
        cost = self.hire_mult * self._fib(self.hires_today[pid])
        if self.money[pid] < cost:
            return
        self.money[pid] -= cost
        self.hires_today[pid] += 1

    def _do_buy_land(self, pid):
        if self.n_extra_land[pid] >= len(LAND_PRICES):
            return
        cost = LAND_PRICES[self.n_extra_land[pid]]
        if self.money[pid] < cost:
            return
        self.money[pid] -= cost
        self.n_extra_land[pid] += 1

    # ---------- per-turn driver ----------
    def process_orders(self, queues):
        qs = [list(q)[:self.max_orders] if isinstance(q, list) else []
              for q in queues]
        states = [[self._parse_order(o) for o in q] for q in qs]
        max_len = max((len(s) for s in states), default=0)
        for i in range(max_len):
            cur = [states[p][i] if i < len(states[p]) else None
                   for p in range(2)]
            # atomic orders once, player order
            for pid in range(2):
                ost = cur[pid]
                if ost is None:
                    continue
                if ost["type"] == "HIRE":
                    self._do_hire(pid)
                    cur[pid] = None
                elif ost["type"] == "BUY_LAND":
                    self._do_buy_land(pid)
                    cur[pid] = None
            # per-unit lockstep: both quote the same pre-commit inventory
            while True:
                quoted = [None, None]
                for pid in range(2):
                    ost = cur[pid]
                    if ost is None or ost.get("remaining", 0) <= 0:
                        continue
                    op, item = ost["type"], ost.get("item")
                    if op == "SELL" and item in PRODUCTS:
                        quoted[pid] = ("SELL", item,
                                       market_price(item, self.inv[item], self.params), ost)
                    elif op == "BUY_PRODUCT" and item in ("WHEAT", "FERTILIZER"):
                        quoted[pid] = ("BUY_PRODUCT", item,
                                       market_price(item, self.inv[item] - 1, self.params), ost)
                    elif op == "BUY_SEED" and item in CROPS:
                        quoted[pid] = ("BUY_SEED", item, CROPS[item], ost)
                    elif op == "BUY_ANIMAL" and item in ANIMAL_COSTS:
                        quoted[pid] = ("BUY_ANIMAL", item, ANIMAL_COSTS[item], ost)
                    else:
                        cur[pid] = None        # malformed sub-op
                if all(q is None for q in quoted):
                    break
                committed_any = False
                for pid in range(2):
                    q = quoted[pid]
                    if q is None:
                        continue
                    op, item, price, ost = q
                    if self._commit_unit(op, item, price, pid):
                        ost["remaining"] -= 1
                        committed_any = True
                    else:
                        cur[pid] = None
                if not committed_any:
                    break
        self._refresh_prices()

    def town_consume(self, step, unlocked_shops):
        """Shops list is an INPUT (read from obs/replay) — keeps twin RNG-free."""
        if step % self.shop_interval == 0:
            for shop_name in unlocked_shops or []:
                products = SHOPS[shop_name]
                mult = 2 if len(products) == 1 else 1
                for item in products:
                    self.inv[item] -= mult
        if step % self.center_interval == 0:
            for item in TOWN_CENTER_PRODUCTS:
                self.inv[item] -= 1
        self._refresh_prices()

    def step_turn(self, orders_p0, orders_p1, step, unlocked_shops):
        """One full engine turn: market lockstep -> town consume (prices final).
        Day boundary: engine's _end_of_day resets hires_today -> mirror here so
        fib() wage pricing stays exact across days."""
        if step > 0 and step % 24 == 0:
            self.hires_today = [0, 0]
        self.process_orders([orders_p0, orders_p1])
        self.town_consume(step, unlocked_shops)




