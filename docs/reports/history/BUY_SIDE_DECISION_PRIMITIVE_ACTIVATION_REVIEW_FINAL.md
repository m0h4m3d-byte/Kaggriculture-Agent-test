# BUY-SIDE DECISION PRIMITIVE — ACTIVATION REVIEW (FINAL)

**Gate:** BUY-SIDE ACTIVATION AUTHORIZATION (post-implementation review, corrected fork)
**Reviewer:** opencode (agent) — evidence reproduced, **no code modified during this review**
**Date:** 2026-08-20
**Baseline immutable HEAD:** `2d6c2143656be86e07200818e803c3b74f59615e` (tag `stage-3-final`)
**Production code under review:** corrected fork `research/cf_fork/fork_eval.py` (advisory-only; `COORD_BUY=False`; production evaluator `src/coord/evaluation.py` NOT modified)
**Status of this review:** COMPLETE — **VERDICT: CONDITIONALLY READY**

---

## 0. Executive Verdict

**CONDITIONALLY READY.**

The corrected Buy-Side Decision Primitive is **economically coherent, technically sound, and
safe as an advisory device**, and it resolves the two defects that produced the prior review's
NOT-READY verdict (capital-opportunity and labor-opportunity terms that exploded on real cash
trajectories; the counterfactual self-reference). Evidence reproduced during this review:

- **Identity exact** (branch_diff = Δsales − Δpurchases + Δterminal, err 0.0 on 1,030 evaluations).
- **Parity 218 compared / 0 mismatches; regression 53/53 (8 suites); two-pass self-reference
  290/290 with coherent refusals 143/143 and **veto rebuy 0 (0.0%)**.
- **Baseline integrity verified**: the 3 modified production files are exactly the refinement
  layer; `COORD_BUY=False`; OFF-path byte-identical; `evaluation.py` unreachable under OFF.
- **No hidden rails**: 0 hits on every forbidden literal; no `one_recent`, no seed-38 rule, no
  sheep caps, no day cutoffs, no opponent/leaderboard logic; pure, read-only, deterministic,
  state-derived.
- **Runtime**: worst-case day 0.09 s, max single call 33 ms, memory ≤ ~85 MiB (fork itself
  97 KiB/eval), submission delta ≈ 70 KiB — orders of magnitude inside the envelope.
- **Generality**: BUY / DO_NOTHING / AMBIGUOUS all arise across SHEEP, COW, FEED WHEAT, WHEAT
  seed, MELON, STRAWBERRY, FERTILIZER, and verdicts flip with state (positive / negative /
  ambiguous all present).

**Why CONDITIONALLY READY and not READY** (per the review's decision rule — use CONDITIONALLY
READY if any material evidence depends on the contaminated veto-overlay or an unresolved
model-form limitation):

1. **Contaminated veto-overlay ground truth.** The refusal-economics evidence (criterion C1)
   in the corrected validation was produced by a veto-overlay harness that hard-blocked
   re-buyable orders (78–96% of its vetoes). The uncontaminated faithful arm shows the genuine
   refusal population is ~neutral on 9/10 seeds with **one material false-refuse (seed 6,
   −6,638)**, and contaminated seeds 8/10 drop −10,147/−19,751. C1's reward-grounding claim
   therefore remains **CONDITIONAL** on uncontaminated ground truth.
2. **Unresolved model-form limitation.** The fork's seed branch plants the candidate's own
   seeds only at the **measured historical planting rate**. When that rate is 0 (agent did not
   plant the crop in the last 3 days), the fork judges last-day seed purchases dead weight and
   refuses them — even though the real planner plants them and they produce. Directly confirmed
   (synthetic MELON, d13): rate=0 → **DO_NOTHING net −480**; rate>0 → **BUY net +3,375**. This
   is the seed-6 false-refuse (−6,638).

**No activation is authorized. `COORD_BUY` remains `False`.** This review is a decision gate
only; the advisory layer and all production code are untouched. Per the authorization: do NOT
commit, do NOT push, do NOT move files, do NOT modify the evaluator. **STOP after delivery.**

---

## 1. Baseline Integrity (VERIFIED)

