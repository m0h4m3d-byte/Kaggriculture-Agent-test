# BUY-SIDE COUNTERFACTUAL & ECONOMIC MODEL — ROOT-CAUSE REPORT

**Phase:** ROOT-CAUSE INVESTIGATION AND MODEL-CORRECTION DESIGN (authorized; verdict C of the
Activation Review accepted as the starting evidence)
**Date:** 2026-08-20
**Baseline immutable HEAD:** `2d6c2143656be86e07200818e803c3b74f59615e` (tag `stage-3-final`)
**Production state:** `COORD_BUY=False`; `src/coord/evaluation.py` **unchanged** (advisory only)
**Status:** INVESTIGATION COMPLETE — **CORRECTION NOT IMPLEMENTED** (awaiting explicit authorization)

---

## 1. Executive Summary

Both systemic blockers identified by the Activation Review are **confirmed, quantified, and
root-caused to specific formulas** in `src/coord/evaluation.py` / `src/coord/state.py`:

1. **Counterfactual self-reference — confirmed, 95.1%.** On real trajectories (seeds 1–10,
   270 h0 states, 494 legal candidate evaluations), **348 of 366 DO_NOTHING verdicts (95.1%)
   rest on the DO_NOTHING branch's own self-predicted gate re-buying the same item within 2
   days** (`rebuy_none_2d`). The veto authority removes exactly those re-buys. The evaluator's
   premise ("the legacy system will buy it tomorrow anyway") and the authority's effect
   ("tomorrow's purchase is vetoed") are contradictory in nearly every refusal.
2. **Capital/labor opportunity-cost mis-scaling — confirmed and doubly wrong.** `farm_cash_rate`
   = mean daily h0-cash growth ÷ mean cash level over a 3-day window (state.py:414-427). On real
   trajectories the rate reaches **0–1.48/day (mean 0.31, median 0.17)** — the synthetic grid
   only exercised 0.03–0.05 — because the farm's cash level is tiny during the mid-season
   purchase window (mean $2,224, median $2,067, min $2) while sales push large daily deltas.
   The rate is an **average net-flow oscillation, not a marginal opportunity cost**. Worse, the
   branch simulation is already cash-aware (gates do `int(cash // price)` partial fills):
   the cash-timing effect of the direct cost is **already inside `branch_diff`** (measured:
   BUY-world gate fills run *below* NONE-world by Δfeed −0.17, Δanimals −0.17, Δseeds −3.3),
   so the capital term `direct × rate × ttv` **charges it a second time**. The labor term
   `steps × step_value × saturation` inherits the same explosion (`step_value = rate × money /
   (hands × 20)` → mean 152.7, **late-phase mean 356, max 1,005 $/step**) and charges the
   candidate's **full** labor while the NONE branch's near-identical labor (re-buy in 95% of
   cases) is never credited back.

**Measured consequence on the 911 vetoes of the paired experiment:** capacity term fired 0
times, downstream 7 times, band median 0 — the damage is produced almost entirely by the
capital and labor terms (e.g., sheep vetoes: direct $500, capital $1,832, labor $5,672 → net
−$7,833; strawberry seeds: capital $4,722 + labor $6,599 on a $1,000 direct cost).

**Corrected architecture is designed (section 17) and a controlled validation design is
provided (section 18). Neither is implemented.** No production file was touched during this
phase; the only new artifact is the research-only measurement harness
`research/run_cf_measurement.py` and its output `research/output/cf_measurement.json`.

---

## 2. Activation Failure Reconstruction

From `BUY_SIDE_DECISION_PRIMITIVE_ACTIVATION_REVIEW.md` (evidence reproduced in this phase):

| Metric | Value |
|---|---|
| Paired same-seed experiment (seeds 1–10) | candidate arm −25,870 worst, mean −8,525, median −14,345; 4 positive / 6 negative |
| Vetoes | 911 across 10 games (73–113 mid-season/game), 0 fail-open |
| Escapes | none in either arm — the damage is *reduced production*, not starvation |
| Verdicts | BUY 70 / DO_NOTHING 1,222 / AMBIGUOUS 107 (of 1,399 candidate-days) |
| Veto composition | BUY_PRODUCT WHEAT 306, BUY_SEED WHEAT 187, SHEEP 121, STRAWBERRY 99, COW 99, FERT 92, MELON 7 |
| Example (seed 1, d13, SHEEP) | direct 500 | capital 8,482.5 (rate 1.4138 × 12d) | labor 2,833.9 (80 steps × stepval 185.6 × sat 0.19) | net −11,316.5, band 0.9 |

