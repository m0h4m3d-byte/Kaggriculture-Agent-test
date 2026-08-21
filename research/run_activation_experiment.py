"""
research/run_activation_experiment.py - paired same-seed experiment for the
BUY-SIDE ACTIVATION REVIEW.

READ-ONLY RESEARCH HARNESS ONLY. NO production code is modified. The
experiment measures what happens when the implemented evaluator
(src/coord/evaluation.py, used EXACTLY as it exists) receives LIMITED
BUY-side authority.

Authority model (the ONLY authority tested - a veto):
  at each h0 the evaluator's candidate_set + evaluate_action produce a
  verdict map for the day's candidate purchases. When the legacy agent
  (src/economy.py, unchanged) later emits a BUY order for a candidate the
  evaluator judges DO_NOTHING beyond its measured band
  (legal and net + band < 0), the order is removed (vetoed).
  BUY / AMBIGUOUS / illegal / unmeasured / any non-BUY order: the legacy
  order stands unchanged (the legacy path is the safe fallback).
  HIRE and BUY_LAND orders are NEVER touched.

Baseline arm:  overlay OFF (pure production agent, COORD_LAYER advisory)
Candidate arm: overlay ON  (same production agent + the veto authority)

Metrics per seed (paired): reward, action-stream deltas, veto log with full
decision attribution, verdict distribution, purchases/sells by commodity,
cash/shed/herd trajectories, escape-risk days, terminal inventory, runtime.
"""

import os
import sys
import time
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
from src.coord.evaluation import candidate_set, evaluate_action, ActionCandidate

from src.main import agent_function

SEEDS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
OUT_DIR = os.path.join(_HERE, 'output')
os.makedirs(OUT_DIR, exist_ok=True)

BUY_PRODUCTS = ('WHEAT', 'FERTILIZER')
TRACKED = ('BUY_ANIMAL', 'BUY_SEED', 'BUY_PRODUCT', 'BUY_LAND', 'HIRE')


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