| Item | Result |
|---|---|
| HEAD | `2d6c2143656be86e07200818e803c3b74f59615e`, tag `stage-3-final` |
| Modified files | exactly 3 — `src/coord/config.py` (+9: `COORD_BUY` toggle, default `False`), `src/coord/state.py` (+6: diagnostic-only `h0_buy_evaluations`, `last_buy_evaluation`), `src/main.py` (+16: advisory block gated by `if coord_cfg.COORD_BUY:` at line 132) |
| Untracked | `src/coord/evaluation.py` (new refinement module), reachable **only** inside the `COORD_BUY=True` gate |
| OFF-path behavior | `COORD_BUY=False` → evaluation.py never imported, advisory block never executed; parity smoke byte-identical |
| Regression re-run | **53 passed** (8 test files), including test_coord_projection ON/OFF parity |

Diffs reviewed line-by-line; all three files are the refinement layer only. No production
decision logic changed outside the `COORD_BUY` gate.

---

## 2. Validation-Reference Limitation: the Veto-Overlay Artifact (RESOLVED)

**What the artifact was.** The corrected validation's overlay ground truth (seeds 1–10) used a
harness veto that hard-removed a legacy BUY order when the fork said `DO_NOTHING`. A join of the
veto log to the paired rows showed **78–96% of vetoed orders were re-buyable** — the fork's
nothing-branch gate re-buys within 2 days. The harness permanently suppressed them, converting
a 1-day deferral into either a benign delay or a permanent loss when the planting window closed
(STRAWBERRY last day 22, MELON 13, WHEAT 28).

**Contaminated arm (previous evidence):** 8/10 seeds improved; seeds 8 (−10,147) and 10
(−19,751) dropped — both from blocking re-buyable strawberry orders near the last planting day.

**Uncontaminated arms (built and run during this review):**
- *Faithful overlay* — veto only a genuine non-re-buyable `DO_NOTHING`:
  **7 improve / 3 neutral / 1 worsen (seed 6 −6,638)**. Every genuine refusal is a `BUY_SEED`
  (seed1 10×STRAWBERRY, seed2 1×MELON, seed5 1×MELON, seed6 1×MELON+8×WHEAT, seed7 1×STRAWBERRY,
  seed8 1×WHEAT, seed9 10×STRAWBERRY, seed10 2×STRAWBERRY).
- *No-seed-veto overlay* — **0 vetoes, rewards exactly equal to baseline** → **all genuine
  refusals are seed purchases**; no animal/feed/fertilizer refusal exists in seeds 1–10.

**Seed-6 false-refuse root cause (model-form limitation, confirmed directly).** d13
`BUY_SEED MELON`, direct = 480 (6 × SEED_COST['MELON']=80). The fork's seed branch plants the
candidate's seeds only at `registry.planting_rate(crop)` (last-3-day average). On seed 6 the
measured melon rate was 0 → both branch worlds plant nothing → bdiff=0 → net = −480 →
`DO_NOTHING`. The real planner plants melon on the same day (day 13 is the last melon day) →
the melons produce → the refusal costs ~6,638. Synthetic confirmation:

| Registry planting history | rate | net | verdict |
|---|---|---|---|
| No melon planted d10–12 | 0 | −480.0 | DO_NOTHING |
| Melon planted d10–12 | 2 | +3,375.3 | BUY |

**Marking of criteria.** The fork's *verdicts* are independent of the artifact (it lives in the
harness's order-blocking; the fork computes identically either way). Internal-coherence criteria
(identity, parity, regression, two-pass self-reference) are uncontaminated and remain VERIFIED.
**C1 "refusals are economically grounded (reward evidence)" is CONDITIONAL**: the faithful arm
does not support strong grounding — 9/10 seeds neutral, one material false-refuse from the
planting-rate limitation. This is one of the two material-evidence dependencies behind the
CONDITIONALLY READY verdict.

---

## 3. Seed-38 AMBIGUOUS Review (DISCRIMINATED — equivalence, not a defect)

Corrected fork result at the seed-38 state (d14, money 778): **AMBIGUOUS**, net 0.0, band 0.0;
branch_diff = 500 (= direct); purchase_delta = −500; shed_delta 0; labor 0; capacity 0
(no_shed_scarcity shadow=0); downstream 0; capital 0; gate events diverge (BUY 53 / NONE 54);
cash-rich variant (money 2500) also net 0.