The failure was already fully attributed at the review; this phase reproduces and deepens the
attribution to the formula level and adds the counterfactual quantification.

---

## 3. Counterfactual Semantics Audit

**Current implementation (evaluation.py:716-791, 449-667):**
- `evaluate_action` runs `_simulate_branch(..., apply_candidate=True)` (World A) and
  `_simulate_branch(..., apply_candidate=False)` (World B) **over the same day loop from
  `today+1` to SEASON_END_DAY**.
- World B's day loop contains the **self-predicted legacy gates**: feed (`_feed_buy_qty`,
  line 558), fert (`_fert_buy_qty`, 568), animals (`_projected_buys`, 577), seeds
  (`seed_plan` literal, 586-601), land (603-609) — all **cash-aware** (`int(cash // price)`
  partial fills). World A contains the identical gates.
- The **only** difference between the worlds is the candidate's upfront cost and its effects
  (animal in `unplaced`, seeds added, wheat/fert in shed).

**Semantic properties observed:**
1. The two worlds differ ONLY in the candidate action — correct counterfactual structure.
2. World B's gates **re-buy the candidate item on later days** whenever the policy targets are
   unmet (measured: 95.1% of DO_NOTHING verdicts have a World-B re-buy of the same item within
   2 days — cf_measurement.json `dn_fraction_rebuy`).
3. The evaluator is **read-only by design** (it cannot see the overlay), so World B cannot know
   that a future veto authority will suppress those re-buys. The veto authority (the only
   authority tested) removes exactly the orders the evaluator's World B assumes will happen.
4. Neither world mutates the real execution state (both are pure simulations of copied state;
   the registry is only read). The "decision happens only after the counterfactual" property
   holds — the overlay applied its verdicts to the already-emitted legacy orders. **The defect
   is not the timing of the decision; it is the inconsistency between the policy World B
   assumes (gates refire) and the policy the authority actually enforces (gates suppressed).**

**Audit verdict:** the counterfactual is *structurally* a two-world comparison but *semantically
inconsistent* with the authority layer. The acting policy (which orders will actually execute)
is not a parameter of the branch simulation.

---

## 4. Root Cause of the Self-Reference

