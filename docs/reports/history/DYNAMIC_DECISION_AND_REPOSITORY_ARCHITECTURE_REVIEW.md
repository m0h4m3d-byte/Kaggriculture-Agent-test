# DYNAMIC DECISION AND REPOSITORY ARCHITECTURE REVIEW

**Status:** ARCHITECTURAL REVIEW ONLY — no implementation, no file moves, no commits.
**Date:** 2026-08-20
**Scope:** (1) whether the validated sheep-purchase decision principle can be generalized into a reusable decision primitive; (2) a repository/submission architecture review; (3) replay evidence classification (offline research only).
**Baseline:** repo `test-kaggriculture`, HEAD `2d6c2143656be86e07200818e803c3b74f59615e`, tag `stage-3-final` (immutable), CRIT 5.46.
**Input evidence:** `WP_SHEEP_DYNAMIC_POLICY_VALIDATION_REPORT.md` (accepted as evidence), six replays under `replays/LEADER DATA/`, the audited production modules listed in Section 2.

**Evidence discipline used throughout:** every conclusion is tagged one of
`OBSERVED FACT`, `DERIVED CONSTRAINT`, `MODEL OUTPUT`, `STATE VARIABLE`,
`POLICY ASSUMPTION`, `HARD-CODED HEURISTIC`, or, where evidence is
insufficient, is explicitly stated as unknown. Process tags
`EVIDENCE / HYPOTHESIS / RECOMMENDATION` are used where the distinction matters.

---

## 1. Executive Summary

1. **The dynamic sheep policy is VALID but transitional.** The selected rule
   (`SHEEP_RULE = one_recent`) is a state-derived decision that beats the fixed
   cap-12 baseline across 40 seeds (+$2,760 combined, 39/40 positive) and 20
   pass opponents (+$3,196, 20/20). It is evidence *for* the state-derived
   direction, not permission to generalize blindly. The rule is threshold-bounded
   (fixed ceilings `unplaced <= 1 / <= 2`, a fixed momentum window, a fixed
   horizon cutoff). It is a **state-gated heuristic**, not yet the marginal-
   evaluation decision the mandate describes. Replacing the cap with these
   bounds improved the outcome, but the mechanism is still "numbers on state",
   not "economic evaluation of state".

2. **The architecture has one genuine generic decision primitive: the SELL-side
   marginal-value mechanism in `src/coord/`** (`valuation.py` two-point
   `value_k = max(S_k, T_k, 0)`; `allocation.py` market-clearing with a shadow
   price). It is uniform across items, mechanism-derived, advisory, and never
   executes by default. **There is no equivalent BUY-side primitive.** Every
   purchase decision in production (animals, seeds, feed, fertilizer, land,
   hires) is a fixed gate with fixed day/price/count bounds — a rail.

3. **The audited decision flow is `STATE -> THRESHOLD -> ACTION` everywhere in
   production.** The mandated target pipeline `STATE -> CONSTRAINTS -> FORECAST ->
   ECONOMIC EVALUATION -> ACTION` exists only partially: constraints exist
   (env-sourced), forecast exists (coord price/arrival projection, sell-side
   only), economic evaluation exists (coord valuation, sell-side only), and
   action selection is gate-based on the buy side. The BUY path never computes an
   expected value or an opportunity cost of capital.

4. **Seed 38 is systemic economic coupling, not an outlier.** The refused day-14
   sheep purchase freed $500 which crossed the agent's own feed gate on the same
   day (d14 h4), bought 3 extra wheat, shifted the labor ledger (PICKUP +6 /
   WATER +10), and cascaded into melon/strawberry cash timing worth -$9,201
   against an otherwise identical ledger. The lesson is architectural: a
   purchase decision has downstream effects (labor, feed, sell timing, capital)
   that no per-commodity threshold can see. This is the strongest argument for a
   generic evaluator that prices the *full marginal effect* of an action.

5. **Repository is sound; organization can be improved later, without any moves
   now.** Production (`src/`), tests, docs, replays, the behavioral clone, and
   submission zips are separated at a usable level. A proposed target structure
   (Section 12) adds a `reports/` split and an explicit research boundary, but
   the recommendation is to **not move anything until the proposal is reviewed**.

6. **The eventual submission package must be `main.py + src/` only** (verified
   against `submission_v14.zip`: exactly that shape). Research artifacts (replays,
   clone, reports, experiments) must never enter the package. The 100 MiB limit
   and `/kaggle_simulations/agent/` location impose no constraint on the current
   package, but the repository must stay larger than the package by design.

7. **Recommendation (Section 20):** do not implement a generic decision engine
   now. Approve the *architecture direction* (a BUY-side marginal evaluator
   modeled on the existing sell-side mechanism), and sequence the work behind
   explicit authorization with controlled validation at each step. This review
   deliberately stops short of authorizing any implementation.

---

## 2. Current Architecture Assessment

### 2.1 Who owns what today

| Layer | Files | Owns | Read-only advisory | Parity guard |
|-------|-------|------|--------------------|--------------|
| Market decisions (buys/sells/hires/land/feed/fert) | `src/economy.py` (`MarketEngine`) | **All market orders** — production authority | — | `tests/test_market_parity.py` |
| Day-phase gates | `src/strategy.py` (`Strategy`) | Season/seed/sell/liquidate windows (pure gates) | — | `tests/test_strategy_parity.py` |
| Labor dispatch | `src/planner.py` (`FarmPlanner`) | Worker jobs: plant/harvest/water/feed/care/place/dig/build | — | `tests/test_planner_behavior.py` |
| Navigation | `src/navigation.py` | Movement of farmer/hands | — | `tests/test_navigation_parity.py` |
| Economic state read | `src/coord/state.py` (`EconomicState`) | — | Tagged read (measured/derived/config) | `tests/test_coord_state.py` |
| Flow projection | `src/coord/projection.py` | — | 5-day shed ledger + price projection + self-prediction of the *current* agent's gates | `tests/test_coord_projection.py` |
| Marginal valuation | `src/coord/valuation.py` | — | Per-item marginal value + hold/sell advisory | `tests/test_valuation_logic.py` |
| Shed allocation | `src/coord/allocation.py` | — (COORD_SELL=False default) | Exit directives + shadow price + conflict ledger | `tests/test_coord_allocation.py` (part of suite) |
| Wiring | `src/main.py` | Builds orders, collects jobs, emits actions | — | — |

`COORD_LAYER=False` and `COORD_SELL=False` are the defaults (`src/coord/config.py`,
`src/main.py:35,124`). The coord layer observes, projects, values, and traces —
it never alters the action path by default (parity guards enforce this).

### 2.2 The decision flow (as built)

```
obs -> MarketEngine.build_orders (SELL first, then hire, land, feed,
      animals, seeds, fert)      ->  orders            [STATE -> THRESHOLD -> ACTION]
     -> FarmPlanner.collect_jobs ->  jobs              [state -> priority queue -> jobs]
     -> unit_action              ->  farmer/hands ops
     -> coord (COORD_LAYER=False): state -> projection -> valuation -> allocation
          -> traced, never executed by default          [read side only]
```

- **State interpretation:** `economy.py` reads raw obs slices directly (money,
  shed, seeds, prices, tiles, inventories) inside `build_orders`; `coord/state.py`
  re-reads the same obs into a tagged `EconomicState`. Duplication of reads
  exists but is intentional: coord is a parallel read-only view.
