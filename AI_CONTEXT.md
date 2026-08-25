# AI_CONTEXT.md — Kaggriculture Agent Operation Context

> **Read this file FIRST before any work in this project.**
> **Also read `docs/overview.txt` — mandatory reference for game rules and specs.**
> Purpose: prevent repeated investigations, prevent regression, transfer exact state losslessly.

---

# 1. PROJECT_IDENTITY

- **Project:** Kaggressive — competition agent for **Kaggriculture** on Kaggle
- **Game:** 2-player farming simulation, 30-day season (720 turns), dynamic market
- **Current production agent:** V15_FIXED (GOLDEN_BASELINE-derived)
- **Performance:** Mean $86,481 (30 seeds) | Best $108,147 | 30/30 wins vs starter locally

---

# 2. CRITICAL BUG FIX (wool_gate)

**The single most impactful change discovered during the entire project.**

**Bug:** `wool_gate` was only assigned inside a conditional block (`if wool_season_max is None or w > season_max`). On subsequent calls to `_sell()` when wool price dropped below season max, the variable was never assigned → `UnboundLocalError` → kaggle_environments silently swallowed the exception → **agent stopped producing any actions for the rest of the game**.

**Fix:** Initialize `wool_gate = SELL_HOLD_DAY["WOOL"]` unconditionally BEFORE the conditional block.

**Impact:** seed 3: $78,430 → $100,710 (+$22,280). This one line doubled agent performance.

---

# 3. PRODUCTION ARCHITECTURE

```
main.py                    <- entry point: agent_function(obs) -> {farmer, hands, market}
src/economy.py             <- MarketEngine: all market orders + tunables
                             - adaptive milk hold (bull/bear detection at d12)
                             - late-game milk bail (-15% drop -> dump)
                             - P4_V2A sheep floor (8 in no-YARN worlds)
                             - wheat sell gate >= $30
                             - fertilizer engine (buy d10-24, apply to strawberry)
src/planner.py             <- FarmPlanner: job queue + per-unit dispatch
                             - priority system: FEED=0 > CARE=1 > HARVEST=2 = WATER=2 = PLANT=2 > DIG=3
                             - maturity gate: prevents planting crops that can't mature
                             - pasture buffer optimization
src/strategy.py            <- Day-phase gates
                             - crop seasons, land purchase timing, hire schedule
                             - STRAWBERRY_START_DAY = 3 (2026-08-25 audit: the old "=8"
                               lived only on this gate, which NO production code calls;
                               real buyer = economy seed_plan start_day 3 - unchanged)
                             - PLANT_TARGET_FULL = 75 / LATE = 30
src/constants.py           <- P3 corrected max_yield_day values
                             - TOMATO: 8 (was 11), STRAWBERRY: 10 (was 16), MELON: 12 (was 10)
```

## P8 Fixes Applied (validated +$14k mean improvement)

| # | Fix | File |
|---|---|---|
| 1 | SELL_HOLD_DAY = all 0 (sell everything immediately) | economy.py |
| 2 | STRAWBERRY_START_DAY = 8 (wheat fills field first)* | strategy.py |

\* *2026-08-25 audit: "=8" existed ONLY on strategy.seed_buy_open — a gate no
production code calls (real buyer: economy seed_plan, start_day=3 since forever,
pinned by test at d3..d22). Constant re-aligned to 3; zero behavior change.*
| 3 | PLANT_TARGET_FULL = 75 (matches worker watering capacity) | strategy.py |

---

# 4. PERFORMANCE

| Set | Mean | Worst | Best | Wins |
|---|---|---|---|---|
| Development (seeds 3,6,12,15,17,21) | $90,030 | $58,883 | $108,147 | -- |
| Holdout (10 unseen seeds) | $65,825 | $44,955 | $81,539 | -- |
| Independent (seeds 30-34) | $68,381 | $58,630 | -- | -- |
| Full 30-seed validation | **$86,481** | $58,887 | **$108,147** | 30/30 |

---

# 5. REJECTED HYPOTHESES (10+ tested with controlled experiments)

**DO NOT re-test any of these without new compelling evidence:**

