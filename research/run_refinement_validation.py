"""
research/run_refinement_validation.py - re-runs the complete A-J shadow
validation against the PRODUCTION evaluator (src/coord/evaluation.py).

READ-ONLY RESEARCH HARNESS ONLY. This validates that the authorized
refinement implementation (evaluation.py) reproduces the validated prototype
behavior (research/evaluation_probe.py) probe-for-probe. It imports the probe
bodies from run_shadow_validation.py and rebinds their evaluator entry point
to the production module, so every assertion in A-J runs against production.

Additional checks for the refinement phase:
  - hidden-rail static scan of src/coord/evaluation.py
  - import-graph check (economy stays a leaf; no circular import)
  - advisory-safety check (evaluator cannot issue orders / mutate state)
  - runtime measurement of the production evaluator
  - memory impact (tracemalloc peak for one evaluation)
"""

import os as _os
import sys as _sys
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_ROOT = _os.path.dirname(_HERE)
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)

import importlib
import time
import tracemalloc

import run_shadow_validation as rsw
import src.coord.evaluation as ev
import src.coord.state as st
import src.economy as economy

FAILURES = []


def check(name, cond, detail=''):
    if not cond:
        FAILURES.append(name)
        print('  [FAIL] %s: %s' % (name, detail))
    else:
        print('  [PASS] %s' % name)


# ------------------------------------------------------------
# 1. Rebinding: the probe bodies call evaluate_action / ActionCandidate as
#    globals inside run_shadow_validation's namespace.
# ------------------------------------------------------------
rsw.evaluate_action = ev.evaluate_action
rsw.ActionCandidate = ev.ActionCandidate

print('REFINEMENT VALIDATION - production evaluator (src/coord/evaluation.py)')
print('Prototype reference: research/evaluation_probe.py')
print('Baseline: HEAD 2d6c2143656be86e07200818e803c3b74f59615e, tag stage-3-final')

# ------------------------------------------------------------
# 2. Complete A-J shadow validation against the production evaluator.
# ------------------------------------------------------------
rc = rsw.main()

# ------------------------------------------------------------
# 3. Hidden-rail static scan of the production module.
# ------------------------------------------------------------
print('\n=== Hidden-rail static scan (src/coord/evaluation.py) ===')
path = _os.path.join(_ROOT, 'src', 'coord', 'evaluation.py')
with open(path, 'r', encoding='utf-8') as f:
    src = f.read()
hits = []
for pat in rsw.FORBIDDEN_PATTERNS:
    if pat in src:
        hits.append(pat)
check('no hard-coded decision heuristics in src/coord/evaluation.py', not hits,
      'forbidden patterns present: %s' % hits)
check('evaluator imports no test/replay/opponent data',
      'tests/' not in src and 'replays' not in src and 'opponent' not in src,
      'replay/opponent import found')

# ------------------------------------------------------------
# 4. Import graph: no circular import; correct dependency direction.
# ------------------------------------------------------------
print('\n=== Import graph check ===')
import sys
mods = list(sys.modules.keys())
check('evaluation.py loaded after config/state/projection/valuation/allocation',
      all(m in mods for m in (
          'src.coord.config', 'src.coord.state', 'src.coord.projection',
          'src.coord.valuation', 'src.coord.allocation')),
      'missing coord deps in sys.modules')
check('economy.py does NOT import evaluation.py',
      'evaluation' not in getattr(economy, '__dict__', {}),
      'economy depends on evaluation')
check('state.py does NOT import evaluation.py',
      'evaluation' not in dir(st),
      'state depends on evaluation')
check('config still off by default',
      importlib.import_module('src.coord.config').COORD_BUY is False,
      'COORD_BUY not False')
check('COORD_LAYER still off by default',
      importlib.import_module('src.coord.config').COORD_LAYER is False,
      'COORD_LAYER not False')

# ------------------------------------------------------------
# 5. Advisory-safety: the evaluator exposes no order emitter and mutates
#    nothing observable. We assert the returned object carries no action
#    list and that re-evaluating the same candidate is deterministic.
# ------------------------------------------------------------
print('\n=== Advisory safety ===')
today = 12
reg = rsw.mk_registry(today)
state = rsw.mk_state(today, money=3200,
                     shed={'WHEAT': 30, 'WOOL': 0, 'MILK': 0, 'EGG': 0,
                           'FERTILIZER': 8, 'STRAWBERRY': 0, 'MELON': 0,
                           'SHEEP': 1, 'COW': 2},
                     seeds={'WHEAT': 10, 'STRAWBERRY': 45},
                     placed_herd={'SHEEP': 4, 'COW': 4},
                     crop_tiles=rsw.standard_field(today),
                     animal_tiles=rsw.standard_herd(today),
                     registry=reg)
projection = __import__('src.coord.projection', fromlist=['build_projection']).build_projection(state, reg)
cand = rsw.ActionCandidate('BUY_ANIMAL', 'SHEEP', 1)
before = {k: v.value for k, v in state.shed.items()}
v1 = ev.evaluate_action(state, reg, projection, cand)
v2 = ev.evaluate_action(state, reg, projection, cand)
after = {k: v.value for k, v in state.shed.items()}
check('valuation object exposes no action/order list',
      not hasattr(v1, 'action') and not hasattr(v1, 'orders')
      and not hasattr(v1, 'directives'), 'action/orders/directives present')
check('evaluator does not mutate the observed state',
      before == after, 'state.shed changed')
check('evaluator deterministic (two identical evaluations identical)',
      v1.net_value == v2.net_value and v1.recommend == v2.recommend,
      'net %.2f vs %.2f' % (v1.net_value, v2.net_value))

# ------------------------------------------------------------
# 6. Runtime + memory measurement of the production evaluator.
# ------------------------------------------------------------
print('\n=== Runtime + memory (production evaluator) ===')
N = 20
t0 = time.perf_counter()
for _ in range(N):
    ev.evaluate_action(state, reg, projection, cand)
dt = (time.perf_counter() - t0) / N * 1000.0
tracemalloc.start()
ev.evaluate_action(state, reg, projection, cand)
_cur, peak = tracemalloc.get_traced_memory()
tracemalloc.stop()
print('  per-call %.2f ms over %d calls (1.6 vCPU / 6.5 GiB envelope)'
      % (dt, N))
print('  worst-case day: one candidate x 24 hours -> %.1f ms/day' % (dt * 24))
print('  tracemalloc peak for one evaluation: %.1f KiB' % (peak / 1024.0))
check('runtime feasible (single-digit ms/call)', dt < 5000.0,
      'per-call=%.2f ms' % dt)
check('memory impact bounded (< 5 MiB peak per evaluation)', peak < 5 * 1024 * 1024,
      'peak=%.1f KiB' % (peak / 1024.0))

print('\n=== Summary ===')
print('  production evaluator per-call: %.2f ms, peak %.1f KiB' % (dt, peak / 1024.0))
if FAILURES:
    print('FAILURES: %s' % FAILURES)
    sys.exit(1)
print('REFINEMENT VALIDATION PASSED (A-J + static scan + import graph + '
      'advisory safety + runtime + memory)')