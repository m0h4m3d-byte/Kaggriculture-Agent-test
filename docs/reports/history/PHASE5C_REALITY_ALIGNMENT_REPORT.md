# Phase 5C — Evaluator Reality Alignment Report

**Status:** `MEASUREMENT COMPLETE — NO CORRECTION DESIGNED`
**Mode:** READ-ONLY forensics. Zero production edits. COORD_LAYER/SELL/BUY all False.
**Basis:** existing 5B.6 hourly traces + 5B.7 shadow-validation replays (parity
`shadow==plain` verified on seeds 6/12/15/17). No game re-run needed.
**Env source of truth:** `kaggle_environments/envs/kaggriculture/kaggriculture.py`
(lines cited below). Model source: `src/coord/state.py`, `src/coord/evaluation.py`.

---

## 1. Environment truth (measured + source-verified)

| Fact | Value | Evidence |
|---|---|---|
| One-time crops start with base yield | `yield_units=1` at PLANT | env L210 |
| WATER bonus (one-time) | +1 (+2 fert) on ages `[ceil(myd/2)..myd]`, immediate | env L427-430 |
| HARVEST | drains ALL accumulated yu; needs age>=fy | env L451-452 |
| Ongoing event | +1, **+2 iff watered AND fertilized** that rollover; standing cap 4 | env L785-787 |
| Ongoing lifetime | ends after `max_yield`(=4) events | env L788-789 |
| Animal event | +1 + banked care while fed; escape at 2 unfed days | env L809-817 |

Measured outcomes (all 4 seeds, whole season):

| Crop | Tiles | Fate | Units/tile (measured) | Mean price | Value/tile |
|---|---|---|---|---|---|
| WHEAT | 278 | 278 harvested | **1u in 278/278 (100%)** | ~35.9 | ~35.9 |
| MELON | 82 | 82 harvested | mode **5u (66/82)**; hist 1x7,3x2,4x7,5x66; mean 4.52 | ~254.7 | ~1152 |
| STRAWBERRY | 203 | 126 harv / 77 alive_eog | drops/tile: **4u x109, 3u x36**, mean 2.81 (late plantings dilute) | ~210 | — |
| TOMATO | 0 | never planted | — | — | — |

## 2. Ranked mismatch catalog (by potential economic impact)

### M1 — WHEAT zero-yield projection [PROJECTION ERROR -> DECISION ERROR]
- **Predicted:** 0 units on **73/73** advisory rows (`pred_units=[0,0]`); net range [-379.3,+80].
- **Realized:** 1u/tile deterministic (278/278). Predicted value 0 vs realized ~qty x price(d+2) (e.g. 8x38=304).
- **Exact cause (two independent terms):**
  1. candidate tile built with `yield_units: 0` (`evaluation.py:428`) omitting the env base unit (env L210);
  2. bonus loop `range(max(day,p+ws), p+fy)` is empty whenever `ws>=fy` — wheat ws=(4+1)//2=2=fy (`state.py:482-489`) so even the window term is mathematically 0.
- **Systematic?** YES — every seed, every day, band=0.0 (deterministic sign error).
- **Decision impact:** 16 land-feasible & maturity-feasible DN instances flip positive.
- **Upper bound (ceiling):** **$5,475** across 4 seeds (~$1.37k/seed; s17 $2,981, s15 $1,520, s6 $626, s12 $348). Raw pre-filter was 24/$8,459 — reduced after excluding land-blocked (`labor_steps_total=0`) and d28 (maturity>day-30) rows. CEILING assuming perfect execution, not an expected gain.

### M2 — MELON base-unit omission (-1u/tile) [PROJECTION ERROR, magnitude-only]
- Predicted 4u (window bonus only, same missing-base cause as M1); realized mode 5u (66/82).
- Systematic YES; today magnitude-only: BUY margins wide (net up to +5343.7); DN rows are land-blocked-correct. Informational under-statement ~1u x ~255$ per BUY row; flip risk ~0 at current margins.

### M3 — Seed storability ignored (plant-today-or-zero) [MODEL SIMPLIFICATION]
- `_state_derived_plant_days` returns [] when `free_tiles_exact=0`; candidate value becomes -direct. Seeds never expire in env.
- Probe: free=0->[], free=3->[(12,3)] — scheduler is NOT all-or-nothing (prior hypothesis refuted).
- Deep instance s6 MELON6@d12: free_exact=0 verified; melon season closes d13; land freed d14 -> deferred planting impossible -> **veto economically CORRECT here; harm $0 proven**.
- Residual risk class documented (temporary land pressure + long-season crop), no provable instance today. Bound $0 proven.

### M4 — STRAWBERRY cohort accounting [RESOLVED — measurement artifact, NOT projection error]
- Prior "40 predicted vs 74 realized" compared the evaluated 10-seed candidate against ALL legacy strawberry purchases post-d13. Per-tile alignment is GOOD: model 4 events x 1u = 4u/tile matches realized mode 4u (109 tiles exactly 4). Fert doubling modeled only when fert active at eval; realized fert premium not visible in drops (no tile >4u) -> minor, unproven.
- Correction to the 5B.7 interim statement issued accordingly.

### M5 — Animal production alignment [UNPROVEN — measurement confounded]
- Naive shed-delta (max-min) < model lower-bound events everywhere (e.g. WOOL 6 vs 18 on s6; MILK 33 vs 40). BUT shed delta ignores SELL drains (MILK sold around d12-16), so realized is understated by construction. Sales-aware reconciliation required before any bias claim. No decision flips attributable.

### M6 — FERT premium [UNPROVEN, low stakes]
- 60 advisory rows, 53 DN (88%), pred covered units [1,8], nets to -934. Realized berry fert premium undetectable in drops histogram. Decisions mostly DN anyway; bound small.

### M7 — TOMATO coverage [ENVIRONMENT NOTE]
- Tomato never planted by the agent (0 tiles season-long) and absent from candidate_set -> no measurable mismatch; informational only.

## 3. Four-layer separation

| Layer | Content |
|---|---|
| **Environment truth** | Sec.1 table; base-unit rule; pooling rule; decay rule; animal banking rule. |
| **Projection/model error** | M1 (dominant, systematic), M2 (systematic, benign), M3 (simplification, $0 proven harm). |
| **Evaluator decision error** | The 16 wheat DN instances (each forgoes $216-336 measured marginal) — caused BY M1; plus 44 AMBIGUOUS wheat rows (boundary, not counted). |
| **Unproven** | M5 animal bias direction, M6 fert premium, s17 SHEEP realized-marginal isolation (5B.7), tomato n/a. |

## 4. Explicit non-claims
- Bound figures are CEILINGS on decision-linked value, assuming flipped buys execute feasibly; they do not assert any reward gain.
- No correction designed or prioritized. WATER-veto hypothesis remains rejected (5B.7). Gates remain OFF.

## 5. Artifacts
`research/analyze_reality_alignment.py`, `research/probe_plant_days.py`,
`research/output/reality_alignment_report.json`, `research/output/p5c_probe.txt`
(+ prior `veto_shadow_seed*.json`, `wh_seed*_trace*.json`). No src/tests changes.