| # | Hypothesis | Result | Key Evidence |
|---|---|---|---|
| P1 | Future-price SELL timing | REJECTED (3/12 vs 4/12) | P9_SELL_TIMING_TEST.md |
| P2 | Inventory-as-capital drives SELL | NOT causally validated | P9_SELL_CAPACITY_TEST: 0/6+0/6 positive |
| B1 | Confidence gate < 500 improves decisions | REJECTED (-45% collapse) | P9_CONFIDENCE_GATE_TEST.md |
| B2 | M2.1 comparison error (not valuation) | REJECTED (valuation error 6/6) | P9_M21_DIAGNOSTIC.md |
| B3 | Strawberry harvest priority boost | REJECTED (-12k to -15k) | P9_STRAWBERRY_TEST.md |
| B4 | Wheat endgame sprint (d17+) | REJECTED (-1242 mean) | P10_EXECUTION_DIFF.md |
| B5 | Weed clearing (DIG 3->2) | REJECTED (-4306 mean) | P10_EXECUTION_DIFF.md |
| B6 | Market-adaptive seeds ±15% | NO_EFFECT locally | P8_MECHANISM_PROBE.md |
| B7 | Price-velocity sell timing | NO_EFFECT locally | M30_PHASE2.md |
| B8 | Sheep reduction 12→8 | REJECTED (-regression combined) | Combined test |

**Engineering Principle:** Plausible ≠ Proven. Every logically sound optimization MUST be validated by controlled counterfactual experiment before integration.

---

# 6. KEY FINDINGS FROM PHASES 7-9

1. **M2.1 valuation has fundamental errors**: gives wheat +140 constant while counterfactual ranges -4529 to +9961.
2. **Confidence gate T500 is optimal**: T100/T25 cause -45% collapse because M2.1 decisions are harmful when forced.
3. **Tile-level abstraction insufficient**: portfolio state + temporal constraints needed to explain decisions.
4. **SELL economics are complex**: price prediction rejected, capacity opportunity rejected, but opponent competition affects prices.
5. **v11/GOLDEN_BASELINE parameters are already near-optimal**: every modification tested caused regression.
6. **Worker movement is the biggest untapped bottleneck**: 58% of actions are movement; reducing this frees capacity for productive work.
7. **Water deficit on Kaggle is critical**: 9-12 waterings/day vs needed 30-50. Workers too spread out.

---

# 7. KAGGLE VS LOCAL GAP

```
Local (vs starter):    $86,000 average
Kaggle (vs real opp):  $33,000-$46,000
Gap:                   ~50% drop due to competitive pressure
Leaders:               $99,000+
```

**Root cause:** Our strategy was optimized for single-player conditions. Real opponents:
- Drain shared market inventory faster
- Compete for same seeds and town demand
- Force price volatility that our static plan can't handle

**Specific execution deficit from replay analysis:**
- WATER actions: ours=9-12/day, needed=30-50/day
- MOVEMENT waste: 58% of worker actions (walking between scattered tasks)
- Strawberry at d15: only 6 plants (opponent: 27+) due to delayed start

---

# 8. FILE STRUCTURE

```
main.py                    <- Kaggle entry point: byte-identical twin of src/main.py,
                              drift pinned shut by tests/test_entrypoint_parity.py
src/
  economy.py               <- MarketEngine (core logic)
  planner.py               <- FarmPlanner (job queue + dispatch)
  strategy.py              <- day-phase gates
  constants.py             <- game constants
  navigation.py            <- unused by runtime path (kept: parity-suite oracle target)
  gamestate.py             <- Tile/GameState helpers (parity-suite oracle target)
docs/
  overview.txt             <- game specification (MANDATORY READ)
  reference/               <- competition rules, agent-doc pointer
  reports/active/          <- current reference reports
  reports/history/         <- closed-phase reports incl. GOLDEN_BASELINE batches (P0-P7)
tests/
  test_*_parity.py         <- baseline parity suites
  monolith_ref.py          <- frozen oracle reference
  opponents.py             <- scripted test opponents
leader_behavioral_clones/  <- KAWASHIGI + Ryo clones (research only)
submissions/v16_unified.tar.gz <- CURRENT submission candidate (V2A fires on shipped path;
                                  root==src unified 2026-08-25, see docs/reports/active/)
submissions/v15_fixed.tar.gz   <- rollback anchor (pre-unification; V2A DEAD on Kaggle path)
GOLDEN_BASELINE-V15        <- git tag marking production release

REMOVED 2026-08-25 (structure cleanup):
- research/ (211 scripts+evidence -> external zip ../kaggriculture_archive/, recoverable from git history)
- replays/ (9 episode JSONs -> external ../kaggriculture_archive/replays/)
- sandbox/{baseline,M30,g0_parity.py,phase0_ab_runner.py,run_ab.py,results} (MD5-verified duplicates)
- sandbox/wheat_trading/ (LAST divergent fork -> ../kaggriculture_archive/sandbox_wheat_trading_2026-08-25/,
  11 files MD5-verified pre-removal; WHEAT TRADING FIX never A/B-proven - decision RESOLVED: archive, not merge)
- src/actions.py + src/task.py (zero importers repo-wide; had still been shipping inside tarballs)
- src/economy.py EconomyEngine legacy class + module globals economy/market (zero importers/readers)
- docs/active/ (folded into docs/reports/history/), docs/archive/, caches, stale submission.zip
```

