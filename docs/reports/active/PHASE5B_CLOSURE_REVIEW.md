# PHASE 5B — CLOSURE REVIEW (Combined Phase 5 + Phase 6 Evidence)

**Status:** `REVIEW DELIVERED — NO CORRECTION IMPLEMENTED — DECISION PENDING`
**Mode:** READ-ONLY synthesis. Zero src/tests changes. COORD_LAYER/SELL/BUY all False.
**Question under review:** Can Phase 5B be formally closed, and does any minimal
correction now carry causal justification?

**Evidence base (all artifacts verified on disk this session):**

| Source | Artifact | Verdict it carries |
|---|---|---|
| 5A forensics | `docs/reports/active/BUY_SIDE_PHASE5A1_FORENSIC_COMPLETION.md` | ROOT CAUSE PARTIALLY PROVEN |
| 5B implementation arc | `..._STATE_CORRECTION_IMPLEMENTATION.md`, `..._CORRECTION_COMPLETION_REPORT.md`, 5B1, 5B2, 5B3 (Option C design) | partially effective / design |
| 5B.4/5B.5 closure | `BUY_SIDE_PHASE5B4_FINAL_CAUSAL_CLOSURE.md`, `BUY_SIDE_PHASE5B5_FINAL_RESIDUAL_GATE.md` | PARTIALLY CLOSED (not 95%) |
| 5B.6 water/harvest | `research/output/wh_causal_summary.json`, `wh_split_accounting.json`, `wh_seed*_trace*.json` | WATER-veto REJECTED |
| 5B.7 veto bridge | `research/output/veto_bridge_report.json`, `veto_shadow_run.log`, `veto_shadow_seed*.json` | bridge closed; veto table partially stale |
| 5C reality alignment | `PHASE5C_REALITY_ALIGNMENT_REPORT.md` + `reality_alignment_report.json` | M1–M7 catalog |
| 5D M1 shadow | `PHASE5D_M1_WHEAT_SHADOW_VALIDATION_REPORT.md` + `m1_wheat_shadow_*.json` | $0 provably recoverable |
| Phase 6 | `PHASE6_LEADER_REVERSE_ENGINEERING_REPORT.md`, `p6_hypotheses.log`, `p6_baseline_traces.log` | H1–H9 + 6E cross-validation |
| SELL-side code facts | `src/economy.py:604,90,155`, `src/constants.py:146`, `src/coord/projection.py:363,435`, `src/planner.py:71-74`, `docs/AGENTS.md:20-21` | read-only citations |

**Explicit exclusion:** the parked, incomplete Phase-7 counterfactual matrix
(`research/output/p7_cf_results.json` — partial seeds only) is NOT used as
evidence anywhere in this review. Phase 6 hypotheses are treated strictly as
*behavioral observations with named counter-evidence*, never as facts.

---

## 0. Executive answers (detail in sections A–H)

| # | Question | Answer |
|---|---|---|
| 1 | Confirmed | 8 causal findings — all *evaluator-internal* or *descriptive-structural*; none connects a fix to farm reward (§A) |
| 2 | Refuted | 8 hypotheses, incl. WATER-veto displacement, all-or-nothing scheduler, 560×8 spread, "95% closed", M1-recoverable (§B) |
| 3 | Valuation-only | 6 items — true statements that change no decision (§C) |
| 4 | Unproven | 9 items — incl. every portfolio-level reward lever (§D) |
| 5 | Phase 6 → Phase 5 reinterpretation | 5 material changes; biggest: per-decision evaluator accuracy is the wrong layer; SELL realization is the largest unmodeled economic variable (§E) |
| 6 | Defensible minimal correction? | **NO** — no candidate passes the three-gate test today (§F) |
| 7 | Why not | Mechanism proven ≠ decision-relevant (advisor OFF) ≠ reward-relevant (no completed causal experiment); the one systematic projection bug yields $0 (§G) |
| 8 | Smallest remaining evidence gap | Executed-SELL telemetry in our own traces (+ one bookkeeping reconciliation inside 5B.5) (§H) |

---

## A. CONFIRMED (causal, within measured scope)

