"""
research/run_activation_probes.py - focused acceptance probes for the
BUY-SIDE ACTIVATION REVIEW.

READ-ONLY RESEARCH HARNESS ONLY. Uses the production evaluator
(src/coord/evaluation.py) EXACTLY as implemented (no patching) on synthetic
states built with the validated harness builders. The verdicts are the
model's own - nothing here decides anything.

Probes:
  P1 sheep acceptance sweep: money x backlog at d16 (probe-A base)
     -> verdict flips with state (placement + capital)
  P2 sheep horizon sweep: day 10..22 (probe-A base, backlog 0)
     -> remaining-horizon term matters
  P3 wheat internal-supply: herd 10, shed wheat 12 (buy 2) vs shed 30
     (gate closed) - no suppression by internal production
  P4 fertilizer positive-control attempt: early unfertilized rows,
     cheap fert - the model must NOT categorically refuse
  P5 AMBIGUOUS conditions: short-history state, money sweep
     -> band measured, not a fixed margin
"""

import os
import sys
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import run_shadow_validation as rsw
import src.coord.evaluation as ev

rsw.evaluate_action = ev.evaluate_action
rsw.ActionCandidate = ev.ActionCandidate


def evaluate(state, reg, cand):
    projection = rsw.build_projection(state, reg)
    return ev.evaluate_action(state, reg, projection, cand)


def fmt(v):
    return '%s net=%.1f band=%.1f | direct %.0f cap %.1f labor %.1f capcost %.1f down %.1f' % (
        v.recommend, v.net_value, v.risk_band, v.direct_cost, v.capital_cost,
        v.labor_cost, v.capacity_cost, v.downstream_effects)


print('=== P1: sheep acceptance sweep (d16, probe-A base) ===')
print('  money x backlog (SHEEP unplaced):')
for money in (1500, 2000, 2500, 3000):
    row = []
    for backlog in (0, 1, 2, 3):
        reg = rsw.mk_registry(16, sheep_backlog=backlog, sheep_buys=1,
                              execution=0.85)
        shed = {'WHEAT': 40, 'WOOL': 0, 'MILK': 0, 'EGG': 0,
                'FERTILIZER': 8, 'STRAWBERRY': 0, 'MELON': 0,
                'SHEEP': backlog, 'COW': 0}
        state = rsw.mk_state(16, money=money, shed=shed,
                             seeds={'WHEAT': 20, 'STRAWBERRY': 45},
                             placed_herd={'SHEEP': 4, 'COW': 4},
                             crop_tiles=rsw.standard_field(16),
                             animal_tiles=rsw.standard_herd(16),
                             registry=reg)
        v = evaluate(state, reg, rsw.ActionCandidate('BUY_ANIMAL', 'SHEEP', 1))
        row.append('%s(%.0f)' % (v.recommend, v.net_value))
    print('  money=%5d: %s' % (money, ' | '.join(row)))
print('  -> backlog rows: 0, 1, 2, 3')

print('\n=== P2: sheep horizon sweep (money 3000, backlog 0) ===')
for day in (10, 14, 16, 20, 22):
    reg = rsw.mk_registry(day, sheep_backlog=0, sheep_buys=1, execution=0.85)
    shed = {'WHEAT': 40, 'WOOL': 0, 'MILK': 0, 'EGG': 0, 'FERTILIZER': 8,
            'STRAWBERRY': 0, 'MELON': 0, 'SHEEP': 0, 'COW': 0}
    state = rsw.mk_state(day, money=3000, shed=shed,
                         seeds={'WHEAT': 20, 'STRAWBERRY': 45},
                         placed_herd={'SHEEP': 4, 'COW': 4},
                         crop_tiles=rsw.standard_field(day),
                         animal_tiles=rsw.standard_herd(day),
                         registry=reg)
    v = evaluate(state, reg, rsw.ActionCandidate('BUY_ANIMAL', 'SHEEP', 1))
    print('  day %2d: %s' % (day, fmt(v)))

