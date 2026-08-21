# BUY-SIDE DECISION PRIMITIVE - ACTIVATION REVIEW

**Gate:** BUY-SIDE ACTIVATION AUTHORIZATION (post-implementation review)
**Reviewer:** opencode (agent) — evidence reproduced, no code modified during this review
**Date:** 2026-08-20
**Baseline immutable HEAD:** `2d6c2143656be86e07200818e803c3b74f59615e` (tag `stage-3-final`)
**Production code under review:** `src/coord/evaluation.py` (implemented, advisory-only; `COORD_BUY=False`)
**Status of this review:** COMPLETE — **VERDICT C: NOT READY FOR LIMITED ACTIVATION**

---

## 1. Executive Verdict

**C — NOT READY.** The implemented BUY-side decision primitive is technically sound as an
**advisory device** (byte-identical streams, 8/8 regression, clean static scan, all A–J and P1–P5
probes pass) but **fails the economic acceptance test for production authority**:

- In a paired same-seed experiment (seeds 1–10) emulating the veto authority, the candidate
  arm **regressed on 6 of 10 seeds by 13,722 to 25,870 reward** (mean **−8,525**, median
  **−14,345**; best +10,074, worst −25,870; 4 positive / 6 negative).
- Root cause (fully attributed, not dismissed): the evaluator's **capital-opportunity and
  labor-opportunity terms explode on real cash trajectories**. The measured `farm_cash_rate`
  reaches **0.59–1.41/day** in real games (the validated synthetic grid only exercised
  0.03–0.05), so a $500 sheep is priced at $8,482 in capital opportunity, a $1,000
  strawberry-seed buy at $16,174, and the model refuses 80+ mid-season purchases per game
  that are empirically worth +$10k–$25k.
- Architectural mismatch: the veto authority **breaks the evaluator's own counterfactual
  premise** — the DO_NOTHING branch self-predicts the legacy gates re-buying "tomorrow";
  under the overlay the gates are suppressed permanently, which the model cannot see.
- The advisory layer remains SAFE and is unaffected by this verdict (it never changes
  decisions). **No activation. No commit. No push.**

---

## 2. Methodology

| Item | Detail |
|---|---|
| Baseline arm (A) | Production agent, `COORD_LAYER=True`, `COORD_BUY=False` — identical to stage-3 behavior. |
| Candidate arm (B) | Same production agent + harness-side veto overlay emulating the intended `COORD_BUY=True` authority. |
| Authority model tested | Veto-only: overlay removes a legacy BUY order only when `v.legal and v.recommend == 'DO_NOTHING' and v.net_value + v.risk_band < 0`. BUY/AMBIGUOUS/illegal/unmeasured/non-BUY orders stand (legacy fallback). HIRE and BUY_LAND never touched. No adds/injections. |
| Evaluator used | `src/coord/evaluation.py` **exactly as implemented** — no patching, no tuning, no recalibration during the review. |
| Games | 10 paired same-seed games (`episodeSteps=720`), seeds 1–10, `kaggriculture` env, `debug=False`. |
| Harness | `research/run_activation_experiment.py` → `research/output/activation_matrix.json` (per-seed metrics) + `research/output/activation_veto_log.json` (911 vetoes with full reason traces). |
| Probe harness | `research/run_activation_probes.py` (P1–P5, descriptive real-state sweeps); `research/run_refinement_validation.py` (A–J, assertion-based); `research/smoke_buy_advisory.py` (parity). |

Reproduction commands (all re-run during this review, all reproduced byte-for-byte):
```
python research/run_activation_experiment.py
python research/run_activation_probes.py
python research/run_refinement_validation.py
python research/smoke_buy_advisory.py
python tests/test_allocation_logic.py  # …all 8 test files (see §10)
```

---

## 3. Experimental Matrix (paired same-seed, baseline vs candidate)