### AUDIT 2026-08-25 (truth pass - keep this current with every deletion!)
- **Test suite honesty restored:** check() now asserts immediately (the old FAILURES-list
  pattern let pytest print green over LIVE failures - proven on record). Direct-run and
  pytest now agree; suite: 24 passed.
- **STRAWBERRY_START_DAY 8->3** on the strategy gate (production-dead path; aligned to the
  real buyer + its parity pin).
- **Citation tags** `main.py:<n>` retagged `monolith_ref.py:<n>` (24x - numbers index the
  frozen oracle file, not today's thin main.py).
- **Tools revived:** p12 wins counter, price_curve money column, leader_clone_sim output path.
- **v16_unified.tar.gz untouched throughout** - SHA256 pinned in submissions/v16_unified_SHA256SUMS.txt.

---

# 9. NON-NEGOTIABLE RULES

1. No seed-specific hacks or day-specific hacks.
2. No future leakage or opponent leakage.
3. Every optimization must pass: Development → Independent Validation → Holdout.
4. Any regression → immediate rollback.
5. **Plausible ≠ Proven** — validate every idea with controlled experiments.
6. Don't re-test rejected hypotheses without new compelling evidence.
7. Don't modify production code without sandbox validation first.
8. Research-only means research-only (no production activation).

---

# 10. WHAT WAS VALIDATED vs WHAT WASN'T

### Validated ✅
- EconomicState abstraction as defensible architecture
- M2.1 useful as advisory/research signal (16/23 accuracy)
- Conservative fallback protects production behavior
- No systematic regression on unseen holdout
- B1 SELL mechanics fully documented (deterministic, cap 10, order matters)

### Not Validated ❌
- M2.1 as production valuation oracle
- Exact SELL policy under competitive pressure
- Individual causal contribution of economic dimensions
- Superiority over baseline in real competition
- ML-based approaches (never attempted)

---

# 11. NEXT STEPS FOR IMPROVEMENT

### Most promising direction: Worker Execution Efficiency
- Reduce worker movement waste (58% of actions are walking)
- Zone-based task assignment to minimize cross-field travel
- Ensure daily watering coverage matches plant count

### Less promising but possible:
- Opponent-aware product diversification
- Dynamic crop mix based on observable opponent behavior
- ML policy trained on accumulated Kaggle replays

### NOT recommended:
- More parameter tuning (exhausted)
- New valuation formulas (M2.1 approach exhausted)
- More confidence gate variants (T500 confirmed optimal)
- More SELL timing experiments (rejected twice)

---

# 12. LADDER INTELLIGENCE PIPELINE (2026-08-25 — first real-ladder data)

Kaggle CLI access confirmed (`dev3mohamed` / team **M0h4m3d-Byte**). Tools built:

- `tools/ladder_replay_harvest.py <id>...` — download→extract→delete replay per episode;
  appends to `tools/out/replays_v16/harvest.csv`; idempotent. Run as background job
  (Start-Process) — foreground long loops get killed by the next terminal command.
- `tools/ladder_batch_report.py` — aggregates harvest.csv into `_batch_report.txt`.
- Episode logs API returns 403 (forbidden) — replays fully compensate.
- v16 submission 55772776: publicScore snapshot 697.4 (best ever); live rating converges (~14 eps/hour).

### First batch findings (18 completed episodes, day-of-upload):
- **Record 10W/8L (56%)** | avg margin +$3,954 | win margins avg +$23.5k (bimodal field)
- **CRUSHER SIGNATURE (all 5 losses >10%): opponent moves LESS, places MORE market orders**
  (Baligh 1744 orders vs our 590; field average 828 vs our 637 → elite trades ~30-180% more)
- Narrow losses (≤$3.4k) have mixed signatures — noise zone.
- **Ladder ceiling proof: Team Rot-Weiß scored $120,246 in a real game** — above our all-time
  local best ($108,147). Elite operates beyond anything we have reached locally.
- Standing: #3738/6327 (40.9 pct), live 635.6 vs median 764.9, top 3082.1.
- Strategic implication: §11's "market/SELL under competitive pressure" (listed Not-Validated ❌)
  now has first-field EVIDENCE as the differentiator vs elites; worker-movement reduction matters
  vs median field (blowout wins correlate with move advantage, corr=+0.54).

---

*AI_CONTEXT.md — Updated after Phase 9 closure, GOLDEN_BASELINE integration, full Kaggle analysis, the 2026-08-25 structure/truth audit, and the 2026-08-25 ladder-intelligence bootstrap. Rule added by that audit: any deletion MUST update this file in the same batch.*
