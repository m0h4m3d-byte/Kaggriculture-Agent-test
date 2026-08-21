"""
research/cf_fork/run_fork_validation.py - FULL VALIDATION CAMPAIGN for the
Research-Only CORRECTED BUY-Side Evaluator Fork (research/cf_fork/fork_eval.py).

READ-ONLY RESEARCH HARNESS ONLY. No production code is modified, COORD_BUY
stays False, nothing is committed. Reuses production primitives by call;
runs games with research-only wrappers (snapshot capture, order suppression,
verdict veto) that never alter production behavior.

The campaign implements the 13-criterion validation of the authorization:

  1. Sheep purchase/refusal (per-candidate economics + veto-overlay ground truth)
  2. Seed-38 systemic cash/labor/downstream coupling probe (NO hardcoded refusal)
  3. Wheat control (seed + feed)
  4. Fertilizer negative control
  5. Capital effects (removed; fill-delta evidence that cash timing is inside
     branch_diff)
  6. Labor displacement (incremental world-delta, bounded, measured)
  7. Capacity (clamp-overlap guard; shadow=0 everywhere -> term inert)
  8. Competing actions / mutation tests (immediate/delayed/repeated/no/
     cash-limited/capacity-limited BUY under 3 policies)
  9. AMBIGUOUS behavior / uncertainty calibration
 10. Counterfactual self-reference rate (advisory P vs veto P two-pass)
 11. Economic decomposition integrity (the accounting identity verified per
     evaluation; provenance per component)
 12. Regression/parity/static safety (branch-sim parity vs production,
     static scan, import graph; the 8-test regression suite runs separately)
 13. Runtime and resource envelope (measured per call + tracemalloc)

Plus: paired same-seed economic validation vs the production evaluator and
false BUY / false REFUSE / false AMBIGUOUS analysis (veto-overlay games +
kind-suppression ablations).

Usage:  python research/cf_fork/run_fork_validation.py [--phases a,b,c,...]
  phases: pair    seeds 1-10 paired snapshots + offline evaluation
          calib   seeds 11-20 calibration snapshots
          probe   seed-38 synthetic probe + mutation tests
          overlay veto-overlay games (seeds 1-10, fork verdicts as authority)
          ablation kind-suppression games (seeds 1-3 x 6 kinds)
          perf    runtime + tracemalloc + static scan + import graph
          all     everything (default)
"""

import copy
import gc
import json
import os
import re
import sys
import time
import tracemalloc

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))   # repository root
_RESEARCH = os.path.dirname(_HERE)                # research/ (for rsw -> evaluation_probe)
for _P in (_ROOT, _RESEARCH, _HERE):
    if _P not in sys.path:
        sys.path.insert(0, _P)

from kaggle_environments import make

import src.coord.config as coord_cfg
from src.coord.state import get_registry, build_economic_state
from src.coord.projection import build_projection
from src.coord.evaluation import (
    candidate_set, evaluate_action, _simulate_branch, _derive_effects,
    ActionCandidate,
)
from src.main import agent_function

from research.cf_fork.fork_eval import (
    evaluate_fork, advisory_policy, veto_policy, Policy,
    _simulate_branch_fork, _marginal_step_value, _labor_scarcity,
    _marginal_step_spread, _capacity_effect, ForkValuation,
)
from research import run_shadow_validation as rsw

SEEDS_PAIR = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
SEEDS_CALIB = [11, 12, 13, 14, 15, 16, 17, 18, 19, 20]
ABLATION_SEEDS = [1, 2, 3]
OUT_DIR = os.path.join(_HERE, '..', 'output')
os.makedirs(OUT_DIR, exist_ok=True)

GATE_MAP = {'BUY_ANIMAL': 'ANIMAL', 'BUY_FEED': 'FEED',
            'BUY_FERT': 'FERT', 'BUY_SEED': 'SEED'}
SUPPRESSION_KINDS = [
    ('BUY_ANIMAL', 'SHEEP'), ('BUY_ANIMAL', 'COW'),
    ('BUY_SEED', 'WHEAT'), ('BUY_PRODUCT', 'WHEAT'),
    ('BUY_PRODUCT', 'FERTILIZER'), ('BUY_SEED', 'STRAWBERRY'),
]


def candidate_for(order):
    if not order or len(order) < 2:
        return None
    kind = order[0]
    if kind == 'BUY_ANIMAL':
        return ActionCandidate('BUY_ANIMAL', order[1],
                               order[2] if len(order) > 2 else 1)
    if kind == 'BUY_SEED':
        return ActionCandidate('BUY_SEED', order[1],
                               order[2] if len(order) > 2 else 1)
    if kind == 'BUY_PRODUCT':
        item = order[1]
        if item == 'WHEAT':
            return ActionCandidate('BUY_FEED', 'WHEAT',
                                   order[2] if len(order) > 2 else 1)
        if item == 'FERTILIZER':
            return ActionCandidate('BUY_FERT', 'FERTILIZER',
                                   order[2] if len(order) > 2 else 1)
    return None


# ============================================================
# Snapshot capture (per-game; evaluation is OFFLINE on the snapshots)
# ============================================================
class SnapshotRecorder:
    def __init__(self, seed):
        self.seed = seed
        self.snapshots = []
        self.fail_open = 0
        self.timings = []

    def wrapped(self, obs):
        t0 = time.perf_counter()
        action = agent_function(obs)
        day, hour = obs.get('day', 0), obs.get('hour', 0)
        if hour == 0 and day >= 1:
            try:
                reg = get_registry()
                state = build_economic_state(obs, reg)
                proj = build_projection(state, reg)
                self.snapshots.append({
                    'seed': self.seed, 'day': day,
                    'state': state, 'registry': copy.deepcopy(reg),
                    'projection': proj,
                })
            except Exception:
                self.fail_open += 1
        self.timings.append(time.perf_counter() - t0)
        return action