| Seed | Baseline A | Candidate B | Delta | Stream-delta | Vetoes | Verdicts (B) |
|---|---|---|---|---|---|---|
| 1 | 62,668 | 66,911 | **+4,243** | 190 | 84 | BUY 10 / DN 116 / AMB 10 |
| 2 | 71,914 | 52,323 | **−19,591** | 213 | 115 | BUY 3 / DN 126 / AMB 11 |
| 3 | 78,430 | 52,560 | **−25,870** | 213 | 87 | BUY 14 / DN 119 / AMB 14 |
| 4 | 81,539 | 67,817 | **−13,722** | 207 | 88 | BUY 7 / DN 129 / AMB 10 |
| 5 | 57,100 | 62,165 | **+5,065** | 220 | 76 | BUY 5 / DN 115 / AMB 11 |
| 6 | 80,705 | 60,363 | **−20,342** | 235 | 108 | BUY 5 / DN 128 / AMB 10 |
| 7 | 44,955 | 55,029 | **+10,074** | 199 | 75 | BUY 5 / DN 127 / AMB 9 |
| 8 | 64,983 | 47,180 | **−17,803** | 210 | 82 | BUY 6 / DN 118 / AMB 10 |
| 9 | 64,920 | 49,952 | **−14,968** | 216 | 101 | BUY 7 / DN 121 / AMB 10 |
| 10 | 70,613 | 78,277 | **+7,664** | 218 | 95 | BUY 8 / DN 123 / AMB 12 |

**Summary:** mean **−8,525.0**, median **−14,345.0**, min **−25,870**, max **+10,074**;
**4 positive / 6 negative**; variance across seeds is high (SD ≈ 14,360). No escapes occurred in
either arm (escape-risk days: none). Terminal shed inventory consistently lower in B
(production loss, not a liquidation artifact). Fail-open count: **0 in all 10 seeds**.

---

## 4. Decision Attribution (every changed BUY)

Full per-veto attribution is in `research/output/activation_veto_log.json` (911 records:
seed, day, hour, order, net, band, full reason trace). Composition:

| Order | Count | Mean net | Min net | Max net |
|---|---|---|---|---|
| BUY_PRODUCT WHEAT (feed) | 306 | −1,148.3 | −4,959.8 | −0.8 |
| BUY_SEED WHEAT | 187 | −1,587.3 | −33,911.0 | −80.0 |
| BUY_ANIMAL SHEEP | 121 | −7,832.5 | −31,346.0 | −918.7 |
| BUY_SEED STRAWBERRY | 99 | −11,417.1 | −78,862.0 | −1,284.6 |
| BUY_ANIMAL COW | 99 | −7,217.6 | −30,489.2 | −635.8 |
| BUY_PRODUCT FERTILIZER | 92 | −6,266.8 | −34,085.0 | −195.5 |
| BUY_SEED MELON | 7 | −8,741.1 | −11,971.8 | −7,024.1 |

Vetoes cluster days 11–24 (73–93/game mid-season). Example reason (seed 1, d13, SHEEP):
`branch_buy 99345.1 vs branch_nothing 98845.1 (diff 500) | direct 500 | capital 8482.53
(rate 1.4138 x 12.0 days) | labor 2833.94 (80 steps x stepval 185.555 x sat 0.19) | net −11316.5`.

---

## 5. Sheep Acceptance Probe

- P1 (money × backlog sweep): verdicts flip with state — non-monotone, driven by the
  cash-path gate couplings (expected, no fixed verdicts).
- P2 (horizon sweep on one trajectory): d10 BUY **+1,052.5**, d14 BUY +226.6, d16 BUY +227.3,
  d20 DO_NOTHING −31.8, d22 BUY +1,965.9 (root-caused: earlier placement captures 8 extra wool,
  wool 42 vs 34, terminal shed 5,578 vs 4,078, animals_bought 3 vs 4); the constrained late
  probe-B state is refused −615.1.
- Probe A (canonical open pipeline): BUY +227.3 band 1.2. Probe B (late): DO_NOTHING −615.1.
- **Result: PASS as a behavioral property** (state-derived, no fixed rule) — but the d13 real-game
  evaluations show the same machinery mis-prices the herd-completion buy by 20–50x (§11), so the
  probe validates *mechanism*, not *real-trajectory economics*.

---

## 6. Seed-38 Systemic Coupling Probe

- Probe C (d14, money 778, the seed-38 state): DO_NOTHING **−3,418.8**, band 0.4, with full
  coupling visible: capital 3,314.39 (rate 0.4735 × 14 days) binding; gate events differ between
  branches (cash → feed gate → labor allocation → crop timing → downstream), feed_bought 180/180,
  animals 4/5, labor 1,438/1,438, terminal shed 5,372/5,372.
- No-capital and no-labor variants weaken the refusal; no seed-38 decision rule exists in the
  evaluator (static scan clean, `one_recent` absent from production).