- **Forecasts:** only in `coord/projection.py`: price drift (OLS trend over 5
  measured days, momentum over 3, confidence-shrunk, projection.py:149-215),
  arrivals (harvest intent split by the *measured* execution ratio, projection.py:510-534),
  fert collection extrapolation, and **self-prediction** of the current agent's
  own buy/sell gates (projection.py:249-378). The economy engine itself has no
  forecast; its "projection" helpers (`_shed_projection`, `_measure_rate`) are
  crude occupancy counters used only by the disabled SRA/anticipatory-exit
  experiments.
- **Economic value calculation:** only in `coord/valuation.py` (uniform marginal
  mechanism, see Section 8) and the *disabled/legacy* `EconomyEngine` heuristic
  estimators (`crop_profit_estimate` etc., economy.py:640-720, "not used by
  MarketEngine").
- **Action selection:** `economy.py` gates (day/price/count bounds) then
  `planner.py` job priorities. No expected-value comparison between alternative
  uses of money.
- **Action execution:** `main.py:144-149` builds the action dict; market orders
  execute same-step in the env; farmer/hands ops execute through the planner.

### 2.3 Where duplication exists

- Three occupancy/pressure predictors exist: `economy._shed_projection` (SRA,
  OFF), `economy._measure_rate` + `_anticipatory_exit_qty` (ANTICIPATORY_EXIT,
  OFF), and `coord/projection.py` (the real one). Two are disabled experiments
  whose lessons are captured in economy.py's comments; they are dead code paths
  gated by `False` constants.
- `EconomyEngine` heuristic estimators duplicate what `coord/valuation.py` does
  rigorously; the former is marked unused.
- Both `economy.py` and `coord/state.py` define env constants (costs, schedules).
  `coord/config.py` keeps its own `ENV_*` copies of the production tables; this
  is a maintenance risk but currently consistent.

### 2.4 Assessment

The production architecture is sound as a *baseline agent*: ownership is clear,
the parity suites protect behavior, and the coord layer is a clean read-side
extension point. The architectural weakness is precisely the question of this
review: **the buy side is a collection of fixed gates with fixed bounds, and
nothing computes the economic value of a purchase or the opportunity cost of the
cash it spends.** Responsibility separation is good; *decision quality* on the
buy side is the gap.

---

## 3. Sheep Dynamic Policy Assessment

### 3.1 The validated rule (evidence accepted from the WP report)

```
SHEEP_RULE = one_recent:
    BUY SHEEP  iff  day <= 22
        AND ( unplaced_sheep <= 1
              OR ( unplaced_sheep <= 2 AND >=1 SHEEP placement in the last 3 days ) )
    else REFUSE
```

`unplaced_sheep` = bought-but-not-placed sheep (shed + worker inventories).
The rule replaces the production target `PLAN["SHEEP"] = 12` on the SHEEP gate
only; all other gates unchanged. Controlled validation used a
synthetic-state simulator (capacity independence, backlog ceiling, horizon
boundary, cash gate, stall protection — all verified) and full harness runs.

### 3.2 Validation results (EVIDENCE, exact)

| Arm | seeds | mean delta vs cap-12 | min | max | positive | buys |
|-----|-------|----------------------|-----|-----|----------|------|
| dyn `one_recent` | 1-40 combined | **+$2,760.03** | -$9,201 | +$13,157 | 39/40 | 6-8 |
| dyn `one_recent` | 1-20 | +$2,926.40 | +$2,000 | +$9,132 | 20/20 | 6-8 (mean 6.85) |
| dyn `one_recent` | 21-40 | +$2,593.65 | -$9,201 (seed 38) | +$13,157 | 19/20 | — |
| cap-6 (fixed) | 1-20 | +$3,310.85 | +$1,169 | +$10,132 | 20/20 | 6 |
| dyn vs *pass* opponent | 1-20 | +$3,195.75 | +$2,000 | +$8,095 | 20/20 | 6-8 |

Variants (all 20 seeds, cap-12 baseline): `zero` mean +$3,993.50 but 15/20 with
5 negatives (worst -$14,056); `one` mean +$3,101.10, 18/20; `burst` mean
+$1,749.25, 20/20, buys 7-11; `one_recent` selected for the best risk profile
(no negative below -$9,201, only seed 38 negative).

### 3.3 Six-way classification of the rule's components

| Component | Classification | Honest reading |
|-----------|---------------|----------------|
| `day <= 22` (value) | **DERIVED CONSTRAINT** | From the env production schedule: a sheep placed on day `p` yields `N(p) = floor((23-p)/3)+1` harvests for p<=23 else 0; a d23 placement yields exactly 1 unit and a d24+ placement yields none, so 22 is the last day a placement still clears the net-cost threshold (sheep cost 500 vs ~2-3 wool events x price). Exact under the env spec. |
| The *decision to hard-cut at that horizon* | **POLICY ASSUMPTION** | Deriving the value does not justify using it as a hard cutoff; a marginal evaluator would *softly* fade value toward the horizon instead of gating at it. |
| `unplaced <= 1` and `unplaced <= 2` | **POLICY ASSUMPTION** | Ceilings on in-flight sheep. Empirically validated (40 seeds) but not derived from any env fact; 1 or 2 are reasonable bounds on placement latency, not provable optima. |
| momentum window "last 3 days" (window length) | **POLICY ASSUMPTION** | The interval 3 aligns with the sheep production interval (a DERIVED CONSTRAINT), but the window formulation and its length are a design choice. |
| `BUY/REFUSE` output | **MODEL OUTPUT** (decision) | The rule's output is a deterministic function of the state variables above. |
| `unplaced_sheep` | **STATE VARIABLE** | Bought-not-placed sheep, read from shed + inventories (measured). |
| cash gate "refuse if money < 500" (harness) | **HARD-CODED HEURISTIC** | Mirrors the engine's cash floor; a fixed capital reserve, not a derived bound. |

### 3.4 Assessment

- The rule is **valid as a state-derived policy**: it adapts to backlog and
  momentum instead of a flat count, and it out-performs both the fixed cap-12
  baseline and (by risk profile) the fixed cap-6 arm.
- It is **not the final architectural form**: every bound is still a fixed
  number evaluated against state. Per the mandate's warning, this is *not* the
  model `STATE -> CONSTRAINTS -> FORECAST -> ECONOMIC EVALUATION -> ACTION`.
  The rule is `STATE -> FIXED BOUNDS -> ACTION`.
- The improvement is evidence that *conditioning on state variables* (placement
  backlog, placement momentum) matters economically — the exact direction the
  generic primitive should mechanize (Section 8).
- Residual risk is documented: seed 38 is a cascade shared with the fixed cap-6
  arm (Section 6), i.e. a property of the purchase-policy change itself, not of
  the dynamic-vs-fixed design.

---

## 4. Hardcoded-Rail Audit

Every production gate below is a fixed bound (a rail) in `src/economy.py`,
`src/strategy.py`, or the planner. They are **legacy, benchmarked, and documented
in-code**, and are classified honestly per the mandate. New decision logic must
not add rails like these; each rail is also a candidate for eventual replacement
by the generic mechanism (Sections 7-8).

| # | Rail (file) | Classification | Provenance / comment |
|---|-------------|----------------|-----------------------|
| R1 | `PLAN = {COW:6, SHEEP:12, MELON:12, STRAWBERRY:45, WHEAT:140}` (economy.py:15) | **HARD-CODED HEURISTIC** | Purchase targets; the sheep 12 is the baseline the validated rule replaced. Phase 14 COW 8 reverted, Phase 6.2 carrot reverted (in-code verdicts). |
| R2 | animal buy window `day <= 24` (economy.py:513, strategy.ANIMAL_LAST_BUY_DAY) | **HARD-CODED HEURISTIC** | Day threshold; note it exceeds the sheep horizon 22 — the cow gate still buys past the sheep-safe window. |
| R3 | `_unplaced_animal >= 10 -> n = 0` (economy.py:522) | **HARD-CODED HEURISTIC** | Dead-capital guard; 10 is a heuristic bound. |
| R4 | animal buy quantity 1/day, d0 pairs 1+1 (economy.py:514-526) | **HARD-CODED HEURISTIC** | Ramp shape (validated; measured d0 pairs from replays). |
| R5 | feed gate: buy if `shed.WHEAT < feed_need` and `wheat_price <= 70`, q up to 6, `feed_cap = 4/2/3` by herd (economy.py:488-509) | **HARD-CODED HEURISTIC** | The <=70 price bound and the tiered cap are heuristic; the need formula (animals+reserve) is derived from herd size (STATE VARIABLE) plus a fixed reserve. |
| R6 | `FEED_RESERVE = 4`, `FEED_FULL_NEED=False`, FDE guards (budget 70, cash floor 600) (economy.py:29,47-49) | **HARD-CODED HEURISTIC** | FEED_RESERVE=4 is a fixed buffer; FEED_FULL_NEED + FDE are documented E1-experiment guards, OFF. |
| R7 | `RESERVE = 15` cash floor for `can(cost)` (economy.py:75,450) | **HARD-CODED HEURISTIC** | Fixed capital reserve. The *form* `money - pending - cost >= floor` is an **economic-evaluation gate (allowed class)**, but the constant 15 is heuristic. |
| R8 | land gates `LAND_DAYS = [6,9,12]` (economy.py:298, strategy.py) | **HARD-CODED HEURISTIC** | Day thresholds for land unlock purchases. `LAND_COSTS=[1000,2000,4000]` are OBSERVED FACT (env). |
| R9 | seed plan `STRAWBERRY (target 45, last 22, cap 10)`, `MELON (12, 13, cap 8/6)`, `WHEAT (140, 28, cap 6/8)` (economy.py:530-532, strategy.py:24-28) | **HARD-CODED HEURISTIC** | Target/last-day/cap are heuristic; last-day values align with the env yield schedule (derived-adjacent) but the caps and targets are empirical. |
| R10 | fert buy window `day 10..24`, `price <= 99`, cap 8, target `min(40, max(4, berry_plants))` (economy.py:545-557) | **HARD-CODED HEURISTIC** | Window and price bound heuristic (documented Phase 13 ROI 4-5x analysis); berry-scaled target is state-driven. |
| R11 | `SHED_DUMP_AT = 80` force-sell (economy.py:218,573) | **HARD-CODED HEURISTIC** | Fixed 80% trigger. `SHED_CAPACITY = 100` is OBSERVED FACT (env config). The coord allocator is designed to *replace* this trigger's authority when COORD_SELL is ON (allocation.py:48-50) without adding a new threshold. |
| R12 | sell hold days `SELL_HOLD_DAY = {MILK:8, WOOL:6, EGG:16, STRAWBERRY:13}` (economy.py:221) | **HARD-CODED HEURISTIC** | Day rails, each with a documented measured-verdict comment (Phase 7, Phase 14). |
| R13 | milk bull/bail `MILK_BULL_D12=180, MILK_BULL_HOLD_DAY=20, MILK_BAIL_FROM_DAY=16, MILK_BAIL_FACTOR=0.85` (economy.py:222-225) | **HARD-CODED HEURISTIC** | Classifier (>=180 at d12) and bail thresholds; documented Phase 10/11 verdicts; the bail never fired in 30 instrumented live games (documented). |
| R14 | commodity sell floors: melon `>=30 or day>=12`, strawberry `<110` safety, wheat `>=30` price gate, sell caps 80/150/40 (economy.py:604-632) | **HARD-CODED HEURISTIC** | Price/day floors and quantity caps; strawberry <110 is a documented safety net ("never binds locally"). |
| R15 | liquidation `day >= 27` (economy.py:634, strategy.LIQUIDATE_DAY) | **HARD-CODED HEURISTIC** | Day rail; consistent with coord's LIQUIDATE_DAY=27 configuration. |
| R16 | hires `target = min(12, 3 + day)`, per-turn pacing (economy.py:469-481) | **HARD-CODED HEURISTIC** | Documented verdict (Phase 6/6.1/6.3 all reverted; "the hire lever is CLOSED"). |
| R17 | sell-hour dispatch (18 crop / 16 animal / 14 milk, documented in strategy comments / clone schedule) | **HARD-CODED HEURISTIC** | Hour rails for order timing. |
| R18 | planner priority order strawberry > melon > wheat; pen building `min(18, ordered + PASTURE_BUFFER=2)` (planner.py) | **HARD-CODED HEURISTIC** | Priority and buffer; the wheat-stop condition in coord/projection is a *derived* mirror of this behavior (projection.py:381-409), not a rail. |
| R19 | `SELL_HOLD_DAY["STRAWBERRY"]=13` / `<110` floor and the Phase-12 "no fert floor" (economy.py:599-610) | **HARD-CODED HEURISTIC** | Included above; flagged because fert's reserve `2 + berry//4` is itself a scaled heuristic. |

**Distinction applied (mandate §4):**
- **Allowed class — economic-evaluation gates:** cash-sufficiency checks
  (`money - pending - cost >= floor`), the coord valuation's `value_k`,
  reconciliation caps (`execution_cap`), the shadow-price comparison. These
  evaluate affordability/value; they are not triggers.
- **Restricted class — heuristic triggers:** every fixed day/price/count bound in
  the table (R1-R19). They are retained in production only because they are the
  *current owner's* benchmarked baseline; the mandate forbids *new* logic in
  this class.

**Conclusion of the audit:** the production agent is today a collection of
documented rails. The rails are not a defect of the current phase (they are the
validated baseline), but they are exactly what the mandate says must not be
*extended*. Any new decision logic must be built on the mechanism class, not the
trigger class.

---

## 5. State-Derived Decision Analysis

### 5.1 The two models

```
CURRENT:  STATE -> THRESHOLD -> ACTION
          (state is read; a fixed bound decides; the action fires)

DESIRED:  STATE -> CONSTRAINTS -> FORECAST -> ECONOMIC EVALUATION -> ACTION
          (state is read; legal actions are bounded by derived constraints;
           the consequences are forecast; the best action is chosen by
           comparing expected value net of opportunity cost; the action fires)
```

### 5.2 Component inventory against the desired pipeline

| Pipeline stage | Exists today? | Where | Class |
|----------------|---------------|-------|-------|
| STATE | Yes | `coord/state.py` tagged reads; `economy.py` raw reads | OBSERVED FACT / STATE VARIABLE |
| CONSTRAINTS | Partially | env tables in `coord/config.py` (costs, schedules, capacity, deadline), the derived sheep horizon | DERIVED CONSTRAINT / OBSERVED FACT |
| FORECAST | Sell-side only | `coord/projection.py` (price drift+confidence, execution-aware arrivals, self-predicted gates) | MODEL OUTPUT |
| ECONOMIC EVALUATION | Sell-side only | `coord/valuation.py` marginal value; `allocation.py` shadow price | MODEL OUTPUT (mechanism) |
| ACTION | Yes (gated) | `economy.py` gates, `planner.py` jobs | HARD-CODED HEURISTIC for buy side |

### 5.3 Gap

The sell side already implements the desired shape (value computed from state +
forecast, decision by comparison, not by a fixed day). The buy side does not:
no forecast is consulted, no value is computed, no opportunity cost is priced.
Every buy is decided by a fixed bound. The sheep rule is the only buy-side
experiment that *conditioned on state*, and it was validated with fixed bounds
— a necessary first measurement, not the final mechanism.

### 5.4 Why the pipeline is architecturally sound for this domain

- The env is deterministic in its production mechanics (costs, schedules,
  capacity, market curve are all spec, i.e. DERIVED CONSTRAINT / OBSERVED FACT),
  so expected value can be computed from state + spec without learning.
- Uncertainty is concentrated in (a) prices (measured, forecastable with
  confidence), (b) labor execution (measured via the arrival reconciliation),
  (c) market luck (crash games). All three are *measurable* quantities the
  coord layer already tracks.
- The actions (buy seed/animal/feed/fert, hire, land, place, plant, sell, hold)
  are a small, enumerable set; each maps to spec-able production, so a uniform
  action-evaluator is feasible without per-resource rules.
- Caveat (evidence discipline): feasibility of a *uniform* evaluator is
  demonstrated for SELL (valuation/allocation run and are tested); it is
  **hypothesized, not demonstrated**, for BUY. This review does not claim the
  buy-side evaluator works until a controlled validation exists.

---

## 6. Seed 38 Causal Analysis

### 6.1 The verified chain (EVIDENCE, from the WP report)

```
d14 h2  dyn refuses the sheep buy (unplaced=1 -> REFUSE); cap-12 buys
        -> dyn money 778 vs 278 (freed $500)
d14 h4  dyn's freed cash crosses the agent's own feed-cash gate
        -> +3 WHEAT bought (base does not buy)
        -> PICKUP +6 / WATER +10 on d14  (labor ledger shift)
then    the labor shift changes melon/berry cash timing day by day:
        melon d24 14 vs 9 ; strawberry d28 11 vs 9 ; strawberry d29 17 vs 14
end     final ledger nearly identical (wool 89=89, milk 153=153;
        revenue +$400; spend -$2,209, mostly the sheep line itself;
        hires 305 vs 306)
        -> -$9,201 final money (score = final money exactly; the env does
           not value the end-of-game shed)
```

Placements (hand-verified): base 4 (d12,15,18,28) vs dyn/cap6 5 (d12,15,18,21,28);
shed@end: base 6 dead sheep vs dyn/cap6 0; escapes (bought - placed - shed,
arithmetic): base 2, dyn 1, cap6 1. **cap6 seed-38 score 55,657 = dyn 55,657
exactly** — the cascade is a property of the purchase-policy change (fewer sheep),
shared by both arms, not of the dynamic-vs-fixed design.

### 6.2 What it teaches the architecture

The chain is fully traced (OBSERVED FACT). The *mechanism* of transmission —
labor-lead-time coupling through the planner's fixed dispatch priority — is a
**HYPOTHESIS** consistent with all observations (the PICKUP/WATER shift is
measured; the priority queue is known code; the exact hour-by-hour propagation
was not instrumented).

Architectural consequences the review records as REQUIRED inputs for any future
decision engine (mandate §5):

1. **Opportunity cost of capital:** the freed $500 was spent on wheat that was
   locally *allowed* (the gate passed) but globally *harmful* (it shifted labor
   on the busiest day of the season). A per-gate yes/no cannot see this. The
   evaluator must price cash against the *next best use* (Section 7).
2. **Downstream action effects:** the purchase changed labor allocation for the
   following days. No threshold model includes labor consequences.
3. **Interaction between resource decisions:** money -> feed -> wheat -> labor
   -> crop timing. One purchase changed four resource systems.
4. **Temporal consequences:** the loss accumulated over 15 days through repeated
   small cash-timing deltas; the final ledger is indistinguishable at the level
   of any single day.
5. **Second-order effects:** the extra wheat's *placement* (PICKUP) and the
   extra *watering* duty were the actual transmission vector — effects two steps
   removed from the original decision.
6. **Competing uses of cash:** at d14 the same $500 had alternatives (land due
   d12 already bought; more seeds; earlier wheat; nothing). The system never
   compares them.

**Conclusion:** Seed 38 is the canonical failure mode of threshold-based
single-commodity policies: locally-correct, globally-coupled. It is not
dismissed; it is the design requirement for the generic evaluator.

---

## 7. Opportunity-Cost Analysis

### 7.1 Current state of opportunity-cost accounting

- **Sell side:** `coord/valuation.py` prices a *cash penalty* for held units,
  but **only** in the budget-constrained regime (`money < next_land_cost`) and
  **only** using the farm's measured cash-growth rate (valuation.py:63-68, 307-312).
  This is the first opportunity-cost mechanism in the codebase — partial,
  sell-side, and advisory.
- **Buy side:** nothing. Every purchase is allowed by `money - pending - cost >=
  floor` (a static reserve) or `>= 0`. The engine never asks "what else could
  this cash do?" The Phase-13 fert buy has a ROI note in comments (4-5x) but the
  gate itself does not compute ROI — it checks price <= 99 and window.

### 7.2 What a buy-side opportunity-cost term must include (design requirement)

For an action costing `C` with cash `M` and the farm's measured capital
productivity `r` (already computable: `registry.farm_cash_rate`,
state.py:408-421):

- **Direct expected value:** spec-derived production x forecast price, minus
  direct costs (e.g. sheep: N placements x expected wool x price, minus feed and
  the cost of the capital).
- **Capital opportunity cost:** `C x r x (days until value realizes)` — the
  return the cash would have earned in its next best use. This is the term that
  would have flagged the d14 wheat buy in Seed 38.
- **Resource opportunity cost:** shed slots, labor steps, pasture/field tiles —
  the scarce non-cash resources the action consumes (the sell-side allocator
  already models the shed slot via its shadow price; a buy-side evaluator needs
  the same for labor and placement capacity).
- **State-transition effect:** the action changes the state (backlog, labor
  queue, feed stock) that every later decision reads — the coupling vector Seed
  38 exposed. Modeling this fully is a search over state; the minimum viable
  version is a *one-step* marginal check (does this action raise or lower the
  projected near-term labor/occupancy pressure?).

### 7.3 Honest scope

A *full* multi-step opportunity-cost model (dynamic-programming over state) is
out of scope for a competition agent and not proven feasible here. The
architectural claim is narrower and demonstrable: a **marginal evaluator** that
compares one action's expected value against (a) its direct cost, (b) the
capital it ties up, (c) the measured pressure it adds to the two scarce
resources (shed, labor) can strictly dominate the current fixed gates, and the
existing sell-side mechanism proves the pattern works in this codebase.

---

## 8. Generic Decision Primitive Assessment

### 8.1 What already exists (the SELL-side primitive — EVIDENCE)

`coord/valuation.py` + `coord/allocation.py` implement a genuinely generic
decision mechanism:

```
For every pool unit k of every sellable item (no per-item constants):
  S_k  = price today (exit value)
  T_k  = projected price at terminal day d* x (1 - discard_risk_k) - cash_cost_k
  value_k = max(S_k, T_k, 0)
  g_k  = value_k - S_k        (forgone gain = the cost of freeing a shed slot)
Rank exit candidates by g ascending; clear until projected occupancy <= capacity;
shadow price = the marginal value of the freed slot (LP dual).
```

- Uniform across items (valuation.py:10-26), sell day emerges from the two-point
  comparison (never a constant), discard risk is derived from the projection's
  raw occupancy, cash cost is measured (farm cash rate) and conditional on the
  constrained regime. The allocator replaces *no* threshold: it reads physical
  capacity and projected occupancy only (allocation.py:48-50). COORD_SELL=False
  by default; execution reconciles with the owner's actual orders (execution_cap,
  allocation.py:151-161).