class Arm:
    def __init__(self, overlay):
        self.overlay = overlay
        self.timings = []
        self.stream = []          # [(day, hour, market orders as emitted)]
        self.vetoes = []          # [{day, hour, order, attribution}]
        self.verdict_counts = {}  # {recommend: n} over all evaluated days
        self.verdict_by_day = {}  # {day: {recommend: n}}
        self.fail_open = 0
        self.escape_days = set()
        self.herd_by_day = {}
        self.shed_by_day = {}
        self.money_by_day = {}
        self.buys_by_day = {}     # {day: {item: qty}}
        self.sells_by_day = {}    # {day: {item: qty}}
        self.last_obs = None
        self._day = None
        self._state = None
        self._reg = None
        self._proj = None
        self._verdicts = {}

    def wrapped(self, obs):
        t0 = time.perf_counter()
        action = agent_function(obs)
        day = obs.get('day', 0)
        hour = obs.get('hour', 0)
        market = action.get('market', [])

        if self.overlay:
            if hour == 0:
                try:
                    reg = get_registry()
                    state = build_economic_state(obs, reg)
                    proj = build_projection(state, reg)
                    verdicts = {}
                    for cand in candidate_set(state, reg, proj):
                        verdicts[(cand.kind, cand.item)] = evaluate_action(
                            state, reg, proj, cand)
                    self._day, self._state = day, state
                    self._reg, self._proj = reg, proj
                    self._verdicts = verdicts
                    counts = {'BUY': 0, 'DO_NOTHING': 0, 'AMBIGUOUS': 0}
                    for v in verdicts.values():
                        counts[v.recommend] = counts.get(v.recommend, 0) + 1
                    self.verdict_counts['BUY'] = self.verdict_counts.get('BUY', 0) + counts['BUY']
                    self.verdict_counts['DO_NOTHING'] = self.verdict_counts.get('DO_NOTHING', 0) + counts['DO_NOTHING']
                    self.verdict_counts['AMBIGUOUS'] = self.verdict_counts.get('AMBIGUOUS', 0) + counts['AMBIGUOUS']
                    self.verdict_by_day[day] = counts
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
                key = (c.kind, c.item)
                v = verdicts.get(key)
                if v is None and self._day == day and self._state is not None:
                    try:
                        v = evaluate_action(self._state, self._reg,
                                            self._proj, c)
                        verdicts[key] = v
                    except Exception:
                        v = None
                if (v is not None and v.legal
                        and v.recommend == 'DO_NOTHING'
                        and v.net_value + v.risk_band < 0):
                    self.vetoes.append({
                        'day': day, 'hour': hour, 'order': list(o),
                        'recommend': v.recommend, 'net': round(v.net_value, 2),
                        'band': round(v.risk_band, 2),
                        'branch_buy': round(v.branch_buy, 2),
                        'branch_nothing': round(v.branch_nothing, 2),
                        'branch_diff': round(v.branch_diff, 2),
                        'direct': round(v.direct_cost, 2),
                        'capital': round(v.capital_cost, 2),
                        'labor': round(v.labor_cost, 2),
                        'capacity': round(v.capacity_cost, 2),
                        'downstream': round(v.downstream_effects, 2),
                        'reason': v.reason,
                    })
                else:
                    kept.append(o)
            action['market'] = kept

        # ---------- metrics (both arms, from the REAL observation) ----------
        me = obs.get('farms', [{}])[obs.get('player', 0)]
        private = obs.get('private', {})
        shed = private.get('shed', {})
        tiles = me.get('tiles', [])
        herd = sum(1 for row in tiles for t in row
                   if isinstance(t, dict) and t.get('kind') == 'ANIMAL')
        risk = sum(1 for row in tiles for t in row
                   if isinstance(t, dict) and t.get('kind') == 'ANIMAL'
                   and t.get('consecutive_unfed', 0) >= 1)
        self.money_by_day[day] = me.get('money', 0)
        self.shed_by_day[day] = sum(shed.values()) if shed else 0
        self.herd_by_day[day] = herd
        if risk > 0:
            self.escape_days.add(day)
        bd = self.buys_by_day.setdefault(day, {})
        sd = self.sells_by_day.setdefault(day, {})
        for o in action.get('market', []):
            if not o:
                continue
            if o[0] == 'BUY_ANIMAL':
                bd['BUY_ANIMAL:' + o[1]] = bd.get('BUY_ANIMAL:' + o[1], 0) + o[2]
            elif o[0] == 'BUY_SEED':
                bd['BUY_SEED:' + o[1]] = bd.get('BUY_SEED:' + o[1], 0) + o[2]
            elif o[0] == 'BUY_PRODUCT':
                bd['BUY_PRODUCT:' + o[1]] = bd.get('BUY_PRODUCT:' + o[1], 0) + o[2]
            elif o[0] == 'SELL':
                sd[o[1]] = sd.get(o[1], 0) + o[2]
        self.stream.append((day, hour, [list(o) for o in action.get('market', [])]))
        self.last_obs = obs
        self.timings.append(time.perf_counter() - t0)
        return action

    def summary(self):
        buys_total = {}
        for bd in self.buys_by_day.values():
            for k, v in bd.items():
                buys_total[k] = buys_total.get(k, 0) + v
        sells_total = {}
        for sd in self.sells_by_day.values():
            for k, v in sd.items():
                sells_total[k] = sells_total.get(k, 0) + v
        return {
            'mean_step_ms': round(sum(self.timings) / len(self.timings) * 1000.0, 3)
            if self.timings else 0.0,
            'verdict_counts': self.verdict_counts,
            'vetoes': len(self.vetoes),
            'fail_open': self.fail_open,
            'buys_total': buys_total,
            'sells_total': sells_total,
            'escape_days': sorted(self.escape_days),
            'money_day0': self.money_by_day.get(0),
            'money_last': self.money_by_day.get(max(self.money_by_day, default=0)),
            'shed_last': self.shed_by_day.get(max(self.shed_by_day, default=0)),
            'herd_last': self.herd_by_day.get(max(self.herd_by_day, default=0)),
        }

    def terminal_inventory(self):
        private = (self.last_obs or {}).get('private', {})
        return {
            'shed': private.get('shed', {}),
            'seeds': private.get('seeds', {}),
        }