- **The experiment adds a crucial fact:** on the seed-1 trajectory, cash rate 0.59–1.01
  inflates the capital term by 10–30x relative to probe states (rate 0.03–0.05) — the coupling
  chain is *represented* but *mis-scaled* on real trajectories (§11).

---

## 7. Wheat Control (internal-supply suppression test)

- No suppression rule exists (static scan clean). Probe P3: gate-open early wheat seed buy
  (qty 2, shed 12) → DO_NOTHING −43.9 (safe 1-day-early purchase veto, gate re-fires next day);
  gate-closed late-season ad hoc feed buy (qty 6, shed 30, internal supply exhausted) → BUY
  **+282.0** (feed-shortfall coverage, unfed 15 vs 14).
- D1 wheat control: BUY +5,808.7 (money-constrained gate, shortage value positive). D2 on the
  post-refusal seed-38 state: BUY +1,115.5 — wheat purchases are **not** categorically refused.
- **Result: PASS** — internal wheat production does not suppress legitimate wheat purchases in
  probe states. (The real-game failures of §11 are rate-scaled, not suppression-based.)

---

## 8. Fertilizer Negative Control

- Probe P4: d8 planted-3 → BUY +1,149.4; d6 planted-1 → BUY +279.3; d10 planted-5 →
  DO_NOTHING −79.5. E1 near-neutral −195.9 band 1.8; E2 genuinely negative state −673.3.
- **Result: PASS** — no "never buy fert" rule; verdicts emerge from measured coverage/price/timing
  terms. (Real-game fert vetoes at mean −6,267 share the §11 rate-scaling failure.)

---

## 9. AMBIGUOUS Safety

- AMBIGUOUS is a first-class verdict with measured band (no fixed margin). In the 10-game
  experiment: **107 of 1,399 candidate-days were AMBIGUOUS (≈7.6%)**; in every such case the
  legacy order stood (fallback) — by construction no veto can fire on AMBIGUOUS
  (`recommend == 'DO_NOTHING'` required).
- Advisory smoke sample: d0 COW net=5.0 band=66.0 → AMBIGUOUS (band covers zero).
- Probe J: band measured from history length (12.0 on short history), verdict AMBIGUOUS when the
  band covers zero, decisive otherwise.
- **Result: PASS** — the ambiguous path is safe and exercised in real games.

---

## 10. Regression (Gate Requirement 8)

Re-run during this review, all 8 suites **PASS**:

| Suite | Result |
|---|---|
| test_allocation_logic | ALLOCATION LOGIC OK — 13 logical cases |
| test_navigation_parity | NAVIGATION PARITY OK |
| test_strategy_parity | STRATEGY PARITY OK (days 0–29, land 0–4) |
| test_planner_behavior | PLANNER BEHAVIOR OK |
| test_valuation_logic | VALUATION LOGIC OK — 19 logical cases |
| test_market_parity | PARITY OK — 5 games, 3,595 steps, 0 mismatches, 5/5 wins |
| test_coord_state | STATE OK — byte-faithful, sourced, deterministic, OFF-clean |
| test_coord_projection | PROJECTION OK — ledger identity, capacity clamp, force-dump gate, ON/OFF parity; 854.5 µs/step |

---

## 11. Economic Distribution and Failure Analysis (every negative root-caused)

**Distribution of per-seed deltas:** mean −8,525.0 | median −14,345.0 | min −25,870 (seed 3) |
max +10,074 (seed 7) | 4 positive / 6 negative | SD ≈ 14,360. Worst affected commodity paths:
herd completion (SHEEP/COW mid-season buys), feed (BUY_PRODUCT WHEAT), strawberry seeds.

**Root cause (attributed with hard evidence, reproduced on a clean baseline):**
1. The evaluator's capital term = `direct_cost × farm_cash_rate × time_to_value` and its labor
   term = `steps × step_value × saturation`, with `step_value = farm_cash_rate × money / (hands × 20)`.
2. On real trajectories `farm_cash_rate` measures **0.59–1.41/day** (cash base small relative to
   daily growth). The validated synthetic grid only ever produced **0.03–0.05** — the model's
   capital/labor terms were never validated in the real operating range.
3. Consequence on a clean (unpolluted) baseline registry, seed 1:
   - d13: SHEEP −8,009.2 (capital 6,065.2 = 500 × 1.01 × 12); STRAWBERRY q10 −16,173.9
     (capital 16,173.9); WHEAT seed −1,877.8; FERT −1,938.0; MELON −8,243.5.
   - d7: rate 0.59 → WHEAT seed −3,580.9 (capital 142, labor 133, plus branch differential).
