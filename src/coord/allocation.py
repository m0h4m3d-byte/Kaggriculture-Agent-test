"""
coord/allocation.py - Stage 3: shed-aware marginal HOLD/SELL allocation.

The first decision-making stage: converts the Stage-2 Expected Retention
Values into EXIT directives for the scarce resource - the shed.

Resource unit: the MARGINAL SHED SLOT (one capacity unit at the binding
day). Every sellable product unit in the pool competes for the slot by
its marginal EXIT COST - the forgone gain g = V - S (the executable
value minus the exit price today); the ranking emerges from state +
projection + valuation - never from item names, never from fixed
thresholds.

Mechanism (market clearing, uniform for every item; g-ranking, Stage 3/B):
    CPS(d)    = Canonical Projected State = the projection's RAW h0
                occupancy at d (the pre-clamp total: an EOD overflow is
                exactly the pressure the layer manages; the env discards
                overflow silently) - current shed + expected arrivals -
                the OWNER's outflow (the legacy's predicted sells,
                policy_sales - counted exactly once, never undone). O' is
                gone: the allocator reads the netted curve directly.
    binding day = argmax CPS(d) (ties: earliest)
    if CPS(binding) <= SHED_CAPACITY: not scarce -> shadow = 0, HOLD all
    overflow = CPS(binding) - SHED_CAPACITY
    exit candidates = the in-shed pool units (available_day == today)
                whose terminal day covers the binding day (an in-shed unit
                liquidates at the terminal day max(LIQUIDATE_DAY, today);
                a binding day beyond it is not clearable now)
    vacating set = the `overflow` lowest-g exit candidates - the units the
                shed cannot keep and whose forgone gain is the least; the
                at-risk future arrivals (g = None, never candidates) are
                traced only when the overflow exceeds every in-shed unit
                (entry-control candidates - Stage 4)
    shadow price = g of the BEST FEASIBLE ALTERNATIVE that gains the freed
                slot: the highest-g exited unit - the LP dual of the
                capacity (adding one slot admits the best displaced unit).
                Feasible by construction: in the shed now, a pool unit
                (not legacy-owned, not a non-shed resource), same
                projection horizon, same valuation mechanism. This is NOT
                the V of the lowest unit that stays - the exit cost is the
                forgone gain, and the V-level ranking is valid only under
                uniform sell prices (the one-shed env has none).
    directive   = SELL the vacating units (net g - shadow <= 0 for every
             vacated unit - the rank rule and the shadow agree)
    the clearing iterates (recompute CPS with the exits applied) until no
    overflow - convergence is monotone (each pass removes units).

This replaces NO threshold: the engine's dump/reserve rules are neither
consulted nor needed when COORD_SELL is ON; the allocator reads only the
physical capacity (env config) and the projected occupancy.

OWNERSHIP (Stage 3 = legacy authority): the legacy (src/economy's gates)
owns the sell decisions; policy_sales is the owner's OUTFLOW - the only
one in the Canonical Projected State. The allocator never executes over
the owner: reconciliation in main.py caps each directive at
min(qty, shed - owner_orders_actual) using the owner's ACTUAL recorded
orders of the step - coordination executes only the units the owner did
NOT already sell (disjoint unit sets; no double action by construction).
The Conflict Ledger records BOTH tension directions (owner sells what
coordination keeps / coordination exits what the owner holds) with
evidence - PROVE-phase data, no execution effect, no override. The
transfer path to a future stage (ADD -> PROVE -> SUPPRESS -> REMOVE)
replaces owner_sales item by item with coordination predictions - this
module's input contract is the occupancy curve + deposits + valuation +
the owner's intent, nothing else.

Execution (main.py): COORD_SELL=False (default) - the allocation is
built and traced but never executed (parity guard). COORD_SELL=True -
the exit directives are appended to the market orders at h0, capped by
the owner's actual orders (reconciliation); the legacy is never deleted
in Stage 3.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from src.coord.config import HORIZON_DAYS, SEASON_END_DAY
from src.coord.projection import Projection
from src.coord.state import EconomicState
from src.coord.valuation import Valuation
from src.economy import SHED_CAPACITY

MAX_CLEARING_ITERATIONS = 50


@dataclass
class Directive:
    """One aggregated exit directive: sell `qty` units of `item` now."""
    item: str
    qty: int
    shadow_price: float
    binding_day: Optional[int]
    peak_occupancy: int
    reason: str


@dataclass
class Conflict:
    """One recorded ownership tension (PROVE data - no execution effect)."""
    item: str
    kind: str            # "coord_exit_owner_hold" | "owner_sell_coord_keep"
    owner_qty: int       # owner's (legacy) sell intent on the item today
    coord_qty: int       # coordination's exit intent on the item today
    evidence: str


@dataclass
class Allocation:
    """The advisory allocation read of one h0 build."""
    built_day: int
    binding_day: Optional[int] = None
    peak_occupancy: int = 0
    shadow_price: float = 0.0
    directives: List[Directive] = field(default_factory=list)
    exit_trace: List[str] = field(default_factory=list)
    conflicts: List[Conflict] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


def _cps_occupancy(state: EconomicState, projection: Projection,
                   today: int) -> Dict[int, int]:
    """CPS(d): the projected h0 occupancy with the owner's outflow NETTED -
    the projection ledger already subtracts the legacy's predicted sells
    (policy_sales is the owner's outflow, counted exactly once; the
    allocator reads the netted curve directly - no O' undo). The RAW
    pre-clamp total is the scarcity signal (the env discards EOD overflow
    silently; the layer manages exactly that pressure). Capped at the
    season end (no market beyond day 29)."""
    end = min(today + HORIZON_DAYS, SEASON_END_DAY)
    occ = {today: state.shed_occupancy.value}
    for f in projection.days:
        if f.day > end:
            break
        occ[f.day] = getattr(f, "raw_occupancy", f.occupancy)
    return occ


def owner_outflow(projection: Projection, day: int) -> Dict[str, int]:
    """The owner's (legacy) sell intent on `day` = the policy_sales of the
    flow modeling that day (a day's sells are predicted in the flow whose
    h0 landing is the next day). This is the single outflow of the
    Canonical Projected State - counted exactly once per day."""
    out: Dict[str, int] = {}
    for f in projection.days:
        if f.day - 1 == day:
            for k, v in f.policy_sales.items():
                out[k] = out.get(k, 0) + v
    return out


def execution_cap(qty: int, item: str, shed: Dict[str, int],
                  owner_orders: Dict[str, int]) -> int:
    """Reconciliation cap (pure function): coordination never executes a
    unit the owner already sold in this step. Returns
    min(qty, shed[item] - owner_orders[item]) - the pool units still left
    for the layer. Enforces the invariants:
        coord_executed <= pool = shed - owner_orders_actual
        coord_executed + owner_executed <= shed
    (both hold by construction of the cap)."""
    return min(qty, max(0, shed.get(item, 0) - owner_orders.get(item, 0)))


def allocate(state: EconomicState, valuation: Valuation,
             projection: Projection) -> Allocation:
    """Rank the pool by marginal value against the shed's shadow price and
    emit HOLD/EXIT directives (advisory; execution is main.py's hook)."""
    today = state.day.value
    out = Allocation(built_day=today)
    units = [u for iv in valuation.items.values() for u in iv.units]
    if not units:
        out.notes.append("empty pool: nothing to allocate")
        return out

    occ = _cps_occupancy(state, projection, today)
    exited = set()          # unit indices (the loop's vacating decisions)
    executed_qty = 0        # units this run has decided to exit

    for _it in range(MAX_CLEARING_ITERATIONS):
        binding = max(occ, key=lambda d: (occ[d], -d))
        peak = occ[binding]
        out.binding_day = binding
        out.peak_occupancy = peak
        if peak <= SHED_CAPACITY:
            if _it == 0:
                out.binding_day = None
                out.peak_occupancy = 0
                out.notes.append("no shed scarcity in the horizon "
                                 "(shadow price 0 -> HOLD all)")
            else:
                out.notes.append("cleared: occupancy within capacity "
                                 "after %d exit pass(es)" % _it)
            break

        # EXIT CANDIDATES (g-ranking): the in-shed pool units whose
        # terminal day still covers the binding day (an in-shed unit
        # liquidates at max(LIQUIDATE_DAY, today); a binding day beyond it
        # is not clearable now). Future arrivals are never candidates.
        present = [(i, u) for i, u in enumerate(units)
                   if u.available_day == today and i not in exited
                   and u.terminal_day >= binding]
        if not present:
            late = [(i, u) for i, u in enumerate(units)
                    if today < u.available_day <= binding
                    and i not in exited]
            if late:
                out.notes.append(
                    "overflow at d%d not clearable now: no in-shed unit "
                    "occupies the binding day (in-shed units liquidate at "
                    "the terminal day); the %d arrival(s) present at the "
                    "binding day remain at risk (entry-control candidates "
                    "- Stage 4)" % (binding, len(late)))
            else:
                out.notes.append(
                    "overflow at d%d not clearable: no unit in the ledger "
                    "occupies the binding day" % binding)
            break
        # rank the candidates by the FORGONE GAIN g = V - S ascending (the
        # cost of freeing the marginal slot); ties broken by value then
        # unit index (deterministic).
        ranked = sorted(present, key=lambda iu: (iu[1].g, iu[1].value, iu[0]))
        overflow = peak - SHED_CAPACITY

        # the `overflow` lowest-g candidates are the ones the shed cannot
        # keep - the vacating set. When the overflow exceeds every in-shed
        # unit, the residual at-risk units are the arrivals present at the
        # binding day (entry-control candidates - Stage 4): they cannot be
        # sold now and must never push higher-g in-shed units out.
        vacate = ranked[:overflow]
        residual = overflow - len(vacate)
        if residual > 0:
            arrivals = [(i, u) for i, u in enumerate(units)
                        if today < u.available_day <= binding
                        and i not in exited]
            at_risk = sorted(arrivals, key=lambda iu: (iu[1].value, iu[0]))
            out.notes.append(
                "overflow at d%d: all %d in-shed unit(s) exited; the %d "
                "lowest-value arrival(s) present at the binding day remain "
                "at risk (entry-control candidates - Stage 4)"
                % (binding, len(vacate), len(at_risk[:residual])))

        # shadow price = g of the BEST FEASIBLE ALTERNATIVE that gains the
        # freed slot = the highest-g exited unit (the LP dual of the
        # capacity: capacity +1 admits the best displaced unit). Every
        # vacated unit has g <= shadow and every kept candidate has
        # g >= shadow - the rank rule and the shadow agree
        # (net = g - shadow).
        shadow = vacate[-1][1].g if vacate else 0.0
        out.shadow_price = shadow

        if not vacate:
            out.notes.append(
                "overflow at d%d not clearable now: no in-shed exit frees "
                "the slot" % binding)
            break

        for i, u in vacate:
            exited.add(i)
            executed_qty += 1
            out.exit_trace.append(
                "%s#%d g=%.2f (V=%.2f S=%.2f) <= shadow %.2f at d%d (occ %d)"
                % (u.item, u.k, u.g, u.value, u.sell_price, shadow,
                   binding, peak))
            for d in occ:
                if u.available_day <= d <= u.terminal_day:
                    occ[d] -= 1
        if executed_qty == 0:
            out.notes.append("no progress in clearing: stopping")
            break

    if executed_qty:
        # aggregate the vacated units into per-item directives
        per_item: Dict[str, List[float]] = {}
        for i, u in enumerate(units):
            if i in exited:
                per_item.setdefault(u.item, []).append(u.g)
        for item, gs in sorted(per_item.items()):
            out.directives.append(Directive(
                item=item, qty=len(gs),
                shadow_price=out.shadow_price,
                binding_day=out.binding_day,
                peak_occupancy=out.peak_occupancy,
                reason=("%d unit(s) forgone gain g<=%.2f at or below the "
                        "shed shadow price %.2f at d%s (occupancy %d); "
                        "sell at the next h0 to free the marginal slot"
                        % (len(gs), max(gs), out.shadow_price,
                           out.binding_day, out.peak_occupancy))))

    # D. Reconciliation read: the Conflict Ledger records BOTH tension
    # directions with evidence (PROVE-phase data - no execution effect, no
    # override of the Stage-3 owner). Same-direction exits (owner sells AND
    # coordination exits the same item) are NOT a conflict: the reconciled
    # decision is one final quantity (owner + coordination, disjoint).
    owner_today = owner_outflow(projection, today)
    coord_today = {d.item: d.qty for d in out.directives}
    for item in sorted(set(owner_today) | set(coord_today)):
        oq = owner_today.get(item, 0)
        cq = coord_today.get(item, 0)
        if cq > 0 and oq == 0:
            iv = valuation.items.get(item)
            units = iv.units if iv is not None else []
            gmax = max((u.g for u in units if u.g is not None), default=0.0)
            out.conflicts.append(Conflict(
                item=item, kind="coord_exit_owner_hold", owner_qty=oq,
                coord_qty=cq,
                evidence=("coordination exits %d (forgone gain g <= shadow "
                          "%.2f at d%s) while the legacy holds the item "
                          "today - the ownership rule (legacy authority) "
                          "keeps the legacy's units in place; evidence for "
                          "the PROVE stage"
                          % (cq, out.shadow_price, out.binding_day))))
        elif oq > 0 and cq == 0:
            iv = valuation.items.get(item)
            units = iv.units if iv is not None else []
            gmin = min((u.g for u in units if u.g is not None), default=0.0)
            out.conflicts.append(Conflict(
                item=item, kind="owner_sell_coord_keep", owner_qty=oq,
                coord_qty=cq,
                evidence=("legacy sells %d while coordination keeps the "
                          "item (min forgone gain g %.2f vs shadow %.2f at "
                          "d%s) - recorded as evidence, no override in "
                          "Stage 3"
                          % (oq, gmin, out.shadow_price, out.binding_day))))
    return out
