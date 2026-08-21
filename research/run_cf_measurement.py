"""
research/run_cf_measurement.py - COUNTERFACTUAL & ECONOMIC MODEL ROOT-CAUSE
MEASUREMENT CAMPAIGN (research-only, production untouched).

What this measures (evidence for BUY_SIDE_COUNTERFACTUAL_ECONOMIC_MODEL_ROOT_CAUSE_REPORT):
  A. per-h0 real-trajectory state on seeds 1-10 (baseline arm):
     money, farm_cash_rate (current definition, window 3), window-1 and
     window-5 variants, step_value, labor saturation, shed shadow price,
     hands, herd, shed occupancy, berry plants, season phase.
  B. per-candidate valuation terms (direct/capital/labor/capacity/downstream,
     net, band, verdict) with BOTH branch outcomes.
  C. counterfactual self-reference frequency: for each legal candidate, does
     the DO_NOTHING branch's self-predicted gate re-buy the SAME item within
     the next 2 days? (If yes, the evaluator's premise is "the legacy system
     will buy it tomorrow anyway" - the premise the veto authority breaks.)
  D. cash-timing double-count evidence: branch-level deltas (feed/fert/animal/
     seed buys, terminal cash) between the BUY and NONE worlds, vs the capital
     term that charges direct x rate x ttv on top.

No production code is modified. COORD_BUY stays False. Nothing is committed.
"""

import os
import sys
import json

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from kaggle_environments import make

import src.coord.config as coord_cfg
from src.coord.state import get_registry, build_economic_state
from src.coord.projection import build_projection
from src.coord.evaluation import candidate_set, evaluate_action, _labor_saturation, _step_value
from src.coord.allocation import allocate
from src.coord.valuation import value_flows
from src.main import agent_function

SEEDS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
OUT = os.path.join(_HERE, 'output', 'cf_measurement.json')

GATE_MAP = {'BUY_ANIMAL': 'ANIMAL', 'BUY_FEED': 'FEED',
            'BUY_FERT': 'FERT', 'BUY_SEED': 'SEED'}


class Recorder:
    def __init__(self):
        self.states = []     # per-h0 aggregate row
        self.candidates = [] # per-candidate row
        self.seed = 0

    def wrapped(self, obs):
        action = agent_function(obs)
        day = obs.get('day', 0)
        hour = obs.get('hour', 0)
        if hour == 0 and day >= 3:
            try:
                reg = get_registry()
                state = build_economic_state(obs, reg)
                proj = build_projection(state, reg)
                self._record_state(day, state, reg, proj)
                for cand in candidate_set(state, reg, proj):
                    self._record_candidate(day, state, reg, proj, cand)
            except Exception:
                pass
        return action

    def _record_state(self, day, state, reg, proj):
        money = state.money.value
        hands = state.hands.value
        herd = sum(t.value for t in state.placed_herd.values())
        shed_occ = sum(t.value for t in state.shed.values())
        berries = sum(1 for c in state.crop_tiles if c.crop.value == 'STRAWBERRY')
        try:
            shadow = allocate(state, value_flows(state, reg, proj), proj).shadow_price
        except Exception:
            shadow = 0.0
        rate3 = reg.farm_cash_rate(3)
        rate1 = reg.farm_cash_rate(1)
        rate5 = reg.farm_cash_rate(5)
        series = sorted((d, v) for d, v in reg.h0_money.items() if d >= 0)
        last5 = [v for d, v in series[-5:]]
        self.states.append({
            'seed': self.seed, 'day': day,
            'money': money, 'money_series': last5,
            'rate_w3': round(rate3, 4), 'rate_w1': round(rate1, 4),
            'rate_w5': round(rate5, 4),
            'step_value': round(_step_value(state, reg), 3),
            'saturation': round(_labor_saturation(reg), 3),
            'shadow': round(shadow, 3),
            'hands': hands, 'herd': herd, 'shed_occ': shed_occ,
            'berries': berries,
            'phase': 'early' if day <= 9 else ('mid' if day <= 19 else 'late'),
        })

    def _record_candidate(self, day, state, reg, proj, cand):
        v = evaluate_action(state, reg, proj, cand)
        row = {
            'seed': self.seed, 'day': day,
            'kind': cand.kind, 'item': cand.item, 'qty': cand.qty,
            'legal': v.legal, 'recommend': v.recommend,
            'net': round(v.net_value, 2), 'band': round(v.risk_band, 2),
            'direct': round(v.direct_cost, 2), 'capital': round(v.capital_cost, 2),
            'labor': round(v.labor_cost, 2), 'capacity': round(v.capacity_cost, 2),
            'downstream': round(v.downstream_effects, 2),
            'branch_diff': round(v.branch_diff, 2),
        }
        if v.legal and v.nothing_outcome is not None and v.buy_outcome is not None:
            b, n = v.buy_outcome, v.nothing_outcome
            gate, item = GATE_MAP.get(cand.kind, ''), cand.item
            rebuy_none = any(g == gate and it == item and day < d <= day + 2
                             for d, g, it, q, c in n.gate_events)
            rebuy_buy = any(g == gate and it == item and day < d <= day + 2
                            for d, g, it, q, c in b.gate_events)
            row['rebuy_none_2d'] = rebuy_none
            row['rebuy_buy_2d'] = rebuy_buy
            row['delta_feed'] = b.feed_bought - n.feed_bought
            row['delta_fert'] = b.fert_bought - n.fert_bought
            row['delta_animals'] = b.animals_bought - n.animals_bought
            row['delta_seeds'] = b.seeds_bought - n.seeds_bought
            row['delta_cash'] = round(b.terminal_cash - n.terminal_cash, 2)
            row['delta_shed'] = round(b.terminal_shed_value - n.terminal_shed_value, 2)
            row['delta_labor'] = round(b.labor_used - n.labor_used, 2)
            row['unfed_buy'] = b.unfed_days
            row['unfed_none'] = n.unfed_days
        self.candidates.append(row)