4. Empirically the vetoed mid-season purchases are worth +$10k–$25k per game (6/10 seeds lost
   13.7k–25.9k); therefore the evaluator's refusal is **economically invalid on real cash
   trajectories**, and the overlay converts that invalidity into realized loss.
5. The 4 positive seeds show the same veto composition (73–93 mid-season vetoes) — they are
   variance within the same mechanism (lower measured rates → less damage + genuine waste
   trimming), not a distinct regime.

**Architectural mismatch (authority safety):** the evaluator's DO_NOTHING counterfactual
self-predicts the legacy gates re-buying tomorrow. The veto authority suppresses those gates
permanently (up to 113 mid-season vetoes in one game). The model's premise — "the system will
buy it tomorrow anyway" — is destroyed by the very authority it would power. Any future
authority design must either (a) fix the capital/labor scaling on real trajectories, and
(b) make the counterfactual aware of the override (e.g., re-firing budget, or add-only with
self-predicted gates intact).

**No negative seed was dismissed as an outlier**; the mechanism above reproduces the sign,
magnitude, and day-clustering of every regression.

---

## 12. Runtime and Resource Envelope

| Metric | Baseline A | Candidate B (overlay) | Envelope |
|---|---|---|---|
| Mean per-step | 0.84–1.31 ms | 1.68–2.45 ms | — |
| Production evaluator per-call | 12.75 ms (20 calls) | — | 1.6 vCPU / 6.5 GiB RAM |
| Worst-case day (24 h × candidate) | 306 ms (production) | 390 ms (probe) | 120 s |
| tracemalloc peak (one evaluation) | 65.4 KiB | — | < 100 MiB |
| Disk | — | — | 8 GiB HDD |

**PASS.** The advisory overhead is +0.65 ms/step (smoke) and the full overlay +0.8–1.0 ms/step;
worst-case day stays under 0.5 s — orders of magnitude inside the envelope. Memory impact
bounded (65.4 KiB/evaluation). Imports confined to `/kaggle_simulations/agent/`.

---

## 13. Fallback Contract

- Legacy policy is the unconditional fallback: any BUY/AMBIGUOUS/illegal/unmeasured/non-BUY
  order stands. **Fail-open count in the experiment: 0** (never failed to map, never threw).
- Legality respected: unaffordable candidates evaluate as legal=False (net 0.0, no veto) — e.g.,
  d7 cash-tight candidates in seed 1 (verified in clean-registry run).
- HIRE and BUY_LAND orders never evaluated/vetoed in any game (authority boundary respected).
- The advisory layer never changes decisions (smoke: byte-identical streams, same reward).
- **PASS** — the fallback itself is intact; the §11 failure is that the fallback is *needed far
  too often* because the verdicts are wrong on real trajectories.

---

## 14. Hidden-Rail Audit (six-way classification)

Static scan of `src/coord/evaluation.py` re-run: **0 hits** on every forbidden literal
(`MAX_`, day cutoffs, `unplaced <= N`, `UNPLACED_`, `BUY_UNTIL`, `MAX_SHEEP`, `<= 1 or`,
`<= 2 and`, `tests/`, `replays`, `opponent`). Import graph clean (evaluation loads after
config/state/projection/valuation/allocation; economy.py and state.py do not import
evaluation.py). Six-way classification:

1. **Legacy system rules** (economy.py gates): permitted domain logic; not present in the
   evaluator. ✓
2. **Implicit structural facts** (prices, crop timings, costs): taken from env constants. ✓
3. **Conditional state rules** (execution/cash/labor/capacity conditions): emergent from
   measured state, no fixed conditions. ✓
4. **Parameterized rules** (rate, step_value, saturation): measured per-game, no hard-coded
   values. ✓
5. **Advisory output** (net_value, band, verdict): output only; no authority. ✓
6. **Fixed decision heuristics**: **none found** — 0 hits. ✓

**No Class-6 parameter exists.** The failure identified in this review is an *economic
calibration* failure (measured-rate scaling vs real trajectories), not a hidden rail: the
evaluator contains no rule that "materially determines BUY" — it contains an opportunity-cost
model whose inputs are measured, but whose magnitude is invalid in the real operating range.

---

## 15. Parity and Authority Safety