def run_seed(seed, overlay):
    coord_cfg.COORD_LAYER = True
    coord_cfg.COORD_BUY = False
    get_registry().reset()
    arm = Arm(overlay)

    def wrapped(obs):
        return arm.wrapped(obs)

    env = make('kaggriculture',
               configuration={'episodeSteps': 720, 'seed': seed}, debug=False)
    env.run([wrapped, 'starter'])
    return arm, env


def stream_delta(stream_a, stream_b):
    n = min(len(stream_a), len(stream_b))
    diff = 0
    for i in range(n):
        if stream_a[i][:2] != stream_b[i][:2] or stream_a[i][2] != stream_b[i][2]:
            diff += 1
    return diff


def main():
    print('ACTIVATION EXPERIMENT - paired same-seed, veto authority only')
    print('baseline: overlay OFF | candidate: overlay ON (evaluator as-is)')
    rows = []
    arms_b = []
    for seed in SEEDS:
        arm_a, env_a = run_seed(seed, overlay=False)
        arm_b, env_b = run_seed(seed, overlay=True)
        arms_b.append(arm_b)
        ra = env_a.state[0]['reward']
        rb = env_b.state[0]['reward']
        sa, sb = arm_a.summary(), arm_b.summary()
        delta = stream_delta(arm_a.stream, arm_b.stream)
        rows.append({
            'seed': seed,
            'reward_a': ra, 'reward_b': rb, 'delta': round(rb - ra, 2),
            'stream_delta_steps': delta,
            'vetoes': sb['vetoes'],
            'verdicts': sb['verdict_counts'],
            'buys_a': sa['buys_total'], 'buys_b': sb['buys_total'],
            'sells_a': sa['sells_total'], 'sells_b': sb['sells_total'],
            'escape_days_a': sa['escape_days'], 'escape_days_b': sb['escape_days'],
            'money_last_a': sa['money_last'], 'money_last_b': sb['money_last'],
            'shed_last_a': sa['shed_last'], 'shed_last_b': sb['shed_last'],
            'herd_last_a': sa['herd_last'], 'herd_last_b': sb['herd_last'],
            'term_a': arm_a.terminal_inventory(),
            'term_b': arm_b.terminal_inventory(),
            'step_ms_a': sa['mean_step_ms'], 'step_ms_b': sb['mean_step_ms'],
            'fail_open': sb['fail_open'],
        })
        print('seed %2d | reward A %6d B %6d d %+7.1f | stream-delta %3d | vetoes %2d | verdicts %s' % (
            seed, ra, rb, rb - ra, delta, sb['vetoes'], sb['verdict_counts']))
        if arm_b.vetoes:
            for v in arm_b.vetoes[:4]:
                print('    veto d%d h%d %s -> net %.1f band %.1f' % (
                    v['day'], v['hour'], v['order'], v['net'], v['band']))

    with open(os.path.join(OUT_DIR, 'activation_matrix.json'), 'w') as f:
        json.dump(rows, f, indent=1, default=str)
    all_vetoes = []
    for seed, arm_b in zip(SEEDS, arms_b):
        all_vetoes.extend({'seed': seed, **v} for v in arm_b.vetoes)
    with open(os.path.join(OUT_DIR, 'activation_veto_log.json'), 'w') as f:
        json.dump(all_vetoes, f, indent=1, default=str)
    print('\nresults -> research/output/activation_matrix.json')
    print('attribution -> research/output/activation_veto_log.json (%d vetoes)' % len(all_vetoes))


if __name__ == '__main__':
    main()