- This is the model the mandate describes as a "generic decision primitive": an
  action (sell unit k) -> immediate value (S_k) -> future value (T_k) ->
  opportunity cost (g_k vs the shadow price) -> resource constraint (shed
  capacity) -> downstream effect (occupancy) -> decision (exit or hold).

### 8.2 The BUY/SIDE gap (the asymmetry — mandate §7)

There is no buy-side equivalent. To buy an animal/seed/feed/fert/land/hire, the
agent uses fixed gates. The missing primitive is the mirror image:

```
candidate purchase
  -> expected immediate value        (spec production, near-term)
  -> expected future value           (forecast price at sale time)
  -> opportunity cost                (capital rate x cost x hold-time; next-best use)
  -> resource constraints            (shed capacity, labor, pasture/tile slots)
  -> downstream effects              (feed demand, labor, backlog, future gates)
  -> risk                            (placement feasibility, price confidence, crash exposure)
  -> resulting utility/value         (decision)
```

None of these terms is computed anywhere on the buy side today. The raw inputs
are all *available*: spec tables (coord/config), measured price history and
projection (coord/projection), measured labor execution (arrival reconciliation),
measured cash rate (state.py farm_cash_rate), placement backlog (measured from
the shed/inventories — the exact state the validated sheep rule uses).

