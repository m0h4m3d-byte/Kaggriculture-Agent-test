# BUY-SIDE PLANTING FORECAST MODEL — ROOT CAUSE REPORT

**Scope:** RESEARCH-ONLY investigation of the measured-planting-rate model-form limitation
(Section 2 of the Final Activation Review: MELON d13 rate=0 → DO_NOTHING −480 vs rate>0 →
BUY +3,375; the Seed-6 false-refuse −6,638).
**Authorized by:** user (research-only; NOT activation of `COORD_BUY`).
**Author:** opencode (agent) — evidence reproduced on a live replay; **no production code,
no evaluator, no config modified during this investigation**.
**Baseline immutable HEAD:** `2d6c2143656be86e07200818e803c3b74f59615e` (tag `stage-3-final`).
**Production code examined (read-only):** `research/cf_fork/fork_eval.py`,
`src/coord/evaluation.py`, `src/coord/state.py`, `src/coord/projection.py`, `src/planner.py`,
`src/strategy.py`, `src/economy.py`, `src/coord/config.py`.
**Date:** 2026-08-20
**Status:** COMPLETE — **FINAL VERDICT: A — CORRECTABLE GENERICALLY**

---

## 1. Root Cause

The BUY-side branch model plants a seed candidate's seeds at the **measured historical
planting rate** (`registry.planting_rate(crop)`, a 3-day average of recorded plantings) instead
of at the **state-derived planting opportunity** (the acting planner's rule). On the Seed-6
trajectory the measured MELON planting rate at d13 is **0** because the last three recorded
planting days (d10, d11, d12) contained no MELON plantings (the agent's melon planting was an
early burst: d1=8, d9=5). The fork therefore projects that the 6 melon seeds the candidate
buys **will never be planted** → both branch worlds produce nothing → `branch_diff ≈ 0`,
`sales_delta = 0`, `net = −480` (= −direct) → `DO_NOTHING`.

The actual continuation **plants the purchased seeds the same day** (the env delivers BUY_SEED
the same day; the planner is in melon season at d13, has free land and the plant target is not
met): 10 MELON tiles planted on d13 (6 pre-existing + 6 bought) vs 6 tiles in the veto arm,
yielding 5 units/tile on d23, sold d24. The refusal cost **6,638 reward**.

The zero is neither a true state-derived consequence (the planner WOULD plant) nor a missing
state variable; it is an **incorrect transition model**: a historical-behavior measurement is
used as the planting intensity for a candidate that *changes* the state (adds seeds), conflating
*"the farm has not been planting crop X recently"* with *"the farm cannot plant crop X."*

### Three specific model-form errors (all in the branch sim's plant step, `fork_eval.py:315-332`)

1. **E1 — intensity = historical rate.** `n = min(seeds[crop], max(0, registry.planting_rate(crop)))`.
   When the recent rate is 0, the candidate's seeds are never planted. The rate is an
   *incomplete proxy*: its zero sometimes coincides with "no opportunity" (correct refusal;
   Seeds 2/5 melon vetoes were *positive* +2,533/+1,545) and sometimes with "opportunity missed
   by measurement" (Seed 6, −6,638). The rate alone cannot distinguish the two.
2. **E2 — planting begins at `today+1`, never `today`.** The branch loop starts at
   `today + 1` (`fork_eval.py:295`) and `_derive_effects` BUY_SEED also uses `d = today + 1`
   (`evaluation.py:305`). The env delivers BUY_SEED **same-day** and the planner plants the same
   day (proven empirically, §5). For a crop whose last usable day is `today` (MELON d13 via
   season; STRAWBERRY d19, WHEAT d27 via maturity), a today+1 start pushes planting past the
   yield horizon → the crop is dead even when the rate is positive (§7).
3. **E3 — no season/maturity/land/target guards.** The sim's plant step plants at the rate for
   the entire remaining horizon with **no** `is_melon_season`/maturity (`day+first_yield ≤ 29`),
   free-land, or plant-target check. Under- and over-projection are both possible; on the real
   trajectories the under-projection (E1) dominates and is the material error.

The corrected fork **inherited** these from the production evaluator's `_derive_effects`
(`evaluation.py:299-333`); they are not new to the fork. The fork's own plant step re-implements
the same rate-based arithmetic.

---

## 2. Exact Failing Trajectory

Seed 6, day 13, hour 0 (the state the fork evaluated; the candidate is the legacy gate's own
`BUY_SEED MELON qty 6` order).

| Snapshot fact (h0 d13, replayed live) | Value |
|---|---|
| money | 5,764 |
| MELON seeds in inventory | 6 |
| MELON tiles on field | 5 (all planted d9; schedule (19, 5)) |
| crop tiles total | 30; animal tiles 8 |
| `planted_by_day` d10 / d11 / d12 | {WHEAT:13} / {WHEAT:5} / {STRAWBERRY:9} |
| `registry.planting_rate('MELON')` (3-day window) | **0** |
| Melon season bound (day ≤ 13) | open at d13 |
| Maturity bound (day + 10 ≤ 29) | open at d13 |
| Free tiles | ≥ 10 (the planner planted 10 MELON on d13 in the actual game) |
| Plant target (75, day ≤ 22) | not met |

The gate's melon buy cap (6) is open at d13; the order is legal (money 5,764 ≥ 480).

---

## 3. State Variables Involved

| Variable | Role | Source |
|---|---|---|
| `state.day` | gates season/maturity, sell windows, horizon | obs |
| `registry.planted_by_day` | the measured planting series → `planting_rate` (E1 input) | recorded at each h0 (`state.py:278-284`) |
| `state.seeds` | candidate qty + pre-existing seeds (the marginal input) | obs |
| `state.crop_tiles` | current plants; free-land is the complement of (plants + structures + locked) | obs |
| `state.money` | legality + cash-timing coupling | obs |
| `state.market_prices` | projected sale price of the marginal crop | obs |
| `state.shed` | terminal value + downstream coupling | obs |
| `ENV_CROPS` | first_yield_day, max_yield, max_yield_day, seed cost, ongoing | env spec (`coord/config.py:124-129`) |
| Season bounds (MELON≤13, STRAWBERRY≤22, WHEAT≤28) | planner's plant gate | strategy (`strategy.py:24-27`) |
| Maturity bound (day + first_yield_day ≤ 29) | planner's plant gate | planner (`planner.py:271`) |
| Plant target (75 / 30) | planner's plant budget | strategy (`strategy.py:98-100`) |

All are present in the observable state or the env spec. **None is missing**; the error is how
they are used (E1/E2/E3), not their absence.

---

## 4. Projection Equations / Mechanics Involved

**Measured planting rate** (`state.py:286-292`):
```
planting_rate(crop, window=3) = round( Σ planted_by_day[d][crop] over last ≤3 recorded days / len(days) )
```
On d13 the last 3 recorded days are d10–d12 → MELON total = 0 → rate = **0**.

**Fork branch sim plant step** (`fork_eval.py:315-332`), executed for `d in range(today+1, SEASON_END_DAY+1)`:
```
if seeds[crop] > 0:
    pr = registry.planting_rate(crop)          # E1: historical intensity
    n  = min(seeds[crop], max(0, pr))
    if n > 0: plant n tiles at day d; schedule yields via _plant_schedule(d, tile)
```
No season guard, no maturity guard, no free-land check, no target check (E3); earliest planting
day is `today+1` (E2). Both branch worlds run this identically; the candidate adds qty to
`seeds` in the BUY world (`_branch_initial`, `evaluation.py:435-437`).

**Net value** (identity contract):
```
branch_diff  = Δ(Σ sales) − Δ(Σ purchases) + Δ(terminal shed value)
net          = branch_diff − direct (+ labor/capacity/downstream marginal terms)
```
With rate=0 the BUY and NOTHING worlds are identical apart from the cash spent:
`branch_diff ≈ 0`, `net = −direct = −480`, `band = 0` → `DO_NOTHING` (`net − band ≤ 0`,
`net + band < 0`).

**Component that flips the verdict.** Re-running the *identical* d13 state with only the
registry's recorded MELON history changed (synthetic, same everything else):

| Registry melon history | rate | branch_diff | sales_delta | net | verdict |
|---|---|---|---|---|---|
| none in last 3 days (Seed-6 situation) | 0 | 0.0 | 0.0 | **−480.0** | DO_NOTHING |
| melon planted d10–12 | 2 | +3,992.4 | +1,996.2 | **+3,375.3** | BUY |

The single determining component is **production**: the fork's BUY branch fails to schedule ANY
melon production (E1) and, independently, would plant one day late even with a positive rate
(E2). Sales (the revenue side) are zero in the failing case; direct (−480), labor (0), capital
(0), capacity (0, no shed scarcity), downstream (0) are identical in both branches and do not
drive the flip. **The flip is entirely the planting/production projection.**

---

## 5. Actual-vs-Predicted Comparison (quantified)

Live replay, seed 6, same seed, two arms (baseline vs faithful-veto that removes exactly the
d13 `BUY_SEED MELON qty6` order):

| Metric | Baseline (order kept) | Faithful veto (order removed) | Δ (actual) | Fork prediction |
|---|---|---|---|---|
| Reward | 80,705 | 74,067 | **−6,638** | −480 (DO_NOTHING) |
| MELON planted on d13 | 10 tiles | 6 tiles | −4 tiles | 0 planted |
| MELON sold at d24 | 43 units | 23 units | −20 units | 0 units |
| d24 MELON price | 234 | 234 | — | — |

- **Fork predicted:** `branch_diff 0`, `sales_delta 0`, `net −480` → no production value.
- **Actual:** the 6-seed order added **4 plantable MELON tiles on d13**, harvested d23,
  sold d24: 20 extra melons × 234 ≈ **4,680 gross** primary revenue; the remainder of the
  ≈6,558 net effect (after the 8 neutral d28 wheat vetoes, ≈ +80) is the downstream
  cash-timing coupling the extra d24 cash buys. Total economic consequence of the refused order:
  **≈ +7,038 gross / ≈ +6,558 net** (prediction sign error and ~14× magnitude error).
- **Same-day delivery/planting proven:** only 6 MELON seeds existed at h0 d13; 10 were planted
  on d13 in the baseline arm vs 6 in the veto arm — the 4 attributable to the d13 order were
  planted **the same day** the order was placed. This refutes the `today+1` planting start (E2).

---

## 6. Economic Consequence

- **Direct, measured reward loss on Seed 6: −6,638** (the single material false-refuse in the
  faithful overlay; the other 23 genuine seed refusals across seeds 1–10 were neutral-to-positive:
  seeds 1 +100, 2 +2,533, 5 +1,545, 7 +900, 8 +70, 9 +100, 10 +400, and 0 on seeds 3/4).
- The old (pre-correction) evaluator's verdict at this state was the *opposite, equally wrong*
  refusal: `prod_net = −9,539.5` (capital term 9,059.5) — the capital explosion the corrected
  fork already removed. The corrected fork removed the capital error but retained a planting
  transition error of the same decision-class.
- The refusal pattern is **not** uniformly wrong: on Seeds 2 and 5 the fork's rate=0 refusals of
  a d13 MELON buy *saved* 2,533/1,545 (the field/season genuinely could not use the seeds). The
  historical rate therefore has real signal but is an *incomplete* condition — it cannot see
  whether land, target, season, and maturity make the seeds plantable.

---

## 7. Generalization Analysis (generic vs melon-specific)

The mechanism is **generic** to every production/planting candidate whose future value depends on
planting windows, land, maturity, or harvest timing. It is NOT melon-specific. Measured on
identical synthetic states differing ONLY in the recorded recent planting history:

| Candidate | Plantable? (real planner) | rate=0 verdict | rate>0 verdict | Model-form issue |
|---|---|---|---|---|
| MELON seed, d13 (qty6) | YES (season d13; maturity ok; land free) | DO_NOTHING **−480** | BUY **+3,375** | **E1 + E2 (material: 10-day value)** |
| STRAWBERRY seed, d19 (qty5) | YES (d19+10=29 ≤ 29) | DO_NOTHING −1,350 | DO_NOTHING −1,558 | **E2 dominates**: even rate>0 → planted d20 → yield d30 (past horizon) → dead. Missed value is small (~1 event/tile, d29). |
| WHEAT seed, d27 (qty4) | YES (d27+2=29 ≤ 29) | DO_NOTHING −40 | DO_NOTHING −40 | **E2 dominates**: planted d28 → yield d30 → dead. Small missed value (1 event, up to 6 units/tile, d29). |
| WHEAT seed, d28 (control) | NO (d28+2=30 > 29) | — | DO_NOTHING −40 | Correct refusal — the 8 d28 wheat vetoes on seed 6 are economically right (only −10 direct each). |
| SHEEP, d14 (veto premise) | YES (structure available) | BUY +2,453 | BUY +2,453 | **None**: `_placement_rate` has a floor (max(0.5,·) or 1.0 fallback, `evaluation.py:195-196`) so animals are never rate-0-stuck. Seed-6 animal verdicts are dominated by gate substitution (47/63 AMBIGUOUS), unaffected. |

**Conclusion:** the rate-as-intensity defect (E1) is a **generic forecasting deficiency** at the
season/maturity boundary of every crop; its magnitude scales with the crop's remaining value
(days from last plantable day to harvest). MELON is the extreme because its season ends early
(d13) while its value extends to d23 (10 days). STRAWBERRY/WHEAT show the same boundary failure
(E2) at d19/d27 with 1–2 days of remaining value — smaller, but the same *class* of error.
Animals are protected by the placement-rate floor (which is itself a pre-existing fixed
fallback — see §8 classification).

---

## 8. Six-Way Classification of Every Decision-Relevant Input

| Input | Class | Notes |
|---|---|---|
| Season bounds (MELON≤13, STRAWBERRY≤22, WHEAT≤28), seed_plan | 1 — legacy system rules | The ACTING POLICY (premise P). **Currently NOT used by the branch plant step** — the defect. |
| Plant target (75/30), planner crop priority (STRAWBERRY>MELON>WHEAT), maturity guard (day+first_yield≤29) | 1 — legacy system rules | Same — part of the premise, unused by the plant step. |
| `ENV_CROPS` (seed cost, first_yield_day, max_yield, max_yield_day, ongoing), `ENV_ANIMALS`, `SEASON_END_DAY=29` | 2 — implicit structural facts (env spec) | Used for yield scheduling. Same-day BUY delivery is a Class-2 market fact the seed branch ignores (E2). |
| `registry.planting_rate`, `_placement_rate` measurements | 3 — conditional state rules (measured) | The rate is a valid *measurement*; using it as the planting *intensity for a state-changing candidate* is the model-form error. |
| `_placement_rate` floor (0.5) / 1.0 no-data fallback | **4 — parameterized rule with a fixed floor (pre-existing, pre-dates this review)** | Honest classification: a mild fixed growth assumption already in production. It protects animals but is not state-derived; flag for the revalidation. |
| Step value, labor saturation, band calibration, projected prices | 4 — parameterized rules (measured per-game) | Not decision-determining constants; measured. |
| net, band, verdict | 5 — advisory output | Output only; no authority. |
| Fixed decision heuristics (caps, cutoffs, seed-specific rules, `one_recent`) | **6 — none found** | 0 hits (§9). |

**No new Class-6 parameter is introduced by this report.** The proposed fix (§10) uses Class-1
(the acting planner's own rule) + Class-2 (env facts), applied identically in both branches.

---

## 9. Hidden-Rail Audit

Static scan of `research/cf_fork/fork_eval.py` (re-run this session) — **0 hits** on every
forbidden literal: `one_recent`, `seed38`, `leaderboard`, `opponent`, fixed sheep caps, day
cutoffs, fixed backlog/commodity limits, `random/time/datetime` imports, state/registry
mutation, order/market emission. No MELON/Seed-6 special case exists (the failing verdict is
emergent from the generic rate). The only numeric comparisons are the verdict rule
`net−band>0` / `net+band<0`. The pre-existing placement floor (§8) is the only fixed growth
assumption anywhere in the evaluated path; it is flagged, not newly introduced.

---

## 10. Candidate Generic Fixes (proposed, NOT implemented)

**Fix 1 (correct, generic, premise-faithful) — state-derived planting step.** Replace the
historical-rate intensity in the branch sim's plant step (`fork_eval.py:315-332`) with the
acting planner's own rule, derived from state + env mechanics:
```
for each day d from today (same-day arrival) to SEASON_END_DAY:
    for crop in (priority order used by the planner):
        if not season_open(crop, d): continue            # strategy.is_*_season
        if day + ENV_CROPS[crop].first_yield_day > LAST_PLAYABLE_DAY: continue  # maturity guard
        n = min(seeds[crop], free_tiles(d), target_remaining(d))
        plant n tiles at day d
```
Applied **identically in both branches** (the premise P is shared); the candidate's seeds are
the only difference between worlds. This is Class-1 + Class-2 (the premise + env facts), requires
no new parameter, and is **generic** across MELON/STRAWBERRY/WHEAT.

**Fix 2 (subsumed by Fix 1) — same-day planting start.** The candidate's seeds arrive same-day
(proven, §5); planting must be schedulable from `today`, not `today+1`. This alone rescues
last-usable-day crops even at rate=0.

**Interim (no code change) — AMBIGUOUS at the boundary class.** For a seed candidate with an
open season+maturity window and free land but measured rate=0, the model structurally cannot
distinguish "no opportunity" from "unmeasured opportunity"; return AMBIGUOUS (premise unchanged,
gate continues) instead of a confident DO_NOTHING. This is the §12 fallback until Fix 1 lands.

**Explicitly excluded (constraint 10):** no planting-rate floor, no fixed rate, no fixed growth
assumption, no fallback that changes decisions. Fix 1 is none of these — it is the premise.

---

## 11. Risks of Each Fix

**Fix 1 risks.**
- *Over-projection when the field is full:* mitigated by the free-tiles and target-remaining
  checks (the real planner is bounded by both). Must use CURRENT free tiles, not the historical
  rate, and not a target that ignores the existing field.
- *Labor not binding in the sim:* the sim's plant step is not labor-gated (it records marginal
  labor cost instead). If labor were the binding constraint, Fix 1 could over-value a large
  planting. Mitigation: the marginal labor term (measured execution/saturation) is already
  charged; the cross-commodity validation (§14) must verify no crop's verdict flips purely on
  planting volume.
- *Planner-priority approximation:* the sim must mirror the planner's crop priority and wheat
  zone order, else the marginal crop mix diverges. Mitigation: reuse `planner.collect_jobs`
  plant-selection semantics verbatim (Class-1), not a re-derived approximation.
- *Runtime:* O(tiles) free-land scan per day is already available in the projection; negligible
  (§15).

**Fix 2 risk.** Same-day start depends on the env's BUY delivery timing. Proven empirically
(§5: 10 planted on d13 from the d13 order), and it is a Class-2 market fact. If a future env
changed delivery to next-day, the start must revert to `today+1` — the two are not conflatable
in code (guard by the measured delivery horizon).

**Interim AMBIGUOUS risk.** Increases AMBIGUOUS frequency at boundaries (currently ~7.6% of
candidate-days). AMBIGUOUS falls back to the gate with zero behavioral change — safe by
construction; only a coverage metric changes.

**Revalidation risk (all fixes).** Any verdict change must be re-validated under the identity
contract, parity, regression, and two-pass suites; a boundary fix that moves a refusal from
DO_NOTHING to BUY must be rewarded positively in the faithful overlay, not assumed (§13/§14).

---

## 12. Is AMBIGUOUS the Correct Fallback?

**Yes — for the boundary class.** When the state shows an open season+maturity window and free
land but the measured rate is 0, the model's information is genuinely incomplete: the historical
rate cannot distinguish a full field (no opportunity — refusal is right, Seeds 2/5) from an
empty field the planner would fill (opportunity — refusal is wrong, Seed 6). Manufacturing a
prediction in either direction requires an assumption the model does not hold. AMBIGUOUS is the
fork's existing first-class verdict (band-measured, safe fallback: the gate continues), so it
expresses the uncertainty without a hidden rail and without changing behavior. It is the correct
interim response; Fix 1 (§10) is the correct *permanent* response because it removes the
ambiguity by deriving the opportunity from the state.

---

## 13. Seed-6 Revalidation Design

1. Implement Fix 1 (state-derived planting step, same-day start) in the fork (research-only).
2. Re-evaluate seed-6 d13 `BUY_SEED MELON qty6`: expect `BUY` with net ≈ +5k–7k (the measured
   actual ±6,558), band covering the price/maturity uncertainty.
3. Re-run the faithful overlay on seeds 1–10 **and** 11–20 (32 seeds total), and require:
   seed 6 non-negative (not merely "passes" — the whole seed set), no new negative seed below
   the pre-fix baseline, and the d13-melon refusals on seeds 2/5 (previously *correct* saves)
   remain DO_NOTHING (Fix 1 must still refuse when land/target genuinely block planting — the
   free-land check is what preserves those).
4. Re-run identity (branch_diff exactness), parity (218+), regression (53), and
   two-pass self-reference (290) suites.
5. Compare the fork's predicted marginal melon production against the actual continuation
   (planted_by_day + sell stream) on every seed with a d12–13 melon buy.

---

## 14. Cross-Commodity Validation Design

For MELON (d12–13), STRAWBERRY (d17–19), WHEAT (d25–27), and SHEEP/COW (placement boundary),
construct paired synthetic states that are **identical except the recorded recent planting/
placement history** (rate=0 vs rate>0) and require:

- **Rate-independence property:** under Fix 1 the verdict must be the SAME for rate=0 and
  rate>0 (the state-derived opportunity, not the history, decides).
- **Boundary correctness:** verify against the actual continuation (planted_by_day evidence)
  that d13 melon, d19 strawberry, and d27 wheat buys were (or were not) planted and harvested,
  and that the fork's verdict matches.
- **Over-projection guard:** confirm the free-land/target/maturity checks prevent the fork from
  valuing plantings the planner cannot execute (e.g., d20 strawberry, d28 wheat).
- **Animal path:** confirm animal verdicts remain unchanged (placement floor already ≥0.5).

Success metric: on every tested seed and commodity, `sign(fork_net) == sign(actual reward
effect)` with |error| ≤ the measured band where the band is honest.

---

## 15. Runtime Implications

Fix 1 adds an O(tiles)-per-day free-land scan (already available in the projection), three
predicate checks (season, maturity, target), and removes the historical-rate lookup. Measured
budget today: worst-case day 88.6 ms, max single call 33 ms, worst full game 0.71 s (seeds
1–10, all candidates every h0). Expected delta: <5% (sub-5 ms/day); worst-case day stays
~0.1 s against a 120 s step budget. No algorithmic change to the branch loop or the identity
accumulators.

---

## 16. Memory Implications

Fix 1 adds no persistent structures (the free-land count is transient per-day; season/maturity
are scalar checks). Current fork peak 97.0 KiB/eval; full-game tracemalloc peak ~85 MiB (incl.
env) vs 6.5 GiB limit. No material change expected.

---

## 17. Impact on the Existing BUY-Side Primitive

- Changes ONLY `BUY_SEED` verdicts at the season/maturity boundary where the measured rate was
  0 or the today+1 start pushed yield past the horizon (recovers missed last-day opportunities,
  e.g., seed-6 melon). It may also flip a rate-positive-but-impossible refusal (e.g., d20+
  strawberry) to DO_NOTHING/AMBIGUOUS via the maturity guard.
- Leaves untouched: the identity contract, the labor/capital/capacity/downstream terms, animal
  placement, BUY_FEED, BUY_FERT, BUY_ANIMAL, HIRE, BUY_LAND, and the two-pass/veto semantics.
- The advisory default (`COORD_BUY=False`) and OFF-path behavior are unchanged; the fork never
  runs under OFF.
- Any verdict changes require revalidation (§13/§14) before the corrected validation report's
  C1 criterion can be re-graded.

---

## 18. Impact on Seed 38

**None.** Seed-38 is an animal (SHEEP) case whose AMBIGUOUS verdict is produced by
substitution-equivalence under premise P (the gate re-buys the same sheep → both worlds
identical; band=0; Δsteps=0), independent of planting. The planting transition fix does not
touch animal placement or the substitution mechanism; Seed-38's AMBIGUOUS stands.

---

## 19. Activation-Readiness Implications

- This investigation **removes the model-form blocker identified in the Final Activation
  Review** (Section 2, CONDITIONALLY READY), *conditional on* the Fix-1 revalidation (§13/§14).
- The remaining blocker for READY is the contaminated-overlay ground-truth criterion (C1
  CONDITIONAL): after the fix, the faithful overlay must be re-run on ≥20 seeds and demonstrate
  non-negative mean reward with acceptable worst-case seed.
- **Activation is NOT authorized.** `COORD_BUY` remains `False`; no production/evaluator/config
  changes; no commit, no push, no file moves. This report is research evidence only.

---

## 20. Final Verdict

**A — CORRECTABLE GENERICALLY.**

The missing information (the future planting/production opportunity of a seed candidate) is
representable from existing state and environment mechanics without any hidden policy rail or
new Class-6 parameter: the acting planner's planting rule (season bounds, maturity guard,
free-land, plant target, crop priority) is the premise P itself, and same-day BUY arrival is an
observed Class-2 env fact. The current branch model fails because it uses a historical
measurement (planting rate) as the planting intensity and a today+1 start instead of the
state-derived planner step — an incorrect transition model, confirmed generically across
MELON/STRAWBERRY/WHEAT with magnitude scaling by the crop's remaining value. The fix (state-
derived planting step, same-day start, applied identically in both worlds) is generic, requires
no rate floor or tuned threshold, and is validated by design (§13/§14). Interim, before the fix
lands, the boundary class (open season+maturity, free land, rate=0) should return AMBIGUOUS
rather than a manufactured DO_NOTHING.

**Deliverable produced; STOP. No implementation, no activation, no commits.**

---

## Evidence Inventory

- `research/output/fork_paired_rows.json` — seed-6 d13 MELON row (fork/prod verdicts, net −480
  vs prod −9,539.5, capital 9,059.5)
- `research/output/fork_veto_log_faithful.json`, `fork_overlay_faithful*.log` — faithful-overlay
  reward deltas (seed 6 −6,638)
- Live replays (this session): seed-6 baseline vs faithful-veto arms — melon planted d13 10 vs 6,
  melon sold d24 43 vs 23, prices 233–234
- Synthetic rate-flip battery (this session): MELON d13 (−480 ↔ +3,375), STRAWBERRY d19,
  WHEAT d27/d28, SHEEP veto-premise
- Source read: `fork_eval.py:295,315-332`, `evaluation.py:178-196,299-333`,
  `state.py:278-292,440-484`, `planner.py:214-277`, `strategy.py:24-27,98-100`,
  `coord/config.py:124-136`, `economy.py`