# Phase 5D — M1 WHEAT Decision-Impact Shadow Validation

**Status:** `VALIDATION COMPLETE — ANSWER: $0 PROVABLY RECOVERABLE`
**Mode:** shadow-only. src/tests untouched; COORD_* all False (asserted each run).
**Harness:** `research/run_m1_wheat_shadow.py` re-runs the plain agent per seed
(6/12/15/17) and, at the exact 16 Phase-5C (seed, day) h0 moments, evaluates the
WHEAT BUY_SEED candidate under BOTH the production module and an in-memory
shadow module identical except the M1 fix.

**Shadow patch scope (verified by asserts):** exactly TWO literals, both
hypothetical CROP-tile constructions, changed to the env-faithful rule
`0 if ongoing else 1` (kaggriculture.py L210):
  1. `_do_state_derived_planting_day` (evaluation.py L376, branch-sim planting)
  2. `_derive_effects` BUY_SEED tile (evaluation.py L429, candidate projection)
The ANIMAL literal (L606) correctly stays 0. Prices/labor/risk-policy/schedules
untouched. Spot check: `_plant_schedule` WHEAT [(15,0)]->[(15,1)]; MELON
[(22,4)]->[(22,5)].

**Integrity gates: ALL PASS**
- Parity 4/4: rewards 80705/76742/76664/58883 == plain; 0 instrumentation errors.
- Provenance 16/16: original-module nets reproduce the recorded 5C rows exactly
  (|delta| <= 1e-6).

## Results (16/16 cases)

**Decision flips DN->BUY: 0. Still AMBIGUOUS: 0. Unchanged DN: 16.**

The corrected model DID fix the projection (predicted units 0 -> 2..8, risk
band 0 -> 0..2.1) but NOT a single decision. Mechanism (measured, not guessed):
`branch_diff` stayed 0.0 in both models because the evaluator's DO_NOTHING
branch self-predicts the agent's own seed gate buying the same wheat seeds
within a simulated day (seed_plan gate, evaluation.py L701-716), producing the
same units one day later, all liquidated by SEASON_END. Buying "today" differs
from the baseline only by paying direct_cost earlier, so
net ~= -direct_cost = -80 regardless of the yield fix. In 6 cases the fix
improved net second-order (s6 d14 -89.8->-10.0; s15 d14 -100->-80;
s17 d14 -379.3->-282.0; three others +0.0) — never crossing zero.

## Ground-truth cross-check (research/check_m1_realized_planting.py)

Did the REAL agent plant wheat on {d, d+1} anyway (production timeline,
independent of the advisory row)?
- 7/16 PLANTED_ANYWAY (s15 d25/26/27; s17 d13/14/21/22)
- 1/16 covered within 2 days (s17 d20 via d21-22)
- 9/16 GAP: no wheat planted within +/-2 days (s6 d13/14; s12 d15; s15 d14;
  s17 d16/17/18/19) — the production agent's own gates did not plant there
  either (post-d11 wheat stops except late s15/s17 bursts).

## The answer to the Phase-5D question

> If we fix WHEAT yield_units 0 -> 1 in the evaluator, how much economic harm
> is PROVABLY recoverable?

**$0.00 — none of it is provably recoverable through this fix.**

Tally (requested aggregates):
- Total theoretical upper bound (5C ceiling): $5,475.1
- DN -> BUY decisions after correction: **0 / 16**
- Total corrected evaluator value over flips: $0 (no flips)
- Unchanged decisions despite corrected model: **16 / 16**
- Realized value provable via flips: **$0**

Why the 5C ceiling collapses (three independent confirmations):
1. The evaluator's own counterfactual baseline includes self-buy: with only
   yield_units fixed, both branches converge and every net stays negative.
   M1 is therefore a VALUATION error, not a DECISION-driving error, under the
   primitive's actual semantics.
2. In 7-8/16 cases the production agent planted the wheat anyway (its legacy
   gates, no advisor involved) — those "lost margins" never existed.
3. In the 9 GAP cases the real agent also chose not to plant; a corrected
   evaluator still advises DN there, so nothing new is executed. Whether a
   hypothetical forced buy would net positive in reality is UNPROVEN (the 5C
   realized-marginal ignored land displacement of the berry program and labor
   contention on exactly those crowded mid-season days).

## Classification (per requested buckets)
- CONFIRMED_ACTIONABLE: **0**
- VALUATION_ONLY mismatch: **16** (10 with literally zero net movement —
  branch_diff identical in both models; 6 improved numerically, none flipped)
- STILL_AMBIGUOUS: **0**

## Non-claims
- This validates ONLY the single-token M1 fix inside the advisory primitive.
- No claim about the seed-gate timing baseline itself (a separate design
  question); no correction designed; no priorities touched; gates stay OFF.
- The 5C report's M1 "decision impact" framing is superseded by this file.

## Artifacts
research/run_m1_wheat_shadow.py, research/smoke_m1_shadow.py,
research/check_m1_realized_planting.py,
research/output/m1_wheat_shadow_seed{6,12,15,17}.json,
research/output/m1_wheat_shadow_summary.json,
research/output/m1_run.log, m1_run.err, m1_smoke.log, m1_plant_check.log.
No changes to src/, tests/, or any gate/priority.