### 8.3 Feasibility assessment

- **Demonstrated:** the sell-side mechanism runs and is tested (8/8 suites),
  the state/forecast infrastructure it needs is shared, and the sheep experiment
  proves the buy side *responds* to state conditioning.
- **Hypothesized:** that a uniform evaluator (not per-resource rules) can express
  all buy decisions with comparable quality. The domain argues yes (small
  enumerable action set, deterministic production spec) but this must be proven
  by a controlled validation (a *research* experiment, e.g. a buy-side evaluator
  for animals first), not assumed.
- **Explicitly NOT claimed:** that every rail should be replaced by a different
  number. The mandate's warning (Section 12) is honored: the evaluator must
  derive the decision from value + constraints + forecast + opportunity cost,
  not swap one constant for another.

### 8.4 Where the primitive should live

`src/coord/` is the natural home (it already owns state/projection/valuation/
allocation and the advisory-execution boundary). A future buy-side evaluator
would sit beside `valuation.py` as a read-side mechanism first (like Stage 1/2
did for sell), then an advisory BUY directive seam (like Stage 3) gated by an
explicit toggle and parity — never defaulted on. No code moves today.

---

## 9. Production vs Research Boundary

| Category | Paths | Status |
|----------|-------|--------|
| **Production (submission-facing)** | `main.py`, `src/*.py` | Tracked, parity-guarded. The only thing that ships. |
| **Architecture/validation docs** | `docs/*.md`, root reports (`WP_*`, `STAGE_*`, `COMPETITIVE_BOTTLENECK_ANALYSIS*`, `FERTILIZER_ECONOMY_ROOT_CAUSE_REPORT.md`, `RESOURCE_ECONOMY_ROOT_CAUSE_MAP.md`, `NEXT_COMPETITIVE_BOTTLENECK_ANALYSIS*.md`, etc.) | Untracked reports; tracked docs. Evidence, never packaged. |
| **Research (offline)** | `replays/`, `leader_behavioral_clone/` | Replays gitignored; clone tracked. Never packaged. |
| **Experiments/harnesses** | `tests/run_*.py`, `tests/benchmark_*.py`, `tests/*_summary_*.json`, bna temp harnesses | Local only; outputs gitignored. |
| **Historical submissions** | `submissions/submission_v7..v14.zip` | Gitignored. Preserved, never repackaged. |
| **Temporary/generated** | `__pycache__`, `*.pyc`, logs, pkl | Gitignored. Deletable (Section 14). |