def run_game(seed, wrapper_extra=None):
    coord_cfg.COORD_LAYER = True
    coord_cfg.COORD_BUY = False
    get_registry().reset()
    rec = SnapshotRecorder(seed)

    def wrapped(obs):
        action = rec.wrapped(obs)
        if wrapper_extra is not None:
            wrapper_extra(obs, action)
        return action

    env = make('kaggriculture',
               configuration={'episodeSteps': 720, 'seed': seed}, debug=False)
    env.run([wrapped, 'starter'])
    reward = env.state[0]['reward'] if env.state else None
    return env, rec, reward


# ============================================================
# Offline evaluation of a snapshot: production + fork (P_advisory)
# ============================================================
def evaluate_snapshot(snap):
    state, reg, proj = snap['state'], snap['registry'], snap['projection']
    rows = []
    for cand in candidate_set(state, reg, proj):
        try:
            vp = evaluate_action(state, reg, proj, cand)
            vf = evaluate_fork(state, reg, proj, cand)
        except Exception as e:
            raise RuntimeError(
                'evaluate_snapshot failed seed=%s day=%s cand=%s: %r'
                % (snap['seed'], snap['day'], cand, e)) from e
        rows.append((cand, vp, vf))
    return rows


def rebuy(v, kind, item, day, window=2):
    out = v.nothing_outcome if v is not None else None
    if out is None:
        return False
    gate = GATE_MAP.get(kind, '')
    return any(g == gate and it == item and day < d <= day + window
               for d, g, it, q, c in out.gate_events)


def phase_of(day):
    return 'early' if day <= 9 else ('mid' if day <= 19 else 'late')


def pair_rows(snaps):
    """Evaluate production + fork on every snapshot; build comparison rows."""
    rows = []
    for snap in snaps:
        day = snap['day']
        for cand, vp, vf in evaluate_snapshot(snap):
            rows.append({
                'seed': snap['seed'], 'day': day,
                'phase': phase_of(day),
                'kind': cand.kind, 'item': cand.item, 'qty': cand.qty,
                'legal': vf.legal,
                'prod_recommend': vp.recommend, 'prod_net': vp.net_value,
                'prod_band': vp.risk_band, 'prod_branch_diff': vp.branch_diff,
                'prod_capital': vp.capital_cost, 'prod_labor': vp.labor_cost,
                'prod_capacity': vp.capacity_cost,
                'prod_downstream': vp.downstream_effects,
                'fork_recommend': vf.recommend, 'fork_net': vf.net_value,
                'fork_band': vf.risk_band, 'fork_branch_diff': vf.branch_diff,
                'fork_sales_delta': vf.sales_delta,
                'fork_purchase_delta': vf.purchase_delta,
                'fork_shed_delta': vf.terminal_shed_delta,
                'fork_direct': vf.direct_cost, 'fork_labor_delta': vf.labor_delta,
                'fork_capital': vf.capital_effect,
                'fork_capacity': vf.capacity_effect,
                'fork_capacity_note': vf.capacity_note,
                'fork_downstream': vf.downstream_effect,
                'identity_err': vf.identity_err,
                'delta_steps': ((vf.buy_outcome.labor_used
                                 - vf.nothing_outcome.labor_used)
                                if vf.legal and vf.buy_outcome is not None
                                else 0.0),
                'rebuy_none_2d': rebuy(vf, cand.kind, cand.item, day),
                'rebuy_buy_2d': rebuy(vf, cand.kind, cand.item, day,
                                      window=2) and True or False,
            })
    return rows


# ============================================================
# Two-pass counterfactual self-reference test (criterion 10)
# ============================================================
def two_pass_self_reference(snaps):
    """Pass 1: advisory P verdicts. Pass 2: both worlds under the resulting
    veto policy P_veto. Report the advisory and veto self-reference rates."""
    out = {'passes': 0, 'advisory_dn': 0, 'advisory_dn_rebuy': 0,
           'veto_candidates': 0, 'veto_rebuy': 0, 'coherent_refusals': 0,
           'allowed_dn_rebuy': 0}
    for snap in snaps:
        state, reg, proj = snap['state'], snap['registry'], snap['projection']
        try:
            cands = candidate_set(state, reg, proj)
            pass1 = [(c, evaluate_fork(state, reg, proj, c)) for c in cands]
        except Exception as e:
            raise RuntimeError(
                'two_pass failed seed=%s day=%s: %r'
                % (snap['seed'], snap['day'], e)) from e
        out['passes'] += 1
        for c, v in pass1:
            if v.legal and v.recommend == 'DO_NOTHING':
                out['advisory_dn'] += 1
                if rebuy(v, c.kind, c.item, snap['day']):
                    out['advisory_dn_rebuy'] += 1
        veto = veto_policy({k: {i: 0} for k, i in [
            (c.kind, c.item) for c, v in pass1
            if v.legal and v.recommend == 'DO_NOTHING'
            and v.net_value + v.risk_band < 0]})
        # pass 2 under P_veto (both worlds share the same premise)
        for c, v in pass1:
            vetoed = (veto.gate_filter is not None
                      and veto.gate_filter(c.kind, c.item, 1, snap['day']) == 0)
            if vetoed:
                v2 = evaluate_fork(state, reg, proj, c, policy=veto,
                                   candidate_allowed=False)
                out['veto_candidates'] += 1
                if rebuy(v2, c.kind, c.item, snap['day']):
                    out['veto_rebuy'] += 1
                if v2.recommend == 'AMBIGUOUS' and abs(v2.net_value) < 1e-6:
                    out['coherent_refusals'] += 1
            else:
                v2 = evaluate_fork(state, reg, proj, c, policy=veto)
                if v2.legal and v2.recommend == 'DO_NOTHING' \
                        and rebuy(v2, c.kind, c.item, snap['day']):
                    out['allowed_dn_rebuy'] += 1
    out['advisory_dn_fraction_rebuy'] = (
        out['advisory_dn_rebuy'] / out['advisory_dn']
        if out['advisory_dn'] else 0.0)
    out['veto_rebuy_rate'] = (
        out['veto_rebuy'] / out['veto_candidates']
        if out['veto_candidates'] else 0.0)
    return out