**A1 — Veto-harm accounting is deterministic bias, not uncertainty.**
Four harmful vetoes (s6 WHEAT8@d14, s12 STRAW10@d13, s15 WHEAT8@d12, s17
SHEEP1@d12): evaluator error 6,242 / 4,143 / 5,795 / 5,184 vs bands
120 / 200 / 150 / 334 → error/band = 52× / 20× / 38× / 15×, same sign 4/4
(5A §16, §19). The band rule under-covers by an order of magnitude; this is a
model bias, provably not sampling noise.

**A2 — Dominant error mechanism: downstream global-`feed_ok` coupling +
per-tile/per-animal state loss at CropView→BranchState.**
Feed_ok per-animal variance explains ~40–60% of veto error; cash-timing
~15–25%; valuation under-estimate ~5%; the residual is attributed to missing
`unit_task` / `consecutive_unwatered` / `watered_today`-history / `pending`
state in BranchState, with 1-day WATER/HARVEST ordering shifts proven as the
direct mechanism (5A §2–4; 5B.4 §3; 5B.5 §3–4). Fix1 exonerated (5A §13).

**A3 — WATER-veto displacement is NOT the harm mechanism (5B.6).**
Forced water-bias arm loses 19,046 / 29,291 / 35,327 / 22,977 reward vs
control, while the measured DIRECT water value loss is only 1,950–4,159
(bonus deficits of 14–23 units; weed_deaths = 0 in 4/4; trace parity exact).
≥4.5–8× amplification → harm flows through systemic/model response, not
through water taken from crops. (Note: `wh_causal_summary.json` and
`wh_split_accounting.json` use two overlapping-but-not-identical direct-loss
accountings — 910–4,159 vs 1,950–4,159; the amplification conclusion holds
under both.)

**A4 — M1 is a real, systematic, two-term projection bug — with zero
decision impact.**
Predicted 0 units on 73/73 wheat advisory rows vs realized 1u/tile in 278/278
tiles (5C §1, M1). Root cause duplicated: `yield_units: 0` literal
(evaluation.py candidate construction) + empty bonus window `range` when
`ws>=fy` (state.py). 5D verified the fix changes predictions (0 → 2..8) —
and flips 0/16 decisions (see C1).

**A5 — DO_NOTHING branch self-buys via the seed gate (branch_diff ≡ 0).**
Measured, not inferred: both branches converge because the branch sim
self-predicts the agent's own seed-gate purchase one day later, liquidated at
SEASON_END; net ≈ −direct_cost regardless of the yield fix (5D Results).

**A6 — The recorded veto table is partially stale.**
s12 STRAW10@d13: current evaluator returns BUY +8,951.6 vs recorded official
−300 (`net_reproduced: false`, veto_bridge_report.json). s15 WHEAT8@d12 now
AMBIGUOUS (net 0.0). Only s6 WHEAT8@d14 (−89.8 vs −200) and s17 SHEEP1@d12
(DO_NOTHING, "illegal: not affordable") reproduce directionally. The 5A/5B
per-veto magnitudes are attached to a veto set that no longer fully exists.

**A7 — At least one recorded "harmful" veto is economically correct.**
MELON6@d12 (5C M3): free_exact = 0, melon season closes d13, land frees d14 →
deferred planting impossible; veto correct, harm $0 proven.

**A8 — Structural portfolio gaps exist in OUR controlled baseline traces
(6E, 4/4 seeds).**
W@25 = 0/0/7/0 vs leaders 28–46; wheat field peaks early (22–24 tiles @d7–8)
then shrinks vs leaders' monotone ramp to ~33; shed wheat @d19 = 0 while
feeding herds of 13–15 (feed coverage 0.00; H8 invariant violated 4/4);
melons harvested as late as d22–23 at $183–249 vs $272 peak. These are
CONFIRMED as behavioral descriptions. Their reward-causality is UNPROVEN (D).

---

## B. REFUTED

- **B1 — WATER-veto displacement hypothesis** (5B.6; see A3). REJECTED.
- **B2 — "Scheduler is all-or-nothing"** (5C M3 probe): free=0→[] but
  free=3→[(12,3)]. Refuted.
- **B3 — Strawberry cohort projection error** (5C M4): prior "40 vs 74"
  compared unlike sets; per-tile model matches realized mode 4u (109 tiles
  exactly). Measurement artifact. Refuted (5B.7 interim statement corrected).