The boundary rule: **research informs production only through the controlled
validation pipeline** (OBSERVATION -> HYPOTHESIS -> CONTROLLED VALIDATION ->
EVIDENCE -> ARCHITECTURAL REVIEW -> AUTHORIZATION -> IMPLEMENTATION -> REGRESSION
-> COMPETITIVE VALIDATION). Nothing moves from research to production outside
that pipeline. The behavioral clone is a *decision-level research artifact*,
frozen by its own rules (README §1, §11) and must not be extended into a
cloning system (mandate §10).

---

## 10. Replay Evidence Classification

Six replays, twelve seats. All are **OFFLINE RESEARCH ONLY**; nothing observed
here is runtime information and nothing becomes a rule.

| File | Seat (P0 / P1) | Rewards | Episode / seed | Era |
|------|----------------|---------|----------------|-----|
| 0KAWASHIGI.json | カワシギ / Thomas Tschinkel | 67,433 / 72,613 | 93377164 | older |
| 1KAWASHIGI.json | Kostiantyn / カワシギ | 113,277 / 118,513 | 93364654 | older |
| 2KAWASHIGI.json | Arman Tuganbaev / カワシギ | 43,298 / 41,429 | 94679895 / seed 1338117857 | new |
| Arman Tuganbaev.json | Arman Tuganbaev / Crop Dusta | 88,125 / 94,100 | 94679900 / seed 1435070573 | new |
| Ryo Hasegawa.json | カワシギ / Ryo Hasegawa | 78,469 / 79,967 | 94679898 / seed 446144430 | new |
| tetsuya.json | Ryo Hasegawa / tetsuya | 72,776 / 70,082 | 94679896 / seed 1215106374 | new |

### 10.1 OBSERVED FROM REPLAY (measured per seat)