print('\n=== P3: wheat - no suppression by internal supply ===')
print('  (herd 10 = 5 sheep + 5 cows; legacy feed gate: need = herd + 4)')
for shed_wheat, label in ((12, 'internal supply 12 < need 14 -> gate BUYs 2'),
                          (30, 'internal supply 30 >= need 14 -> gate CLOSED')):
    reg = rsw.mk_registry(12, execution=0.9, wheat_buys=3, sheep_backlog=0)
    shed = {'WHEAT': shed_wheat, 'WOOL': 0, 'MILK': 0, 'EGG': 0,
            'FERTILIZER': 8, 'STRAWBERRY': 0, 'MELON': 0, 'SHEEP': 0, 'COW': 0}
    state = rsw.mk_state(12, money=4000, shed=shed,
                         seeds={'WHEAT': 10, 'STRAWBERRY': 45},
                         placed_herd={'SHEEP': 5, 'COW': 5},
                         crop_tiles=rsw.standard_field(12),
                         animal_tiles=rsw.standard_herd(12),
                         registry=reg)
    q = 2 if shed_wheat == 12 else 6
    v = evaluate(state, reg, rsw.ActionCandidate('BUY_FEED', 'WHEAT', q))
    print('  %s -> %s' % (label, fmt(v)))
print('  (the candidate is selected only when the gate is open: selection is')
print('   self-prediction, the verdict is the economic model)')

print('\n=== P4: fertilizer - positive control attempt ===')
print('  (early unfertilized rows, cheap fert, full history)')
for day, planted in ((8, 3), (6, 1), (10, 5)):
    reg = rsw.mk_registry(day, execution=0.9, fert_buys=2)
    shed = {'WHEAT': 30, 'WOOL': 0, 'MILK': 0, 'EGG': 0, 'FERTILIZER': 0,
            'STRAWBERRY': 0, 'MELON': 0, 'SHEEP': 1, 'COW': 2}
    crops = []
    for row in range(10):
        for col in range(10):
            if len(crops) < 30:
                crops.append(rsw.mk_crop(col, row, 'STRAWBERRY', planted))
    state = rsw.mk_state(day, money=4000, shed=shed,
                         seeds={'WHEAT': 10, 'STRAWBERRY': 45},
                         placed_herd={'SHEEP': 4, 'COW': 4},
                         crop_tiles=crops,
                         animal_tiles=rsw.standard_herd(day),
                         prices=dict(rsw.DEFAULT_PRICES, FERTILIZER=60),
                         registry=reg)
    v = evaluate(state, reg, rsw.ActionCandidate('BUY_FERT', 'FERTILIZER', 8))
    print('  day %2d planted %d (first harvest day %d): %s' % (
        day, planted, planted + 4, fmt(v)))
print('  (no categorical rule: the verdict is the coverage x price economics)')

print('\n=== P5: AMBIGUOUS conditions (short history -> wide measured band) ===')
reg = rsw.CoordRegistry()
for item, base in rsw.DEFAULT_PRICES.items():
    reg.price_history[item] = [(11, base), (12, base)]
reg._last_price_day = 12
for d in range(13):
    reg.h0_money[d] = 2500 + 250 * d
base_shed = {'WHEAT': 30, 'WOOL': 5, 'MILK': 5, 'EGG': 2, 'STRAWBERRY': 5,
             'MELON': 2, 'FERTILIZER': 10, 'SHEEP': 1, 'COW': 2}
for d in range(13):
    reg.h0_shed[d] = dict(base_shed)
for d in range(10, 12):
    reg.buy_orders_by_day[d] = {'SHEEP': 1}
for crop in rsw.ENV_CROPS.keys():
    for d in range(11, 13):
        reg.scheduled_arrivals.setdefault(crop, {})[d] = 3
        reg.arrivals_by_day.setdefault(crop, {})[d] = 2
reg.planted_by_day = {d: {'WHEAT': 2, 'STRAWBERRY': 1} for d in (11, 12)}
for money in (3200, 1500, 1000):
    shed = {'WHEAT': 30, 'WOOL': 0, 'MILK': 0, 'EGG': 0, 'FERTILIZER': 8,
            'STRAWBERRY': 0, 'MELON': 0, 'SHEEP': 1, 'COW': 2}
    state = rsw.mk_state(12, money=money, shed=shed,
                         seeds={'WHEAT': 10, 'STRAWBERRY': 45},
                         placed_herd={'SHEEP': 4, 'COW': 4},
                         crop_tiles=rsw.standard_field(12),
                         animal_tiles=rsw.standard_herd(12),
                         registry=reg)
    v = evaluate(state, reg, rsw.ActionCandidate('BUY_ANIMAL', 'SHEEP', 1))
    print('  money %4d: %s' % (money, fmt(v)))

print('\nACTIVATION PROBES COMPLETE (no assertions - descriptive evidence)')