| Hypothesis | Verdict |
|---|---|
| **True economic equivalence** | **YES — the cause.** Under premise P (the acting legacy gates — which is what the agent actually does when COORD_BUY=False), the candidate sheep order at h0 IS the gate's own order. The nothing-branch re-buys the same sheep the same day; both worlds converge to the identical herd → Δsteps=0, Δsales=0, Δpurchases=−500 (timing only) → net=0 exactly. Confirmed by the divergent purchase *paths* (BUY 53 vs NONE 54) reaching the same state. |
| Band overlap | NO — band=0. No marginal uncertainty exists (Δproduced=0, Δsales=0, Δsteps=0). The AMBIGUOUS is the verdict-rule boundary `net−band=0` at exact indifference, not a measured-uncertainty overlap. |
| Projection limitation | PARTIAL but **premise-symmetric** (same re-buy premise in both worlds; no bias). Under an alternative premise (no re-buy anywhere), the verdict flips to strongly **DO_NOTHING net −9,108** (cash 778: buying drains feed cash and collapses the herd). At cash 3,200 under the veto premise the campaign mutation test shows SHEEP **BUY +3,653.2**. The result is premise-conditional — the model is not stuck at AMBIGUOUS. |
| Missing labor/capital/downstream info | NO — all represented and zero because the substitution makes both worlds identical (Δsteps=0, capital removed, downstream=0). |
| Accidental cancellation | NO — structural and verified: branch_diff=+500 exactly offsets direct=500 (purchase_delta=−500=−direct), identity_err=0, gate events diverge. Provenance labels every term; nothing hidden. |

The old model claimed **BUY +9,200** at this state; the corrected model says AMBIGUOUS
(equivalence under the acting premise) or DO_NOTHING (cash collapse under a no-rebuy premise) —
never +9,200. **The verdict stands as AMBIGUOUS; it is not converted to BUY or DO_NOTHING**
(per the review instruction). AMBIGUOUS consumption = premise unchanged (the gate continues), so
under premise P doing nothing is exactly what P does — fully self-consistent.

---

## 4. Activation Safety Contract (VERIFIED)

Code audit of `research/cf_fork/fork_eval.py` and its inputs:

