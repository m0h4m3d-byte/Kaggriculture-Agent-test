# Phase 7.1A.1 — Evidence Integrity Audit

**Status:** READ-ONLY audit of `research/output/p7_evidence.json` (no `src/` changes, no V, no ranking)

## Coverage
- Expected: 54 (6 seeds × 9 days)
- Actual: 48
- Missing: 6 — reason: day 29 absent in all seeds — instrumentation records EOD 0..27 only (720 steps = 30*24, but EOD 29 would be after final turn; no EOD entry). Reproducible: p7_cf_results.json base eod keys stop at 27.
- Per-seed present: {3: [0, 7, 13, 17, 19, 22, 25, 27], 6: [0, 7, 13, 17, 19, 22, 25, 27], 12: [0, 7, 13, 17, 19, 22, 25, 27], 15: [0, 7, 13, 17, 19, 22, 25, 27], 17: [0, 7, 13, 17, 19, 22, 25, 27], 21: [0, 7, 13, 17, 19, 22, 25, 27]}
- Per-seed missing: {3: [29], 6: [29], 12: [29], 15: [29], 17: [29], 21: [29]}

## Per-field classification

| Field | Source | Class | Threshold | Type | Leakage | Causality |
|---|---|---|---|---|---|---|
| A.money_h0 | p7_cf_results.json:steps[day,0,money] | OBSERVED | none | n/a | no — hour 0 before actions of day | observed only |
| A.prices_h0 | p7_cf_results.json:prices0[day] | OBSERVED | none | n/a | no | observed market state |
| A.shed_EOD_prev / crops_EOD_prev / animals_prev / unfed_prev / hands_prev | p7_cf_results.json:eod[day-1] | OBSERVED | none | n/a | no — uses day-1, not day outcome | observed state at decision time |
| A.remaining_turns | derived: (29-day)*24 | DERIVED | none | game rule (30 days) | no | deterministic horizon |
| A.field_capacity_prev | game rule: 25 tiles per quadrant, but unlocked quadrants not in telemetry | INFERRED | 25 assumed Q1 only | INFERENCE — not observed per-state; assumes no land buy yet | no | insufficient for binding — needs per-state unlocked_quadrants |
| A.seeds_inventory | not in p7 telemetry | UNKNOWN | none | n/a | no | blocks feasibility; cannot claim binding without it |
| B.shed_EOD / crops_EOD / animals / unfed / hands | p7_cf_results.json:eod[day] | OBSERVED outcome | none | n/a | B isolated from A/C by construction — never used to build A/C | observed outcome only |
| B.reward_final | p7_cf_results.json:reward (final money) | OBSERVED outcome | none | n/a | B only — not in A/C | final outcome, not per-decision causal |
| C.hist_prices 5d / hist_money 5d | derived: filter prices0/steps where day<d | DERIVED | window 5 chosen for audit convenience | audit param — not used for decision | no — strictly day<d, verified | derivable estimators, not yet estimators |
| D.delta_reward/crops/shed/hands/unfed per arm | derived: p7[seed][arm].eod[day] - p7[seed][base].eod[day] | DERIVED counterfactual | none | n/a | D is validation only — never feeds A/C/V | observed result of forced policy, not proof of optimal action |
| E.shed_capacity occupancy/utilization | observed: sum(shed_EOD) vs capacity 100 (game rule) | OBSERVED + DERIVED | bottleneck flagged at >=90 (audit heuristic) | INFERENCE — 90 is not game rule; game discards >100 at EOD | no | observed constraint only — not binding, not causal (overflow may be consequence of bad sell timing) |
| E.field_capacity planted_tiles | observed: sum(crops_EOD) | OBSERVED + DERIVED | bottleneck at >=45 | INFERENCE — 45 not game rule; true capacity depends on unlocked quadrants | no | observed constraint only |
| E.cash bottleneck money<1000 | observed money_h0 | OBSERVED + INFERRED threshold | 1000 | INFERENCE — approx next_land_cost, not per-state measured | no | observed only |
| E.remaining_turns bottleneck day>=27 | derived remaining | DERIVED + INFERRED threshold | 27 | INFERENCE — LIQUIDATE_DAY=27 is game config but binding depends on crop maturity | no | observed horizon pressure only |
| E.workers / sell_capacity_queue / seeds_feed / maturity / animal / movement / market | not in p7 at decision-critical granularity | UNKNOWN | none | n/a | no | blocks binding/causal claim |

## Thresholds
- Inferred (must not enter V until proven binding): 5 — A.field_capacity_prev, E.shed_capacity occupancy/utilization, E.field_capacity planted_tiles, E.cash bottleneck money<1000, E.remaining_turns bottleneck day>=27
- Game-fact thresholds: 0 (none of the 90/45/1000/27 are pure facts)

## Leakage
- Verified: A uses eod[day-1] and steps day,0; C uses day<d filter; B/D never referenced when building A/C (code: p7_economic_evidence.py lines 70-90). No future outcome leaks into decision-time.

## SELL coverage
- Instrumented seeds: ['6', '12', '15', '17']
- Granularity: instrumented data has per-turn executed per item where trade occurred (sparse), not dense per-turn for all 720 turns
- Overflow semantics: overflow = EOD discard when shed occupancy >100 after DROP; not per-turn queue reject. Distinct from sell queue cap (10/turn). 116 events are EOD overflows, not queue rejects.
- Missing: seeds 3,21 have no instrumented trace; per-tile state and per-worker path not in either telemetry; per-turn queue depth not explicitly logged

## Contradictions
- - Count 48 vs 54: not an error — day 29 missing in all seeds (telemetry stops at EOD 27). Expected 54 if telemetry covered 0..29 inclusive; actual 48 is correct given source.
- No other internal contradictions: per-seed missing pattern identical (day 29 only), so coverage is uniform and reproducible.

## Sufficiency
- Sufficient for: ['observing that a resource is near a limit (observed constraint)']
- Insufficient for: ['proving a constraint is binding (needs feasibility: can the agent actually not plant/harvest/sell due to it?)', 'proving a constraint is causal bottleneck (needs marginal value: ΔReward if relaxed — requires counterfactual with that constraint alone relaxed)', 'computing defensible V (needs per-tile state, executed price, worker demand, seed inventory — all UNKNOWN above)']
- Next instrumentation: ['per-tile GameState tiles (planted_day, watered_today, yield_units, consecutive_unwatered)', 'per-turn executed SELL qty + realized price + queue depth (turn_meta dense)', 'per-turn task queue from planner (water/harvest/plant/feed precedence) + worker positions for path cost', 'unlocked_quadrants and seed/feed inventory at hour 0']

## Model comparison
- Keep A/B/C competing — no assumption that C is correct.

## Verdict
- PASS with gaps — evidence table is internally consistent and leak-free, but 5 UNKNOWNs block binding/causal claims and defensible V. No threshold should enter V/ranking until proven binding.
