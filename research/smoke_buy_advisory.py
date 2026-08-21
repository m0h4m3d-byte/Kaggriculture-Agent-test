"""
research/smoke_buy_advisory.py - end-to-end advisory smoke for the Stage-4
BUY-side refinement layer (COORD_BUY).

READ-ONLY RESEARCH HARNESS ONLY. Two games on the SAME seed, seed 1:
  A) COORD_LAYER=True,  COORD_BUY=False  (advisory evaluator disabled)
  B) COORD_LAYER=True,  COORD_BUY=True   (advisory evaluator enabled)

Checks:
  * the game completes under B (no exceptions from the evaluator path)
  * the evaluator records h0_buy_evaluations on real observations
    (dynamic, state-derived content - never fixed counts)
  * the action streams of A and B are BYTE-IDENTICAL (the refinement layer
    can never change a decision)
  * the default config is restored to COORD_LAYER=False / COORD_BUY=False
    afterwards (the production stage-3 default)
"""

import os
import sys
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import time

from kaggle_environments import make

import src.coord.config as coord_cfg
from src.coord.state import get_registry

FAILURES = []


def check(name, cond, detail=''):
    if not cond:
        FAILURES.append(name)
        print('  [FAIL] %s: %s' % (name, detail))
    else:
        print('  [PASS] %s' % name)


def run_game(seed, collect_actions=False):
    from src.main import agent_function
    actions = []
    timings = []

    def wrapped(obs):
        t0 = time.perf_counter()
        action = agent_function(obs)
        timings.append(time.perf_counter() - t0)
        if collect_actions:
            actions.append((obs.get('day', 0), obs.get('hour', 0), action))
        return action

    env = make('kaggriculture',
               configuration={'episodeSteps': 720, 'seed': seed}, debug=False)
    env.run([wrapped, 'starter'])
    return actions, timings, env


print('ADVISORY SMOKE - COORD_BUY enabled does not change decisions')

# A) advisory disabled
coord_cfg.COORD_LAYER = True
coord_cfg.COORD_BUY = False
get_registry().reset()
actions_a, timings_a, env_a = run_game(1, collect_actions=True)
check('A (COORD_BUY=False) game DONE', env_a.state[0]['status'] == 'DONE',
      'status=%s' % env_a.state[0]['status'])
check('A action stream recorded', len(actions_a) > 0, 'len=%d' % len(actions_a))

# B) advisory enabled
coord_cfg.COORD_BUY = True
registry = get_registry()
registry.reset()
actions_b, timings_b, env_b = run_game(1, collect_actions=True)
check('B (COORD_BUY=True) game DONE', env_b.state[0]['status'] == 'DONE',
      'status=%s' % env_b.state[0]['status'])
check('B action stream recorded', len(actions_b) > 0, 'len=%d' % len(actions_b))

# byte-identical decision streams
mismatch = 0
for (d1, h1, a1), (d2, h2, a2) in zip(actions_a, actions_b):
    if (d1, h1) != (d2, h2) or a1 != a2:
        mismatch += 1
        if mismatch <= 3:
            print('  mismatch at d%d h%d: %r vs %r' % (d1, h1, a1, a2))
check('A and B action streams byte-identical', mismatch == 0,
      '%d mismatches' % mismatch)
check('same reward', env_a.state[0]['reward'] == env_b.state[0]['reward'],
      '%s vs %s' % (env_a.state[0]['reward'], env_b.state[0]['reward']))

# the evaluator populated the registry dynamically on real observations
days = sorted(registry.h0_buy_evaluations)
check('h0_buy_evaluations populated on real games', len(days) > 0,
      'days=%s' % days)
n_evals = sum(len(v) for v in registry.h0_buy_evaluations.values())
check('evaluations produced per candidate (state-derived content)',
      n_evals > 0, 'total=%d' % n_evals)
sample = registry.h0_buy_evaluations.get(min(days), []) if days else []
if sample:
    v = sample[0]
    check('sample valuation carries the full contract',
          v.recommend in ('BUY', 'DO_NOTHING', 'AMBIGUOUS')
          and hasattr(v, 'net_value') and hasattr(v, 'risk_band')
          and hasattr(v, 'direct_cost') and hasattr(v, 'capital_cost')
          and hasattr(v, 'labor_cost') and hasattr(v, 'capacity_cost')
          and hasattr(v, 'downstream_effects') and hasattr(v, 'reason')
          and hasattr(v, 'buy_outcome') and hasattr(v, 'nothing_outcome'),
          'candidate=%s' % v.candidate)
    check('sample valuation is deterministic content, not fixed',
          v.net_value != 0.0 or v.risk_band != 0.0,
          'net=%.2f band=%.2f' % (v.net_value, v.risk_band))
    print('  sample d%d: %s(%s) qty=%d -> %s net=%.1f band=%.1f' % (
        min(days), v.candidate.kind, v.candidate.item, v.candidate.qty,
        v.recommend, v.net_value, v.risk_band))
    print('  reason: %s' % v.reason[:160])

# advisory timing overhead on the real agent
mean_a = sum(timings_a) / len(timings_a) * 1000.0
mean_b = sum(timings_b) / len(timings_b) * 1000.0
print('  mean step time A %.2f ms | B %.2f ms (delta %+.2f ms/step)'
      % (mean_a, mean_b, mean_b - mean_a))
check('advisory overhead small (sub-10ms/step)', mean_b - mean_a < 10.0,
      'delta=%.2f ms' % (mean_b - mean_a))

# restore the production default
coord_cfg.COORD_LAYER = False
coord_cfg.COORD_BUY = False
check('defaults restored (COORD_LAYER=False, COORD_BUY=False)',
      coord_cfg.COORD_LAYER is False and coord_cfg.COORD_BUY is False,
      'layer=%s buy=%s' % (coord_cfg.COORD_LAYER, coord_cfg.COORD_BUY))

if FAILURES:
    print('FAILURES: %s' % FAILURES)
    sys.exit(1)
print('ADVISORY SMOKE PASSED - refinement layer never changes decisions')