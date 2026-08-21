# PROJECT SYSTEM REORIENTATION REVIEW

**Date:** 2026-08-21
**Type:** READ-ONLY architectural / context audit — no production code modified, no activation
**Baseline anchor:** `HEAD = 2d6c2143656be86e07200818e803c3b74f59615e` tag `stage-3-final`
**Authorization:** This review is the ONLY permitted activity until reorientation report is complete. `COORD_BUY` remains `False`.

---

## 1. Project Objective

**OBSERVED FACT:** README/docs describe Kaggriculture as a 30-day (720 turn), two-player farming simulation where the winner is the highest bank balance at season end. Income comes from crops (Wheat/Carrot/Tomato/Strawberry/Melon), livestock (Goose/Cow/Sheep), hiring, land, fertilizer, and a dynamic market with town demand.

**GENERALIZED HYPOTHESIS (Project Intent):** The long-term goal is **not** to clone one opponent (KAWASHIGI, Arman, Ryo, tetsuya), hard-code a winning seed/crop/day rail, or pass one harness. The stated philosophy is a **strong, general, adaptive, state-driven autonomous agent** that continuously understands its current state, constraints, opportunities, economic consequences, uncertainty and downstream effects, then chooses actions dynamically.

**PRODUCTION-AVAILABLE principle:** `OBSERVATION → STATE UNDERSTANDING → CONSTRAINTS → FORECAST → ECONOMIC EVALUATION → UNCERTAINTY → ACTION` — never `HARD-CODED RULE → ACTION` nor `HISTORICAL PATTERN → ACTION`. Prohibited rails: `day X → always Y`, `crop X → always buy N`, `sheep count → fixed cap`, `seed X → special`, `opponent X → special`, `copy leader schedule`.

---

## 2. Competition Constraints

**OBSERVED FACT — Known limits (from task statement, AGENTS.md, kaggle_environments spec):**

| Constraint | Value | Source | Class |
|---|---|---|---|
| Submission size | 100 MiB | task prompt | 1 OBSERVED FACT |
| HDD | 8 GiB | task prompt | 1 |
| RAM | 6.5 GiB | task prompt | 1 |
| vCPUs | 1.6 | task prompt | 1 |
| Runtime location | `/kaggle_simulations/agent/` | task prompt | 1 |
| Daily submissions | 5 | docs/Competition Rules.txt §2.2a | 1 |
| Active submissions | most recent 2 | task prompt | 1 |
| Episode length | 720 turns (24×30 days) | docs/README.md | 1 |
| Board | 10×10 (four 5×5 quadrants) | docs/README.md | 1 |
| Starting money | 3000 | docs/README.md | 1 |

No ingress/egress during episode (Competition Rules §2.12). Only seeds/livestock/BUY_PRODUCT wheat+fertilizer have fixed costs; sale prices are dynamic per `MARKET_PARAMS` curve. These are environment constraints, not policy.

**POLICY ASSUMPTION:** HORIZON_DAYS=5, SEASON_END_DAY=29, LIQUIDATE_DAY=27 are documented engineering/policy frames, not env hard limits beyond market stopping at day 29. See §10.

---

## 3. Submission Boundary

**OBSERVED FACT:**

- **Submission package = `main.py + src/` only** (`src/main.py:15-16`, docs/AGENTS.md §Submit). Root README confirms `src/` is the agent source and `main.py` is entry point.
- **Repository ≠ submission.** Repository contains production + infra + tests + research + reports + replays + submissions ZIPs + leader_behavioral_clone. The repo is large; the submission is small and verified.
- Historical ZIPs in `submissions/` (v7–v14, 11–32 KB each) are evidence and must not be deleted casually.
- `.gitignore` explicitly excludes `*.json`, `*.csv`, `replays/*.json`, `submissions/*.zip`, `tests/benchmark_*` from commits — the research artifacts are not part of production.
- **Production import safety:** `src/main.py` is the Kaggle entry; imports are `from src.*` and `src/coord/*`. Any tree reorganization that changes imports breaks submission packaging.

**GENERALIZED HYPOTHESIS:** A clean tree helps, but moves without import/test/packaging verification create drift.

---

## 4. Repository Structure

**OBSERVED FACT (as of this audit, `glob` + `read` verification):**

```
test-kaggriculture/
├── src/main.py               # thin wiring: Agent → MarketEngine + FarmPlanner + coord hooks
├── src/coord/
│   ├── config.py             # toggles + source vocab + HORIZON + ENV tables (CROPS/ANIMALS)
│   ├── state.py              # EconomicState + CoordRegistry + Tag + CropView/AnimalView
│   ├── projection.py         # DayFlow/Projection ledger simulation
│   ├── allocation.py         # g-ranking, shadow price, CPS, Conflict Ledger
│   ├── valuation.py          # Theorem A, V/S/T/g, price confidence
│   └── evaluation.py         # BUY-side advisory primitive (NEW, untracked, COORD_BUY-gated)
├── src/economy.py            # MarketEngine (all market orders + PLAN + gates)
├── src/planner.py            # FarmPlanner (job queue + per-unit dispatch, priority 0-5)
├── src/strategy.py           # day-phase gates (is_melon_season etc.)
├── src/constants.py          # CROP_CONFIG, SHED_TILES, PASTURE_POS (pyramidal)
├── src/gamestate.py          # Tile/GameState dataclasses (auxiliary)
├── src/navigation.py         # direction helpers
├── src/task.py / wheat_engine.py / actions.py  # auxiliary
├── tests/                    # parity + logic suites + validate_projection + opponents
├── docs/                     # README.md, AGENTS.md, Competition Rules, PHASE4/5 docs, overview.txt
├── research/                 # fork, evaluation_probe, harness outputs (untracked pycache)
├── replays/                  # OUR DATA / LEADER DATA (gitignored JSON)
├── submissions/*.zip         # historical ZIPs (gitignored)
├── leader_behavioral_clone/  # historical research
└── *.md reports (root)      # stage/phase/BUY-side reports (untracked, do not delete)
```

**OBSERVED FACT:** Modified-but-uncommitted: `src/coord/config.py`, `src/coord/state.py`, `src/main.py` (all COORD_BUY wiring). Untracked: `src/coord/evaluation.py` + ~20 root reports + `research/` outputs. No commit/push is authorized.

---

## 5. Production Architecture

**OBSERVED FACT — Layering (`src/main.py:24-165`, `src/economy.py`, `src/planner.py`):**

```
Observation (kaggle obs dict)
  → Agent.__call__ (src/main.py:56)
    → MarketEngine.build_orders (src/economy.py:438)  # SELL/HIRE/LAND/FEED/ANIMAL/SEED/FERT
    → FarmPlanner.on_day + collect_jobs (src/planner.py:101)  # priority-sorted job tuples
    → [coord hooks at h0 if COORD_LAYER]  # advisory read-only
    → FarmPlanner.unit_action per unit (src/planner.py:289)  # _step, _go_to_shed_and_pickup
    → return {farmer, hands, market}
```

**Key modules — lines of authority:**

- `src/economy.py:15 PLAN = {COW:6, SHEEP:12, GOOSE:0, MELON:12, STRAWBERRY:45, WHEAT:140}` — the agent's own production plan. Tunables like `PASTURE_BUFFER=2`, `SHED_DUMP_AT=80`, `SELL_HOLD_DAY`, `MILK_BULL_D12=180` are documented gates ported from v11. Market parity is pinned by `tests/test_market_parity.py` (5/5 wins, 3595 steps, 0 mismatches — STAGE_3_FINAL_AUDIT §12).
- `src/planner.py:36-38 PASTURE_POS` pyramidal ring (Phase 9), `LAST_PLAYABLE_DAY=29`, priority scheme `FEED 0 < CARE/COLLECT 1 < HARVEST/WATER/PLANT/BUILD/PLACE 2 < DIG 3 < FERTILIZE 5`, with wheat_engine zone scanning from `WHEAT_ENGINE_DAY` onward.
- `src/strategy.py:24-38` day gates (`MELON_LAST_DAY=13`, `STRAWBERRY_LAST_DAY=22`, `WHEAT_LAST_DAY=28`, `PLANT_TARGET_FULL=75` / `LATE=30`). All gates parity-tested (`tests/test_strategy_parity.py` days 0-29).
- `src/constants.py:90-136 CROP_CONFIG` + `src/coord/config.py:124-141 ENV_CROPS/ANIMALS` are **game spec** (Class 1), not policy.
- Determinism, explainability, single-responsibility, replaceability are stated principles (task §7). Verified by sorted iteration + deterministic tie-breaks throughout.