Structural constants (all 12 seats, uniform):
- Wheat sells from d0, fertilizer from d1-2, wool from d6, milk from d8
  (exception: Arman's milk first sell d13 in *both* his games), melon from d10
  (exception: tetsuya d14), strawberry from d13-16 (Kawashigi always d16; Arman
  d13; Ryo d14; tetsuya d11).
- Hire events: 255-307 per game; land: all seats stop at two land purchases
  (NE+SW; SE never unlocked — documented by the clone's MEASURED land schedule).
- H0 money curves are captured per seat (e.g. 1KAWASHIGI Kawashigi: 144 / 1,949 /
  19,643 / 45,955 / 89,193 / 107,024 at d5/10/15/20/25/29).

Animal purchases (OBSERVED, unambiguous — market orders):
| Seat | Cows (buy range) | Sheep (buy range) | Goose | Reward |
|------|------------------|-------------------|-------|--------|
| カワシギ 0KAW | 8 (d0-9) | 6 (d0-11) | 0 | 67,433 |
| Thomas 0KAW | 10 (d0-11) | 4 (d0-7) | 0 | 72,613 |
| Kostiantyn 1KAW | 10 (d0-11) | 4 (d0-8) | 0 | 113,277 |
| カワシギ 1KAW | 10 (d0-11) | 4 (d0-7) | 0 | 118,513 |
| Arman 2KAW | 8 (d4-8) | 4 (d0) | 1 (d9) | 43,298 |
| カワシギ 2KAW | 8 (d0-9) | 6 (d0-11) | 0 | 41,429 |
| Arman (2nd) | 8 (d4-9) | 4 (d0) | 0 | 88,125 |
| Crop Dusta | 9 (d0-9) | 6 (d0-18) | 1 (d8) | 94,100 |
| カワシギ Ryo game | 6 (d0-7) | 8 (d0-11) | 0 | 78,469 |
| Ryo Hasegawa | 6 (d0-8) | 8 (d0-20) | 0 | 79,967 |
| Ryo (tetsuya game) | 12 (d0-10) | 2 (d0) | 0 | 72,776 |
| tetsuya | 12 (d0-11) | 3 (d0) | 0 | 70,082 |

Sheep totals: 2-8, mean ~4.9. Cows: 6-12, mean ~8.9. Wool sold per seat: 65-208
(mean ~128). Milk sold: 149-303 (mean ~229). Strawberry sold: 165-300. Wheat
sold: 272-1,225; seeds bought 121-194; feed (PD_WHEAT) 68-747. Fertilizer sold:
136-2,523 (Kawashigi's signature line, mean ~2,038 over his 4 games, vs 136-249
for every other seat). Crop mix: melon 7-26 seeds, carrot 0-24, tomato in
tetsuya/Ryo games only (8-22 seeds, sold from d14-19).

Note on placements: PLACE ops in the replay reference both animal names
(`SHEEP/COW/GOOSE`) and product names (`WOOL/MILK/EGG`) in the raw action lists,
so exact placement-day extraction is ambiguous; buy ranges above are exact
(market orders). The earlier draft claim that "Arman bought sheep but never
placed" is withdrawn (his actions contain `PLACE SHEEP`; he bought 4 sheep, not 1).

### 10.2 GENERALIZED HYPOTHESIS (consistent with replays, not proven)

- **H1 — "leaders hold sheep to ~4-8 total":** the competitive norm is 4-8 sheep
  bought (12 seats), not the cap-12 plan. Consistent with our controlled
  validation (dyn/cap6 buys 6-8 beat cap-12). Two independent evidence streams
  converge; both remain separately classified (replay = OBSERVED; harness =
  EVIDENCE).
- **H2 — "sheep placement capacity (not purchase appetite) is the binding
  constraint":** purchases are spread across d0-d18/20 even for late buyers (Ryo
  d0-20, Crop Dusta d0-18) while totals stay low; consistent with the backlog
  ceiling the simulator measured. Not directly proven by the replays.
- **H3 — "the fertilizer line is a major revenue channel for Kawashigi-class
  play" but is map-luck sensitive:** economy.py Phase 12 already notes his ~65
  fert/day vs our ~10-15 at identical collection rates is "likely map-luck —
  not replicated blind". OBSERVED in all 4 Kawashigi games (1,547-2,523 sold),
  but the *cause* (off-tile spawn luck) is a documented hypothesis, not a fact.
- **H4 — "early milk/wool selling (d8/d6) is the norm and late milk selling
  (Arman d13) is a losing deviation":** Arman is the only milk-d13 seller and
  lost both games; the highest scorers sell milk d8. Consistent with the Phase 7
  verdict already in code. Still a hypothesis: n=2 for the deviation.
- **H5 — "sheep placement continues late in good games (momentum)":** Crop
  Dusta/Ryo buy sheep through d18-20; Kawashigi stops at d11. The "recent
  placement momentum" state variable the validated rule uses has a weak visual
  counterpart here. Not quantified from replays.

### 10.3 PRODUCTION-AVAILABLE INFORMATION (may inform future work)

- The environment spec (already in `coord/config.py` and `economy.py`): CROPS /
  ANIMALS tables, market price curves (`MARKET_PARAMS`, verbatim env), land costs,
  the fib hiring curve, shed capacity 100.
- Our own measured history (price series, h0 money, arrival execution ratios) —
  the coord registry.
- The set of legal actions and the obs schema (prices, shed, seeds, tiles,
  market inventory, town shops).

**Not production-available:** any leader schedule, any leader sell-hour,
Kawashigi's fert line, Ryo's tomato line, any per-seat count. These must never
be encoded as rules.

---

## 11. Recent Opponent Replay Assessment

The four NEW replays (2KAWASHIGI, Arman Tuganbaev, Ryo Hasegawa, tetsuya) are
five games from the newer competitive era (eps 94679xxx). Assessment against
*our* current production behavior (all comparisons OBSERVED vs OUR PLAN):

| Dimension | Leaders (observed) | Ours (production) | Reading |
|-----------|--------------------|-------------------|---------|
| Sheep bought | 2-8 (mean ~4.4 in the 5 new games) | PLAN 12 (cap baseline); validated dynamic 6-8 | Our PLAN is the outlier; the validated range matches the observed norm (H1) |
| Cows bought | 6-12 | PLAN 6 | Leaders run more cows (milk-dominant) than we do |
| Land | 2 (NE+SW) | 2 (NE+SW, LAND_DAYS 6/9) | Match |
| Hires | 255-307 events | target 12/day (~same order) | Match order of magnitude |
| Milk first sell | d8 (norm), d13 (Arman, lost) | d8 (MILK_SELL_DAY 8) | Match |
| Wool first sell | d6 (norm), d7 (tetsuya) | d6 | Match |
| Melon first sell | d10 (norm) | d10-12 (MELON_SELL_DAY 12) | Close; melon price peaks ~d10 (OBSERVED) |
| Strawberry first sell | d13-16 (Kawashigi d16, Arman/Ryo/CropD d13-14) | SELL_HOLD_DAY 13 | Within the observed band |
| Tomato | tetsuya/Ryo run 8-22 seeds | Not grown | A line we do not run; no validation of its value here |
| Wheat | 68-248 bought, 272-1,225 sold | PLAN 140 seeds, feed-capped | Leaders run larger wheat/feed flows (H3-adjacent) |

Key structural observations (OBSERVED):
- **2KAWASHIGI is a crash game** (both seats 41-43k): even a top player
  (Kawashigi, 41,429) collapses with 253 strawberry + 2,308 fert sold — the
  strawberry/milk crash mode. Our agent also crashes in such games (documented
  Phase 11/12 analysis). No policy difference explains the crash; it is market
  luck exposure (consistent with our own crash analysis).
- **Crop Dusta won the animal-heavy game** (9 cows, 6 sheep, 1 goose, 248 feed
  bought) with 94,100 — the largest animal line among the new replays. Supports
  the milk-dominant direction but n=1.
- **Arman's d13 milk + d13 strawberry + d5 first wheat sell is a distinct,
  cash-flow-light profile** and he lost both games (43k, 88k). Weak evidence for
  the "never gate the early cash flow" lesson already in economy.py (Phase 6.5).
- **Kawashigi's fertilizer engine** appears in all 4 of his games regardless of
  outcome (1,547-2,523 sold) — the only seat with a sustained fert line — but the
  collection-rate gap vs us is unexplained (H3, map-luck hypothesis; not
  replicated blind per economy.py).

No opponent-specific, seed-specific, leaderboard-specific, or replay-specific
policy is derived here, and none may be: the replays are offline research whose
only permitted output is the general hypotheses above (H1-H5) and the
cross-check that our validated sheep range matches the observed competitive
norm.

---

## 12. Repository Organization Proposal

**No files moved, deleted, renamed, or re-imported by this review.** The
proposal below is the target; migration is deferred to a reviewed plan (Section
15 notes the import/test-discovery constraints any move must respect).

### 12.1 Current layout (tracked; 71 files)

```
AGENTS.md, README.md, requirements.txt, docs/
src/  (production) + src/coord/  (advisory layer)
tests/  (8 parity/validation suites + run_* experiments + benchmark summaries)
replays/LEADER DATA/  (6 json, gitignored)
leader_behavioral_clone/  (decision-level research package, tracked)
submissions/  (submission_v7..v14.zip, gitignored)
root *.md  (11 untracked reports: WP_*, STAGE_*, COMPETITIVE_*, FERTILIZER_*,
            RESOURCE_*, NEXT_*, WP1_*, WP3_*)
```

### 12.2 Proposed target structure

```
repo/
  AGENTS.md                  keep (canonical instructions)
  README.md                  keep (update the layout section only)
  requirements.txt           keep
  docs/                      keep (architecture + competition + phase docs)
  src/                       KEEP UNTOUCHED (production; imports fixed)
    + src/coord/             keep (advisory layer; inert by default)
  tests/                     keep test_* suites for discovery; move run_*/benchmark
                             experiments under tests/experiments/ (see 12.4)
  reports/                   NEW, moved from root only after review:
    validation/              WP_* reports (WP_SHEEP_DYNAMIC_POLICY_VALIDATION_REPORT,
                             WP_SHEEP_PURCHASE_VALIDATION_REPORT, WP1_ENTRY_CONTROL,
                             WP3_INTRADAY_SELL_WINDOW, WP_FERT1_PURCHASE_NECESSITY)
    investigations/          COMPETITIVE_BOTTLENECK_ANALYSIS*, NEXT_*,
                             FERTILIZER_ECONOMY_ROOT_CAUSE_REPORT,
                             RESOURCE_ECONOMY_ROOT_CAUSE_MAP, B4/R1 phase reports
    stage/                   STAGE_3_FINAL_AUDIT_REPORT, STAGE_4_DEFINITION_AND_AUTHORIZATION
  research/
    replays/                 (replays/ -> research/replays/; data only, no imports)
    leader_behavioral_clone/ (keep, frozen, standalone)
  submissions/               keep (historical zips; never repackaged)
```

### 12.3 Classification the proposal enforces

| Class | Location | Ships? |
|-------|----------|--------|
| Production code | `src/`, `main.py` | YES |
| Architecture/validation docs | `docs/`, `reports/` | NO |
| Research (replays, clone) | `research/` | NO |
| Experiments + evidence | `tests/experiments/`, bna temp | NO |
| Historical submissions | `submissions/` | NO |
| Generated artifacts | ignored, deletable | NO |

### 12.4 Move-impact notes (for the reviewed migration, not executed now)

- `src/*` moves: NONE. Every module is import-linked (`from src.economy import
  ...`; tests import `src.*`). Moving production breaks the parity suites and
  the package shape.
- `tests/` moves: `test_*.py` must stay discoverable by `python tests/test_x.py`
  and any pytest/collector in use. Only the `run_*.py` / `benchmark_*.py`
  experiment drivers and their `.json` outputs would move to a subfolder; each
  driver's relative imports would need a check before any move.
- `replays/` move: no code impact (data). The clone README and
  `leader_behavioral_clone/config/schedule.py` cite the literal path
  `replays/LEADER DATA/...` — a move requires updating those two files'
  references. This is why no move happens now.
- Root reports -> `reports/`: zero code impact (untracked markdown), but it is a
  large reorganization; batch it with the reviewed migration.
- `submissions/`, `docs/`: no change.

---

## 13. Submission Boundary

Competition constraints (mandate §9): 100 MiB package, 8 GiB HDD, 6.5 GiB RAM,
1.6 vCPUs, runtime `/kaggle_simulations/agent/`.

### 13.1 The package boundary

Verified against `submission_v14.zip` (the current production shape):

```
main.py
src/__init__.py
src/actions.py
src/constants.py
src/economy.py
src/gamestate.py
src/main.py
src/navigation.py
src/planner.py
src/strategy.py
src/task.py
```

The eventual package = `main.py` + the `src/` package + `requirements.txt`.
`src/coord/` is part of `src/` and ships by the same import graph, but is inert
by default (`COORD_LAYER=False`); a future submission may include it in exactly
this state with zero behavior change (parity guard). Nothing else ships:
- No `replays/`, no `leader_behavioral_clone/`, no `tests/`, no reports, no
  `submissions/` zips, no experiment JSON, no research assets.
- The repository is intentionally larger than the package (Section 9).

### 13.2 Resource headroom (OBSERVED FACT / derived)

- Package size: well under 100 MiB (a few hundred KB of Python).
- Runtime cost: the coord layer is OFF by default; with COORD_LAYER=True its h0
  work is O(horizon x items) per day — far below the 1.6 vCPU budget. No
  measurement exists for a *future* buy-side evaluator; that is future work, and
  the 6.5 GiB / 1.6 vCPU envelope must be respected by design (pure-Python,
  no heavy libs, no learned models).

---

## 14. Generated Artifact Policy

### 14.1 Current `.gitignore` coverage (OBSERVED FACT)

Already ignores: `__pycache__/`, `*.pyc`, `*.json` (except `requirements.txt`),
`*.csv`, `*.log`, `*.pkl`, `replays/*.json`, `submissions/*.zip`, `*.zip`,
and benchmark outputs under `tests/`.

### 14.2 Classification of generated artifacts

| Artifact | Class | Action |
|----------|-------|--------|
| `__pycache__/` (9 dirs: src, src/coord, tests, leader_behavioral_clone/{actions,config,policy,state,tests,validation}) | TEMPORARY, regenerable | Safe to delete from the working tree at any time (ignored; regenerated on import). |
| `tests/*_summary_*.json`, benchmark outputs | EXPERIMENT EVIDENCE | Preserve; ignored. (Do not delete — evidence.) |
| `submissions/*.zip` (v7-v14) | HISTORICAL SUBMISSION ARTIFACTS | Preserve; ignored. (Classify, do not delete — mandate §10.) |
| `replays/*.json` | REPLAY EVIDENCE | Preserve; ignored. |
| bna temp harnesses + evidence JSONs (outside the repo) | RESEARCH TEMP | Preserve until the reviewed migration; then decide per plan. |
| root `*.md` reports | EVIDENCE | Preserve; untracked. |

Policy: evidence is preserved and classified, never deleted; only regenerable
cache (`__pycache__`) is deletable. This review deletes nothing.

---

## 15. Import / Dependency Safety

- **Production graph:** `main.py` imports `src.economy`, `src.planner`,
  `src.coord.config`. `src/coord/{state,projection,valuation,allocation}.py`
  import `src.economy` constants (`SELLABLE`, `SHED_CAPACITY`, `SEED_COST`,
  `PLAN`, `SELL_HOLD_DAY`, gates, etc.) — the advisory layer *reads the owner's
  constants*, which is the documented self-prediction seam. `coord/config.py`
  keeps env-table copies (`ENV_*`) that duplicate production tables; they are
  consistent today.
- **Tests** import `src.*` and `leader_behavioral_clone` is standalone (imports
  nothing from `src`). No cycle beyond the intentional
  coord -> economy read.
- **No dependency has been added or altered by this review.** Any future move
  (Section 12.4) must first verify the import graph, and any future module must
  follow the pattern: read-only advisory, default-off, parity-guarded.

---

## 16. Stage 3 Contract Protection

Verified state at review end:

- HEAD: `2d6c2143656be86e07200818e803c3b74f59615e` (unchanged).
- Tag: `stage-3-final` (present, untouched).
- Production behavior: **unmodified** — no edits to `economy.py`, `planner.py`,
  `strategy.py`, `main.py`, `coord/*`; all toggles remain at their defaults
  (`COORD_LAYER=False`, `COORD_SELL=False`, `SHED_RESERVATION=False`,
  `ANTICIPATORY_EXIT=False`, `FEED_FULL_NEED=False`).
- Parity suite: 8/8 green (allocation, navigation, market, coord_state,
  coord_projection, strategy, planner, valuation; benchmark suite is
  interactive/excluded).
- No commits, no pushes, no file moves, no deletions. The only filesystem writes
  this review made: two temp scripts under the pre-approved temp dir
  (`profile_all.py` and an inline probe) and this report (untracked).
- The Stage-3 ownership contract (legacy authority; coord advisory; reconciliation
  via `execution_cap`; conflict ledger) is untouched.

---

## 17. Required Future Work

Conditional on review and explicit authorization (NOT started by this review).
Each item is a research step with its own controlled validation:

1. **BUY-side marginal evaluator, research-first.** Prototype a read-side
   evaluator beside `valuation.py` that, for candidate purchases, computes
   expected value, capital opportunity cost, and resource pressure (Section 8.2).
   First target: **animal purchases** (the validated sheep rule is the natural
   benchmark — the evaluator must beat or match `one_recent` on the same 40-seed
   + pass-opponent harness before anything else).
2. **Labor-cost term.** Model the marginal labor/placement feasibility of a
   purchase from the planner's measured ledger (the Seed 38 transmission
   vector), and validate that it captures the d14 wheat case.