- **COORD_BUY=False ≡ stage-3:** advisory smoke re-run — A and B action streams **byte-identical**,
  same reward; defaults restored (`COORD_LAYER=False`, `COORD_BUY=False`). test_coord_projection
  ON/OFF parity holds. ✓
- **COORD_BUY=True (intended) changes ONLY the BUY path:** the overlay touched only
  `action["market"]` BUY orders; HIRE/BUY_LAND/SELL/planner/strategy untouched; no adds. ✓
- **FAILING criterion (authority safety):** the veto authority's *effect* exceeds its design —
  it removes 73–113 orders/game whose removal is economically destructive. Authority safety
  requires the authority to be *right*, and the evaluator is not right on real trajectories.
  This is the deciding defect for the verdict.

---

## 16. Risks

| Risk | Severity | Detail |
|---|---|---|
| Economic invalidity on real trajectories | **CRITICAL** | capital/labor terms explode (rate 0.6–1.4 vs validated 0.03–0.05); −13.7k to −25.9k on 6/10 seeds |
| Counterfactual self-reference | **HIGH** | veto authority destroys the evaluator's own "gate re-buys tomorrow" premise |
| Over-trimming of early wheat | MEDIUM | d5–d7 wheat-seed vetoes (−232 avg) are the least harmful and may be genuinely wasteful — but indistinguishable from the harmful mid-season vetoes without the rate fix |
| AMBIGUOUS misclassification | LOW | 7.6% AMBIGUOUS, always falls back; band can still be miscalibrated if rate is wrong |
| Advisory-only regression risk | NONE | smoke proves byte-identical behavior; advisory layer remains safe |

---

## 17. Activation Boundary (what was tested, what was not)

**Tested:** veto-only authority on BUY_ANIMAL/BUY_SEED/BUY_PRODUCT orders, production evaluator
as-is, paired same-seed 10-game matrix, all probes, regression, parity, runtime, hidden-rail audit.

**NOT tested / NOT in scope:** HIRE, BUY_LAND, SELL, planner, strategy, global control,
any add/inject authority, any evaluator modification (explicitly forbidden during this review).

---

## 18. Blockers to Activation (in priority order)

1. **Fix the capital/labor opportunity-cost scaling on real cash trajectories** — the
   `farm_cash_rate`-driven terms must be re-derived/validated over real game trajectories
   (0.3–1.5/day range), not only the synthetic grid (0.03–0.05). This is a *research-model
   change* and requires a new authorization; it is not a tuning tweak and was not permitted here.
2. **Resolve the counterfactual self-reference** — any authority wiring must either keep the
   legacy gates' re-firing behavior inside the counterfactual, or be restricted (e.g., per-day
   veto budget) so the premise "the gate will buy tomorrow" stays true.
3. **Re-run the paired experiment** (seeds 1–10, plus at least 20 more) and demonstrate mean
   delta ≥ +3,000 with ≥ 8/10 non-negative seeds before re-submitting to an activation review.

---

## 19. Final Recommendation

**Verdict: C — NOT READY for limited activation.**
- The implementation gate evidence (regression 8/8, static scan 0 hits, byte-identical advisory,
  A–J/P1–P5 probes, runtime envelope) is fully reproduced and passes.
- The economic acceptance evidence **fails**: paired same-seed experiment shows unacceptable
  regression (mean −8,525, median −14,345, worst −25,870), root-caused and attributed to
  invalid opportunity-cost scaling on real cash trajectories plus an authority-safety
  counterfactual flaw.
- Per the authorization: "Do NOT recommend activation merely because all technical tests pass.
  Economic evidence and architectural safety are both required." **Economic evidence fails.**

The advisory layer (`COORD_BUY=False`) stays in place and is unaffected by this verdict.

---

## 20. Exact Next Step (pending explicit user authorization)

- **Do nothing further on activation.** `COORD_BUY` remains `False`; no commit, no push, no file
  moves, no evaluator changes.
- Recommended next step, IF the user authorizes a new research phase: re-derive and validate the
  capital/labor opportunity-cost terms against real game cash trajectories (measured rates
  0.3–1.5/day), then re-run the paired experiment (seeds 1–10 + 20 more) with the fixed model,
  and re-submit to a fresh activation review with this report as baseline.
- Raw evidence: `research/output/activation_matrix.json`, `research/output/activation_veto_log.json`,
  `research/run_activation_experiment.py`, `research/run_activation_probes.py`,
  `research/run_refinement_validation.py`, `research/smoke_buy_advisory.py`.