- **B4 — Execution-spread = 560×8 = 4,480** (5B.4/5B.5): double-counted
  per-tile; corrected to ~70 (64× overestimate), overlapping `unit_task`.
- **B5 — "seed_plan shift explains ~30%"** (5A §12): measured ~10% average
  (s6 1.8%, s15 8.4%).
- **B6 — "Fix1 causes the harmful vetoes"** (5A §13 ablation): same sign,
  same veto pre/post Fix1. Refuted.
- **B7 — "Phase 5B is 95% causally closed"** (5B.4 exec summary; repeated in
  5B.5 exec summary): 5B.5's own final verdict and final evidence tables say
  NOT closed — explained 25.2–75.8% per veto in the tables vs the exec
  summary's 95% claim. The "95%" figure is refuted by the report's own data.
- **B8 — "Fixing the M1 projection recovers value"** (5D): $0 provably
  recoverable; 0/16 decision flips; the $5,475 ceiling collapses.

---

## C. VALUATION-ONLY (true, but changes no decision)

- **C1 — M1 wheat zero-yield projection.** 16/16 cases VALUATION_ONLY,
  0 flips (5D classification). The ceiling ($5,475 / 4 seeds) is an upper
  bound assuming forced execution that ignores land displacement of the
  berry program and labor contention (5D non-claims) — never an expected
  gain.
- **C2 — Melon SELL-side gate is non-binding (static proof + code).**
  `src/economy.py:604`: sell all melon while `price ≥ 30 OR day ≥ 12`; melon
  price never sits below 30 in any measured game → the agent already sells
  melon on sight. Any melon-value leak is harvest/production-side timing,
  not the sell gate. (Corollary from the v-era record
  (`docs/PHASE4_GAP_ANALYSIS.md`): our first executed sale came d11 @$118
  after the d10 $271 peak — a gate problem then; leaders' own d10 orders
  were partially REJECTED for the opposite reason, empty shed at order hour.
  Execution ORDERING (harvest→shed→sell), not gate policy, is the live
  sell-side risk.)
- **C3 — M2 melon base-unit −1u/tile under-statement** (5C): systematic,
  magnitude-only; BUY margins wide (net up to +5,343.7), flip risk ≈ 0.