3. **Capital-opportunity term validation.** Extend the constrained-regime cash
   penalty (currently sell-side only) to buy-side decisions; validate on the
   cash-stressed early-mid game.
4. **Forecast reuse.** Confirm the price/arrival projection (already shared) is
   sufficient for buy-side evaluation, or extend it (e.g. per-item sale-day
   forecast) with the same measured-confidence discipline.
5. **Stepwise rail retirement.** For each rail in Section 4 (R1-R19), a
   controlled single-variable replacement experiment (evaluator-based) before
   any production change — never a blanket swap.
6. **Repository migration plan** (Section 12.4) as a separate reviewed change.
7. **Competitive validation** of any authorized production change on the real
   ladder, following the documented decision sequence.

---

## 18. Risks

| # | Risk | Mitigation / status |
|---|------|---------------------|
| 1 | **Cascade risk (Seed 38 class).** Any purchase change shifts labor/feed/cash timing and can cost far more than its direct value. | The evaluator must include the labor/cash terms; validation must include the 21-40 seeds where cascades live. |
| 2 | **Over-generalization of the sheep evidence.** The validated rule is threshold-bounded; generalizing it to "replace rails with state bounds" would just move the rails (mandate §12). | Scope the evaluator as a *mechanism*, validated per action class; never a global rewrite. |
| 3 | **Replay-derived overfitting.** Leader observations are OBSERVED data, not rules; H1-H5 are hypotheses. | Offline-only policy (Section 9); no leader thresholds in code. |
| 4 | **Coord-layer correctness drift.** `coord` reads `economy` constants; a change to the owner without the coord mirror breaks self-prediction. | Parity suites + tagged sources; the mirror is a maintenance risk noted in Section 2.3. |
| 5 | **Buy-side evaluator cost/latency.** A searchy evaluator could exceed the 1.6 vCPU / 6.5 GiB envelope. | Pure-Python, O(horizon x actions) design, measured before any enablement. |
| 6 | **Threshold ambiguity in the projection** (R3 `threshold_ambiguous`): sellable near the 80 dump line is uncertain. | Already advisory; the allocator ignores the threshold by construction. |
| 7 | **Untracked root clutter.** 11 untracked reports in the root complicate the repo surface. | Section 12.4 migration (reviewed, not executed). |
| 8 | **"Fert engine" map-luck trap.** H3 is unproven; investing in a fert strategy based on Kawashigi's line would be building on a hypothesis. | Keep fert work gated behind controlled validation; economy.py already documents the non-replication. |