def run(seed):
    coord_cfg.COORD_LAYER = True
    coord_cfg.COORD_BUY = False
    get_registry().reset()
    rec = Recorder()
    rec.seed = seed

    def wrapped(obs):
        return rec.wrapped(obs)

    env = make('kaggriculture',
               configuration={'episodeSteps': 720, 'seed': seed}, debug=False)
    env.run([wrapped, 'starter'])
    return rec


def aggregate(recs):
    states = [s for r in recs for s in r.states]
    cands = [c for r in recs for c in r.candidates]
    out = {'n_states': len(states), 'n_candidates': len(cands)}

    def stats(name, vals):
        vs = sorted(vals)
        n = len(vs)
        out[name] = {
            'n': n,
            'mean': round(sum(vs) / n, 4) if n else 0,
            'median': round((vs[n // 2] if n % 2 else (vs[n // 2 - 1] + vs[n // 2]) / 2), 4) if n else 0,
            'min': round(vs[0], 4) if n else 0,
            'max': round(vs[-1], 4) if n else 0,
        }

    stats('rate_w3', [s['rate_w3'] for s in states])
    stats('rate_w1', [s['rate_w1'] for s in states])
    stats('rate_w5', [s['rate_w5'] for s in states])
    stats('step_value', [s['step_value'] for s in states])
    stats('saturation', [s['saturation'] for s in states])
    stats('shadow', [s['shadow'] for s in states])
    stats('money', [s['money'] for s in states])

    out['rate_by_phase'] = {}
    for phase in ('early', 'mid', 'late'):
        stats('rate_w3_' + phase, [s['rate_w3'] for s in states if s['phase'] == phase])
        stats('step_value_' + phase, [s['step_value'] for s in states if s['phase'] == phase])
        stats('money_' + phase, [s['money'] for s in states if s['phase'] == phase])

    out['rate_by_money_bucket'] = {}
    buckets = {'<2000': 2000, '2000-5000': 5000, '5000-10000': 10000,
               '10000-20000': 20000, '>=20000': 10 ** 9}
    labels = list(buckets.keys())
    bounds = list(buckets.values())
    for i, lab in enumerate(labels):
        lo = 0 if i == 0 else bounds[i - 1]
        hi = bounds[i]
        vals = [s['rate_w3'] for s in states if lo <= s['money'] < hi]
        stats('rate_bucket_' + lab, vals)
        stats('n_bucket_' + lab, [1.0 for _ in vals])

    legal = [c for c in cands if c['legal']]
    dn = [c for c in legal if c['recommend'] == 'DO_NOTHING']
    am = [c for c in legal if c['recommend'] == 'AMBIGUOUS']
    by = [c for c in legal if c['recommend'] == 'BUY']
    out['verdict_counts'] = {
        'BUY': len(by), 'DO_NOTHING': len(dn), 'AMBIGUOUS': len(am),
        'total_legal': len(legal)}

    # self-reference: of the DO_NOTHING verdicts, how often does the NONE
    # branch's own gate re-buy the same item within 2 days?
    rebuy = [c for c in dn if c.get('rebuy_none_2d')]
    out['dn_with_2d_rebuy'] = len(rebuy)
    out['dn_fraction_rebuy'] = round(len(rebuy) / len(dn), 4) if dn else 0.0
    out['dn_rebuy_by_kind'] = {}
    for c in dn:
        k = '%s:%s' % (c['kind'], c['item'])
        out['dn_rebuy_by_kind'][k] = out['dn_rebuy_by_kind'].get(k, 0) + (1 if c.get('rebuy_none_2d') else 0)
    out['dn_total_by_kind'] = {}
    for c in dn:
        k = '%s:%s' % (c['kind'], c['item'])
        out['dn_total_by_kind'][k] = out['dn_total_by_kind'].get(k, 0) + 1

    # double-count evidence: among legal animal/feed/fert/seed candidates
    # with a 2-day re-buy in the NONE branch (the legacy completes the same
    # purchase anyway), the branch_diff should be ~timing-only while the
    # capital term charges direct x rate x ttv.
    rb = [c for c in legal if c.get('rebuy_none_2d')]
    if rb:
        stats('rebuy_branch_diff', [c['branch_diff'] for c in rb])
        stats('rebuy_capital', [c['capital'] for c in rb])
        stats('rebuy_direct', [c['direct'] for c in rb])
        stats('rebuy_labor', [c['labor'] for c in rb])
        stats('rebuy_net', [c['net'] for c in rb])
        stats('rebuy_delta_cash', [c['delta_cash'] for c in rb])
        stats('rebuy_delta_feed', [c['delta_feed'] for c in rb])
        stats('rebuy_delta_animals', [c['delta_animals'] for c in rb])
        stats('rebuy_delta_seeds', [c['delta_seeds'] for c in rb])
        out['rebuy_delta_cash_frac'] = {
            'equal': sum(1 for c in rb if abs(c['delta_cash']) < 1),
            'near': sum(1 for c in rb if abs(c['delta_cash']) < 50),
            'n': len(rb)}
        out['rebuy_delta_shed'] = {
            'mean': round(sum(c['delta_shed'] for c in rb) / len(rb), 2),
            'n': len(rb)}
    return out


def main():
    print('CF MEASUREMENT - real-trajectory terms + self-reference + double-count')
    recs = []
    for seed in SEEDS:
        rec = run(seed)
        recs.append(rec)
        print('seed %2d: states %3d candidates %3d' % (
            seed, len(rec.states), len(rec.candidates)))
    agg = aggregate(recs)
    with open(OUT, 'w') as f:
        json.dump(agg, f, indent=1, default=str)
    print('rate   w3: %(rate_w3)s' % agg)
    print('        w1: %(rate_w1)s' % agg)
    print('        w5: %(rate_w5)s' % agg)
    print('step_value : %(step_value)s' % agg)
    print('saturation : %(saturation)s' % agg)
    print('shadow     : %(shadow)s' % agg)
    print('verdicts   : %(verdict_counts)s' % agg)
    print('DO_NOTHING with NONE-branch 2-day re-buy: %d / %d = %.1f%%' % (
        agg['dn_with_2d_rebuy'], agg['verdict_counts']['DO_NOTHING'],
        100 * agg['dn_fraction_rebuy']))
    print('re-buy breakdown:', agg['dn_rebuy_by_kind'])
    print('DO_NOTHING totals :', agg['dn_total_by_kind'])
    print('re-buy branch_diff: %(rebuy_branch_diff)s' % agg)
    print('re-buy capital    : %(rebuy_capital)s' % agg)
    print('re-buy delta_cash : %(rebuy_delta_cash)s near-equal: %(rebuy_delta_cash_frac)s' % agg)
    print('-> ' + OUT)


if __name__ == '__main__':
    main()