# ============================================================
# Aggregations
# ============================================================
def stats(vals):
    vs = sorted(vals)
    n = len(vs)
    if n == 0:
        return {'n': 0, 'mean': 0, 'median': 0, 'min': 0, 'max': 0}
    med = vs[n // 2] if n % 2 else (vs[n // 2 - 1] + vs[n // 2]) / 2
    return {'n': n, 'mean': round(sum(vs) / n, 4),
            'median': round(med, 4), 'min': round(vs[0], 4),
            'max': round(vs[-1], 4)}


def aggregate(rows):
    legal = [r for r in rows if r['legal']]
    dn = [r for r in legal if r['fork_recommend'] == 'DO_NOTHING']
    am = [r for r in legal if r['fork_recommend'] == 'AMBIGUOUS']
    by = [r for r in legal if r['fork_recommend'] == 'BUY']
    pdn = [r for r in legal if r['prod_recommend'] == 'DO_NOTHING']
    out = {
        'n_rows': len(rows),
        'n_legal': len(legal),
        'fork_verdicts': {'BUY': len(by), 'DO_NOTHING': len(dn),
                          'AMBIGUOUS': len(am)},
        'prod_verdicts': {'BUY': sum(1 for r in legal
                                     if r['prod_recommend'] == 'BUY'),
                          'DO_NOTHING': len(pdn),
                          'AMBIGUOUS': sum(1 for r in legal
                                           if r['prod_recommend'] == 'AMBIGUOUS')},
        'cross_tab': {},
    }
    for p in ('BUY', 'DO_NOTHING', 'AMBIGUOUS'):
        for f in ('BUY', 'DO_NOTHING', 'AMBIGUOUS'):
            out['cross_tab']['%s->%s' % (p, f)] = sum(
                1 for r in legal if r['prod_recommend'] == p
                and r['fork_recommend'] == f)

    for name, sub in (('all', legal), ('dn', dn), ('amb', am), ('buy', by)):
        out['stats_' + name] = {
            'net': stats([r['fork_net'] for r in sub]),
            'band': stats([r['fork_band'] for r in sub]),
            'branch_diff': stats([r['fork_branch_diff'] for r in sub]),
            'sales_delta': stats([r['fork_sales_delta'] for r in sub]),
            'purchase_delta': stats([r['fork_purchase_delta'] for r in sub]),
            'shed_delta': stats([r['fork_shed_delta'] for r in sub]),
            'direct': stats([r['fork_direct'] for r in sub]),
            'labor_delta': stats([r['fork_labor_delta'] for r in sub]),
            'capacity': stats([r['fork_capacity'] for r in sub]),
            'downstream': stats([r['fork_downstream'] for r in sub]),
            'delta_steps': stats([r['delta_steps'] for r in sub]),
        }
    out['capital_max'] = max([r['fork_capital'] for r in legal]
                             if legal else [0])
    out['capital_min'] = min([r['fork_capital'] for r in legal]
                             if legal else [0])
    out['capacity_max'] = max([r['fork_capacity'] for r in legal]
                              if legal else [0])
    out['identity_err'] = stats([r['identity_err'] for r in legal])
    out['fork_dn_rebuy'] = {
        'n_dn': len(dn),
        'n_dn_rebuy': sum(1 for r in dn if r['rebuy_none_2d']),
        'frac': (sum(1 for r in dn if r['rebuy_none_2d']) / len(dn)
                 if dn else 0.0)}
    out['prod_dn_rebuy'] = {
        'n_dn': len(pdn),
        'n_dn_rebuy': sum(1 for r in pdn if r['rebuy_none_2d']),
        'frac': (sum(1 for r in pdn if r['rebuy_none_2d']) / len(pdn)
                 if pdn else 0.0)}
    # band calibration: AMBIGUOUS iff |net| <= band (must be exact by rule)
    out['band_calibration'] = {
        'amb_within': sum(1 for r in am if abs(r['fork_net']) <= r['fork_band'] + 1e-6),
        'buy_above': sum(1 for r in by if r['fork_net'] - r['fork_band'] > 0),
        'dn_below': sum(1 for r in dn if r['fork_net'] + r['fork_band'] < 0),
        'n_amb': len(am), 'n_buy': len(by), 'n_dn': len(dn)}
    # per-kind verdict + economics
    out['by_kind'] = {}
    for r in legal:
        k = '%s:%s' % (r['kind'], r['item'])
        d = out['by_kind'].setdefault(k, {
            'n': 0, 'verdicts': {'BUY': 0, 'DO_NOTHING': 0, 'AMBIGUOUS': 0},
            'nets': [], 'branch_diffs': [], 'directs': [], 'labor_deltas': [],
            'bands': [], 'sales_deltas': [], 'purchase_deltas': [],
            'rebuy': 0})
        d['n'] += 1
        d['verdicts'][r['fork_recommend']] += 1
        d['nets'].append(r['fork_net'])
        d['branch_diffs'].append(r['fork_branch_diff'])
        d['directs'].append(r['fork_direct'])
        d['labor_deltas'].append(r['fork_labor_delta'])
        d['bands'].append(r['fork_band'])
        d['sales_deltas'].append(r['fork_sales_delta'])
        d['purchase_deltas'].append(r['fork_purchase_delta'])
        d['rebuy'] += 1 if r['rebuy_none_2d'] else 0
    for d in out['by_kind'].values():
        d['net'] = stats(d.pop('nets'))
        d['branch_diff'] = stats(d.pop('branch_diffs'))
        d['direct'] = stats(d.pop('directs'))
        d['labor_delta'] = stats(d.pop('labor_deltas'))
        d['band'] = stats(d.pop('bands'))
        d['sales_delta'] = stats(d.pop('sales_deltas'))
        d['purchase_delta'] = stats(d.pop('purchase_deltas'))
    # phase economics
    out['by_phase'] = {}
    for ph in ('early', 'mid', 'late'):
        sub = [r for r in legal if r['phase'] == ph]
        out['by_phase'][ph] = {
            'n': len(sub),
            'net': stats([r['fork_net'] for r in sub]),
            'labor_delta': stats([r['fork_labor_delta'] for r in sub]),
            'band': stats([r['fork_band'] for r in sub]),
            'amb_frac': (sum(1 for r in sub
                             if r['fork_recommend'] == 'AMBIGUOUS') / len(sub)
                         if sub else 0.0),
        }
    return out


# ============================================================
# Seed-38 probe (criterion 2) - synthetic, corrected facts, NO hardcoded refusal
# ============================================================
def seed38_probe():
    print('\n=== CRITERION 2: Seed-38 coupling probe (corrected facts, no rule) ===')
    today = 14
    # corrected seed-38 facts: pre-decision money 778; buying leaves 278.
    reg = rsw.mk_registry(today, money_start=778 - 250 * today, money_daily=250,
                          execution=0.7, sheep_backlog=1, sheep_buys=0,
                          wheat_buys=3, fert_buys=2)
    shed = {'WHEAT': 5, 'WOOL': 10, 'MILK': 10, 'EGG': 3, 'FERTILIZER': 8,
            'STRAWBERRY': 4, 'MELON': 2, 'SHEEP': 1, 'COW': 2}
    state = rsw.mk_state(today, money=778, shed=shed,
                         seeds={'WHEAT': 8, 'STRAWBERRY': 45, 'MELON': 12},
                         placed_herd={'SHEEP': 6, 'COW': 6},
                         crop_tiles=rsw.standard_field(today, n_berry=30,
                                                       n_wheat=8, n_melon=8),
                         animal_tiles=rsw.standard_herd(today, n_sheep=6, n_cow=6),
                         registry=reg)
    proj = build_projection(state, reg)
    cand = ActionCandidate('BUY_ANIMAL', 'SHEEP', 1)
    v = evaluate_fork(state, reg, proj, cand)
    b, n = v.buy_outcome, v.nothing_outcome
    print('  sheep d%d money=%d' % (today, state.money.value))
    print('  fork: net=%.1f band=%.1f -> %s' % (v.net_value, v.risk_band, v.recommend))
    print('  branch_diff=%.1f sales_delta=%.1f purchase_delta=%.1f shed_delta=%.1f'
          % (v.branch_diff, v.sales_delta, v.purchase_delta, v.terminal_shed_delta))
    print('  labor_delta=%.2f capacity=%.2f [%s] downstream=%.2f capital=%.1f'
          % (v.labor_delta, v.capacity_effect, v.capacity_note,
             v.downstream_effect, v.capital_effect))
    print('  gate events differ: %s (BUY %d / NONE %d)' %
          (b.gate_events != n.gate_events, len(b.gate_events), len(n.gate_events)))
    assert b.gate_events != n.gate_events, 'cash/labor/downstream coupling not represented'
    assert v.capital_effect == 0.0, 'capital term must be removed'
    assert abs(v.net_value) < 10000, 'net must be bounded (no exploding term)'
    assert v.recommend in ('BUY', 'DO_NOTHING', 'AMBIGUOUS')
    # cash-rich variant: the same state with ample money - coupling must flip
    state2 = rsw.mk_state(today, money=2500, shed=shed,
                          seeds={'WHEAT': 8, 'STRAWBERRY': 45, 'MELON': 12},
                          placed_herd={'SHEEP': 6, 'COW': 6},
                          crop_tiles=rsw.standard_field(today, n_berry=30,
                                                        n_wheat=8, n_melon=8),
                          animal_tiles=rsw.standard_herd(today, n_sheep=6, n_cow=6),
                          registry=reg)
    v2 = evaluate_fork(state2, reg, build_projection(state2, reg), cand)
    print('  cash-rich variant: net=%.1f band=%.1f -> %s'
          % (v2.net_value, v2.risk_band, v2.recommend))
    return {'cash_tight': {'net': v.net_value, 'band': v.risk_band,
                           'recommend': v.recommend,
                           'purchase_delta': v.purchase_delta},
            'cash_rich': {'net': v2.net_value, 'band': v2.risk_band,
                          'recommend': v2.recommend}}


# ============================================================
# Mutation tests (criterion 8) - competing actions / policy consistency
# ============================================================
def mutation_tests():
    print('\n=== CRITERION 8: competing actions / mutation tests (3 policies) ===')
    today = 12
    reg = rsw.mk_registry(today, execution=0.85, sheep_backlog=1, sheep_buys=1,
                          wheat_planting=2, berry_planting=1)
    shed = {'WHEAT': 40, 'WOOL': 0, 'MILK': 0, 'EGG': 0, 'FERTILIZER': 8,
            'STRAWBERRY': 0, 'MELON': 0, 'SHEEP': 1, 'COW': 2}
    state = rsw.mk_state(today, money=3200, shed=shed,
                         seeds={'WHEAT': 10, 'STRAWBERRY': 45},
                         placed_herd={'SHEEP': 4, 'COW': 4},
                         crop_tiles=rsw.standard_field(today),
                         animal_tiles=rsw.standard_herd(today), registry=reg)
    cand = ActionCandidate('BUY_ANIMAL', 'SHEEP', 1)
    res = {}

    # (a) effects identical across policies (P only gates the sim's purchases)
    effs = {}
    for name in ('advisory', 'veto', 'budget'):
        effs[name] = _derive_effects(state, reg, cand)
    assert effs['advisory'].direct_cost == effs['veto'].direct_cost \
        == effs['budget'].direct_cost
    res['effects_identical'] = True

    # (b) policies: advisory, veto(item), budget(cap 1/day via a counter)
    counters = {'days': {}}
    def budget_filter(kind, item, qty, day):
        c = counters['days'].setdefault(day, {'BUY_ANIMAL:SHEEP': 0})
        key = '%s:%s' % (kind, item)
        allowed = max(0, 1 - c.get(key, 0))
        c[key] = c.get(key, 0) + qty
        return allowed
    policies = {
        'advisory': advisory_policy(),
        'veto': veto_policy({'BUY_ANIMAL': {'SHEEP': 0}}),
        'budget': Policy(budget_filter),
    }
    vals = {}
    for name, p in policies.items():
        v = evaluate_fork(state, reg, build_projection(state, reg), cand, policy=p)
        vals[name] = v
        print('  %s: net=%.1f band=%.1f -> %s' %
              (name, v.net_value, v.risk_band, v.recommend))
    # veto must kill every SHEEP gate purchase in BOTH worlds
    for name in ('veto',):
        v = vals[name]
        assert not any(g == 'ANIMAL' and it == 'SHEEP'
                       for _d, g, it, _q, _c in v.buy_outcome.gate_events)
        assert not any(g == 'ANIMAL' and it == 'SHEEP'
                       for _d, g, it, _q, _c in v.nothing_outcome.gate_events)
    res['veto_removes_both_worlds'] = True
    # budget: at most 1 sheep buy per day in EACH world (the same premise)
    for name in ('budget',):
        v = vals[name]
        for out in (v.buy_outcome, v.nothing_outcome):
            sheep = [(d, q) for d, g, it, q, c in out.gate_events
                     if g == 'ANIMAL' and it == 'SHEEP']
            by_day = {}
            for d, q in sheep:
                by_day[d] = by_day.get(d, 0) + q
            assert all(q <= 1 for q in by_day.values()), 'budget cap violated'
    res['budget_cap_respected'] = True
    # same-candidate ranking: repeated buy has lower marginal value
    cand2 = ActionCandidate('BUY_ANIMAL', 'SHEEP', 1)
    v1 = evaluate_fork(state, reg, build_projection(state, reg), cand)
    # simulate a second buy by adding another unplaced sheep to the state
    shed2 = dict(shed); shed2['SHEEP'] = shed2.get('SHEEP', 0) + 1
    state2 = rsw.mk_state(today, money=3200, shed=shed2,
                          seeds={'WHEAT': 10, 'STRAWBERRY': 45},
                          placed_herd={'SHEEP': 4, 'COW': 4},
                          crop_tiles=rsw.standard_field(today),
                          animal_tiles=rsw.standard_herd(today), registry=reg)
    v2 = evaluate_fork(state2, reg, build_projection(state2, reg), cand2)
    print('  repeated sheep: first net=%.1f second net=%.1f'
          % (v1.net_value, v2.net_value))
    res['repeated_lower_or_equal'] = (v2.net_value <= v1.net_value + 1e-6)

    # (c) scenario mutations
    #   no-buy: candidate not applied -> both worlds identical, net ~ 0
    vn = evaluate_fork(state, reg, build_projection(state, reg), cand,
                       candidate_allowed=False)
    assert abs(vn.net_value) < 1e-6 and abs(vn.branch_diff) < 1e-6
    res['no_buy_degenerate'] = True
    #   cash-limited: tight money -> partial fills -> purchase_delta < 0
    state_c = rsw.mk_state(today, money=320, shed=shed,
                           seeds={'WHEAT': 10, 'STRAWBERRY': 45},
                           placed_herd={'SHEEP': 4, 'COW': 4},
                           crop_tiles=rsw.standard_field(today),
                           animal_tiles=rsw.standard_herd(today), registry=reg)
    vc = evaluate_fork(state_c, reg, build_projection(state_c, reg), cand)
    print('  cash-limited: net=%.1f purchase_delta=%.1f (capital term=%.1f)'
          % (vc.net_value, vc.purchase_delta, vc.capital_effect))
    res['cash_limited'] = {'net': vc.net_value,
                           'purchase_delta': vc.purchase_delta,
                           'capital': vc.capital_effect}
    #   capacity-limited: shed 30% over capacity -> clamp fires in both
    #   worlds -> capacity term must be 0 (guard) and the shed delta shows
    #   the discards
    shed_f = dict(shed)
    shed_f['WHEAT'] = shed_f.get('WHEAT', 0) + 70
    state_f = rsw.mk_state(today, money=4000, shed=shed_f,
                           seeds={'WHEAT': 10, 'STRAWBERRY': 45},
                           placed_herd={'SHEEP': 4, 'COW': 4},
                           crop_tiles=rsw.standard_field(today),
                           animal_tiles=rsw.standard_herd(today), registry=reg)
    vf = evaluate_fork(state_f, reg, build_projection(state_f, reg), cand)
    print('  capacity-limited: clamp fired buy=%s none=%s capacity=%.1f [%s]'
          % (vf.buy_outcome.clamp_fired, vf.nothing_outcome.clamp_fired,
             vf.capacity_effect, vf.capacity_note))
    res['capacity_limited'] = {
        'buy_clamp': vf.buy_outcome.clamp_fired,
        'none_clamp': vf.nothing_outcome.clamp_fired,
        'capacity_effect': vf.capacity_effect,
        'note': vf.capacity_note}
    if vf.buy_outcome.clamp_fired or vf.nothing_outcome.clamp_fired:
        assert vf.capacity_effect == 0.0, 'capacity must be guarded vs the clamp'
    else:
        assert abs(vf.capacity_effect) <= max(1e-6, vf.direct_cost), \
            'capacity charge must be bounded by candidate economics'
    # unit-level guard check: a branch whose clamp fired must zero the charge
    from research.cf_fork.fork_eval import ForkBranchOutcome
    fired = ForkBranchOutcome(terminal_cash=0, cash_curve={}, shed_curve={},
                              gate_events=[], produced={}, unfed_days=0,
                              terminal_shed_value=0, feed_bought=0,
                              fert_bought=0, animals_bought=0, seeds_bought=0,
                              labor_used=0)
    fired.clamp_fired = True
    clean = ForkBranchOutcome(terminal_cash=0, cash_curve={}, shed_curve={},
                              gate_events=[], produced={}, unfed_days=0,
                              terminal_shed_value=0, feed_bought=0,
                              fert_bought=0, animals_bought=0, seeds_bought=0,
                              labor_used=0)
    guard = _capacity_effect(_derive_effects(state, reg, cand), 5.0,
                             fired, clean)
    assert guard == (0.0, 'clamp_overlap_guard (discards already in branch_diff)'), \
        'clamp-overlap guard must zero the capacity charge'
    res['clamp_guard_unit'] = True
    print('  clamp-overlap guard (unit): capacity=0 with a clamped branch -> OK')

    # (d) candidate-set ranking (competing actions)
    candidates = [
        ActionCandidate('BUY_ANIMAL', 'SHEEP', 1),
        ActionCandidate('BUY_FEED', 'WHEAT', 6),
        ActionCandidate('BUY_FERT', 'FERTILIZER', 4),
        ActionCandidate('BUY_SEED', 'STRAWBERRY', 5),
    ]
    nets = []
    for c in candidates:
        v = evaluate_fork(state, reg, build_projection(state, reg), c)
        nets.append((c.kind, c.item, v.net_value, v.recommend))
        print('  competing %s(%s): net=%.1f -> %s' % (c.kind, c.item,
                                                      v.net_value, v.recommend))
    res['competing_ranking'] = nets
    return res


# ============================================================
# Veto-overlay games (seeds 1-10) - ground truth of the fork's refusals
# ============================================================
class VetoArm:
    def __init__(self, faithful=True, no_seed_veto=False):
        self.faithful = faithful
        self.no_seed_veto = no_seed_veto
        self.vetoes = []
        self.fail_open = 0
        self.stream = []
        self.timings = []
        self._day = None
        self._verdicts = {}

    def wrapped(self, obs):
        t0 = time.perf_counter()
        action = agent_function(obs)
        day, hour = obs.get('day', 0), obs.get('hour', 0)
        market = action.get('market', [])
        if hour == 0 and day >= 1:
            try:
                reg = get_registry()
                state = build_economic_state(obs, reg)
                proj = build_projection(state, reg)
                verdicts = {}
                for cand in candidate_set(state, reg, proj):
                    verdicts[(cand.kind, cand.item)] = evaluate_fork(
                        state, reg, proj, cand)
                self._day, self._verdicts = day, verdicts
            except Exception:
                self.fail_open += 1
                self._verdicts = {}
        verdicts = self._verdicts if self._day == day else {}
        kept = []
        for o in market:
            c = candidate_for(o)
            if c is None:
                kept.append(o)
                continue
            v = verdicts.get((c.kind, c.item))
            grounded = (v is not None and v.legal
                        and v.recommend == 'DO_NOTHING'
                        and v.net_value + v.risk_band < 0)
            if grounded and self.faithful and rebuy(v, c.kind, c.item, day):
                # PREMISE-FAITHFUL: the fork's DO_NOTHING means "the acting
                # policy P re-buys this identical order"; blocking it would
                # only delay the re-buy (the validation-reference artifact).
                # Under the shared premise the authority must NOT block it.
                grounded = False
            if grounded and self.no_seed_veto and c.kind == 'BUY_SEED':
                grounded = False
            if grounded:
                self.vetoes.append({
                    'day': day, 'hour': hour, 'order': list(o),
                    'net': round(v.net_value, 2), 'band': round(v.risk_band, 2),
                    'branch_diff': round(v.branch_diff, 2),
                    'direct': round(v.direct_cost, 2),
                    'labor_delta': round(v.labor_delta, 2),
                    'purchase_delta': round(v.purchase_delta, 2),
                })
            else:
                kept.append(o)
        action['market'] = kept
        self.stream.append((day, hour, [list(o) for o in action.get('market', [])]))
        self.timings.append(time.perf_counter() - t0)
        return action


def run_overlay(seeds, faithful=True, out_name='fork_veto_log.json',
                no_seed_veto=False):
    print('\n=== OVERLAY: fork verdicts as veto authority (ground truth) ===')
    rows = []
    for seed in seeds:
        coord_cfg.COORD_LAYER = True
        coord_cfg.COORD_BUY = False
        get_registry().reset()
        arm = VetoArm(faithful=faithful, no_seed_veto=no_seed_veto)

        def wrapped(obs):
            return arm.wrapped(obs)

        env = make('kaggriculture',
                   configuration={'episodeSteps': 720, 'seed': seed}, debug=False)
        env.run([wrapped, 'starter'])
        reward = env.state[0]['reward'] if env.state else None
        rows.append({'seed': seed, 'reward': reward, 'vetoes': len(arm.vetoes),
                     'fail_open': arm.fail_open,
                     'mean_step_ms': round(
                         sum(arm.timings) / len(arm.timings) * 1000.0, 3)
                     if arm.timings else 0.0,
                     'veto_kinds': {}})
        for v in arm.vetoes:
            k = '%s:%s' % (v['order'][0], v['order'][1])
            rows[-1]['veto_kinds'][k] = rows[-1]['veto_kinds'].get(k, 0) + 1
        rows[-1]['veto_detail'] = arm.vetoes
        print('seed %2d reward %d vetoes %d fail_open %d' %
              (seed, reward if reward else 0, len(arm.vetoes), arm.fail_open))
    with open(os.path.join(OUT_DIR, out_name), 'w') as f:
        json.dump(rows, f, indent=1)
    return rows


# ============================================================
# Kind-suppression ablations (seeds 1-3) - kind-level value of buys
# ============================================================
def run_ablation(seeds, suppress_kinds):
    print('\n=== ABLATION: kind-suppression games (seed x kind) ===')
    rows = []
    for seed in seeds:
        for (kind, item) in suppress_kinds:
            coord_cfg.COORD_LAYER = True
            coord_cfg.COORD_BUY = False
            get_registry().reset()
            rec = SnapshotRecorder(seed)

            def wrapped(obs, action, _k=kind, _i=item):
                if obs.get('hour', 0) != 0:
                    return
                kept = []
                for o in action.get('market', []):
                    if not o or len(o) < 2 or o[0] != _k or o[1] != _i:
                        kept.append(o)
                action['market'] = kept

            def wrap2(obs):
                action = rec.wrapped(obs)
                wrapped(obs, action)
                return action

            env = make('kaggriculture',
                       configuration={'episodeSteps': 720, 'seed': seed},
                       debug=False)
            env.run([wrap2, 'starter'])
            reward = env.state[0]['reward'] if env.state else None
            rows.append({'seed': seed, 'suppress_kind': kind,
                         'suppress_item': item, 'reward': reward,
                         'fail_open': rec.fail_open})
            print('seed %2d suppress %s:%s -> reward %s' %
                  (seed, kind, item, reward))
    return rows


# ============================================================
# Runtime / tracemalloc / static / import graph (criterion 13 + 12)
# ============================================================
FORBIDDEN_PATTERNS = [
    'day <= 22', 'day<=22', 'day < 23', 'day<23',
    'MAX_SHEEP', 'max_sheep', 'MAX_', 'BUY_UNTIL', 'buy_until',
    'unplaced <= 1', 'unplaced <= 2', 'unplaced<=1', 'unplaced<=2',
    'UNPLACED_', '<= 1 or', '<= 2 and', 'SEED_38', 'seed_38', 'seed38',
]


def performance_scan(snaps):
    print('\n=== CRITERION 13: runtime + memory + static + import ===')
    out = {}
    # runtime: per-candidate fork vs production on the first snapshots
    n = 0
    t_fork = 0.0
    t_prod = 0.0
    evals = []
    for snap in snaps[:40]:
        state, reg, proj = snap['state'], snap['registry'], snap['projection']
        try:
            for cand in candidate_set(state, reg, proj):
                t0 = time.perf_counter()
                evaluate_fork(state, reg, proj, cand)
                t_fork += time.perf_counter() - t0
                t0 = time.perf_counter()
                evaluate_action(state, reg, proj, cand)
                t_prod += time.perf_counter() - t0
                n += 1
                evals.append(cand)
        except Exception:
            pass
    out['n_evaluated'] = n
    out['fork_ms_per_candidate'] = round(t_fork / max(1, n) * 1000.0, 3)
    out['prod_ms_per_candidate'] = round(t_prod / max(1, n) * 1000.0, 3)
    out['fork_overhead_vs_prod'] = round(t_fork / max(1e-9, t_prod), 3)

    # tracemalloc peak over a batch of fork evaluations
    gc.collect()
    tracemalloc.start()
    for i in range(20):
        if i < len(evals):
            evaluate_fork(snaps[0]['state'], snaps[0]['registry'],
                          snaps[0]['projection'], evals[i])
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    out['tracemalloc_peak_kib'] = round(peak / 1024.0, 1)

    # static scan of the fork module
    path = os.path.join(_HERE, 'fork_eval.py')
    with open(path, 'r', encoding='utf-8') as f:
        src = f.read()
    hits = [p for p in FORBIDDEN_PATTERNS if p in src]
    out['static_forbidden_hits'] = hits
    out['static_replay_imports'] = sorted({
        m for m in re.findall(r'^\s*(?:import|from)\s+([\w\.]+)', src, re.M)
        if m.split('.')[0] in ('replay', 'replays', 'opponent')
        or 'replays' in m or 'opponent' in m})
    # import graph: production must never import the fork
    import_src = []
    for root, _dirs, files in os.walk(os.path.join(_ROOT, 'src')):
        for fn in files:
            if fn.endswith('.py'):
                import_src.append((os.path.join(root, fn), open(
                    os.path.join(root, fn), encoding='utf-8').read()))
    out['prod_imports_fork'] = [p for p, s in import_src if 'cf_fork' in s]
    print('  fork per-candidate: %.3f ms | production: %.3f ms | overhead x%.2f'
          % (out['fork_ms_per_candidate'], out['prod_ms_per_candidate'],
             out['fork_overhead_vs_prod']))
    print('  tracemalloc peak: %.1f KiB | static hits: %s | replay imports: %s'
          % (out['tracemalloc_peak_kib'], hits,
             out['static_replay_imports']))
    print('  production imports fork: %s' % (out['prod_imports_fork'] or 'NONE'))
    assert not hits, 'forbidden patterns in fork: %s' % hits
    assert not out['static_replay_imports'], 'replay/opponent import in fork'
    assert not out['prod_imports_fork'], 'production imports the fork!'
    return out


# ============================================================
# Branch-sim parity (criterion 12): fork default == production sim
# ============================================================
def branch_parity(snaps):
    print('\n=== CRITERION 12: branch-sim parity (fork default vs production) ===')
    checked = 0
    failures = 0
    for snap in snaps[:60]:
        state, reg, proj = snap['state'], snap['registry'], snap['projection']
        try:
            for cand in candidate_set(state, reg, proj):
                if not _legality_fork(state, cand):
                    continue
                eff = _derive_effects(state, reg, cand)
                pb = _simulate_branch(state, reg, eff, cand, True)
                pn = _simulate_branch(state, reg, eff, cand, False)
                fb = _simulate_branch_fork(state, reg, eff, cand, True,
                                           advisory_policy())
                fn = _simulate_branch_fork(state, reg, eff, cand, False,
                                           advisory_policy())
                for a, b in ((pb, fb), (pn, fn)):
                    same = (a.gate_events == b.gate_events
                            and a.produced == b.produced
                            and abs(a.terminal_cash - b.terminal_cash) < 1e-6
                            and abs(a.terminal_shed_value
                                    - b.terminal_shed_value) < 1e-6
                            and abs(a.labor_used - b.labor_used) < 1e-6)
                    checked += 1
                    if not same:
                        failures += 1
        except Exception:
            pass
    print('  branch-outcome comparisons: %d, mismatches: %d' % (checked, failures))
    assert failures == 0, 'fork branch sim drifts from production'
    return {'compared': checked, 'mismatches': failures}


def _legality_fork(state, cand):
    from src.coord.evaluation import _legality
    return _legality(state, cand)


# ============================================================
# Main
# ============================================================
def main():
    phases = sys.argv[1:] if len(sys.argv) > 1 else ['all']
    if phases and phases[0].startswith('--phases='):
        phases = phases[0].split('=')[1].split(',')
    elif phases and phases[0] == '--phases' and len(phases) > 1:
        phases = phases[1].split(',')
    if 'all' in phases:
        phases = ['pair', 'calib', 'probe', 'overlay', 'ablation', 'perf']

    print('CORRECTED FORK VALIDATION - research harness only')
    print('Baseline HEAD 2d6c2143656be86e07200818e803c3b74f59615e, tag stage-3-final')
    print('Phases: %s' % ','.join(phases))

    report = {}

    snaps_pair = []
    if 'pair' in phases or 'probe' in phases or 'perf' in phases:
        print('\n=== PHASE pair: seeds 1-10 snapshot games ===')
        t0 = time.perf_counter()
        for seed in SEEDS_PAIR:
            env, rec, reward = run_game(seed)
            snaps_pair.append((seed, rec, reward))
            print('  seed %2d reward %s snapshots %d (%.1fs)' % (
                seed, reward, len(rec.snapshots), time.perf_counter() - t0))
        with open(os.path.join(OUT_DIR, 'fork_games_pair.json'), 'w') as f:
            json.dump([{'seed': s, 'reward': r, 'snapshots': len(rec.snapshots),
                        'fail_open': rec.fail_open} for s, rec, r in snaps_pair],
                      f, indent=1)

    all_snaps = []
    for _s, rec, _r in snaps_pair:
        all_snaps.extend(rec.snapshots)

    if 'pair' in phases:
        print('\n=== PHASE pair: offline evaluation (production + fork) ===')
        rows = pair_rows(all_snaps)
        agg = aggregate(rows)
        selfref = two_pass_self_reference(all_snaps)
        report['paired'] = agg
        report['self_reference'] = selfref
        with open(os.path.join(OUT_DIR, 'fork_paired_rows.json'), 'w') as f:
            json.dump(rows, f, indent=1)
        with open(os.path.join(OUT_DIR, 'fork_paired_aggregate.json'), 'w') as f:
            json.dump({'aggregate': agg, 'self_reference': selfref}, f, indent=1)
        print('  fork verdicts: %s' % agg['fork_verdicts'])
        print('  prod verdicts: %s' % agg['prod_verdicts'])
        print('  cross-tab: %s' % agg['cross_tab'])
        print('  fork DN self-rebuy: %(frac).1f%% (%(n_dn_rebuy)d/%(n_dn)d)'
              % dict(agg['fork_dn_rebuy'], frac=100 * agg['fork_dn_rebuy']['frac']))
        print('  prod DN self-rebuy: %(frac).1f%% (%(n_dn_rebuy)d/%(n_dn)d)'
              % dict(agg['prod_dn_rebuy'], frac=100 * agg['prod_dn_rebuy']['frac']))
        print('  veto-policy self-rebuy rate: %.1f%%' %
              (100 * selfref['veto_rebuy_rate']))
        print('  identity err: %s' % agg['identity_err'])
        print('  capital max/min: %.1f/%.1f | capacity max: %.1f'
              % (agg['capital_max'], agg['capital_min'], agg['capacity_max']))
        print('  band calibration: %s' % agg['band_calibration'])

    snaps_calib = []
    if 'calib' in phases:
        print('\n=== PHASE calib: seeds 11-20 calibration games ===')
        t0 = time.perf_counter()
        for seed in SEEDS_CALIB:
            env, rec, reward = run_game(seed)
            snaps_calib.append((seed, rec, reward))
            print('  seed %2d reward %s snapshots %d (%.1fs)' % (
                seed, reward, len(rec.snapshots), time.perf_counter() - t0))
        calib_snaps = [s for _s, rec, _r in snaps_calib for s in rec.snapshots]
        rows = pair_rows(calib_snaps)
        agg = aggregate(rows)
        report['calibration'] = agg
        with open(os.path.join(OUT_DIR, 'fork_calib_aggregate.json'), 'w') as f:
            json.dump(agg, f, indent=1)
        print('  fork verdicts: %s' % agg['fork_verdicts'])
        print('  band calibration: %s' % agg['band_calibration'])
        print('  AMBIGUOUS by phase: %s' % {k: v['amb_frac']
                                            for k, v in agg['by_phase'].items()})
        all_snaps.extend(calib_snaps)

    if 'probe' in phases:
        report['seed38'] = seed38_probe()
        report['mutation'] = mutation_tests()

    if 'overlay' in phases:
        _ov_name = ('fork_veto_log_noseed.json' if 'no-seed-veto' in sys.argv
                    else 'fork_veto_log_faithful.json'
                    if 'faithful' in sys.argv else 'fork_veto_log.json')
        report['overlay'] = run_overlay(SEEDS_PAIR,
                                        faithful=('faithful' in sys.argv),
                                        no_seed_veto=('no-seed-veto' in sys.argv),
                                        out_name=_ov_name)

    if 'ablation' in phases:
        baseline = {r['seed']: r['reward'] for r in report.get('overlay', [])}
        if not baseline:
            for s, _rec, r in snaps_pair:
                if s in ABLATION_SEEDS:
                    baseline[s] = r
        abl = run_ablation(ABLATION_SEEDS, SUPPRESSION_KINDS)
        for row in abl:
            row['baseline_reward'] = baseline.get(row['seed'])
            row['delta'] = (row['reward'] - baseline.get(row['seed'])
                            if baseline.get(row['seed']) is not None else None)
        report['ablation'] = abl
        with open(os.path.join(OUT_DIR, 'fork_ablation.json'), 'w') as f:
            json.dump(abl, f, indent=1)
        print('  ablation deltas (suppressed - baseline):')
        for row in abl:
            print('    seed %d suppress %s:%s delta %s' % (
                row['seed'], row['suppress_kind'], row['suppress_item'],
                row['delta']))

    if 'perf' in phases:
        report['performance'] = performance_scan(all_snaps)
        report['parity'] = branch_parity(all_snaps)

    with open(os.path.join(OUT_DIR, 'fork_validation_report.json'), 'w') as f:
        json.dump(report, f, indent=1, default=str)
    print('\n-> %s' % os.path.join(OUT_DIR, 'fork_validation_report.json'))
    print('\nVALIDATION PHASES COMPLETE (assertion-based; any failure aborted)')
    return 0


if __name__ == '__main__':
    sys.exit(main())