| Check | Result |
|---|---|
| `one_recent` | absent |
| seed-38 / seed-specific rule | absent |
| opponent / leaderboard logic | absent (appears only in the module's docstring prohibition, line 39) |
| random / time / datetime imports | absent |
| fixed sheep caps / day cutoffs / backlog limits | absent |
| state / registry mutation | absent — `_branch_initial` and the branch sims deep-copy all mutable inputs into locals; inputs are never written |
| order / market emission | absent — the fork returns valuations only; it is incapable of issuing orders in advisory mode |
| decision thresholds | only the verdict rule `net−band>0 → BUY`, `net+band<0 → DO_NOTHING`, else AMBIGUOUS — the identical measured-relative risk policy as production; **no hardcoded thresholds** |
| determinism | pure function of (state, registry, projection, candidate, policy); no globals, no caching |
| Class-6 parameters | none — the branch sims' seed_plan last-days (MELON 13, STRAWBERRY 22, WHEAT 28) and PLAN targets are the **legacy gate parameters mirrored from economy.py**, applied symmetrically to BOTH worlds as the premise (the acting policy), not evaluator decision rules |

**VERIFIED.** The fork is read-only, deterministic, state-derived, free of Class-6
decision-determining parameters, and structurally incapable of changing behavior.

---

## 5. Authority Boundary (VERIFIED — consumption semantics documented)

The fork's `DO_NOTHING` means *"under premise P (the acting policy), doing nothing = the gate
acts."* Any consumer that suppresses a pass-1 `DO_NOTHING` while the acting layer would re-buy
violates P — this is precisely the old self-invalidation (the contaminated overlay reproduced it:
78–96% of suppressed orders were re-buys).

**Self-consistent consumption contract (matches the validated two-pass semantics):**
1. Evaluate all candidates at h0 under a premise P that **exactly equals** the layer's own
   acting behavior at that h0.
2. Pass-1 verdicts are advisory only; **never hard-veto a re-buyable `DO_NOTHING`** (a
   suppression must change the premise).
3. Derive P′ = P ∪ {pass-1 decisions}; re-evaluate every candidate under P′ (pass-2); act
   exactly per P′ — both worlds of every pass-2 verdict run under P′, so the premise always
   equals the acting behavior (no self-invalidation).
4. **AMBIGUOUS** → no change from P (gate continues). **BUY** → included in P′, re-verified
   under P′.
5. Advisory consumption of pass-1 (COORD_BUY advisory mode) changes nothing by construction.

Validated: two-pass self-reference 290/290 passes; coherent refusals **143/143**; **veto rebuy 0
(0.0%)** (every refusal was non-re-buyable under P_veto — the premise was honored); production
DO_NOTHING re-buy 348/366 (95.1%); residual allowed_dn_rebuy 7 documented. **VERIFIED.**

---

## 6. Economic Correctness — Final Decomposition Review (VERIFIED)

Every term is counted once; lineage and classification:

| Term | Lineage | Classification | Counted once? |
|---|---|---|---|
| Sales | branch sim accumulator (sales_value per world) → branch cash | class-3 derived | yes — flows into branch_diff; `sales_delta` is audit-only, never re-charged |
| Purchases | branch sim accumulator (gate+land purchase_cost per world) → branch cash | class-3 derived | yes — into branch_diff; candidate direct cost excluded (contract identity) |
| Terminal shed value | branch terminal valuation at projected prices → branch cash | class-3 derived | yes |
| Direct cost | env-spec arithmetic (SEED_COST / ENV_ANIMALS cost / current price × qty) | env-spec | yes — charged once in net; `+direct` add-back in the buy branch exactly cancels the paid cash (identity_err 0.0) |
| Labor | measured Δsteps between worlds × measured step value × scarcity | model output (marginal, world-delta) | yes |
| Capital | **REMOVED** — provenance "already accounted" (realized via purchase_delta/branch_diff timing) | model output | once (0) |
| Capacity | sell-side shed shadow × shed_units, guarded (shadow≤0 or clamp → 0) | model output | yes |
| Downstream | labor of extra gate purchases induced by the branch (transport steps × step value × scarcity); purchase cost itself stays in purchase_delta | model output | yes — labor only |
| Uncertainty band | measured calibration spread; used only in the verdict rule | measured | not a decision threshold |

`_derive_effects` (evaluation.py:267) reviewed per kind (BUY_ANIMAL, BUY_SEED, BUY_FEED,
BUY_FERT): `production` is used only to select the band's uncertain item — never as revenue —
and `labor_steps_*` are not used by the fork (it uses measured Δsteps). Identity
`branch_diff = Δsales − Δpurchases + Δterminal` holds exactly (0.0 on 504 + 526 evals) — the
once-counting proof at the aggregate level. **VERIFIED.**

---

## 7. Competitive Safety — Generality (VERIFIED)

Verdicts arise across every decision-relevant kind, and flip with state (not with identity of
item). Representative contrasting rows from the paired corpus (seeds 1–10):

| Kind | Verdict | net | band | Driver |
|---|---|---|---|---|
| SHEEP d16 | BUY | +294.9 | 230.6 | herd-completion value |
| SHEEP d15 | DO_NOTHING | −811.2 | 253.7 | cash/labor collapse (sales −1,069) |
| COW d13 | AMBIGUOUS | 0.0 | 0.0 | substitution (gate re-buys) |
| WHEAT seed d1 | BUY | +3,323.0 | 1,596 | full planting window |
| WHEAT seed d25 | DO_NOTHING | −80.0 | 0.0 | last day, no window |
| MELON d13 | BUY | +1,867.8 | 1,042 | measured rate > 0 |
| MELON d12 | DO_NOTHING | −480.0 | 0.0 | measured rate = 0 (§2 limitation) |
| STRAWBERRY d14 | BUY | +1,140.9 | 960 | window open |
| STRAWBERRY d20 | DO_NOTHING | −900.0 | 0.0 | window closed |
| FERTILIZER d20 | DO_NOTHING | −13.7 | 8.7 | net+band<0 (marginal refusal) |

Population means (paired, seeds 1–10): SHEEP 63 rows (9 BUY / 7 DN / 47 AMB, net −32.7);
COW 14 (0/0/14, net 0); FEED WHEAT 8 (1/5/2, net +9.7); FERTILIZER 115 (0/24/91, net −8.4);
MELON 12 (5/5/2, net +2,103.2); STRAWBERRY 84 (18/38/28, net +240.9); WHEAT seed 208
(17/69/122, net +89.8). AMBIGUOUS fraction rises with season (early 21.4% → mid 63.7% → late
69.6%). Band calibration exact on both sets (306/306 BUY-eligible amb, 50/50 buy, 148/148 dn;
calib 308/308, 51/51, 167/167). Positive, negative, and ambiguous value all present; no fixed
rule produces any verdict class. **VERIFIED** (with the §2 caveat applying to last-day seed
refusals only).

---

## 8. Runtime and Competition Envelope (VERIFIED — worst-case measured)

Full-game measurement (10 seeds, fork evaluated on every candidate at every h0, 111–115
evals/game):

| Metric | Worst measured | Envelope | Margin |
|---|---|---|---|
| Per-candidate mean | 2.85–6.37 ms | — | — |
| Max single call | 33.1 ms (cold start; ≤21.7 ms thereafter) | — | — |
| Worst per-day candidate set | **88.6 ms** | 120 s step budget | ~1,350× |
| Worst full-game fork total | 0.71 s | — | — |
| Memory (tracemalloc, full game incl. env) | ~85 MiB | 6.5 GiB RAM | ~75× |
| Fork's own peak | 97.0 KiB/eval (n=172) | — | — |
| Submission size delta | ≈ 70 KiB (evaluation.py 38.9 + fork_eval.py 31.6) | 100 MiB | ~1,500× |
| Disk | negligible | 8 GiB HDD | — |
| vCPU | single-threaded pure CPU | 1.6 vCPU | — |
| Imports | confined to `/kaggle_simulations/agent/` | — | — |

**VERIFIED.** Worst-case day stays at ~0.09 s — orders of magnitude inside the envelope.

---

## 9. Final Verdict and Conditions

**Verdict: CONDITIONALLY READY.**

Rationale:
- **Not NOT READY.** The corrected fork resolved the old capital/labor explosion (capital term
  removed, labor measured from world-delta Δsteps); identity exact; parity 218/0; regression
  53/53; two-pass coherent 143/143 with veto-rebuy 0; genuine refusals neutral on 9/10 seeds
  (vs the old model's mean −8,525 with 6/10 regressions); safety contract, hidden-rail audit,
  and authority boundary all clean; runtime/memory far inside the envelope; generality across
  all commodity kinds with all three verdict classes.
- **Not READY (per the review's decision rule).** Two material-evidence dependencies remain:
  (1) **contaminated veto-overlay ground truth** — criterion C1's reward-grounding evidence
  must be based on the faithful/no-seed-veto arms, which show a neutral genuine-refusal
  population with one material false-refuse; (2) **unresolved model-form limitation** — the
  measured-planting-rate rule blinds the fork to the candidate's own last-day seed purchases
  (confirmed: MELON d13 rate=0 → DO_NOTHING −480 vs rate>0 → BUY +3,375; caused seed 6 −6,638).

**Conditions to reach READY** (require a new, explicitly authorized research phase — **not
performed here**, and **not activation**):
1. Re-run the refusal ground truth under faithful/no-seed-veto semantics over ≥20 seeds;
   require mean delta ≥ 0 with acceptable worst-case seed (resolve the seed-6 class).
2. Resolve the planting-rate model-form limitation so a candidate's own seeds are plantable per
   the env's actual planner behavior (same-day last-day plantings), not only at the measured
   historical rate.
3. Re-run C1 plus the full identity / parity / regression / two-pass suites after (2).

**Authorization status:** `COORD_BUY` remains `False`. The advisory layer is unaffected. No
commit, no push, no file moves, no evaluator modification. **Review complete — STOP.**

---

## Evidence inventory

- `research/output/fork_validation_report.json`, `fork_paired_aggregate.json`,
  `fork_paired_rows.json`, `fork_ablation.json`, `fork_final.log`
- `research/output/fork_veto_log.json` (contaminated), `fork_veto_log_faithful.json`,
  `fork_veto_log_noseed.json`; `fork_overlay_{contaminated,faitful,noseed}.log`
- `research/cf_fork/run_fork_validation.py` (harness: `faithful` / `no-seed-veto` overlay
  modes), `research/cf_fork/fork_eval.py`
- `BUY_SIDE_CORRECTED_FORK_VALIDATION_REPORT.md` (prior deliverable, campaign evidence)
- Synthetic confirmations performed during this review: planting-rate dependence (MELON d13),
  seed-38 premise sweep (advisory/veto/no-history/cash-rich)
- Full-game worst-case timing/memory table above (seeds 1–10)