**GENERALIZED HYPOTHESIS:** Production is the proven v11 behavior, now modular but byte-identical. The parity suites are the contract; any drift fails loudly.

---

## 6. Coordination Architecture

**OBSERVED FACT — The coord layer is an additive advisory read side (src/main.py:77-139, src/coord/*):**

```
Observation → EconomicState (src/coord/state.py:build_economic_state)
           → Projection (src/coord/projection.py:build_projection)
           → Valuation  (src/coord/valuation.py:value_flows)      # V/S/T/g per unit
           → Allocation (src/coord/allocation.py:allocate)        # g-ranking vs shadow price
           → [BUY evaluation (src/coord/evaluation.py)]           # candidate_set + evaluate_action
           → registry trace only; execution gated
```

**Toggles (src/coord/config.py:22-38, src/main.py:77-152):**

| Toggle | Default | Effect | Class |
|---|---|---|---|
| `COORD_LAYER` | `False` | Entire layer never built → byte-identical parity | 3 MODEL OUTPUT gate |
| `COORD_SELL` | `False` | Allocation built+traced at h0, never executed | 5 POLICY ASSUMPTION |
| `COORD_BUY` | `False` | Evaluation never built; when True, advisory only, no orders | 5 |

When `COORD_LAYER=True` and at `hour==0`: `build_economic_state` → `build_projection` → `value_flows` → `allocate` → (if `COORD_BUY`) `candidate_set`/`evaluate_action` → registry. `COORD_SELL=True` appends allocation directives at h0 with reconciliation cap `min(qty, shed - owner_orders)` (disjoint sets — no double action).

**State details (src/coord/state.py):**

- `Tagged` values (measured/derived/config), `CropView`/`AnimalView` with `schedule: [(day, units)]`, `EconomicState` with 20+ fields, `CoordRegistry` holding `price_history`, `h0_shed`, `planted_by_day`, `arrivals_by_day/scheduled_arrivals`, `execution_ratio`, `farm_cash_rate`, `h0_money`, `h0_valuations/allocations/buy_evaluations` (new), `h0_shed_totals/projected_discards` (Q6).
- `planted_by_day` recorded **after** each h0 build (`state.py:278-284`) — creates a one-day lag that the X2b gate must account for.
- `HORIZON_DAYS=5` (engineering parameter), `SEASON_END_DAY=29`, `LIQUIDATE_DAY=27`, `SHED_BUDGET=75`, `DAY_SLOTS=(H0_ACTION,MID_DAY,EOD)` with `DEPOSIT_SLOT` per item — all documented as configuration (src/coord/config.py:40-107).

**Validation:** State byte-faithful/sourced/deterministic (30 h0 obs, 0 invalid tags), projection ledger identity `net_delta == inflows - outflows - discarded`, capacity clamp scales to exact 100, force-dump `sellable >= 80` — all re-verified in STAGE_3_FINAL_AUDIT §12. B4 CRIT MAE 5.46 < 6.00 (20 seeds) is the closure criterion.

---

## 7. Decision Architecture

**OBSERVED FACT:** Established principle (§9.6 of this review's task statement) is `OBSERVATION → STATE UNDERSTANDING → CONSTRAINTS → FORECAST → ECONOMIC EVALUATION → UNCERTAINTY → ACTION`. This is implemented as the coord pipeline above.

**Anti-pattern (explicitly rejected):** `HARD-CODED RULE → ACTION` (e.g., `if sheep >=6: refuse`) or `HISTORICAL PATTERN → ACTION`. The sheep `6` cap and `one_recent` are reference oracles for research, not production rails (tasks §11-12). Every quantity must be classified (six-way, §10).

**PRODUCTION-AVAILABLE:** At runtime the agent sees only `obs = {player, day, hour, farms[player], private, market, town}` plus the env spec. Replays/leaderboards/offline experiments are **OFFLINE-ONLY** evidence for hypothesis generation — they must never become runtime `if opponent==...` or `if seed==38` logic (§3).

---

## 8. Current BUY-side Architecture

**OBSERVED FACT — The BUY-side evaluator is a new advisory refinement (src/coord/evaluation.py, 868 lines, untracked, COORD_BUY-gated):**

- **Primitive:** `evaluate_action(state, registry, projection, candidate) -> ActionValuation` and `evaluate(candidate, state, context)` (authorization contract). Also `candidate_set(state, registry, projection) -> List[ActionCandidate]` (selection heuristic, group-6 self-prediction, never a decision bound).
- **Economic model (src/coord/evaluation.py:14-15, 716-768):**
  ```
  MV = E[V|BUY] - E[V|DO_NOTHING] - direct_cost - capital - labor - capacity - downstream
  E[V|branch] = gross terminal cash (candidate upfront excluded) + terminal shed value
  branch_diff = branch_buy - branch_nothing   # already embeds the candidate cost in BUY branch
  net = branch_diff - direct - capital - labor - capacity - downstream
  verdict: BUY if net - band > 0, DO_NOTHING if net + band < 0, else AMBIGUOUS
  ```
- **Branch simulation (`_simulate_branch`, evaluation.py:448-667):** Day-by-day to `SEASON_END_DAY=29`, simulating placements (measured `_placement_rate`), seed planting (measured `planting_rate`), feed consumption, production events, `_policy_sales` (self-prediction), and self-predicted buy gates (`_feed_buy_qty`, `_fert_buy_qty`, `_projected_buys`, seed_plan, `LAND_DAYS`). Cash-aware partial fills, fertilize application (first-event +2 vs +1), capacity clamp (products only), labor accounting.
- **Term sources:**
  - `direct_cost` — Class 1 (seed/animal/feed/fert/land costs)
  - `capital = direct * farm_cash_rate * time_to_value` — Class 3 measured rate, Class 5 horizon
  - `labor = (steps_total + steps_per_day*remaining) * step_value * saturation` — Class 3 (execution_ratio, farm_cash_rate)
  - `capacity = shed_units * shadow_price` — Class 3 (allocation shadow price reuse)
  - `downstream = extra feed/fert/animal buys * TRANSPORT * step_value * saturation` — Class 3
  - `band = max(price_unc (gross*(1-conf)), spread_unc (spread*price), cap_unc (shadow*shed_units))` — Class 3, measured/confidence
- **Candidate kinds:** `BUY_ANIMAL / BUY_SEED (with planting-rate plant step) / BUY_FEED / BUY_FERT / HIRE / BUY_LAND`. Legality is affordability+availability only (`_legality`, evaluation.py:238-260).

**Safety contract (task §6):**

- OFF path preserves Stage-3 behavior (parity, byte-identical when `COORD_BUY=False` — which is the committed default).
- ON path is advisory/research-only unless explicitly activated — emits NO orders, mutates nothing, never silences legacy buy gates (MarketEngine keeps full ownership). The wiring in `src/main.py:132-139` builds the evaluations into `registry.h0_buy_evaluations` only.
- Future activation must preserve deterministic execution, parity, explainability, replaceability, responsibility ownership, maintainability, runtime feasibility — explicitly listed invariants.

**Current status:** RESEARCH-ONLY, default OFF, no activation authorization. The evaluator lives on the modified working tree only, not on `stage-3-final` HEAD.

---

## 9. Dynamic-Decision Philosophy

**OBSERVED FACT:** The architecture explicitly rejects rails of the form `sheep >= 6 → refuse` merely because 6 was experimentally strong. The validated `one_recent` sheep policy was valuable **because it exposed the state variables and constraints** (herd state, unplaced animals, available capacity, future production, placement opportunities, feed/labor consequences, capital opportunity cost, remaining season, uncertainty) — but it is an acceptance/reference oracle, not final architecture (task §11).

**GENERALIZED HYPOTHESIS:** The durable conclusion is: sheep (and every) purchase should eventually **emerge from a generic BUY-side economic evaluator** rather than from a sheep-specific threshold. Replacing one hard-coded sheep rule with another disguised sheep rule is prohibited. Seed 38 similarly must be a coupling stress test, not a verdict.

**PRODUCTION-AVAILABLE corollary:** The decision at hour 0 must be derivable from `money, shed, seeds, placed_herd, field rows (free tiles, maturity, season, target, priority), hands/hires, market prices/inventory, tile schedules, registry history (price drift, execution, planting rates)` — all measured or derived from measured + spec. No fixed per-commodity cap is a decision input.

---

## 10. Six-Way Classification

**OBSERVED FACT — Mandatory taxonomy (task §10; evaluation.py:32-55 documents every input):**

| Class | Meaning | Example in this codebase |
|---|---|---|
| 1 OBSERVED FACT | Environment truth, copy-verbatim | `ENV_CROPS/ANIMALS` costs/schedules, `MARKET_PARAMS`, `SHED_CAPACITY=100`, `SEASON_END_DAY=29`, `SHED_DUMP_AT=80`, `SEED_COST`, `DAY_SLOTS` |
| 2 DERIVED CONSTRAINT | Arithmetic from spec | `N(p)` event feasibility (`placed+first_yield+k*interval` capped at `max_held`), planting-day estimates, affordability bounds, `LAST_PLAYABLE_DAY` maturity arithmetic |
| 3 MODEL OUTPUT | Measured series / derived mechanism | price drift+confidence (OLS), `execution_ratio`, `planting_rate`, `placement_rate`, `farm_cash_rate`, `shadow_price`, `measured_spread`, `labor_saturation` |
| 4 STATE VARIABLE | Live measured inputs | `day, money, shed, seeds, placed_herd, field rows, hands, hires, market prices/inventory, CropView/AnimalView` |
| 5 POLICY ASSUMPTION | Shared operating frame, labeled, appears in trace, replaceable | `HORIZON_DAYS=5`, `LIQUIDATE_DAY=27`, `SELL_ALL_AFTER=27`, `LABOR_STEPS`, `STEPS_PER_WORKER_PER_DAY=20`, risk policy (`band` rule), milk bull/bail self-prediction |
| 6 HARD-CODED HEURISTIC | Arbitrary coefficient/threshold/weight, never decision-determining unless explicitly authorized as policy | Legacy buy/sell gates **inside the DO_NOTHING branch only** (self-prediction) and inside `candidate_set` selection — never decision bounds; the verdict is `net vs band` only |

**Critical discipline:** Do not disguise Class 5/6 as Class 2. An experimentally chosen threshold is a policy assumption, not a physical fact. A decision-determining Class-6 input is a STOP condition unless explicitly authorized. The BUY evaluator docstring (evaluation.py:56-59) explicitly states it contains NO sheep limits, NO day thresholds, NO cap rules, NO commodity-specific logic, NO rival/leaderboard/replay/seed data.

**Current audit note:** `PLANT_TARGET_FULL=75 / LATE=30` (src/strategy.py:37-38, src/planner.py:219) is Class 1 (legacy system rule) as the acting planner's budget, but its use in the evaluator's branch sim requires verification that it is not silently promoted into a physical constraint with an unexplained value — the current planting-forecast investigation (§21) is precisely about whether those targets belong in the model and with what provenance.

---

## 11. Validation Methodology

**OBSERVED FACT — Established sequence (task §19):**

```
OBSERVATION → HYPOTHESIS → CONTROLLED VALIDATION → EVIDENCE
  → ARCHITECTURAL REVIEW → AUTHORIZATION → IMPLEMENTATION
  → REGRESSION → COMPETITIVE VALIDATION
```

Do not skip stages; do not implement first and rationalize after; do not interpret one positive run as proof; do not dismiss negative runs as outliers without root-cause.

**Applied to this project:**

- **Stage 3 closure** required: B4 CRIT MAE < 6.00 (20 seeds), 8 closure conditions, full regression suite green (STAGE_3_FINAL_AUDIT §1, §12 — 9 suites, all green, fresh run).
- **BUY-side work** has followed `candidate_set` selection vs `evaluate_action` verdict separation, branch_diff identity, two-pass self-reference, parity suites, shadow validation (`tests/research` outputs), and the corrected fork validation (BUY_SIDE_CORRECTED_FORK_VALIDATION_REPORT). Any planting fix must repeat: faithful overlay on ≥20 seeds, identity/parity/regression/two-pass suites, and prediction-vs-actual production checks (BUY_SIDE_PLANTING_FORECAST_MODEL_ROOT_CAUSE_REPORT §13-14).

**Current authorization:** Research-only (instrumentation + validation allowed, production unchanged, `COORD_BUY=False`, no commit/push). Implementation authorization ≠ activation authorization.

---

## 12. Authorization Methodology

**OBSERVED FACT (task §20 + git state):**

- **Explicit authorization is required** for every transition. Context does not imply authorization.
- **Research-only** = fork/instrumentation/validation allowed; production `COORD_BUY=False`; no activation/commit/push.
- **Implementation** ≠ **Activation**. Activation needs its own review.
- **Immutable baseline** `stage-3-final` (`2d6c214`) is the safety anchor — do not reopen Stage 3 casually, do not rewrite history, do not commit without explicit authorization.
- **Current working tree** has 3 modified + 1 new file + ~20 untracked reports — all research artifacts; none are committed. The next commit, if any, requires explicit user authorization.

**GENERALIZED HYPOTHESIS:** Authorization boundaries are the project's primary defense against architectural drift. Respecting them is more valuable than speed.

---

## 13. Replay/Evidence Policy

**OBSERVED FACT:**

- Current leader replay evidence (task §17): `0KAWASHIGI.json`, `1KAWASHIGI.json`, `2KAWASHIGI.json`, `Arman Tuganbaev.json`, `Ryo Hasegawa.json`, `tetsuya.json` (the latter four downloaded after leaderboard shift; KAWASHIGI dropped to 4th). Historically the strongest evidence source was KAWASHIGI only; now it is broader but still **OFFLINE-ONLY**.
- `docs/PHASE4_GAP_ANALYSIS.md` is the canonical **executed-only** baseline: KAWASHIGI's issued `SELL MELON 58-64` at d10/271 were rejected (shed empty), `FERTILIZE 73-77` realized only 1-2/77, the 67k vs 118k gap is market-path variance, and the leader's ~1970-unit fertilizer line was order-counting fiction (real 327-337). This discipline — *leader intent ≠ leader execution* — is the evidence standard.
- `leader_behavioral_clone/` is historical research context only — do not extend into opponent-specific strategy.

**Strict separation (task §3):**

```
Observed evidence (replays, traces, experiments, env behavior)
  ≠ Generalized hypothesis (inferred)
  ≠ Production-available information (what the live agent can know)
```

**OFFLINE RESEARCH DATA MUST NEVER BECOME RUNTIME OPPONENT-SPECIFIC INFORMATION.** Prohibited: `if opponent == "KAWASHIGI"`, `if seed == 38`, `if seed in leaderboard_top`, or any replay-conditioned runtime branch. The replays are for hypothesis generation and validation, not for runtime policy.

---

## 14. Leader-Clone Status

**OBSERVED FACT:** `leader_behavioral_clone/` (Phases 1-3, commit `0a2537a` doc) exists as a **historical package** — a scripted attempt to mimic KAWASHIGI. It is explicitly closed and must not be extended into a new opponent-specific strategy. The current direction is a **general competitive agent**, not a behavioral clone.

**GENERALIZED HYPOTHESIS:** Its existence is valuable as a negative example: it demonstrated that copying a schedule without understanding coupling and constraints does not yield a robust agent.

---

## 15. Sheep Research History

**OBSERVED FACT (WP_SHEEP_* reports + task §12):**

| Phase | Rule | Result | Status |
|---|---|---|---|
| Fixed cap | `6 sheep` | Experimentally strong | Validated but NOT final architecture |
| Dynamic | `one_recent` (one recent placement window) | Also validated | Valuable because it exposed required state variables/constraints — acceptance/reference oracle |
| Architectural conclusion | Sheep purchase should emerge from generic BUY-side evaluator | Intended | Not yet production |

The 12-animal herd (COW 6 + SHEEP 12 per PLAN) is the agent's attempted herd, but Phase 14 notes it starved on feed at 12 animals (36 wheat/day needed vs ~21-28 own + ≤18 bought, cap 6). The ladder's 14-animal completed herd was fed by a **wheat trading line** (buy 911/sell 1271) the agent does not run.

**POLICY ASSUMPTION:** No sheep-specific threshold may be the final rail. Any sheep logic in the evaluator must be a generic economic consequence (production, feed, labor, capacity, price, uncertainty), with no hidden sheep cap, no `one_recent` hard-coding, no per-commodity decision branch.

---

## 16. Seed-38 Lessons

**OBSERVED FACT:** Seed 38 is **NOT a special-case rule** (task §13). It is a **systemic coupling probe** — the discovery was:

```
purchase decision → cash changes → feed gate changes → labor allocation changes
  → crop timing changes → downstream economic result
```

Therefore the evaluator must represent economic **coupling** (cash timing, feed scarcity, labor displacement, capacity pressure, downstream production). The evaluator's branch sim does this via shared cash/shed/field state and the labor/capacity/downstream terms, each justified and measured.

**Prohibited:** `if seed == 38: ...` or any seed-conditioned logic. The test is whether the model understands coupling, not whether it memorizes a verdict.

---

## 17. BUY Evaluator History

**OBSERVED FACT — Traceable report lineage (untracked root *.md, git log):**

- `BUY_SIDE_DECISION_PRIMITIVE_RESEARCH.md` — primitive definition, MV formula, classification.
- `BUY_SIDE_DECISION_PRIMITIVE_VALIDATION_DESIGN.md` — validation design (20-seed overlay etc.).
- `BUY_SIDE_MARGINAL_MEASUREMENT_REGISTRY_INVENTORY.md` — what the registry can measure.
- `BUY_SIDE_DECISION_PRIMITIVE_REFINEMENT_IMPLEMENTATION_REPORT.md` — landed advisory layer (the `src/coord/evaluation.py` now on working tree).
- `BUY_SIDE_DECISION_PRIMITIVE_SHADOW_VALIDATION_REPORT.md` / `ARCHITECTURE_VERIFICATION.md` / `IMPLEMENTATION_READINESS_GATE.md` — gates.
- First activation attempt **failed** (see §18).
- `BUY_SIDE_COUNTERFACTUAL_ECONOMIC_MODEL_ROOT_CAUSE_REPORT.md` — diagnosed double-countings.
- Corrected fork (`research/cf_fork/fork_eval.py`) — the repaired model.
- `BUY_SIDE_CORRECTED_FORK_VALIDATION_REPORT.md` — corrected validation.
- `BUY_SIDE_PLANTING_FORECAST_MODEL_ROOT_CAUSE_REPORT.md` — **current blocker**: planting forecast model-form failure (Seed 6, this audit's §21).

**GENERALIZED HYPOTHESIS:** History shows iterative repair: model error → diagnosis → corrected fork → new model-form error. Each repair narrows the class of error; the trajectory is toward generic mechanism, not rails.

---

## 18. Previous Activation Failure

**OBSERVED FACT — Five documented failure modes from the first BUY activation (task §14 + COUNTERFACTUAL report):**

| Failure | Mechanism | Impact | Fix in corrected fork |
|---|---|---|---|
| **Counterfactual self-reference** | DO_NOTHING world assumed future re-buys; evaluator's own veto prevented those re-buys, changing the world it evaluated | Invalid counterfactual (self-defeating) | Branches are isolated; candidate cost excluded from `branch_buy` gross; `branch_diff` compares gross worlds |
| **Capital double-counting** | `farm_cash_rate × money` charged as opportunity cost while branch sim already represented the same economics | ~9,059 extra in capital term (Seed-6 `prod_net -9,539` vs corrected `-480`) | Capital is `direct * cash_rate * time_to_value` only (evaluation.py:744), not whole-bank |
| **Labor double-counting** | Full candidate-step labor charges not marginal vs DO_NOTHING baseline | Inflated labor penalty | Labor uses `_labor_saturation = max(0,1-avg execution_ratio)` and `step_value = rate*money/(hands*20)` (evaluation.py:199-219), with downstream gate-refire coupling in `_downstream_effects` |
| **Capacity double-counting** | Capacity already in sim was charged again | Inflated capacity cost | Capacity is `shed_units * shadow_price` from existing allocation mechanism (evaluation.py:753), 0 when not scarce |
| **Downstream double-counting** | Already-represented downstream effects charged again | Inflated downstream | Downstream is extra gate buys only: `extra feed/fert/animal * TRANSPORT * step_value * saturation` (evaluation.py:681-687) |

**These failures are now architectural knowledge — do not reintroduce them.** The corrected fork removed the capital explosion and the other double-countings; the remaining −480 vs true +6,558 gap on Seed 6 is now a **different** class (planting transition, not pricing).

---

## 19. Counterfactual Architecture

**OBSERVED FACT — Contract (evaluation.py:12-15):**

- `BUY` (candidate purchased, cost paid, state changed) vs `DO_NOTHING` (no purchase, legacy self-prediction continues).
- The evaluator compares **resulting economic consequences**: `MV = branch_diff - costs…` with `E[V|branch] = gross terminal cash + terminal shed value` (candidate upfront excluded from BUY gross so `branch_diff` already embeds the cost difference; `direct_cost` subtracted once yields pure terminal difference — evaluation.py:734-740).
- Branches are **isolated and identically simulated** (`_simulate_branch` called twice with same `effects` structure, `apply_candidate` differing) from `today+1` to `SEASON_END_DAY`. They share horizon, gates, price projection, labor/capacity model. The only difference is the candidate's state change.
- Earlier failure was self-reference: DO_NOTHING assumed the legacy would re-buy the same candidate on a future day, but the evaluator would then veto that future buy — the evaluator changed its own counterfactual. Corrected design avoids this by making each day's candidate_set evaluation independent and by not encoding "future re-buy" as a vetoed opportunity inside the branch sim's seed_plan (which is the agent's general seed plan, not a single-candidate retry).

**GENERALIZED HYPOTHESIS:** A counterfactual is valid only if the evaluator does not alter the world it evaluates. The isolation principle is load-bearing.

---

## 20. Economic-Model Architecture

**OBSERVED FACT — MV term decomposition (evaluation.py:96-110, 670-711):**

```
MV = branch_diff - direct - capital - labor - capacity - downstream
     ± band
```

| Term | Formula | Class | When active |
|---|---|---|---|
| `direct` | `ENV_ANIMALS/ENV_CROPS/SEED_COST * qty` + market buy price | 1 | Always |
| `capital` | `direct * farm_cash_rate * time_to_value` (ttv = first production day - today, ≥1) | 3 | Always, but zero when `farm_cash_rate` is zero (cash not productive) |
| `labor` | `(labor_steps_total + steps_per_day * remaining) * step_value * saturation` | 3 | Always, but zero when saturation is zero (no measured displacement) |
| `capacity` | `shed_units * shadow_price` (sell-side allocation) | 3 | When `shadow_price > 0` (shed scarce within horizon) |
| `downstream` | `extra feed/fert/animal buys * TRANSPORT * step_value * saturation` | 3 | When extra gate buys differ between branches |
| `band` | `max(price_unc, spread_unc, cap_unc)` | 3 | Always; determines AMBIGUOUS |
| `branch_diff` | `gross(B) - gross(N)` with `gross = terminal_cash + direct + terminal_shed_value` for BUY, no `direct` add for N | 2/3 | Core value difference |

**Price model:** `_projected_price` (projection.py:190-215) is OLS trend (5d) + OLS momentum (3d, wins on sign disagreement) + `confidence = depth * snr * distance_decay` (`snr = slope*scale/(slope*scale+vol)`). Future price = `fitted level at today + conf*drift*decay per day`, monotone in drift direction but marginal premium fades. Used identically in both branches. **No arbitrary coefficients** beyond documented `PRICE_SNR_SLOPE_SCALE=5.0`, `HORIZON_DAYS=5`, `TREND_WINDOW` — all labeled as policy assumptions (Class 5) or configuration.

**Validated prototype:** `research/evaluation_probe.py` ported to `src/coord/evaluation.py` with no new thresholds.

**POLICY ASSUMPTION:** The labor `STEPS_PER_WORKER_PER_DAY=20`, `LABOR_STEPS` map, `SHED_CAPACITY=100` are documented. Every term must be justified; no hidden weights survive the corrected fork.

---

## 21. Planting-Forecast Issue

**OBSERVED FACT — The current blocker, diagnosed in BUY_SIDE_PLANTING_FORECAST_MODEL_ROOT_CAUSE_REPORT (2026-08-20, read-only, no prod code changed):**

**Root cause:** The BUY_SEED branch sim plants candidate seeds at the **measured historical planting rate** (`registry.planting_rate(crop)`, 3-day avg of `planted_by_day`) instead of at the **state-derived planting opportunity** (the acting planner's rule). This conflates *"farm has not planted X recently"* with *"farm cannot plant X"*.

**Concrete failure — Seed 6, day 13, `BUY_SEED MELON qty6`:**

| Fact | Value | Class |
|---|---|---|
| Money at h0 d13 | 5,764 (legal for 6×80=480) | 4 |
| MELON seeds at h0 | 6 | 4 |
| MELON tiles | 5 (planted d9, schedule (19,5)) | 4 |
| `planted_by_day` d10/d11/d12 | WHEAT:13 / WHEAT:5 / STRAW:9 → MELON 0 | 3 |
| `planting_rate(MELON)` | 0 (3-day window total 0 / 3) | 3 |
| Season (MELON ≤13) | Open at d13 | 1 |
| Maturity (d+10 ≤29) | Open at d13 | 1 |
| Free tiles / target | ≥10 free, target 75 not met | 4+1 |
| Actual continuation | 10 MELON planted on d13 (6 prior + 6 bought → 4 attributable) → 5u/tile d23 → 43 sold d24 at 234 → reward 80,705 vs veto 74,067 = **−6,638 loss** | Evidence |
| Fork prediction | `branch_diff 0`, net −480 → DO_NOTHING | Model output |

**Three model-form errors in `evaluation.py:299-333` / `fork_eval.py:315-332`:**

1. **E1 — Intensity = historical rate.** `n = min(seeds[crop], max(0, planting_rate(crop)))`. Rate=0 → seeds never planted. The rate has real signal (Seeds 2/5 melon vetoes at +2,533/+1,545 were correct saves — field genuinely could not use seeds) — it is an *incomplete condition*, not pure noise.
2. **E2 — Planting starts `today+1`, never `today`.** Both `_derive_effects` (evaluation.py:305 `d=today+1`) and branch loop (`evaluation.py:476 range(today+1, ...)`) miss same-day delivery. Env delivers `BUY_SEED` same-day (proven: 6→10 plantings on d13). For crops at last usable day (MELON d13, STRAWBERRY d19, WHEAT d27) this pushes planting past yield horizon.
3. **E3 — No season/maturity/land/target guards.** Branch plants at rate for whole horizon with no `is_*_season`, `day+first_yield ≤29`, free-land, or target checks — under- and over-projection both possible (under dominates).

**Generic scope:** Same class hits STRAWBERRY d19 and WHEAT d27 at small magnitude (1 event/tile remaining) and MELON d13 at large magnitude (10-day value). Animal placement is protected by `_placement_rate` floor `max(0.5, avg)` / `1.0` fallback (evaluation.py:195-196) — Class 6-adjacent but pre-existing.

**PRODUCTION-AVAILABLE fix (proposed, NOT implemented):** Replace historical-rate intensity with the acting planner's own rule, derived from state + spec, applied identically in both branches:

```
for d from today (same-day arrival) to SEASON_END_DAY:
  for crop in planner priority (STRAWBERRY > MELON > WHEAT; wheat zone order):
    if not season_open(crop,d): continue
    if d + first_yield_day > LAST_PLAYABLE_DAY: continue
    n = min(seeds[crop], free_tiles(d), target_remaining(d))
    plant n at d
```

This uses Class 1 (acting policy = premise P) + Class 2 (env facts), requires no new parameter, and is generic across crops. Interim fallback at the boundary class (open season+maturity + free land but rate=0) is AMBIGUOUS, not a manufactured DO_NOTHING — AMBIGUOUS falls back to the gate with zero behavior change.

**Critical warning (task §15):** Do NOT invent new planting caps as a fix. Before treating `PLANT_TARGET_FULL=75 / LATE=30` as a constraint, determine its provenance: it is the production planner's target (`strategy.py:37-38`, `planner.py:219`, `economy.py PLAN`), ported from v11 `main.py:284`. It **exists in production** (daily `collect_jobs` stops planting when `plant_count >= plant_target`), is a **planner policy** (Class 5, chosen once, never binding — see strategy.py comment "Phase 1 raised to 88, reverted: never binding"), not an environment constraint, and was never a hard capacity cap. Using it as free-land complement in the branch sim is legitimate (it is the acting rule), but silently promoting it into a new physical "planting cap" without provenance would be a Class-6 rail.

---

## 22. CropView/Branch-State Issue

**OBSERVED FACT:**

- **Production state representation:** `state.py:64-85 CropView` is a frozen dataclass with 14 fields: `(x, y, crop, planted_day, yield_units, watered_today, fertilized_until_day, unwatered_days, decay_step, first_yield_day, max_yield_day, interval, max_yield, ongoing, ready_today, schedule)` — each tagged measured/derived/config. `schedule: [(day, units)]` is computed by `_plant_schedule` (state.py:440-484) from `tile["crop"], planted_day, yield_units, fertilized_until_day, ongoing` plus `ENV_CROPS`. Similarly `AnimalView` (state.py:88-108) holds `schedule` via `_animal_schedule`.
- **Branch state representation:** `evaluation.py:391-447 _BranchState` holds `cash, shed, seeds, unplaced, placed, animal_tiles: [{animal, placed_day, yield_units, pending_care_bonus, consecutive_unfed, events:{day:units}}], crop_tiles: [{crop, planted_day, yield_units, fertilized_until_day, watered_today, unwatered_days, fertilized, events:{day:units}}]`. Events are precomputed once via `_plant_schedule`/`_animal_schedule` from the h0 snapshot.
- **Boundary:** The conversion is `state.py CropView/AnimalView → evaluation.py _branch_initial dicts` (evaluation.py:403-446). The planner (`src/planner.py:123-168`) reads raw `tiles[y][x]` dicts, not CropView — so the branch sim does not need to simulate navigation, only the economic consequence of harvests/sales after the production event lands in the shed.

**Architectural question (task §16 — must investigate, not patch):**

- **Is the conversion semantically lossless?** The branch sim copies `crop, planted_day, yield_units, fertilized_until_day, watered_today, unwatered_days` — it drops `consecutive_unwatered`, `decay_step/max_lifespan_step`, `watered_today` nuance beyond schedule, and it collapses the tile's future watering obligation into the schedule's locked bonus assumption ("planner waters every non-ready plant daily" — state.py:461). `AnimalView` copies `pending_care_bonus, consecutive_unfed` but the branch sim's `feed_ok = 1 - unfed/feed_need` (evaluation.py:522) is an aggregate, not per-tile starvation.
- **Missing information candidate:** Per-tile `consecutive_unwatered` (2+ → WEED at EOD) and `max_lifespan_step` (decay) are lost — the branch sim never weeds or decays a tile, so it can over-value a late crop whose tile would have died. The production state's `consecutive_unfed` risk is reduced to a global `feed_ok` scalar. Whether this matters is horizon-dependent (advisory horizon is 5 days for projection, but branch sim runs to day 29).
- **Correct approach:** First determine `production state → CropView → planner mechanics` vs `branch state → branch representation → projection`, then determine if the conversion is lossless. If insufficient, **report the missing information — do not invent it**. Do not simply add `dict(crop_tile)` adapter without proving semantic equivalence (the `CropView` fields are not all consumed by the planner's `age >= first_yield_day` and `watered_today` checks).

**POLICY ASSUMPTION:** Until proven lossless, the branch sim's locked-watering and no-weed assumptions are operating assumptions, not facts. They should be labeled as such and bounded (the maturity horizon already bounds the exposure: a weed at day 28 has at most 1 harvest).

---

## 23. Current Repository State

**OBSERVED FACT — Git and working tree (this audit, `git log/status/diff` verified):**

- `HEAD = 2d6c214` `stage-3-final` (2026-08-19) — Stage 3 closed, no category-C blocker, 8 closure conditions, full regression green, advisory-only `COORD_LAYER/COORD_SELL=False`. This is the **immutable baseline / safety anchor**.
- Branch `main` up to date with `origin/main`. No local commits since `2d6c214`. No push since Stage 3.
- **Modified (not staged, diff verified):**
  - `src/coord/config.py` — added `COORD_BUY = False` block (advisory gate, parity-preserving)
  - `src/coord/state.py` — added `h0_buy_evaluations/last_buy_evaluation` to `CoordRegistry` + `record` handling
  - `src/main.py` — added h0 `if COORD_BUY: candidate_set → evaluate_action` wiring (advisory, no orders)
- **Untracked (research/production-disabled layer):**
  - `src/coord/evaluation.py` (868 lines) — the BUY primitive itself
  - ~20 root reports (`BUY_SIDE_*`, `COMPETITIVE_BOTTLENECK_*`, `DYNAMIC_DECISION_*`, `STAGE_*`, `WP_*`, `RESOURCE_ECONOMY_*`, etc.) — evidence, must not be deleted
  - `research/` tree: `evaluation_probe.py`, `cf_fork/fork_eval.py`, `run_*`, `output/fork_*` — fork validation artifacts
- **No production behavior change:** `COORD_BUY=False` default means `evaluation.py` is never imported (guarded by `if coord_cfg.COORD_BUY:`). `COORD_LAYER=False` and experiment toggles (`FEED_FULL_NEED`, `SHED_RESERVATION`, `ANTICIPATORY_EXIT`, `MELON_EARLY_EXIT`, `wheat_engine.ENABLED`) all default OFF. Parity is certified byte-identical on `stage-3-final`.

**GENERALIZED HYPOTHESIS:** The BUY-side refinement exists as an **additive, disabled, replaceable layer** — the safety contract is intact. Any regression to Stage-3 invariants would be immediately caught by the parity suites.

---

## 24. Current Modified/Untracked Artifacts

**OBSERVED FACT — Complete inventory of non-HEAD artifacts (verified by `git status` + `glob` + `bash`):**

**Modified (diff = COORD_BUY wiring only):**

- `src/coord/config.py` — `+COORD_BUY` docstring + constant
- `src/coord/state.py` — `+h0_buy_evaluations: Dict[int, object]`, `+last_buy_evaluation`
- `src/main.py` — `+if coord_cfg.COORD_BUY:` block (lines 124-139 in working copy)

**Untracked — Root reports (evidence, do not delete, do not move):**

- `BUY_SIDE_CORRECTED_FORK_VALIDATION_REPORT.md`
- `BUY_SIDE_COUNTERFACTUAL_ECONOMIC_MODEL_ROOT_CAUSE_REPORT.md`
- `BUY_SIDE_DECISION_PRIMITIVE_ACTIVATION_REVIEW.md` / `ACTIVATION_REVIEW_FINAL.md`
- `BUY_SIDE_DECISION_PRIMITIVE_ARCHITECTURE_VERIFICATION.md`
- `BUY_SIDE_DECISION_PRIMITIVE_IMPLEMENTATION_READINESS_GATE.md`
- `BUY_SIDE_DECISION_PRIMITIVE_REFINEMENT_IMPLEMENTATION_REPORT.md`
- `BUY_SIDE_DECISION_PRIMITIVE_RESEARCH.md`
- `BUY_SIDE_DECISION_PRIMITIVE_SHADOW_VALIDATION_REPORT.md`
- `BUY_SIDE_DECISION_PRIMITIVE_VALIDATION_DESIGN.md`
- `BUY_SIDE_MARGINAL_MEASUREMENT_REGISTRY_INVENTORY.md`
- `BUY_SIDE_PLANTING_FORECAST_MODEL_ROOT_CAUSE_REPORT.md` — **current planting issue**
- `COMPETITIVE_BOTTLENECK_ANALYSIS.md` / `NEXT_*` / `NEXT_*_V2.md`
- `DYNAMIC_DECISION_AND_REPOSITORY_ARCHITECTURE_REVIEW.md`
- `FERTILIZER_ECONOMY_ROOT_CAUSE_REPORT.md`
- `RESOURCE_ECONOMY_ROOT_CAUSE_MAP.md`
- `STAGE_4_DEFINITION_AND_AUTHORIZATION_REPORT.md`
- `WP1_ENTRY_CONTROL_EVIDENCE_REPORT.md` / `WP3_INTRADAY_SELL_WINDOW_*` / `WP_FERT1_*` / `WP_SHEEP_*` (validation reports)
- `B4_*`, `R1_*`, `STAGE_3_FINAL_AUDIT_REPORT.md` (pre-existing, committed history)

**Untracked — Research code (advisory forks, never production):**

- `src/coord/evaluation.py` — BUY primitive (868 lines, the only untracked `src/` file)
- `research/evaluation_probe.py` (prototype ported to evaluation.py)
- `research/cf_fork/fork_eval.py` + `run_fork_validation.py` (corrected fork)
- `research/run_*`, `smoke_buy_advisory.py`, `harness_output.txt`, `research/output/fork_*` (validation outputs)

**Untracked — Pycache (build artifacts, gitignored):** `src/__pycache__/`, `research/__pycache__/`, `tests/__pycache__/` — all excluded by `.gitignore`, not committed.

**Submissions / Replays (gitignored, never committed per .gitignore):**

- `submissions/*.zip` (v7–v14, 11–32 KB)
- `replays/OUR DATA/` + `replays/LEADER DATA/` (JSON replays; excluded)

**Nothing is staged, nothing is committed, nothing is pushed since `stage-3-final`.** All artifacts are accounted for by authorized phases or research forks.

---

## 25. Current Risks

**GENERALIZED HYPOTHESIS — Risks that must be managed before any planting fix lands:**

| Risk | Class | Severity | Mitigation |
|---|---|---|---|
| **Planting-forecast model-form error (E1/E2/E3)** — historical rate ≠ planner decision; Seed-6 −6,638 is the realized cost. Generic across MELON/STRAWBERRY/WHEAT | 6→1 misclassification | **High** | Fix 1 (state-derived planner step, same-day start, identical in both branches) or interim AMBIGUOUS at boundary |
| **Invented planting caps** — promoting `PLANT_TARGET_FULL=75` / `LATE=30` into a new physical constraint without provenance | Class-6 rail | **High** | Verify each cap's origin (planner policy, not env), keep it as premise-P only, no new threshold |
| **CropView/branch-state semantic gap** — `consecutive_unwatered→WEED`, `max_lifespan_step→decay`, per-tile starvation lost in branch sim; could over-value late crops | Model assumption | Medium | Investigate boundary first (task §16), report missing info, do not adapter-patch |
| **Over-projection when field is full** — state-derived planting without free-land/target checks could value unplantable seeds | Model error | Medium | `free_tiles(d)` + `target_remaining(d)` guards (Fix 1 mitigations) |
| **Labor non-binding over-value** — large planting valued but labor actually binding | Model error | Low-Medium | Labor term already charges saturation; cross-commodity validation must verify no volume-only flips |
| **Re-introducing double-countings** — capital/labor/capacity/downstream/counterfactual errors from §18 | Class-6 regression | **High** | No `farm_cash_rate*money`, no whole-branch labor cap, reuse allocation shadow price, isolate branches |
| **Seed-38 / opponent / seed-specific logic creep** — evidence becomes runtime policy | Architecture drift | High | Enforce evidence-vs-policy separation, six-way audit on every new line |
| **Repository drift** — moving/deleting evidence to "clean up" breaks import safety, test discovery, submission packaging, reproducibility | Process risk | Medium | No moves/deletes without controlled authorization; verify imports + discovery + packaging each time |
| **Activation before revalidation** — `COORD_BUY=True` with the planting bug still present reproduces the −6,638 loss on every similar trajectory | Validation risk | **High** | Full revalidation: 20+ seed faithful overlay non-negative mean, no new negative seed, gate saves preserved, suites green |

---

## 26. Current Blockers

**OBSERVED FACT:**

1. **Planting-forecast model-form blocker** — Buys at season/maturity boundary (especially MELON d13) can be refused despite available opportunity because the branch sim uses a historical rate that is zero. Classified **CORRECTABLE GENERICALLY (Verdict A)** — the missing info is representable from state + spec, but the fix is **NOT yet implemented** in `src/coord/evaluation.py`. No production code was changed during the investigation (research-only).

2. **`PLANT_TARGET` provenance question** — Before the planting step can use `75/30` as a constraint, the documented origin (v11 `main.py:284`, `strategy.py:37-38`, `planner.py:219`) and its class (planner policy, not env capacity) must be established in the architecture. The current `PLANT_TARGET` values **exist in production**, are **used by the real planner**, but are **policy choices** (never binding per comment) — they belong in the branch sim as premise-P, not as a new invented cap. This is a clarifying blocker, not a code blocker.

3. **CropView/branch-state boundary investigation** — The conversion `CropView → branch dict` must be audited as a semantic boundary before any `dict(crop_tile)` adapter is added. The missing fields (`consecutive_unwatered`, `max_lifespan_step`, per-tile starvation) must be reported, not silently patched.

4. **No implementation/activation authorization for the planting correction** — The Final Activation Review was **CONDITIONALLY READY** on planting revalidation (§13-14 of the crop report). Until Fix 1 is landed (research-only) and revalidated (identity, parity, regression, two-pass, faithful overlay 20+ seeds, cross-commodity rate-independence + boundary correctness + over-projection guard), the contaminated-overlay ground-truth criterion (C1) remains conditional and activation is **NOT authorized**.

All four must be cleared before any `COORD_BUY` activation or commit.

---

## 27. Current Active Work

**OBSERVED FACT:**

- **This review itself** — the full project reorientation and system-level audit. No other implementation work is permitted concurrently.
- **Planting-forecast correction research** — The BUY_SIDE_PLANTING_FORECAST_MODEL_ROOT_CAUSE_REPORT is complete (Verdict A, Fix 1 generic state-derived step, interim AMBIGUOUS fallback, full revalidation design). The corrected fork (`research/cf_fork/fork_eval.py`) and its validation harness (`run_fork_validation.py`) exist as research artifacts. The Seed-6 live replay (baseline vs faithful veto + synthetic rate-flip battery across MELON d13, STRAWBERRY d19, WHEAT d27/d28, SHEEP) is the evidence base.
- **BUY-side refinement layer** — Advisory code on the working tree (`src/coord/evaluation.py` + `config.py/state.py/main.py` diffs) with `COORD_BUY=False`. Shadow validation, two-pass, and paired-row outputs in `research/output/`.
- **No production activation** — `COORD_BUY` remains `False`; the legacy `MarketEngine` retains full buy authority.
- **No commits since `stage-3-final`** — All work is in the untracked/modified working tree.

The recent leader replays (`0KAWASHIGI…tetsuya.json`) are available as **offline evidence only** for hypothesis generation — no new opponent-specific work is active or authorized.

---

## 28. Recommended Next Architectural Step

**GENERALIZED HYPOTHESIS — After this review STOPs and awaits user review (task §26), the next step (upon explicit authorization only) should be:**

1. **Complete this review, then STOP.** Do not implement the planting fix, do not activate BUY, do not modify production, do not invent caps (task §25).

2. **Upon research-only authorization for the planting correction:**
   a. Treat Fix 1 as the **premise-faithful, generic repair**: derive the planting opportunity from the acting planner's rule (`strategy.is_*_season`, `day + first_yield_day ≤ LAST_PLAYABLE_DAY`, `free_tiles(d)`, `target_remaining(d)`, crop priority including `WHEAT_ZONE` order), starting **same-day** (`today`, not `today+1`), applied identically in both branches. This is Class 1 + Class 2, no new Class-6 parameter.
   b. Verify `PLANT_TARGET_FULL/LATE` provenance in the same change — document it as planner policy (Class 5) reused as premise-P, not a new physical cap.
   c. Audit `CropView → branch dict` conversion as part of the same patch — document any field dropped as an explicit operating assumption with bounded exposure.
   d. Keep the change **surgical and replaceable**: the only modified region should be `_derive_effects` (BUY_SEED) + `_simulate_branch` planting loop (evaluation.py:299-333 / 315-332 in fork); no market, strategy, navigation, or planner behavior change; deterministic and explainable.
   e. Provide **interim AMBIGUOUS fallback** at the boundary class while Fix 1 is under test (open season+maturity + free land but rate=0 → AMBIGUOUS).

3. **Revalidation (must pass before any activation consideration):**
   - Identity contract (`branch_diff` exactness), parity suites (market/strategy/navigation/planner), regression (53), two-pass self-reference (290).
   - Faithful overlay on ≥20 seeds (seeds 1–10 and 11–20) — require seed 6 non-negative, no new negative seed below pre-fix baseline, and previously correct saves (seeds 2/5 melon) preserved via free-land guard.
   - Cross-commodity validation: MELON d12-13, STRAWBERRY d17-19, WHEAT d25-27, SHEEP/COW — rate-independence property, boundary correctness vs actual continuation, over-projection guard.
   - `sign(fork_net) == sign(actual reward effect)` with `|error| ≤ band` where band is honest.

4. **No activation** until the planting revalidation re-grades C1 to non-negative mean + acceptable worst-case, and a dedicated activation review is explicitly authorized.

---

## 29. What Must NOT Be Changed

**OBSERVED FACT — Absolute rules during this review (task §25), and durable prohibitions beyond it:**

Until reorientation report is complete, **DO NOT:**

- implement the planting fix
- activate BUY (`COORD_BUY` stays `False`)
- modify production logic (`src/economy.py` gates, `src/planner.py` dispatch, `src/strategy.py` day gates, `src/constants.py` / `src/coord/config.py` tunables)
- introduce new caps, thresholds, rails, or per-crop/per-day rules
- introduce crop-specific, opponent-specific, seed-specific, leaderboard-specific, or replay-conditioned runtime behavior
- modify planner, economy, or navigation mechanics
- move repository files, delete artifacts, delete reports, delete replay data, delete historical submission ZIPs
- change imports to make the tree look cleaner
- commit or push

**Durably (beyond this review):**

- Do not disguise policy assumption as derived constraint or hard-coded heuristic as measured fact (six-way discipline).
- Do not create `if seed == 38`, `if opponent == "KAWASHIGI"`, `if day == 13 and crop == "MELON": buy 6` or equivalent rails.
- Do not let the historical rate become the planting decision mechanism.
- Do not double-count economics already in the branch sim (capital, labor, capacity, downstream, counterfactual).
- Do not copy leader behavior as policy — leaders are evidence for understanding the environment, not runtime instructions.
- Do not confuse repository organization with submission packaging (`main.py + src/` boundary is verified and narrow).
- Do not optimize for one seed/crop/validation harness at the cost of mean/worst-case, generalization, stability, economic coherence, adaptability, maintainability, or runtime feasibility (~20 steps/day, `COORD_LAYER` overhead must stay measured).

---

## 30. Final System-Level Understanding

This section answers the diagnostic questions from task §26 without referring only to the latest planting issue.

**What are we building?** A strong, general, adaptive, state-driven autonomous farming agent for Kaggriculture — competitive across seeds, trajectories, and opponents, not a reproduction of one opponent or a hard-coded sequence. The agent continuously understands its state, constraints, opportunities, economic consequences, uncertainty and downstream effects, then chooses actions dynamically.

**Why are we building it this way?** Because hard-coded rails (`day → always do Y`) and historical-pattern copying do not generalize, do not adapt to constraint changes, and create tomorrow's technical debt. The `OBSERVATION → STATE → CONSTRAINTS → FORECAST → ECONOMIC EVALUATION → UNCERTAINTY → ACTION` pipeline with measured series, derived constraints, and a generic marginal-value mechanism yields explainability, determinism, replaceability, and maintainability.

**What are the competition constraints?** 100 MiB submission, 8 GiB HDD, 6.5 GiB RAM, 1.6 vCPUs, `/kaggle_simulations/agent/`, 5 submissions/day, 2 active, 720 turns (30×24), 10×10 board, 3000 starting money, dynamic market per `MARKET_PARAMS`, town demand, no ingress/egress, CC-BY-4.0 winner license. See §2.

**What information is available at runtime?** `obs = {player, day, hour, farms[player].tiles/farmer/hands/money/unlocked_quadrants/hires_today, private.shed/seeds/inventories, market.prices/inventory, town.unlocked_shops}` plus the env spec (`ENV_CROPS/ANIMALS`, `MARKET_PARAMS`, `SHED_CAPACITY`, `PLAN`, `CROP_CONFIG`, `PASTURE_POS` etc.). Also the coord-maintained measured history (`price_history`, `h0_shed`, `planted_by_day`, `arrivals_by_day`, `h0_money`) which is derived from observed facts. Nothing else.

**What information is offline-only?** Leader replays (KAWASHIGI 0-2, Arman, Ryo, tetsuya), `leader_behavioral_clone`, Phase-4/5 executed-only evidence, `research/cf_fork` diagnostics, planted-vs-intended arrival ratios per seed, `one_recent` oracle, seed-specific verdicts. These are evidence for hypothesis generation and validation — they **must never** become runtime `if opponent/seed/replay` branches.

**What is production code?** `src/main.py + src/economy.py + src/planner.py + src/strategy.py + src/constants.py + src/gamestate.py + src/navigation.py + src/task.py + src/wheat_engine.py + src/actions.py` and, when `COORD_LAYER=True` (currently False), `src/coord/state.py + projection.py + valuation.py + allocation.py` plus `src/coord/config.py`. This is what runs on Kaggle; parity suites pin it. `src/coord/evaluation.py` is **not** production until activation (currently `COORD_BUY=False`, never imported).

**What is research code?** `research/evaluation_probe.py`, `research/cf_fork/fork_eval.py` + `run_fork_validation.py`, `research/run_*`, `research/output/fork_*`, `research/smoke_buy_advisory.py`, plus all root `BUY_SIDE_*`/`WP_*`/`RESOURCE_*` reports. Advisory, not wired to actions.

**What is evidence?** Measured facts: engine traces (719 calls/game, fb_engine_trace, hourly_probe), market/strategy/navigation/planner parity (0 mismatches), B4 CRIT 5.46, R1 wheat-gate landing, E1 mixed-shed counterexample (highest-V strawberry g=0 exits first), PHASE4 executed-only table (WHEAT 984/888, MILK 228/261, MELON 6, FERTILIZE 1-2/73), Phase-5 experiment deltas (E1 -5,440 … Exit +1,770).

**What is a hypothesis?** A generalized claim inferred from evidence: e.g., "siloed E1 feeding damages cross-resource" → proved then rejected; "wheat planting stops when live strawberry tiles ≥ live wheat tiles" → proved as X2b gate; "planting opportunity is state-derived, not rate-derived" → diagnosed as E1/E2/E3, fix-proposed but not yet landed.

**What is a policy assumption?** A documented operating frame the system adopts, labeled, replaceable, appearing in the trace, never decision-determining alone: `HORIZON_DAYS=5`, `LIQUIDATE_DAY=27`/`SEASON_END_DAY=29`, `LABOR_STEPS`, `STEPS_PER_WORKER=20`, `band` risk policy, milk bull/bail self-prediction, `price confidence = depth*snr*decay`. Also `PLANT_TARGET_FULL/LATE` as planner policy.

**What constitutes a hard-coded rail?** Any decision-determining Class-6 input that is not explicitly authorized as policy: a fixed cap (`if sheep >= 6: refuse`), a fixed day threshold (`if day == 13 and crop == MELON: buy 6`), a fixed rate floor, a seed/opponent-specific special case, or a historical pattern lifted into runtime (`if planting_rate == 0: always DO_NOTHING`). A rail is a STOP condition.

**What is the current baseline?** `stage-3-final` (`2d6c214`, 2026-08-19) — the last audited, parity-certified, regression-green, advisory-only (COORD_LAYER/COORD_SELL=False) checkpoint. Theorem A / V/g / g-ranking / shadow / CPS / reconciliation / Q6 all verified; B4/R1 closed; no category-C blocker. This is the architectural safety anchor.

**What has already been validated?** See STAGE_3_FINAL_AUDIT §1-16: B4 CRIT 5.46 < 6.00 (20 seeds), mixed-shed g-ranking (E1 PROVEN), shadow = LP dual in g-space, capacity/occupancy identities, reconciliation + Conflict Ledger, projection ledger identities + timing + X2b gate, Q6 instrumentation, full parity chain (market/strategy/navigation/planner 0 mismatches), valuation 19 cases + allocation 13 cases. Phase-4/5 negative experiments (E1/FDE/H2/SRA) are validated rejections with measured deltas. The BUY corrected fork removed the capital explosion and four double-countings — but left the planting transition.

**What failed and why?** The first BUY activation failed on five double-countings + counterfactual self-reference (§18) — the economic model charged costs already in the branch sim and assumed a future that its own veto negated. The corrected fork fixed those, but introduced (inherited) a planting transition failure: using the historical `planting_rate` as planting intensity and `today+1` start conflates measurement with mechanism, refusing plantable seeds (Seed-6 MELON d13 −6,638). The failure is a model-form error at the season/maturity boundary, generic across crops — not a tuning error.

**What is currently implemented?** On HEAD: Stage-3 coordination (state/projection/valuation/allocation) advisory-only, OFF by default. On the working tree: the BUY-side refinement on top of that — `COORD_BUY` toggle + registry field + `main.py` h0 wiring + `src/coord/evaluation.py` (candidate selection, branch simulation, MV terms, band, BUY/DO_NOTHING/AMBIGUOUS verdict). It reuses valuation/allocation/projection by call and mutates nothing.

**What is currently disabled?** `COORD_BUY=False` (and `COORD_LAYER=False`, `COORD_SELL=False`) — the BUY evaluator is never built, never imported, produces no orders, touches no production state, and OFF-path behavior is byte-identical to `stage-3-final`. All experiment toggles in `economy.py` and `planner.py` are OFF (`FEED_FULL_NEED`, `SHED_RESERVATION`, `ANTICIPATORY_EXIT`, `MELON_EARLY_EXIT`, `wheat_engine.ENABLED`).

**What is currently authorized?** **Research-only** — instrumentation, controlled validation, fork repair, evidence gathering — with production unchanged, `COORD_BUY=False`, no activation, no commit, no push. This audit is the only permitted activity until the reorientation report is complete.

**What is NOT authorized?** Implementing the planting fix, activating BUY, modifying production logic, inventing new caps/thresholds/crop-specific rails, adding opponent/seed/replay-conditioned runtime logic, moving/deleting evidence, committing, pushing, or deviating from the advisory-only contract. Implementation authorization ≠ activation authorization — activation requires its own review and a re-graded C1 (faithful overlay ≥20 seeds, non-negative mean, acceptable worst-case).

**What is the long-term decision architecture?**

```
Observation (obs + env spec)
  → State understanding (EconomicState, source-tagged)
  → Constraints (derived: feasibility, season/maturity/land/target, affordability)
  → Forecast (Projection ledger + candidate schedule arithmetic)
  → Economic evaluation (Branch BUY vs NOTHING: terminal value, MV decomposition)
  → Uncertainty (price confidence, execution ratio, measured spread, band → AMBIGUOUS)
  → Action (MarketEngine gates today; future BUY directive only when net - band > 0)
```

Every quantity carries its six-way source tag; the forecast is evidence for understanding, not a runtime instruction; the evaluation is generic (no commodity/day/seed/opponent rail); the action is emergent from net vs measured band, reconciled with ownership, and traceable.

**Why must decisions remain dynamic?** Because the system operates under time-varying, coupled constraints (shed capacity 100 vs sellable pressure, cash timing vs land/feed/seed gates, single-worker ~20 steps/day vs field priority, market drift vs crop windows, stochastic town demand). A rail binds decisions to a historical context that no longer holds; a dynamic system derives `BUY vs DO_NOTHING` from the current state's constraints and economic consequences, reasoning about unplaced animals, available capacity, future production, placement opportunities, feed/labor consequences, capital opportunity cost, downstream production, remaining season, and uncertainty — the very variables the `one_recent` policy usefully exposed but did not architecturally solve.

**How should the BUY evaluator interact with the existing planner/economy?**

- **Reuse by call, not by copy:** The evaluator reuses `state.py _plant_schedule/_animal_schedule`, `projection.py _projected_price/price_confidence + _feed_buy_qty/_fert_buy_qty/_projected_buys/_policy_sales/_milk_classification`, and `valuation.py/allocation.py` shadow price — the same gates the production agent runs, used for **self-prediction** in the DO_NOTHING branch. No gate is re-derived.
- **Shared-state isolation:** Both branches share the h0 snapshot + spec + measured series; only the candidate's state change (seeds/cash/unplaced) differs. The legacy economy/planner are **never modified** by the evaluation — they retain full ownership of orders/jobs/actions.
- **Additive, replaceable seam:** The evaluator is a refinement layer gated by `COORD_BUY`; OFF → old behavior, ON → controlled experimental behavior with additive directives reconciled via `execution_cap` (disjoint sets, no double action). Components are replaceable without redesigning the whole system — each has one clear responsibility.

**What must happen before activation?**

1. This reorientation review completes and is user-reviewed (STOP).
2. Planting-forecast correction (Fix 1) lands as a **research-only, bounded change** (same-day start, state-derived step, verified `PLANT_TARGET` provenance, CropView boundary documented).
3. **Full revalidation passes:** identity/parity/regression/two-pass suites green; faithful overlay on ≥20 seeds with seed-6 non-negative, no new negative seed, saved vetoes preserved; cross-commodity validation (rate-independence, boundary correctness, over-projection guard) green; `sign(fork_net)==sign(actual)` with `|error|≤band`.
4. **Dedicated activation review** explicitly authorizes `COORD_BUY=True`, verifies deterministic execution, parity, explainability, replaceability, ownership, maintainability, and runtime feasibility (≈0.1 s/day budget, 6.5 GiB / 1.6 vCPU, 100 MiB).

**What must happen before competitive submission?** All activation gates above, plus mean/worst-case competitive validation against starter **and** scripted opponents (`tests/opponents.py` leader-balanced + wheat-machine), benchmark exports in `tests/`, and a packaging check that `main.py + src/` bundles correctly to `/kaggle_simulations/agent/` at ≤100 MiB, reproducing the audited behavior with no replay/opponent/seed-conditioned runtime.

---

## Evidence Traceability

All file:line citations in this review were verified by `Read` on the working tree (not inferred). The `src/coord/evaluation.py:line` citations refer to the **untracked working-tree file** (868 lines), not to committed HEAD. The `stage-3-final` anchor (`2d6c214`) is the sole commit referenced for production facts; every post-Stage-3 BUY claim points to the working tree or to explicitly named research reports (which are themselves untracked evidence, not production).

---

*End of PROJECT_SYSTEM_REORIENTATION_REVIEW. No implementation, activation, production modification, cap invention, file move, deletion, commit, or push was performed during this review. `COORD_BUY` remains `False`. Awaiting user review before any further step.*