- **C4 — H1 (idle cash) and H2 (labor ramp) as local levers.** The CURRENT
  baseline is already compliant in sim (hands≥12 by d10–12; ≤1 idle-cash day;
  6E). The ladder violations (OURS#1) are game/opponent-specific, not code
  properties. No local decision changes.
- **C5 — H7 (never buy SE land).** Zero leader support (7/7), but the
  absence-of-evidence caveat is explicit in Phase 6; no sim ablation run.
  Not actionable on current evidence.
- **C6 — 5C ceilings generally** (M1 $5,475 etc.): ceilings on
  decision-linked value under perfect execution, explicitly not reward
  claims (5C §4).

---

## D. UNPROVEN

- **D1 — Option C (BranchState per-tile state) recovers any reward.** Design
  selected (5B.3; re-selected 5B.4 §16 / 5B.5 §12), never implemented. Given
  5D's demonstrated projection→decision decoupling, evaluator-accuracy value
  is unknown; the evaluator is advisory and OFF (COORD_BUY=False).
- **D2 — The residual veto-error accounting is complete.** 5B.5 is internally
  inconsistent: exec summary claims residual 311–611 (5–10%) after overlap
  merges; its own final tables show residuals 1,003–3,879 (explained
  25.2–75.8%). Both cannot be right; neither is audited.
- **D3 — H3 melon window discipline as a reward lever in sim.** The ~$12.9k
  window-miss figure (OURS#0 ladder game) is SUBMITTED-order value at an
  assumed held peak price — an upper bound by construction (order cap 10
  orders/turn, `src/constants.py:146`, extras silently dropped; shed cap 100
  with EOD discard, `docs/AGENTS.md`; inventory-dependent price curve where
  gluts crash premium goods toward the $1 floor). Our own traces contain NO
  market-order telemetry (6E: "Exact SELL timing is not recorded in
  traces"). Sim-side, the baseline re-plants and completes late harvests at
  $183–249 vs $272 peak, so the true sim gap is smaller than the raw window
  gap and is unmeasured.
- **D4 — H4+H5 (berry→wheat conversion timing) as a reward lever.**
  Structural gap confirmed (A8); causal test designed but incomplete and
  parked.
- **D5 — H8 (feed buffer) as a reward lever.** Invariant violation confirmed
  4/4; but E1's full-feed lesson shows naive feed stocking can destroy
  value; causal test designed but incomplete and parked.
- **D6 — H6 (fertilizer export) magnitude.** Leaders' 136–1,776 submitted
  units are submission-inflated (shed cap forces flow-selling; orders
  reject); directional only (Phase 6 H6 counter-evidence). Our 265/45 vs
  their range is a real behavioral difference of unknown value.
- **D7 — M5 animal-production bias direction** (5C): naive shed-delta is
  understated by construction because SELL drains are ignored (WOOL 6 vs 18,
  MILK 33 vs 40). Requires SELL-aware reconciliation before any claim.
- **D8 — Ladder-vs-local transfer.** v13/v15 history shows leaderboard gains
  invisible locally and vice versa; no local win predicts ladder win.
- **D9 — H7 SE-land ablation** (see C5).

---

## E. Phase 6 findings that materially change the Phase 5 interpretation

**E1 — The object of study was second-order.** Phase 5A/5B measured
evaluator-internal errors of ~4–6k per veto. Phase 6 measured portfolio-level
edges an order of magnitude larger (melon window ~$12.9k on ONE ladder game;
endgame wheat sprint structurally absent). The evaluator is an OFF advisory
layer; its errors currently touch nothing. Phase 5B's causal accounting is
internally valid but was aimed at a component with zero live decision
authority.

**E2 — 5D's $0 result is now principled, not incidental.** Phase 6 synthesis
(independently derived from leader replays): "WATER/HARVEST/FEED are
maintenance floors inside the cash loop, not profit centers — which is why
leaders never optimize them in isolation (and why Phase 5D found zero
recoverable value in fixing the evaluator's wheat-yield bug for decision
purposes)." Two independent methods converge on the same conclusion.

**E3 — SELL is a first-class economic variable that Phase 5 accounting
treated as a seam, not a measurement.** The 5A "actual" harm figures counted
production, feed, cash and labor, but sales entered via the branch model's
`policy_sales` SELF-PREDICTION (`src/coord/projection.py:435-437` explicitly
labels this seam) — never as executed market outcomes. Meanwhile:
executed-vs-submitted divergence is structural (cap 10 orders/turn; extras
silently dropped), the shed discards overflow beyond 100 at end-of-day, and
prices are inventory-dependent (premium goods crash on gluts toward the $1
floor). The largest single measured edge in the entire corpus (H3 timing,
~$12.9k) lives entirely on this unmeasured side. Any future profitability
claim — including every counterfactual in the parked matrix — must account
for sell-side realization: what sold, when, at what executed price, after
order-cap and shed constraints.

**E4 — Hypothesis re-prioritization.** H1/H2 demote (baseline compliant in
sim); H4/H5/H8 confirm as the structural gap set on our own controlled
traces (6E); H3 stays replay-side with bounded sim support; H6/H7 remain
directional. Phase 5's "harmful veto" framing does not survive as the top
reward question — it survives as an evaluator-quality question.

**E5 — Single-game evidence is weak (H9).** KAWASHIGI scored 43.3k and
118.5k playing the same strategy family; within-agent variance tracks
execution details. This retroactively warns that per-veto magnitudes
measured on single games (5A) carry wide uncertainty — consistent with
5B.5's bookkeeping instability (D2).

---

## F. Is a minimal correction now defensible? — NO

Three gates must ALL pass: (i) proven mechanism, (ii) decision relevance,
(iii) reward relevance. Candidates assessed:

| Candidate | (i) Mechanism | (ii) Decision | (iii) Reward | Verdict |
|---|---|---|---|---|
| Option C — BranchState per-tile state (`unit_task`, `consecutive_unwatered`, `watered_history`, `pending`) | PROVEN for evaluator accuracy (A2) | NONE — evaluator OFF; and 5D proved projection fixes need not flip decisions (0/16) | NONE measured; the analog case (M1) yielded $0 | FAILS ii+iii |
| Widen veto bands (error/band 15–52×, A1) | PROVEN bias | NONE — evaluator OFF | NONE; bands sit on a self-referential projection (`branch_diff≡0`, A5) — widening them validates a number with no external referent | FAILS ii+iii |
| Portfolio changes: H4+H5 conversion, H8 feed buffer, H3 window, H6 export, H7 SE | STRUCTURAL only (A8) — behavioral, not causal | Would be real (planner-level) | UNPROVEN (D3–D6); the causal experiments exist only as an incomplete parked matrix | FAILS iii |
| Re-activate `MELON_EARLY_EXIT` (exists at `planner.py:71-74`, default OFF — behaviorally confirmed by base-arm parity) | Plausible | Yes (planner-level) | UNPROVEN; harvest-side only — the sell gate is already non-binding (C2), so its value is bounded by harvest-timing gains nobody has measured in sim | FAILS iii |

The one correction class with a proven mechanism (evaluator accuracy) fails
decision- and reward-relevance; the correction class with plausible reward
relevance (portfolio) fails causal proof. Implementing either now would
repeat the exact pattern Phase 5B was created to stop: acting on unvalidated
causal chains.

---

## G. Why no correction is justified — exact reasoning

1. **The advisor is OFF.** `COORD_BUY=False` (asserted every run, all
   phases). Evaluator-accuracy corrections change nothing until activation,
   and activation is a separate, later decision.
2. **Projection accuracy ≠ decisions.** The only systematic projection bug
   found (M1) was fixed in shadow and flipped 0/16 decisions — the
   DO_NOTHING branch self-buys through the seed gate (A5). This is a
   measured, structural property of the primitive's semantics, not bad luck.
3. **Decisions ≠ reward.** No completed experiment connects ANY available
   change to farm-level reward. The structural gaps (A8) are real, but their
   causal reward test is the parked, incomplete matrix — excluded from this
   review by scope and by the partial-data rule.
4. **The largest known edge is unmeasured on our side.** SELL realization
   (E3) is absent from our traces. Any correction justified while sell-side
   execution is unmeasured would be justified on an incomplete economic
   model — the precise omission this review is directed to never repeat.
5. **The accounting itself is not settled.** 5B.5's residual is internally
   inconsistent by a factor of ~3–12× (D2). A closure claim built on an
   unaudited residual would manufacture certainty.
6. **Project standard.** "تحسّن reward في بذرة واحدة ليس نجاحًا" — improvement
   must be general and causally justified; nothing on the table currently
   meets that bar.

---

## H. Smallest remaining evidence gap(s) blocking formal closure

**Gap 1 (accounting only, zero new experiments): reconcile the 5B.5
residual.** The exec summary (311–611; 5–10%) and the final tables (1,003–
3,879; 25.2–75.8% unexplained) disagree. One audit pass over
`veto_bridge_report.json` + the 5B.4/5B.5 component tables — with overlaps
(`unit_task`↔execution, WATER↔`unit_task`, pending↔feed,
WHEAT_ZONE↔seed_plan) merged once under a stated rule — produces a single
defensible residual figure. Without it, "PARTIALLY CLOSED" has no number
attached.

**Gap 2 (one instrumented re-run, zero behavior change): executed-SELL
telemetry in our own traces.** Per-day accumulators (`sell_orders_by_day` /
`buy_orders_by_day`) already exist in the marginal-measurement registry
design, but the 5B.6/6E traces recorded no market orders. Re-running the 4
parity seeds with sell-side logging (submitted vs executed vs rejected, per
item per day, plus EOD shed overflow) closes, in one stroke: (a) M5's
SELL-aware reconciliation (D7), (b) sim-side H3 window-loss accounting (D3),
(c) the sell-side realization baseline every future counterfactual must use
(E3). This is the smallest NEW-evidence gap; everything else (causal
portfolio tests) is strictly larger and — per the roadmap — gated behind
Phase 5B closure, not inside it.

Everything else that remains open (D1, D3–D6, D8–D9) is either gated behind
closure by the roadmap or is explicitly a post-closure research question.

---

## I. Closure options for your decision (no action taken)

- **Option 1 — Close now, as-is.** Verdict: "CAUSAL ROOT CAUSE PARTIALLY
  CLOSED (residual documented, unaudited); NO correction justified;
  evaluator remains OFF; portfolio hypotheses remain RESEARCH hypotheses."
  Cheapest; leaves Gap 1/Gap 2 open as documented caveats.
- **Option 2 — Close after Gap 1 + Gap 2.** One audit pass + one
  instrumented parity re-run (zero behavior change, src/tests untouched).
  Produces an airtight residual figure and the sell-side realization
  baseline. Recommended if 5B's closure is meant to be load-bearing for
  later phases.
- **Option 3 — Keep 5B open** until the causal portfolio matrix completes.
  Not recommended: it makes 5B hostage to work the roadmap places after it,
  and none of that work changes the evaluator-accuracy conclusions above.

**This review recommends Option 2**, and recommends NO production correction
in any case. Phase 6 findings remain available as the evidence bank for
whatever follows closure.

---

## Non-claims
- No claim here is proven beyond its cited artifact.
- Phase 6 leader behaviors are observations with named counter-evidence, not
  facts about causality; "leaders do X" is nowhere treated as "X causes the
  lead".
- No primitive-level improvement is assumed to be farm-level reward.
- The parked counterfactual matrix contributed ZERO evidence to this review.
- src/ and tests/ untouched; COORD_LAYER/SELL/BUY all False; Phase 5B
  formally remains OPEN pending your decision; no new phase created.

## STOP
Awaiting your decision (Option 1 / 2 / 3, or other) before any further action.

---

# ADDENDUM — Option 2 Execution (2026-08-22)

**Status:** `GAPS EXECUTED — CLOSURE STILL PENDING USER APPROVAL`
Per user authorization of **Option 2 only**: Gap 1 and Gap 2 were executed
exactly as scoped. No src/tests changes; no production correction; no new
phase; no Phase-7 work; no reward-level conclusions from incomplete data.

---

## Gap 1 RESULT — Residual Accounting Audit (documentation only; zero experiments)

**Ground set (identical across 5A §16, 5B.4, 5B.5):** actual per-veto errors
s6 WHEAT8@d14 = $6,242 · s12 STRAW10@d13 = $4,143 · s15 WHEAT8@d12 = $5,795 ·
s17 SHEEP1@d12 = $5,184. Total error = **$21,364**.

**The two conflicting scopes inside 5B.5:**
- Exec summary + §2 claim: "95% causally closed", residual **311–611
  (5–10%)**, "explained 3031+1771=4802 of 6242 (76.9%)".
- §13 final tables compute: explained 3,536 / 3,140 / 3,468 / 1,305 →
  unexplained **2,706 / 1,003 / 2,327 / 3,879**, with final verdict "not 95%
  closed".

**Root causes of the discrepancy (each verified against report text):**
1. **Published draft algebra.** §2's seed-6 cell contains the literal,
   unresolved self-argument "…so residual 2552−105−150=2297? Actually
   2552−(35+32+400+38)=205+? Wait 2552−505=2047" immediately before
   asserting "**311 after overlap removal**". None of the three inline
   computations equals 311; no table row anywhere derives 311 (or 611).
   The 95% figure descends from this never-completed step (and from 5B.4's
   identical exec-summary pattern, which 5B.4's own final verdict already
   retracted: "not 95% closed").
2. **Seed-specific values globalized.** "3031 explained" is the SEED-6-ONLY
   baseline; §2 itself lists s12 = 2,635, s15 = 2,963, s17 = 800. The exec
   summary generalizes 3031 across all seeds and quotes its range against
   s6's denominator.
3. **Double-counted merges.** The "+1771" added on top of 3031 includes at
   least seed_plan 1,200 + WHEAT_ZONE 200, which are ALREADY inside the 3031
   baseline per 5B.5's own §7 overlap table (WHEAT_ZONE merged INTO
   seed_plan). The +1771 appears nowhere else and is not derivable from the
   documented merge treatment.
4. **Component re-valuation drift.** §13's component table re-values feed at
   20 (5A used ~960) and price at 84 (5A used 144) while still ADDING the
   state-loss terms on top of the old baseline — two mutually exclusive
   valuations of the same mechanisms coexist. The fresh s6 component sum
   (2,024) matches neither 3,536 nor 4,802.
5. **Stale sections left in place.** A §10-region table still shows
   "Residual 2777" and §13's header repeats it, while §13's own rows compute
   2,706; s17's uncertainty term (70) is counted as explained while s6/s12/
   s15's (154/90/150) are not.

**Adopted accounting:** the ONLY form that closes arithmetically for all four
seeds (explained + unexplained = actual error, verified row by row) is §13's
additive form. It is adopted as PRIMARY, with the caveat that its baseline
embeds older, larger component valuations — so it is an UPPER BOUND on causal
attribution:

| Metric | Value |
|---|---|
| Total veto-harm error (4 vetoes) | $21,364 |
| Causally attributed (≤ upper bound) | $11,449 = **53.6%** |
| Residual | $9,915 = **46.4%** |
| Residual per veto | **$1,003 – $3,879** (24.2%–74.8%) |
| Dominant residual | s17 SHEEP1: $3,879 (74.8% of that veto's error) |

**Corrected status:** "causally attributed ≥ ~54% (upper bound); residual ≤
~46%" — the "95% closed / residual 311–611" claim is RETRACTED as a drafting
artifact. Corrected verdict string for Phase 5B accounting: **CAUSAL ROOT
CAUSE PARTIALLY CLOSED — attributed ≤54% (upper bound), residual ≥46%,
s17-dominated.**

**Impact on prior conclusions:** none change. Option C design selection,
zero-Class-6 finding, gates-OFF status, and the WATER-veto/M1 refutations
are unaffected. Practical stakes remain bounded: these four vetoes attach to
a partially stale veto set (STRAW10 no longer reproduces) on an advisor that
is OFF.

---

## Gap 2 RESULT — Executed-SELL Telemetry (parity re-run, zero behavior change)

**Method.** `research/run_sell_telemetry.py` runs the production agent twice
per seed (PLAIN, then INSTRUMENTED) on the standard deterministic sim
(`make("kaggriculture", seed=S)`, 720 steps, opponent "starter"). The
instrumented run adds four IN-MEMORY, pass-through-only wrappers:
`MarketEngine.build_orders` (SUBMITTED orders, our seat),
env `_process_market` (per-turn P0 money deltas, seat-identity capture),
env `_commit_unit` (per-UNIT SELL outcome: executed vs rejected-with-empty-
shed, at the EXACT quoted pre-commit inventory price; plus BUY_* spend),
env `_drop_inventories_to_shed` (EOD hand→shed inflow and overflow beyond
capacity 100). Every wrapper calls the original and returns its result
unmodified; all are restored in `finally` with identity asserts; COORD_*
gates asserted False around every game. No src/tests edits; no evaluator/
policy/strategy change; no correction inference.

**Parity verification (hard gates, ALL PASS 4/4):**

| Seed | Plain reward | Instrumented reward | Stored 5B.6 | Hourly money curve | EOD snapshots | Verdict |
|---|---|---|---|---|---|---|
| 6 | 80,705 | 80,705 | 80,705 ✓ | identical | identical | PARITY OK |
| 12 | 76,742 | 76,742 | 76,742 ✓ | identical | identical | PARITY OK |
| 15 | 76,664 | 76,664 | 76,664 ✓ | identical | identical | PARITY OK |
| 17 | 58,883 | 58,883 | 58,883 ✓ | identical | identical | PARITY OK |

Additional instrumentation-validity checks: agent calls == market-processing
calls (719 = 719 every seed); money reconciliation on every turn without
HIRE/BUY_LAND (Σ executed-sell revenue − Σ executed-buy spend == observed
money delta): **0 mismatches in 2,233 checked turns**. The telemetry is
therefore provably behavior-transparent and arithmetically exact.

**Measured SELL realization (our seat; executed units at exact quoted prices):**

| Seed | Crop | Submitted u | Cap-cut u | Executed u | Rejected u | Avg executed $ |
|---|---|---|---|---|---|---|
| 6 | FERT / MELON / MILK | 284 / 107 / 156 | 0 / 0 / 0 | 281 / 107 / 129 | 1 / 0 / 5 | 83.89 / 233.36 / 303.47 |
| 6 | STRAW / WHEAT / WOOL | 173 / 207 / 90 | 0 / 0 / 0 | 132 / 130 / 78 | 6 / 14 / 3 | 189.88 / 38.96 / 242.79 |
| 12 | FERT / MELON / MILK | 321 / 64 / 161 | 0 / 0 / 0 | 312 / 64 / 133 | 1 / 0 / 5 | 81.31 / 248.86 / 275.79 |
| 12 | STRAW / WHEAT / WOOL | 194 / 215 / 111 | 0 / 0 / 0 | 142 / 135 / 90 | 4 / 13 / 2 | 256.33 / 40.47 / 146.26 |
| 15 | FERT / MELON / MILK | 306 / 125 / 159 | 0 / 0 / 0 | 296 / 125 / 132 | 3 / 0 / 4 | 82.61 / 223.53 / 268.37 |
| 15 | STRAW / WHEAT / WOOL | 149 / 213 / 94 | 0 / 0 / 0 | 115 / 131 / 78 | 6 / 13 / 3 | 218.29 / 42.83 / 166.56 |
| 17 | FERT / MELON / MILK | 283 / 60 / 105 | 0 / 0 / 0 | 280 / 60 / 87 | 1 / 0 / 4 | 83.91 / 250.08 / 159.62 |
| 17 | STRAW / WHEAT / WOOL | 194 / 203 / 137 | 0 / 0 / 0 | 145 / 132 / 117 | 6 / 13 / 4 | 196.15 / 38.74 / 234.38 |

**Key measured facts (no interpretation beyond the numbers):**
1. **The 10-orders/turn cap is NOT binding for our baseline**: 0 turns over
   cap, 0 cap-cut units, all four seeds. In OUR games the submitted-vs-
   executed gap comes entirely from STOCK exhaustion (orders persisting
   while the shed is empty), concentrated in WHEAT (13–14 rejected
   units/seed, ~6% of submitted); MELON rejections are 0.
2. **Stock-out rejections are small but real**: 25–33 rejected units/seed
   (~3–5% of submitted) across crops.
3. **Melon realization**: 100% of submitted melon executed; average executed
   price = 82.2%–91.9% of the $272 replay-side d10 reference peak (per-unit
   prices captured exactly; the average reflects the baseline's known late-
   dribble pattern). No counterfactual is computed here, by scope.
4. **Shed overflow essentially absent**: 1 discarded unit total (seed 15);
   the EOD-discard channel is inactive for us locally.
5. **Fertilizer export is active in sim**: 280–312 executed units/seed at
   ~$81–84 — factual context for the Phase-6 H6 comparison (ladder
   SUBMITTED counts were 265/45).
6. WHEAT realized averages ($38.74–$42.83) sit near the 5C measured mean
   (~$35.9) plus late-season drift — consistent with prior measurement.

**Artifacts:** `research/run_sell_telemetry.py`,
`research/analyze_sell_telemetry.py`,
`research/output/sell_telemetry_results.json`,
`research/output/sell_telemetry_summary.json`,
`research/output/sell_tel_run.log`.

**Scope limits / remaining uncertainty:**
- Local sim only (4 seeds, "starter" opponent); ladder markets differ
  (main-review items E3/D8 stand).
- `prices0` are hour-0 snapshots; the $272 peak is the Phase-6 replay-side
  reference, not a per-seed local maximum.
- Describes the CURRENT agent's sell realization only; does NOT validate any
  counterfactual's sell assumptions; no reward-level conclusion drawn.

---

## Closure-readiness verdict (pending YOUR approval)

With Gap 1 (residual corrected to **attributed ≤54% upper bound, residual
≥46%, s17-dominated** — the "95% closed / 311–611" claim retracted as a
drafting artifact) and Gap 2 (executed-SELL realization baseline established
under exact 4/4 parity), **Phase 5B is now formally closable** with the
proposed verdict:

> **PHASE 5B CLOSED — CAUSAL ROOT CAUSE PARTIALLY CLOSED.**
> Veto-harm accounting attributed ≤54% (upper bound; residual ≥46%,
> s17-dominated). No correction causally justified; evaluator remains OFF
> (COORD_BUY=False). Executed-SELL realization baseline established
> (4-seed parity-exact). Portfolio hypotheses (H3/H4/H5/H6/H7/H8) remain
> RESEARCH hypotheses pending causal validation. Phase 6 findings stand as
> the evidence bank.

Closure does NOT mean: any correction implemented, any gate activated, or
any portfolio hypothesis promoted to fact. Per your instruction, **Phase 5B
is NOT closed until you approve**; after approval the roadmap proceeds to
the Phase 6 review, then Phase 7.

## STOP (updated)
Awaiting your approval to formally close Phase 5B.