---

## 19. Recommended Implementation Sequence

Only after our review authorizes each step (the decision sequence
OBSERVATION -> HYPOTHESIS -> CONTROLLED VALIDATION -> EVIDENCE -> ARCHITECTURAL
REVIEW -> AUTHORIZATION -> IMPLEMENTATION -> REGRESSION -> COMPETITIVE
VALIDATION is NOT skipped):

1. **Authorize the architecture direction** (this review) — no code.
2. **Research phase A:** read-side BUY evaluator for animal purchases,
   benchmarked against the validated sheep rule on the existing 40-seed +
   pass harness. Deliverable: an evidence report, no production change.
3. **Review phase A evidence.** If the evaluator matches or beats `one_recent`
   with stable risk, authorize a parity-guarded advisory BUY seam (a
   `COORD_BUY=False` toggle mirroring `COORD_SELL`), regression 8/8, then
   competitive validation on the ladder.
4. **Iterate the evaluator** to the next action class (seeds/feed/fert) one at a
   time, each with its own controlled validation.
5. **Repository migration** (Section 12.4) as a separate reviewed, low-risk
   reorganization, executed only on explicit approval and reported file-by-file.
6. **Rail retirement** (Section 17.5) proceeds only as each evaluator-class
   experiment passes.

---

## 20. Final Authorization Recommendation

**Recommendation: APPROVE THE DIRECTION, NOT THE IMPLEMENTATION.**

- The sheep-policy evidence is sufficient to support the *architectural thesis*:
  state-derived, forecast-aware, economically-evaluated buy decisions are worth
  building — but the validated rule is a state-gated heuristic, and the
  architecture that realizes the thesis is a **marginal-value evaluator** on the
  buy side, mirroring the existing sell-side mechanism.
- This review **does not authorize**: any production code change, any new
  decision logic, any new execution authority, any coord/valuation/allocation
  semantics change, any file move/delete/rename, any commit/push, or reopening
  of Stage 3. HEAD `2d6c214...` and tag `stage-3-final` remain the immutable
  baseline.
- The next authorized step is **research phase A** (Section 19.2): a read-only,
  parity-guarded, OFF-by-default buy-side evaluator for animal purchases,
  validated against the existing sheep harness — pending our review of this
  report.

**Bottom line:** the current architecture is *insufficient for the stated
goal* — the buy side is a collection of documented rails with no economic
evaluation — and that insufficiency is a valid, evidence-supported conclusion,
not a gap to paper over with more numbers. The path forward is a reusable
decision primitive, validated one action class at a time, gated by the
decision sequence above.

---

## Appendix A — Git / filesystem state at report end

- HEAD: `2d6c2143656be86e07200818e803c3b74f59615e`
- Tag: `stage-3-final` present and untouched
- Commits/pushes: none
- Files created: this report (untracked); temp scripts `profile_all.py` and an
  inline probe under the pre-approved temp dir `C:\Users\muham\AppData\Local\Temp\opencode\bna\` (outside the repo)
- Files modified: none in the repo
- Files moved: none
- Files deleted: none
- Temporary artifacts: `bna\profile_all.py` (replay profile extraction) and its
  output; `bna\profile_all.py` is re-runnable
- Untracked: 11 root reports + this report (all evidence; preserved)
- Parity suite: 8/8 green