1. The branch simulation self-predicts the legacy buy gates (group-6 self-prediction per the
   implementation's own classification) — a deliberate, documented choice made when the
   evaluator was an **advisory-only** device (in advisory mode the gates DO refire, so the
   prediction is faithful).
2. The activation authority was specified as a **veto** ("remove the legacy BUY order when the
   evaluator says DO_NOTHING beyond band"). A veto is precisely the operation that breaks the
   advisory-mode premise: the evaluator refuses "because the gate will buy tomorrow", and the
   veto prevents the gate from buying tomorrow.
3. The two components were therefore designed against **different worlds**: the evaluator
   assumes policy P₀ (gates run unimpeded); the authority implements P₁ (gates filtered by
   verdicts). Nothing in the evaluator's input (state, registry, projection) can express P₁,
   so the counterfactual is wrong *for the authority it was meant to serve* — a structural
   (architectural) defect, not a tuning defect.
4. Measured magnitude: 348/366 refusals depend on the 2-day re-buy; the same count that the
   authority then cancels. This is the direct, quantified mechanism of the −8,525 mean
   regression.

**Design consequence:** the evaluator must receive the **acting policy** (including any
refinement/authority rules) as an explicit parameter of the branch simulation, and both worlds
must be simulated under the SAME policy. Then World A vs World B differ in exactly one
respect — the candidate action — by construction, in every authority configuration.

---

## 5. Capital Opportunity-Cost Audit

**The quantity (state.py:414-427):**
```
farm_cash_rate(w=3) = mean(Δ h0_money over last ≤3 days) / mean(h0_money level)
```

**The ten questions, answered from code and measurement:**

1. *What does it represent?* The farm's **net h0-cash flow** (sales − purchases − hires) over
   the last 1–3 days, expressed as a fraction of the average cash level. It is an accounting
   residual of the whole economy, not a property of the marginal dollar.
2. *What should it represent?* The **marginal opportunity cost of the specific cash spent on
   the candidate**: what that cash would have produced if not spent — i.e., the value of the
   policy's next-best use of the money.
3. *Over what horizon?* It should be measured over the horizon in which the cash would be
   redeployed (the candidate's own time-to-value, and the policy's purchase schedule) — not an
   arbitrary trailing 3-day window dominated by the farm's own spend/recover oscillation.
4. *Marginal or average?* **Average** (mean Δ / mean level). The marginal quantity is not
   measured anywhere. Evidence of the difference: the rate is *not* monotone in cash level —
   measured means by level bucket: <2k → 0.30, 2–5k → 0.31, 5–10k → **0.54**, 10–20k → 0.44,
   ≥20k → 0.23. The peaks sit in the mid buckets — the farm's purchase cycles, not a stable
   productivity parameter.
5. *Does it double-count labor?* Indirectly: `step_value` is derived from the same rate
   (section 6), so capital and labor both scale with one noisy input; and the rate itself is
   driven by the labor-produced sales — pricing labor's product into "capital" and then pricing
   labor again as a cost double-counts the same production.
6. *Does it double-count downstream cash generation?* Yes, in the worst case: the branch
   simulation ALREADY includes the downstream production/sales of the purchased asset
   (production events → sells → terminal cash). The capital term then taxes the upfront spend
   at the *whole farm's* growth rate — charging the downstream value twice (once as branch
   production, once as the forgone "growth" of the spent cash).
7. *Does it include mandatory/policy spending?* Yes — it is a NET flow, so every gate purchase
   (seed/feed/fert/animal/land) and every hire reduces the measured rate, and every sale
   increases it. The rate therefore measures *the agent's own policy activity*, not an
   exogenous cost of capital.
8. *Sensitive to season phase?* Yes, strongly. Measured h0-money: early mean $113 (median
   $111!), mid $2,224, late $32,888. rate_w3: early 0.28 / mid 0.39 / late 0.26; step_value:
   early 2.6 / mid 54.1 / **late 356.3** (max 1,005). The same farm looks "capital-starved"
   early and "labor-priced at $1,000/step" late — an artifact of the level normalization.
9. *Distorted by the legacy gates?* Yes, decisively. The mid-season rate spikes are the
   gate-driven spend-down/recovery oscillation (rate_w3 max 1.476 at cash < 2k with money
   series such as [~100, ~2,100, ~4,100]). The "141%/day" of the activation example is the
   farm's own purchase cycle.
10. *Can it be replaced by a more direct marginal calculation?* **Yes — and the branch
    simulation already computes it.** The BUY world's gate-fill deltas vs the NONE world
    (measured: Δfeed −0.17, Δanimals −0.17, Δseeds −3.3 on the 462 re-buy cases; terminal
    cash equal in 204/462, within $50 in 317/462) ARE the marginal consequence of the spent
    cash, priced at projected prices inside `branch_diff`. The designed correction (section
    17) removes the separate capital term and relies on the branch-level attribution, with the
    capital term reduced to a diagnostic.

**Double-count evidence (cf_measurement.json, 462 re-buy candidates):**
| Quantity | mean | median | max |
|---|---|---|---|
| branch_diff (the sim's own economic content) | 496.8 | 288.1 | 6,480 |
| capital term (charged on top) | 1,838.9 | 236.3 | 25,085.9 |
| net (after all terms) | −2,905.6 | −866.0 | +4,831.8 |

The sim says the purchase is worth ≈ +$288 (earlier placement); the capital term alone (−$236
median, up to −$25k) plus labor (−$96 median, up to −$26k) invert it. This is the precise
numerical signature of the defect.

---

## 6. Labor Opportunity-Cost Audit

**The quantities (evaluation.py:199-219, 748-750):**
```
saturation = max(0, 1 − mean(execution_ratio(crop)))      # crops only, harvest items
step_value = farm_cash_rate × money / (hands × 20)
labor      = (candidate steps total + per-day × remaining) × step_value × saturation
```

**Findings:**
1. `step_value` inherits the rate explosion AND multiplies by money: measured mean 152.7,
   median 20.7, **late-phase mean 356.3, max 1,005.5 $/step**. At $1,000/step, 80 steps of
   animal care are "worth" $80k — far beyond any marginal product of labor in this game (a
   worker-day ≈ 20 steps produces at most a few hundred dollars of marginal value late season).
2. **The NONE branch's labor is never credited.** For every candidate the NONE branch performs
   the same FEED/CARE/COLLECT/PLACE work one day later (re-buy in 95.1% of DO_NOTHING cases,
   and near-identical `labor_used` — both branches run the same loop with the same gates).
   The labor term charges the candidate's FULL labor (placement → day 29); the identical
   World-B labor is subtracted nowhere. The correct quantity is the **labor delta between the
   worlds** (`buy.labor_used − nothing.labor_used`), which the harness measured but the
   formula never uses.
3. **Saturation is mis-scoped.** It is measured on crop-harvest execution ratios only
   (state.py execution_ratio over ENV_CROPS). It then scales *animal care and feed transport
   steps* — step types whose displacement profile (planting/watering/harvesting labor) is
   different. It is a farm-wide average, not a per-step-type displacement measure.
4. **Truly scarce vs recoverable labor is not distinguished.** The sim never constrains
   production by labor availability (`labor_used` is bookkeeping only; production events fire
   regardless). So the labor term is the ONLY labor representation, and it is an unconstrained
   average-price penalty — it cannot distinguish scarce, occupied, recoverable, or
   revenue-producing labor. The corrected design (section 17) replaces it with a measured
   marginal labor product applied to the world-to-world labor delta.

**Measured labor term on the 911 vetoes:** SHEEP $5,672 mean (on $500 direct), COW $5,686,
FERT $5,620, STRAWBERRY $6,599, WHEAT-seed $1,384, feed $508 — the labor term is the single
largest contributor to the animal/fert/berry vetoes.

---

## 7. Capacity Audit

- Source: the sell-side allocation's shadow price (allocation.py:241-248) = the forgone gain
  g = V − S of the best displaced unit when the shed overflows the binding day — a **genuinely
  marginal, well-defined quantity** (the LP dual of the capacity constraint).
- **Measured on real trajectories: shadow = 0 in all 270 h0 states; capacity term = 0 in all
  911 vetoes.** The capacity term is **inert** on real games — the sell-side never sees an
  overflow within the 5-day horizon in these states.
- Overlap risk: the branch sim has its own capacity clamp (evaluation.py:638-652, discarding
  overflow). If the shadow ever fired, the clamp's discard loss would already be inside
  `branch_diff` — a latent double-count. The corrected design resolves this by making the sim
  **unclamped** (report the raw overflow) and letting the shadow represent the capacity cost
  exactly once.
- Verdict: not a cause of the activation failure, but needs the clamp/shadow de-duplication in
  the design.

---

## 8. Downstream Economics Audit

- Term (evaluation.py:680-687): `extra downstream buys (feed+fert+animals) × TRANSPORT ×
  step_value × saturation` — the labor cost of the EXTRA purchases the BUY world triggers.
- Measured: fired in **7 of 911** vetoes; when fired it inherits the exploded step_value.
- Structural note: the extra buys' CASH and VALUE are already in `branch_diff` (both worlds
  run the same cash-aware gates); the term only prices their transport labor — correctly
  scoped, but priced with the same mis-scaled step_value.
- Verdict: minor contributor; must follow the labor fix (per-step marginal value).

---

## 9. Double-Counting Audit (accounting table)

| Effect | Included where | Why | Double-count risk |
|---|---|---|---|
| Direct cost | `branch_diff` (BUY world paid it; grossed back) + explicit −direct | exactly once, by construction | none |
| Cash timing of the direct spend | **inside `branch_diff`** (BUY-world gate partial fills run lower: Δfeed −0.17, Δanimals −0.17, Δseeds −3.3) | the sim is cash-aware | **DOUBLE — the capital term charges it again (`direct × rate × ttv`)** |
| Downstream revenue of the asset | inside `branch_diff` (production → sells → terminal cash) | sim produces and sells | **DOUBLE — capital term taxes the spend at the whole-farm growth rate (forgone "growth" of spent cash)** |
| Labor of the candidate | `labor` term on FULL candidate steps | only representation (sim is labor-inelastic) | **OVERCHARGE — World-B performs the same labor 1 day later and is never credited; saturation is crop-harvest-only** |
| Labor of extra downstream buys | `downstream` term | disjoint from candidate steps | low (disjoint sets) but priced at the same exploded step_value |
| Capacity | sim clamp (discard overflow) + `capacity` term (shadow) | shadow inert in practice (0/270 states, 0/911 vetoes) | **latent DOUBLE — if shadow fires, the clamp's loss is already in branch_diff** |
| Price/arrival uncertainty | `band` (compared, not subtracted) | separate from net | none |

**Summary:** three concrete double-count/overcharge paths (capital↔branch cash-timing,
capital↔downstream revenue, labor full-steps↔World-B labor) — all three active in the veto
population; two latent (capacity clamp↔shadow).

---

## 10. Real-Trajectory Evidence

Measurement campaign `research/run_cf_measurement.py` (research-only; seeds 1–10, baseline
arm, 270 h0 states, 494 legal candidate evaluations) → `research/output/cf_measurement.json`:

| Quantity | mean | median | min | max |
|---|---|---|---|---|
| farm_cash_rate (w3, current) | 0.3113 | 0.1699 | 0 | 1.4756 |
| farm_cash_rate (w5) | 0.2464 | 0.1961 | 0 | 1.1769 |
| step_value ($/step) | 152.7 | 20.7 | 0 | 1,005.5 |
| saturation | 0.1289 | 0.12 | 0 | 0.32 |
| shed shadow | 0.0 | 0.0 | 0 | 0 |

**Money level by phase:** early mean $112.8 (median $111, max $357) — the cash base is
essentially empty; mid mean $2,223.7 (median $2,067); late mean $32,887.9.

**Rate by money bucket** (the rate does not fall with cash; it follows the farm's own cycles):
<2k → 0.30, 2–5k → 0.31, 5–10k → 0.54, 10–20k → 0.44, ≥20k → 0.23.

**Step_value by phase:** early 2.6, mid 54.1, **late 356.3 (max 1,005.5)**.

**Self-reference:** 348/366 DO_NOTHING (95.1%) have a World-B gate re-buy of the same item
within 2 days (WHEAT seeds 162/168, strawberry 61/65, fert 52/56, sheep 50/50, cow 14/14,
feed 7/7, melon 2/6).

**Branch-level cash-timing attribution (462 re-buy cases):** terminal-cash delta equal in
204, within $50 in 317; branch_diff mean 496.8 / median 288.1; capital term mean 1,838.9 /
median 236.3; labor term mean 1,122.3 / median 96.3; net mean −2,905.6 / median −866.0.
The synthetic validation grid (research harness) only ever produced rates 0.03–0.05 — the
model was never validated in the real operating range (0–1.48).

---

## 11. Sheep Analysis (probe, not target)

- Real-trajectory: 50/50 sheep DO_NOTHING verdicts rest on the World-B re-buy — the refusal
  is "the gate will complete the herd tomorrow anyway", combined with capital $1,832 + labor
  $5,672 mean on the vetoes.
- The branch sim's own content for re-buy sheep candidates is positive (median branch_diff
  +288 overall; probe P2: earlier placement captures 8 extra wool — wool 42 vs 34, terminal
  shed 5,578 vs 4,078, animals_bought 3 vs 4). The counterfactual engine sees the value; the
  added terms erase it.
- `one_recent` remains an empirical reference only. The corrected evaluator must independently
  derive when a sheep purchase is worth more than the World-B re-buy (placement timing,
  feed coverage, capital elsewhere). No threshold of `one_recent` is reproduced anywhere.
- Verdict: the sheep case is the clearest instance of the capital+labor overcharge; nothing
  in the evidence supports a commodity-specific rule.

---

## 12. Wheat Control

- No suppression of internal-supply wheat exists in the code (static scan clean; the wheat
  seed/feed candidates are evaluated by the same machinery — confirmed 168 wheat-seed DO_NOTHING
  all flow through the same terms).
- The wheat-seed refusals (162/168 with World-B re-buy) are the **least harmful** vetoes —
  they trim purchases the gate redoes 1 day later at the same price (probe P3 shed-12 case:
  DO_NOTHING −43.9, gate refires next day). They are the likely source of the 4 positive seeds'
  small gains.
- Genuine shortage BUY value is produced when the gate is closed/needs unmet: probe P3
  shed-30 BUY +282.0 (unfed 15 vs 14), D1 BUY +5,808.7, D2 BUY +1,115.5 — the model CAN say
  BUY for wheat when the branch content is positive.
- Verdict: wheat is NOT suppressed categorically; the wheat vetoes' residual risk is the
  mis-scaled capital/labor when step_value explodes late (wheat-seed labor mean $1,384).

---

## 13. Fertilizer Control

- No "never buy fert" rule (P4: BUY +1,149.4 / +279.3 / −79.5 by state; E1 −195.9, E2 −673.3).
- Real-trajectory fert vetoes: 52/56 DO_NOTHING with World-B re-buy; labor term mean $5,620
  (step_value explosion) dominates — the model refuses because the gate would restock anyway,
  plus an inflated labor price. The internal generation (fert collection) IS represented in
  the branch sim (fert arrives via collection, the gate tops up).
- Verdict: structural representation is correct; the vetoes inherit the two systemic defects.

---

## 14. Seed-38 Systemic Coupling

- The chain `cash → feed gate → labor allocation → crop timing → downstream` is fully
  represented inside the branch simulation (the feed gate reacts to cash: `int(cash //
  price)`; crop timing from `_plant_schedule`; downstream from gate refires). No seed-38
  special case exists (static scan clean; no `one_recent` in production).
- The probe-C refusal (−3,418.8) was driven by `capital 3,314.4 (rate 0.4735 × 14 days)` —
  the coupling chain is present but its SCALE is wrong (the rate is the farm's own
  spend-recovery oscillation, 0.47/day at money $778 with sales inflow — not a marginal
  cost of capital).
- Verdict: the structural coupling requirement is met; the coupling's economic magnitude is
  corrupted by the same rate defect. No seed-specific rule is warranted.

---

## 15. Uncertainty Analysis

- Band (evaluation.py:690-710) = max(price uncertainty on the candidate's revenue
  `gross_revenue × (1 − confidence)`, measured arrival spread × price, shadow × units).
- Measured on the veto population: **median band 0.0** (most vetoes carry band 0), mean 193.6,
  max 6,225 (fert). The band reflects *revenue* uncertainty only — it does **not** scale with
  the mis-scaled capital/labor terms, so in exploded-rate states the net sits at −8,000 with
  band ~1: the model is "certain" about an economically wrong refusal. AMBIGUOUS cannot
  rescue a verdict whose net is corrupted by terms outside the band's domain.
- AMBIGUOUS is otherwise healthy: 107/494 legal candidates (21.7%) in the measurement; 107/1,399
  candidate-days (7.6%) in the experiment; always falls back to the legacy order.
- Corrected design: the band must cover the *model-parameter* uncertainty of the terms that
  drive the net (rate/step_value calibration, execution spread), not only revenue uncertainty;
  once the terms are fixed, the band's domain returns to revenue/arrival/capacity uncertainty.

---

## 16. Six-Way Classification (every parameter in the evaluator)

| Parameter | Class | Notes |
|---|---|---|
| ENV costs/prices/schedules, SHED_CAPACITY 100, SEASON_END_DAY 29, SHED_DUMP_AT 80, SEED_COST, LAND_DAYS | 1 OBSERVED FACT | env spec, verbatim |
| Event feasibility N(p), crop schedule arithmetic, placement-day, affordability | 2 DERIVED CONSTRAINT | spec arithmetic |
| price drift/confidence, execution ratio, planting/placement rates, farm cash rate, shed shadow, measured spread | 3 MODEL OUTPUT | measured series (rate is the defect, but it IS measured — not hard-coded) |
| day/money/shed/seeds/placed/field/hands/prices/tiles | 4 STATE VARIABLE | measured inputs |
| HORIZON_DAYS 5, LIQUIDATE_DAY 27 self-prediction, LABOR_STEPS, STEPS_PER_WORKER_PER_DAY 20, band policy (net vs band), milk bull/bail | 5 POLICY ASSUMPTION | labeled, appear in traces |
| legacy buy/sell gates, PLAN targets, seed_plan literals, `day <= 24`, `wheat_price <= 70` etc. inside the branch sim and candidate_set | 6 HARD-CODED HEURISTIC | **self-prediction inside the counterfactual and candidate selection ONLY — never decision bounds** |

**Class-6 check:** no decision-determining Class-6 parameter exists: the verdict comes from
`net vs band` where `net` is computed from classes 1–5. The `seed_plan`/`day<=24`/price-bound
literals are group-6 by the module's own documented classification, confined to the
self-predicted World-B gates and candidate selection. **This classification is preserved in the
corrected design** (the policy is passed in as a parameter — class 5 — rather than being
re-derived inside the sim).

---

## 17. Proposed Corrected Architecture (DESIGN ONLY — not implemented)

### 17.1 Counterfactual independence (fixes blocker 1)
- The **acting policy** becomes an explicit parameter of the branch simulation: a policy object
  `P(d, state, cash, ...) -> orders` that both worlds call identically. In advisory mode P =
  legacy gates; under authority, P = legacy gates filtered by the verdict map (or a bounded
  veto budget) — the SAME P both worlds use, so World B's re-buys exist only if the authority
  would actually allow them.
- The decision (verdict) is produced strictly AFTER both branch outcomes (already true);
  the authority consumes the verdict afterwards (already true). The two worlds remain pure
  simulations (no real-state mutation) — verified property, retained.
- Mutation tests (§3 of the authorization) must verify: changing the authority policy changes
  BOTH worlds consistently and never retroactively alters the candidate's own effects.

### 17.2 Capital term (fixes blocker 2a)
- Remove `capital = direct × rate × ttv` as a decision term. The branch simulation is
  cash-aware; the marginal consequence of the spent cash is the **world-to-world gate-fill
  delta, already inside `branch_diff`** and measured (Δfeed/Δanimals/Δseeds). Keep the fill
  delta as an explicit *attribution line* (diagnostic, class 3/4), not a separate cost.
- If a future authority needs an explicit liquidity constraint (e.g., forced reserve), model
  it as a policy rule (class 5) inside P — never as a rate multiplier.

### 17.3 Labor term (fixes blocker 2b)
- Replace `step_value = rate × money / (hands × 20)` with a **measured marginal labor
  product**: `Δ(farm production value) / Δ(worker-steps available)` estimated on real
  trajectories (e.g., cross-day execution deltas, per season phase — a class-3 measured
  series, no fixed price).
- Apply it to the **labor delta between worlds** (`buy.labor_used − nothing.labor_used`),
  not to the candidate's full steps; the World-B same-work is then naturally credited.
- Replace the crop-harvest-only saturation with a per-step-type displacement measure (or
  drop the saturation multiplier once the marginal product already reflects scarcity).

### 17.4 Capacity
- Run the branch sim **unclamped** (report raw overflow as a diagnostic), and let the
  shadow price (a correct marginal quantity) represent the capacity cost exactly once.

### 17.5 Uncertainty
- Band domain: revenue/arrival/capacity uncertainty PLUS the measured calibration error of
  the marginal-product and fill-delta series (a class-3 measured spread). No fixed confidence
  threshold.

### 17.6 Invariants (the evaluator must remain)
state-driven → forecast-driven → economically evaluated → uncertainty-aware; NO threshold
rules, NO commodity-specific decisions, NO seed-specific logic, NO manual coefficients.
Every new parameter must carry its six-way class in the trace.

---

## 18. Validation Design (before any implementation — pass/fail criteria)

| # | Area | Controlled experiment | Pass criterion |
|---|---|---|---|
| 1 | Counterfactual independence | Mutation matrix: immediate/delayed/repeated/no/cash-limited/capacity-limited BUY (authorization §3), under (a) advisory P, (b) veto P, (c) budget P | branch outcomes change only through P; the candidate's effects identical across P; no verdict retroactively alters either branch |
| 2 | Capital opportunity cost | Real-trajectory states (seeds 1–10, h0 d≥3): compare net with the removed capital term vs branch fill-delta attribution | |Δ(terminal value)| from fill deltas ≤ 5% of direct; no rate-dependent term in the net |
| 3 | Labor opportunity cost | Marginal product series vs step_value series on the same states | marginal product mean within [0.5×, 2×] of the measured per-step marginal value; labor term = world-delta × marginal product |
| 4 | Capacity | Overflow states (shed ≥ 90 projected) | shadow > 0 exactly when the raw occupancy crosses 100; no clamp+shadow double count |
| 5 | Downstream | Extra-buy cases (herd growth under buy) | downstream = Δbuys × marginal labor only |
| 6 | Double counting | Re-run the §9 accounting table on 20 new games | every effect appears in exactly one term |
| 7 | Uncertainty | Band vs realized spread on hold-out seeds 11–20 | ≥ 80% of verdicts stable under the band; AMBIGUOUS fraction 5–25% |
| 8 | Real trajectories | 30 games (seeds 1–30), all h0 | no term distribution outside the measured envelope; rate/step_value defect classes absent |
| 9 | Sheep | Canonical + late + cash-tight states | verdicts derive from fill-delta + marginal labor, not from magnitude of terms; no threshold |
| 10 | Wheat | Gate-open/gate-closed internal-shortage states | BUY obtainable under genuine shortage (P3/D1/D2 parity); no suppression |
| 11 | Fertilizer | Positive/neutral/negative states | verdicts follow marginal value (P4/E1/E2 parity); no categorical refusal |
| 12 | Seed 38 | The systemic chain state | DO_NOTHING only if the fill-delta/marginal evidence supports it; no special case |
| 13 | Competing actions | Multi-candidate days (I probe) | ranking stable under the corrected terms; top candidate = max net |

**Gate:** every criterion must pass with raw evidence logged to `research/output/` before the
corrected model may be submitted to a new activation review. `COORD_BUY` stays `False` through
this entire design.

---

## 19. Remaining Risks

| Risk | Severity | Mitigation in design |
|---|---|---|
| Fill-delta attribution noisy on short cash runs | MEDIUM | measure over the full branch horizon; report spread; band covers it |
| Marginal labor product hard to measure early-season (few execution deltas) | MEDIUM | phase-binned series with explicit n; AMBIGUOUS when unmeasured |
| Authority policy parameterization adds coupling between evaluator and authority | MEDIUM | P is a pure function of (day, sim state); both worlds share it; mutation tests |
| Latent clamp/shadow double-count if capacity becomes binding | LOW | unclamped sim + single shadow term |
| AMBIGUOUS share drift after term changes | LOW | band calibrated on hold-out seeds 11–20 |
| Advisory-layer safety regression | NONE (advisory is byte-identical by construction; smoke re-run in the gate) | re-run smoke + regression suite before any review |

---

## 20. Exact Authorization Required for the Next Step

This phase is COMPLETE: root causes confirmed with measurements, corrected architecture and
validation design delivered. **Per the authorization, implementation is NOT performed.**

The next step requires **explicit authorization** for:
1. A **research-implementation phase**: implement the corrected counterfactual
   (parameterized policy P, removal of the capital term, marginal-labor labor term, unclamped
   capacity, band-domain fix) — **initially as a research fork/harness only, NOT wired into
   production** (`COORD_BUY` stays `False`; production `src/` untouched until a later
   separate authorization);
2. Execution of the 13-criterion validation design (section 18) on seeds 1–30;
3. Only then — if and only if every criterion passes — a fresh activation review with the
   evidence of this report as baseline.

**Files affected by THIS phase (none in production):**
- Created (research-only, untracked): `research/run_cf_measurement.py`,
  `research/output/cf_measurement.json` (measurement harness + evidence).
- Read-only (unchanged, verified): `src/coord/evaluation.py`, `src/coord/state.py`,
  `src/coord/projection.py`, `src/coord/allocation.py`, `src/coord/valuation.py`,
  `src/economy.py`, `src/main.py`.
- Prior evidence reused: `research/output/activation_matrix.json`,
  `research/output/activation_veto_log.json`, `research/run_activation_experiment.py`,
  `research/run_activation_probes.py`, `research/run_refinement_validation.py`,
  `research/smoke_buy_advisory.py`.

**Reproduction commands:**
```
python research/run_cf_measurement.py          # this phase's measurement campaign
python research/run_activation_experiment.py   # prior-gate paired experiment (evidence base)
python research/run_refinement_validation.py   # prior-gate A-J probes (unchanged, PASS)
python research/smoke_buy_advisory.py          # prior-gate parity (unchanged, PASS)
```

**Repository safety (verified at phase end):** HEAD `2d6c2143656be86e07200818e803c3b74f59615e`
unchanged; tag `stage-3-final` intact; no commits, no pushes, no deletions, no file moves;
`COORD_BUY` remains `False`; the evaluator remains advisory-only.