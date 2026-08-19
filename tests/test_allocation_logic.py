"""
test_allocation_logic.py - PHASE 6 Stage 3 (Allocation): logical validation
on KNOWN cases, driven by synthetic measured history.

The allocator's job: rank the pool by marginal value against the shed's
shadow price and emit HOLD/SELL directives. The tests assert the LOGICAL
properties the mechanism must satisfy - no specific numbers, no
KAWASHIGI-like behavior, and no tuning:

1. rising + low pressure   -> HOLD (shadow 0, no directives)
   2. falling + high pressure -> SELL (qty == overflow, at the binding day)
   3. crowded by higher value -> the LOWEST-g units exit (g-ranked, not
                                 name-ranked, not V-ranked)
   4. pressure drops          -> the same item stops exiting
   5. price regime flip       -> the exiting item flips with it
   6. arrival timing          -> the binding day follows the congestion
   7. high-value arrival      -> previously-held units exit; the at-risk
                                 ARRIVALS are only traced (Stage 4 entry
                                 control - they never push in-shed units
                                 out); the shadow = the marginal forgone
                                 gain (falling units forgo nothing -> 0)
   8. the shadow              -> = g of the BEST FEASIBLE ALTERNATIVE that
                                 gains the freed slot (the highest-g exited
                                 in-shed unit), not the lowest keeper
   9. reconciliation          -> O' is DELETED: the allocator reads the
                                 NETTED occupancy (policy_sales = the
                                 owner's outflow, counted exactly once);
                                 the execution cap keeps coordination and
                                 owner on DISJOINT unit sets
                                 (coord <= pool, coord + owner <= shed);
                                 the Conflict Ledger records BOTH tension
                                 directions as PROVE evidence - no override
   10. no per-item policy     -> no item names, no SHED_DUMP_AT anywhere in
                                 the allocator
   11. mixed-shed counterexample (E1): the env has ONE shed holding every
        item (capacity 100), so the V-level ranking is NOT valid - the
        exit cost is the FORGONE GAIN g = V - S; the HIGHEST-V units can
        be the cheapest to exit (their price already sits at the terminal:
        S ~ V, g ~ 0) and must exit FIRST

Usage:
    python tests/test_allocation_logic.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.coord.allocation import allocate, execution_cap
from src.coord.valuation import value_flows
from tests.test_valuation_logic import mk_state, mk_registry, mk_projection

FAILURES = []


def check(name, cond, detail=""):
    if not cond:
        FAILURES.append(f"{name}: {detail}")


# Benign horizon for the VALUATION (no congestion -> no discard risk, so
# the values are clean); the ALLOCATION gets its own traffic projection.
BENIGN = {11: 40, 12: 40}

WHEAT_RISING = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)]}
WHEAT_FALLING = {"WHEAT": [(7, 30), (8, 29), (9, 28), (10, 26)]}


# ============================================================
# 1. Rising + low pressure -> HOLD (no scarcity, shadow 0)
# ============================================================
def test_rising_low_pressure_hold():
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "rising"})
    val = value_flows(state, mk_registry(WHEAT_RISING), mk_projection(BENIGN))
    out = allocate(state, val, mk_projection({11: 50, 12: 50}))
    check("hold: no scarcity -> no directives",
          len(out.directives) == 0,
          str([(d.item, d.qty) for d in out.directives]))
    check("hold: no binding day", out.binding_day is None,
          str(out.binding_day))
    check("hold: shadow price 0", out.shadow_price == 0.0,
          str(out.shadow_price))
    check("hold: the note says so",
          any("no shed scarcity" in n for n in out.notes), str(out.notes))


# ============================================================
# 2. Falling + high pressure -> SELL (qty == overflow)
# ============================================================
def test_falling_high_pressure_sell():
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "falling"})
    val = value_flows(state, mk_registry(WHEAT_FALLING), mk_projection(BENIGN))
    out = allocate(state, val, mk_projection({11: 98, 12: 105}))
    check("sell: one directive", len(out.directives) == 1,
          str([(d.item, d.qty) for d in out.directives]))
    check("sell: qty == overflow (5)",
          out.directives[0].item == "WHEAT" and out.directives[0].qty == 5,
          str([(d.item, d.qty) for d in out.directives]))
    check("sell: binding day is the congested day", out.binding_day == 12,
          str(out.binding_day))
    check("sell: shadow 0 in g-space - the falling wheat forgoes nothing "
          "by exiting (S = V; the marginal slot has no opportunity cost)",
          out.shadow_price == 0.0, str(out.shadow_price))
    check("sell: every traced unit exited", len(out.exit_trace) == 5,
          str(len(out.exit_trace)))


# ============================================================
# 3. Crowded by higher value: the LOW-VALUE units exit
# ============================================================
def test_low_value_exits_when_crowded():
    hist = dict(WHEAT_FALLING)
    hist["STRAWBERRY"] = [(7, 118), (8, 118), (9, 119), (10, 120)]
    state = mk_state(shed={"WHEAT": 10, "STRAWBERRY": 10},
                     prices={"WHEAT": 26, "STRAWBERRY": 120},
                     inv={"WHEAT": 10000, "STRAWBERRY": 10000},
                     direction={"WHEAT": "falling",
                                "STRAWBERRY": "rising"})
    val = value_flows(state, mk_registry(hist), mk_projection(BENIGN))
    wheat_v = [u.value for u in val.items["WHEAT"].units]
    berry_v = [u.value for u in val.items["STRAWBERRY"].units]
    check("crowded: values separated (WHEAT low, STRAWBERRY high)",
          max(wheat_v) < min(berry_v),
          f"wheat max {max(wheat_v):.1f} vs berry min {min(berry_v):.1f}")
    out = allocate(state, val, mk_projection({11: 110}))
    check("crowded: exactly one directive", len(out.directives) == 1,
          str([(d.item, d.qty) for d in out.directives]))
    check("crowded: the LOW-VALUE item exits (V-ranked, not name-ranked)",
          out.directives[0].item == "WHEAT" and out.directives[0].qty == 10,
          str([(d.item, d.qty) for d in out.directives]))
    check("crowded: the high-value item stays",
          all("STRAWBERRY" not in t for t in out.exit_trace),
          str(out.exit_trace))


# ============================================================
# 4. Pressure drops -> the same item stops exiting
# ============================================================
def test_pressure_drop_stops_exits():
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "falling"})
    val = value_flows(state, mk_registry(WHEAT_FALLING), mk_projection(BENIGN))
    tight = allocate(state, val, mk_projection({11: 108}))
    loose = allocate(state, val, mk_projection({11: 95}))
    check("pressure: tight shed -> exits",
          [d.item for d in tight.directives] == ["WHEAT"],
          str([(d.item, d.qty) for d in tight.directives]))
    check("pressure: loose shed -> nothing exits",
          len(loose.directives) == 0, str(loose.directives))
    check("pressure: tight overflow is 8",
          sum(d.qty for d in tight.directives) == 8,
          str([(d.item, d.qty) for d in tight.directives]))


# ============================================================
# 5. Price regime flip -> the exiting item flips with it
# ============================================================
def test_price_regime_flip_changes_exit():
    shed = {"WHEAT": 5, "CARROT": 5}
    proj = mk_projection({11: 103})
    # A: wheat falling, carrot rising -> WHEAT is the low value
    hist_a = {"WHEAT": [(7, 30), (8, 29), (9, 28), (10, 26)],
              "CARROT": [(7, 34), (8, 34), (9, 35), (10, 36)]}
    state_a = mk_state(shed=shed, prices={"WHEAT": 26, "CARROT": 36},
                       inv={"WHEAT": 10000, "CARROT": 10000},
                       direction={"WHEAT": "falling", "CARROT": "rising"})
    val_a = value_flows(state_a, mk_registry(hist_a), mk_projection(BENIGN))
    out_a = allocate(state_a, val_a, proj)
    # B: wheat rising, carrot falling -> CARROT is now the low value
    hist_b = {"WHEAT": [(7, 20), (8, 21), (9, 24), (10, 27)],
              "CARROT": [(7, 30), (8, 29), (9, 28), (10, 26)]}
    state_b = mk_state(shed=shed, prices={"WHEAT": 27, "CARROT": 26},
                       inv={"WHEAT": 10000, "CARROT": 10000},
                       direction={"WHEAT": "rising", "CARROT": "falling"})
    val_b = value_flows(state_b, mk_registry(hist_b), mk_projection(BENIGN))
    out_b = allocate(state_b, val_b, proj)
    vw_a = min(u.value for u in val_a.items["WHEAT"].units)
    vc_a = min(u.value for u in val_a.items["CARROT"].units)
    check("flip A: WHEAT below CARROT (V-ranked)",
          vw_a < vc_a, f"wheat {vw_a:.2f} vs carrot {vc_a:.2f}")
    check("flip A: the LOW-VALUE item exits",
          [d.item for d in out_a.directives] == ["WHEAT"],
          str([(d.item, d.qty) for d in out_a.directives]))
    vw_b = min(u.value for u in val_b.items["WHEAT"].units)
    vc_b = min(u.value for u in val_b.items["CARROT"].units)
    check("flip B: CARROT below WHEAT (V-ranked)",
          vc_b < vw_b, f"carrot {vc_b:.2f} vs wheat {vw_b:.2f}")
    check("flip B: the LOW-VALUE item exits",
          [d.item for d in out_b.directives] == ["CARROT"],
          str([(d.item, d.qty) for d in out_b.directives]))
    check("flip: same pressure, same overflow",
          out_a.directives[0].qty == out_b.directives[0].qty == 3,
          f"{out_a.directives[0].qty} vs {out_b.directives[0].qty}")


# ============================================================
# 6. Arrival timing -> the binding day follows the congestion
# ============================================================
def test_arrival_timing_changes_binding_day():
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "falling"})
    val = value_flows(state, mk_registry(WHEAT_FALLING), mk_projection(BENIGN))
    early = allocate(state, val, mk_projection({11: 105, 12: 100}))
    late = allocate(state, val,
                    mk_projection({11: 55, 12: 60, 13: 55, 14: 105}))
    check("timing: early congestion -> binding day 11",
          early.binding_day == 11, str(early.binding_day))
    check("timing: late congestion -> binding day 14",
          late.binding_day == 14, str(late.binding_day))
    check("timing: both free the same overflow (5)",
          early.directives[0].qty == 5 and late.directives[0].qty == 5,
          f"{early.directives[0].qty} vs {late.directives[0].qty}")


# ============================================================
# 7. High-value arrival: previously-held units exit; the at-risk
#    arrivals are only TRACED (Stage 4 entry control); the shadow is the
#    marginal forgone gain in g-space
# ============================================================
def test_high_value_arrival_raises_shadow():
    hist = dict(WHEAT_FALLING)
    hist["STRAWBERRY"] = [(7, 118), (8, 118), (9, 119), (10, 120)]
    kw = dict(prices={"WHEAT": 26, "STRAWBERRY": 120},
              inv={"WHEAT": 10000, "STRAWBERRY": 10000},
              direction={"WHEAT": "falling", "STRAWBERRY": "rising"})
    # A: 10 wheat in the shed, modest congestion (overflow 3)
    state_a = mk_state(shed={"WHEAT": 10}, **kw)
    val_a = value_flows(state_a, mk_registry(hist), mk_projection(BENIGN))
    out_a = allocate(state_a, val_a, mk_projection({11: 103}))
    # B: a high-value strawberry arrival lands at day 11 (overflow 13)
    state_b = mk_state(shed={"WHEAT": 10}, **kw)
    val_b = value_flows(state_b, mk_registry(hist),
                        mk_projection(BENIGN, deposits={11: {"STRAWBERRY": 10}}))
    out_b = allocate(state_b, val_b, mk_projection({11: 113}))
    check("arrival: without it, only the lowest-g 3 exit",
          out_a.directives[0].qty == 3, str(out_a.directives[0].qty))
    check("arrival: with it, ALL in-shed units exit (the arrival is never "
          "an exit candidate)",
          out_b.directives[0].item == "WHEAT" and out_b.directives[0].qty == 10,
          str([(d.item, d.qty) for d in out_b.directives]))
    check("arrival: shadow = the marginal forgone gain in g-space (the "
          "falling wheat forgoes nothing: 0 in both scenarios)",
          out_a.shadow_price == 0.0 and out_b.shadow_price == 0.0,
          f"{out_a.shadow_price:.1f} vs {out_b.shadow_price:.1f}")
    check("arrival: the at-risk arrivals are only TRACED (entry control)",
          any("entry-control" in n for n in out_b.notes), str(out_b.notes))
    check("arrival: the high-value arrival itself is never sold",
          all("STRAWBERRY" not in t for t in out_b.exit_trace),
          str(out_b.exit_trace))


# ============================================================
# 8. The shadow = g of the BEST FEASIBLE ALTERNATIVE that gains the freed
#    slot: the highest-g EXITED in-shed unit (the LP dual of the capacity
#    in g-space) - the marginal forgone gain, NOT the marginal V
# ============================================================
def test_shadow_is_best_displaced_alternative():
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)],     # rising
            "CARROT": [(7, 30), (8, 29), (9, 28), (10, 26)]}    # falling
    state = mk_state(shed={"WHEAT": 10, "CARROT": 5},
                     prices={"WHEAT": 26, "CARROT": 26},
                     inv={"WHEAT": 10000, "CARROT": 10000},
                     direction={"WHEAT": "rising", "CARROT": "falling"})
    val = value_flows(state, mk_registry(hist), mk_projection(BENIGN))
    out = allocate(state, val, mk_projection({11: 113}))
    # overflow 13 of 15 in-shed units: the 5 carrots (g=0) + 8 wheat
    # (g>0, the lowest-g wheat = the highest marginal index) exit.
    exited_ids = {(t.split("#")[0], int(t.split("#")[1].split()[0]))
                  for t in out.exit_trace}
    exited_gs = [u.g for iv in val.items.values() for u in iv.units
                 if (u.item, u.k) in exited_ids]
    kept_gs = [u.g for iv in val.items.values() for u in iv.units
               if (u.item, u.k) not in exited_ids and u.g is not None]
    check("shadow: = the g of the highest-g exited unit",
          abs(out.shadow_price - max(exited_gs)) < 1e-6,
          f"{out.shadow_price:.2f} vs {max(exited_gs):.2f}")
    check("shadow: every exited unit has g <= shadow",
          all(g <= out.shadow_price + 1e-6 for g in exited_gs),
          str(exited_gs))
    check("shadow: every kept candidate has g >= shadow",
          all(g >= out.shadow_price - 1e-6 for g in kept_gs),
          str(kept_gs))
    check("shadow: positive (the displaced units forgo a rising trend)",
          out.shadow_price > 0, str(out.shadow_price))
    check("shadow: the carrots exit first (g=0: falling forgoes nothing)",
          [d.item for d in out.directives] == ["CARROT", "WHEAT"],
          str([(d.item, d.qty) for d in out.directives]))
    check("shadow: the qty split frees exactly the overflow (5 + 8 = 13)",
          sum(d.qty for d in out.directives) == 13,
          str([(d.item, d.qty) for d in out.directives]))


# ============================================================
# 9. Reconciliation: O' is deleted - the allocator reads the NETTED
#    occupancy (the owner's outflow counted exactly once); the execution
#    cap keeps coordination and owner on DISJOINT unit sets; the Conflict
#    Ledger records both tension directions (PROVE data, no override)
# ============================================================
def test_reconciliation_net_occupancy_drives_directives():
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "falling"})
    val = value_flows(state, mk_registry(WHEAT_FALLING), mk_projection(BENIGN))
    # The owner's predicted 5-wheat sale keeps the net occupancy at
    # 100/100 - the allocator reads it as-is (never undone): no overflow,
    # HOLD in both cases (identical net curves -> identical decisions).
    p1 = mk_projection({11: 100, 12: 100}, sales={11: {"WHEAT": 5}})
    p2 = mk_projection({11: 100, 12: 100})
    o1 = allocate(state, val, p1)
    o2 = allocate(state, val, p2)
    check("net CPS: the owner's sale is NOT undone (no overflow -> HOLD)",
          len(o1.directives) == 0 and len(o2.directives) == 0,
          f"{[(d.item, d.qty) for d in o1.directives]} vs "
          f"{[(d.item, d.qty) for d in o2.directives]}")
    # The SAME physical future WITHOUT the owner's sale IS scarce (net
    # occupancy 105 at day 12): the coordination decides on the net curve.
    p3 = mk_projection({11: 100, 12: 105})
    o3 = allocate(state, val, p3)
    check("net CPS: the netted curve drives the directive",
          [(d.item, d.qty) for d in o3.directives] == [("WHEAT", 5)],
          str([(d.item, d.qty) for d in o3.directives]))


def test_execution_cap_reconciliation():
    """Coordination executes only the units the owner did NOT already sell
    in the step - disjoint unit sets (no double action). Invariants:
    coord_executed <= pool = shed - owner_orders_actual and
    coord_executed + owner_executed <= shed."""
    shed = {"WHEAT": 25}
    check("cap: no owner orders -> min(qty, shed)",
          execution_cap(10, "WHEAT", shed, {}) == 10,
          str(execution_cap(10, "WHEAT", shed, {})))
    check("cap: owner sold a few -> the remainder is still available",
          execution_cap(10, "WHEAT", shed, {"WHEAT": 8}) == 10,
          str(execution_cap(10, "WHEAT", shed, {"WHEAT": 8})))
    check("cap: owner sold most -> capped to the pool left",
          execution_cap(10, "WHEAT", shed, {"WHEAT": 20}) == 5,
          str(execution_cap(10, "WHEAT", shed, {"WHEAT": 20})))
    check("cap: owner sold everything -> nothing executes",
          execution_cap(10, "WHEAT", shed, {"WHEAT": 25}) == 0,
          str(execution_cap(10, "WHEAT", shed, {"WHEAT": 25})))
    check("cap: never negative",
          execution_cap(3, "WHEAT", {"WHEAT": 2}, {"WHEAT": 5}) == 0,
          "negative")
    for owner in (0, 8, 20, 25):
        coord = execution_cap(10, "WHEAT", shed, {"WHEAT": owner})
        check(f"cap invariant: coord+owner <= shed (owner {owner})",
              coord + owner <= shed["WHEAT"],
              f"{coord}+{owner} > {shed['WHEAT']}")
        check(f"cap invariant: coord <= pool (owner {owner})",
              coord <= shed["WHEAT"] - owner,
              f"{coord} > {shed['WHEAT']}-{owner}")


def test_conflict_ledger_records_both_directions():
    """The ledger records BOTH tension directions with evidence (PROVE
    data - no execution effect, no override of the Stage-3 owner)."""
    state = mk_state(shed={"WHEAT": 10}, prices={"WHEAT": 26},
                     inv={"WHEAT": 10000}, direction={"WHEAT": "falling"})
    val = value_flows(state, mk_registry(WHEAT_FALLING), mk_projection(BENIGN))
    # A: coordination exits wheat while the legacy holds it today.
    oa = allocate(state, val, mk_projection({11: 108}))
    kinds_a = [(c.item, c.kind, c.owner_qty, c.coord_qty)
               for c in oa.conflicts]
    check("ledger A: coord EXIT vs owner HOLD is recorded",
          ("WHEAT", "coord_exit_owner_hold", 0, 8) in kinds_a,
          str(kinds_a))
    check("ledger A: evidence present",
          any(c.item == "WHEAT" and c.evidence for c in oa.conflicts),
          str([c.evidence for c in oa.conflicts]))
    # B: the legacy sells wheat today while coordination keeps it (loose
    # shed - no directives).
    ob = allocate(state, val, mk_projection({11: 95}, sales={11: {"WHEAT": 3}}))
    kinds_b = [(c.item, c.kind, c.owner_qty, c.coord_qty)
               for c in ob.conflicts]
    check("ledger B: owner SELL vs coord KEEP is recorded",
          ("WHEAT", "owner_sell_coord_keep", 3, 0) in kinds_b,
          str(kinds_b))
    # C: BOTH want the same exit -> ONE decision, NO conflict entry (the
    # reconciled final = owner_sells + coord_exits over disjoint units).
    oc = allocate(state, val, mk_projection({11: 108}, sales={11: {"WHEAT": 3}}))
    check("ledger C: same-direction exits are not a conflict",
          all(c.item != "WHEAT" for c in oc.conflicts),
          str([(c.item, c.kind) for c in oc.conflicts]))
    check("ledger C: the directive still fires (disjoint units)",
          [(d.item, d.qty) for d in oc.directives] == [("WHEAT", 8)],
          str([(d.item, d.qty) for d in oc.directives]))


# ============================================================
# 10. No per-item policy anywhere in the allocator
# ============================================================
def test_allocator_has_no_item_policy():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "src", "coord", "allocation.py")) as fh:
        src = fh.read()
    for name in ("SHED_DUMP_AT", "WHEAT", "CARROT", "TOMATO",
                 "STRAWBERRY", "MELON", "MILK", "WOOL", "EGG",
                 "FERTILIZER", "COW", "SHEEP", "GOOSE"):
        check(f"no per-item policy: '{name}' absent from the allocator",
              name not in src, name)


# ============================================================
# 11. Mixed-shed counterexample (E1): ONE shed holds every item, so the
#     V-level ranking is NOT valid - the exit cost is the FORGONE GAIN
#     g = V - S. A unit whose price already sits at the terminal (S ~ V,
#     g ~ 0) is the CHEAPEST to exit even with the highest V - it must
#     exit FIRST (V-ranking would keep it and exit the wheat: wrong).
# ============================================================
def test_mixed_shed_exits_by_forgone_gain_not_value():
    hist = {"WHEAT": [(7, 24), (8, 24), (9, 25), (10, 26)],      # rising
            "STRAWBERRY": [(7, 120), (8, 120), (9, 120), (10, 120)]}  # flat
    state = mk_state(shed={"WHEAT": 10, "STRAWBERRY": 2},
                     prices={"WHEAT": 26, "STRAWBERRY": 120},
                     inv={"WHEAT": 10000, "STRAWBERRY": 10000},
                     direction={"WHEAT": "rising", "STRAWBERRY": "flat"})
    val = value_flows(state, mk_registry(hist), mk_projection(BENIGN))
    wheat_g = [u.g for u in val.items["WHEAT"].units]
    berry_g = [u.g for u in val.items["STRAWBERRY"].units]
    wheat_v = [u.value for u in val.items["WHEAT"].units]
    berry_v = [u.value for u in val.items["STRAWBERRY"].units]
    check("counterexample: the strawberry's VALUE is far above the wheat's",
          min(berry_v) > max(wheat_v),
          f"berry V {min(berry_v):.1f} vs wheat V {max(wheat_v):.1f}")
    check("counterexample: yet its FORGONE GAIN is below the wheat's "
          "(flat price: S ~ V, g = 0)",
          all(g == 0.0 for g in berry_g) and min(wheat_g) > 0.0,
          f"berry g {berry_g} vs wheat g {min(wheat_g):.2f}")
    out = allocate(state, val, mk_projection({11: 108}))
    check("counterexample: the HIGHEST-V units exit FIRST (g-ranked)",
          [(d.item, d.qty) for d in out.directives]
          == [("STRAWBERRY", 2), ("WHEAT", 6)],
          str([(d.item, d.qty) for d in out.directives]))
    check("counterexample: the strawberry leads the exit trace",
          out.exit_trace and out.exit_trace[0].startswith("STRAWBERRY"),
          str(out.exit_trace[:2]))
    check("counterexample: the shadow = the wheat's forgone gain (> 0)",
          out.shadow_price > 0, str(out.shadow_price))


if __name__ == "__main__":
    test_rising_low_pressure_hold()
    test_falling_high_pressure_sell()
    test_low_value_exits_when_crowded()
    test_pressure_drop_stops_exits()
    test_price_regime_flip_changes_exit()
    test_arrival_timing_changes_binding_day()
    test_high_value_arrival_raises_shadow()
    test_shadow_is_best_displaced_alternative()
    test_reconciliation_net_occupancy_drives_directives()
    test_execution_cap_reconciliation()
    test_conflict_ledger_records_both_directions()
    test_allocator_has_no_item_policy()
    test_mixed_shed_exits_by_forgone_gain_not_value()
    if FAILURES:
        print("ALLOCATION LOGIC FAILED:")
        for f in FAILURES:
            print("  -", f)
        sys.exit(1)
    print("ALLOCATION LOGIC OK - 13 logical cases hold (no item policy, no thresholds).")
