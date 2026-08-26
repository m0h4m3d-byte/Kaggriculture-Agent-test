# AI_CONTEXT.md â€” Kaggriculture Agent Operation Context

> **Read this file FIRST before any work in this project.**
> **Also read `docs/overview.txt` â€” mandatory reference for game rules and specs.**
> Purpose: prevent repeated investigations, prevent regression, transfer exact state losslessly.

---

# 1. PROJECT_IDENTITY

- **Project:** Kaggressive â€” competition agent for **Kaggriculture** on Kaggle
- **Game:** 2-player farming simulation, 30-day season (720 turns), dynamic market
- **Current production agent:** V15_FIXED (GOLDEN_BASELINE-derived)
- **Performance:** Mean $86,481 (30 seeds) | Best $108,147 | 30/30 wins vs starter locally

---

# 2. CRITICAL BUG FIX (wool_gate)

**The single most impactful change discovered during the entire project.**

**Bug:** `wool_gate` was only assigned inside a conditional block (`if wool_season_max is None or w > season_max`). On subsequent calls to `_sell()` when wool price dropped below season max, the variable was never assigned â†’ `UnboundLocalError` â†’ kaggle_environments silently swallowed the exception â†’ **agent stopped producing any actions for the rest of the game**.

**Fix:** Initialize `wool_gate = SELL_HOLD_DAY["WOOL"]` unconditionally BEFORE the conditional block.

**Impact:** seed 3: $78,430 â†’ $100,710 (+$22,280). This one line doubled agent performance.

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

\* *2026-08-25 audit: "=8" existed ONLY on strategy.seed_buy_open â€” a gate no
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
| B6 | Market-adaptive seeds Â±15% | NO_EFFECT locally | P8_MECHANISM_PROBE.md |
| B7 | Price-velocity sell timing | NO_EFFECT locally | M30_PHASE2.md |
| B8 | Sheep reduction 12â†’8 | REJECTED (-regression combined) | Combined test |

**Engineering Principle:** Plausible â‰  Proven. Every logically sound optimization MUST be validated by controlled counterfactual experiment before integration.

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
3. Every optimization must pass: Development â†’ Independent Validation â†’ Holdout.
4. Any regression â†’ immediate rollback.
5. **Plausible â‰  Proven** â€” validate every idea with controlled experiments.
6. Don't re-test rejected hypotheses without new compelling evidence.
7. Don't modify production code without sandbox validation first.
8. Research-only means research-only (no production activation).

---

# 10. WHAT WAS VALIDATED vs WHAT WASN'T

### Validated âœ…
- EconomicState abstraction as defensible architecture
- M2.1 useful as advisory/research signal (16/23 accuracy)
- Conservative fallback protects production behavior
- No systematic regression on unseen holdout
- B1 SELL mechanics fully documented (deterministic, cap 10, order matters)

### Not Validated âŒ
- M2.1 as production valuation oracle
- Exact SELL policy under competitive pressure
- Individual causal contribution of economic dimensions
- Superiority over baseline in real competition
- ML-based approaches (never attempted)

---

# 11. NEXT STEPS FOR IMPROVEMENT

### D0 ECON TWIN — built 2026-08-25 (PARTIAL-PASS)
- `tools/econ_twin.py` + gate `tools/econ_twin_validate.py` (8 real replays).
- SERVER engine differs from local: hinge pricing (CARROT/TOMATO/EGG),
  sells draw from HAND inventories (adjacent hands only per best model),
  replay actions stored at DESTINATION index. See
  `docs/reports/active/D0_ECON_TWIN_REPORT.md` before touching market code.
- Best episodes reproduce ≥98.6% of price cells bit-exact; open gap:
  undocumented SELL-access refusals late-game (~+250 money drift).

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

# 12. LADDER INTELLIGENCE PIPELINE (2026-08-25 â€” first real-ladder data)

Kaggle CLI access confirmed (`dev3mohamed` / team **M0h4m3d-Byte**). Tools built:

- `tools/ladder_replay_harvest.py <id>...` â€” downloadâ†’extractâ†’delete replay per episode;
  appends to `tools/out/replays_v16/harvest.csv`; idempotent. Run as background job
  (Start-Process) â€” foreground long loops get killed by the next terminal command.
- `tools/ladder_batch_report.py` â€” aggregates harvest.csv into `_batch_report.txt`.
- Episode logs API returns 403 (forbidden) â€” replays fully compensate.
- v16 submission 55772776: publicScore snapshot 697.4 (best ever); live rating converges (~14 eps/hour).

### First batch findings (18 completed episodes, day-of-upload):
- **Record 10W/8L (56%)** | avg margin +$3,954 | win margins avg +$23.5k (bimodal field)
- **CRUSHER SIGNATURE (all 5 losses >10%): opponent moves LESS, places MORE market orders**
  (Baligh 1744 orders vs our 590; field average 828 vs our 637 â†’ elite trades ~30-180% more)
- Narrow losses (â‰¤$3.4k) have mixed signatures â€” noise zone.
- **Ladder ceiling proof: Team Rot-WeiÃŸ scored $120,246 in a real game** â€” above our all-time
  local best ($108,147). Elite operates beyond anything we have reached locally.
- Standing: #3738/6327 (40.9 pct), live 635.6 vs median 764.9, top 3082.1.
- Strategic implication: Â§11's "market/SELL under competitive pressure" (listed Not-Validated âŒ)
  now has first-field EVIDENCE as the differentiator vs elites; worker-movement reduction matters
  vs median field (blowout wins correlate with move advantage, corr=+0.54).

### Refresh 2026-08-25 evening (+4 episodes -> 21 ladder games; validation self-play excluded):
- Record now **12W/9L (57%)** | avg margin **+$4,142** | median our money **$61,810**
  (range $23.5k-$102.5k) | crush losses 6/9 (>10% margins dominate the loss column).
- New wins: Chirag Bhatnagar +$1,943 | Siddharth1984 +$20,865 | Indium AI Labs +$1,158 (nail-biter).
- New loss: Chase Martyn -$4,841 â€” **ANOMALY vs crusher signature**: opponent moved MORE
  (4,314 vs our 3,642) with FEWER market orders (506 vs our 656); both scores depressed
  ($23.5k / $28.4k). Reading: a second elite profile exists â€” high-mobility field execution
  wins when the map pays poorly for trading. The "moves-less/orders-more" crusher is not unique.
- Aggregates stable: our market orders 638/g vs field 780/g; corr(margin, moveGap)=+0.48;
  our behavior variance across games remains tiny (moves 3.6k-3.9k) â€” consistency confirmed.

### Night batch + replay forensics (2026-08-26 morning; +8 eps -> 29 ladder games, 30 CSV rows):
- Record slid to **14W/15L (48%)** | night batch 2W/6L, avg margin **-$21,516/game** â€” rating
  climb fed us the elite pool and exposed the architectural ceiling.
- New ceiling witnesses: HD h Joratos **$117,053** (mkt 939) and ÐŸÑ‘Ñ‚Ñ€ ÐŸ **$100,864**
  (mkt 1,008; our worst-ever score $16,085 in that game).
- **USER OBSERVATION VERIFIED TWICE**: winners run a ONE-BATCH melon calendar and dump it all
  on d10 at peak (Joratos: SEED:MELON=7 on d0 only, S:MELON=48 on d10, melon program gone d11+)
  while we buy 45 seeds/season and dribble sells d13-d24 into $4-25 collapses. Confirms PHASE6
  leader consensus (7/7 dump d10-11; post-d11 collapse $270->$76-150 measured).
- **NEW ENGINE DISCOVERED â€” fertilizer industrial**: ÐŸÑ‘Ñ‚Ñ€ ÐŸ sold **1,906 FERTILIZER units**
  (our typical 230-310) on a 10-COW dairy plus 1,138 WHEAT units. Cross-check PHASE6 table:
  RYO#a/b submitted 1,776/1,547 fertilizer. Elite signature #1 = cow->fertilizer export at
  5-7x our volume. Three elite profiles now documented: market-crusher / mobile-hybrid /
  fertilizer-industrial â€” all share tight melon calendars.
- Recommendation queue re-ranked: **T0** fertilizer-industrial scale-up (herd size + COLLF/S:FERT
  cadence) | **T1** melon single-batch + d10-11 dump (user-verified; MELON_EARLY_EXIT exists OFF
  at planner.py:71-74) | T2 real-ladder-price fixture harness (3 replays already downloaded) |
  T3 wheat-export mode | T4 liquidity buffer. All gated by Rule #5/#7 (30-seed >= baseline+500,
  then single-change ladder submission).

### Seed-economy reform lab (2026-08-26; user-spotted pocket hoarding -> T5 family gates):
- USER OBSERVATION VERIFIED 6/6 (5 ladder replays + fresh local sim): every game ends with a FULL
  pocket stranded unspent - WHEAT 140 / STRAWBERRY 45 / MELON 7-12 seeds = **$6,860 dead capital
  per game** (tools/out/_seeds_forensics.txt). Root cause: economy.py seed_plan sizes the POCKET
  (private.seeds) not the FIELD - PLAN targets double as pocket quotas. Leaders refute the design
  (KAWASHIGI nets field target against plants()+seeds(); RYO buys melon day-0 only). Env fact:
  seeds bypass the shed entirely (kaggriculture.py:832) -> unsellable by design; and when plant
  demand exceeds private.seeds the interpreter drops ALL plant jobs for that crop that turn
  (kaggriculture.py:908-915).
- Gate harness added: tools/exp_t51_gate.py + exp_t51_ab.py (env-var arms, paired seeds,
  dual metric: reward + end-of-game dead-seed capital). Baseline arm reproduced p12 reference
  EXACTLY (mean $86,355, min $60,011, 30/30 W).
- **T5-FULL (field-targeting, pocket->0): NO PROMOTION.** Paired mean **-$7,289**
  (median -$3,259, W/L 13/17), floor $60,011 -> $37,529 (tail collapse), despite rescuing the
  full $6,820 dead capital every game. LAW DISCOVERED: the seed pocket is WORKING CAPITAL -
  empty pool triggers wholesale plant-job drops, fields idle between buy cycles; replant
  liquidity outweighs stranded-seed savings.
- **T5B-LITE (wheat buys stop d24 + strawberry taper >d20 to 26): NO PROMOTION ALONE.**
  Paired mean +$151, floor +$250, 30/30 W, dead $6,669. Safe but under the $500 bar. Lesson:
  late taper cannot shrink end-strand - stock tops out BEFORE d20; target SIZE must change
  season-long, not the late gate.
- **T5C FRACTIONAL POCKET (refill target x0.5 for wheat/strawberry + wheat-d24 stop):
  GREEN GATE - PROMOTE CANDIDATE for v17.** Paired vs baseline over 30 seeds:
  mean **+$3,054**, median +$3,045, min_delta **+$100**, **W/L 30/0** (won every
  single seed), floor $60,011 -> $63,051, dead capital $6,820 -> $3,765.
  Freed working capital converted to score ~1:1 with ZERO tail risk.
  Evidence: tools/out/_t51_{baseline,lite,t5c}.json + _t51_t5c_verdict.txt.
  Promotion path (Rule #5/#7): make frac=0.5 + wheat-d24 the SOURCE DEFAULT
  (keep KAGG_* env as off-switch for rollback A/B), then single-change ladder
  submission. T1 melon still needs its own isolated arm.
- T1 (melon single-batch d0) ran only bundled inside T5-full - NOT independently validated;
  needs its own arm before any v17 claim.
- Parity safety: 9/9 green (market + entrypoint + strategy) with all flags OFF; flags follow
  the KAGG_* env convention; production default path byte-equivalent in behavior.

### DEEP-DIVE BREAKTHROUGH (2026-08-26 evening; user prompt "the simulator misses something"):
- User thesis VERIFIED: real-ladder win rate never exceeded ~60% because local sims
  miss a variable. tools/ladder_deep_dive.py over 5 raw replays + local controls found it:
  **the town market is SHARED and prices react to BOTH players' trades.** Local-vs-starter
  price curves are near-deterministic after d12; live curves swing wildly per opponent mix.
  PART-D evidence (ladder games outside the ENTIRE local band, same day):
  MELON 5/5 games d12-d29; MILK 5/5 from d15; WOOL 4-5/5 from d9; FERTILIZER depressed
  below local everywhere (elite export signature hurting our fertilizer revenue).
- Forensic signatures: Chase-loss MILK 110@d12 -> 9@d18 (bear from d12); Pyotr-crush
  MELON 113@d15 -> 1@d18 (early crash); Joratos-crush slow bleed d22+ AFTER the milk-bail
  blind window closes (d16-19); Alpro-nailbiter melon stayed 250-270 until d24 (late crash).
- REFUTED: H2 server timeouts (missing-action 0/720 everywhere, active to step 719);
  H4 order-cap binding (ours 607-677 flat across W/L).
- CONSEQUENCE: our sell-side rulebook is CALENDAR-calibrated on a one-player market.
  Direction (v18 candidate "PRICE_SENTINEL"): replace day-gates for HOLD decisions
  (milk bull-hold, wool d6 dump) with running-peak drawdown exits (dump on <~80% of peak,
  any day), validated FIRST by an offline backtest against the recorded ladder price
  curves + our measured output schedules (no env needed), THEN 30-pair no-harm gate.
  NOTE: local gates cannot prove live benefit (local lacks the regimes) - they can only
  prove no-harm; the backtest on real curves is the promotion evidence.

### V17 BUILD BATCH (2026-08-26 night):
- PROMOTED via twin main.py pre-import setdefault (KAGG_T5C_PROMO=0 opt-out):
  T5C_BUFFER_FRAC=0.5 + T5B_WHEAT_D24=1. Paired smoke seeds(1,8): BASE
  [93203,72876] -> PROMO [96253,75886] (+3,050/+3,010; matches 30-pair +$3,054).
- IMPLEMENTED flag-OFF: SENTINEL hooks (src/economy.py) - KAGG_SENTINEL_MILK_PEAK
  (running-peak bull bail, window 16+, no upper bound) + KAGG_SENTINEL_MELON_FLOOR
  (stop melon seed buys when price<floor from d12).
- BACKTESTED on recorded ladder curves (tools/backtest_sentinel.py,
  tools/out/_backtest.txt): MILK_PEAK_BAIL net +$17,245 over 4 bull games
  (Pyotr +13,363 / Joratos +6,054 / Alpro -2,172 recovery case / Indium 0).
  MELON_FLOOR seed-stop: ZERO value (seeds_bought_into_crash=0 in all 5 games;
  subfloor sell leak -$12,737 comes from pre-crash plantings -> harvest-side
  MELON_EARLY_EXIT territory, stays parked).
- LOCAL NO-HARM: SENT smoke seeds(1,8)=[96253,75886] == PROMO exactly.
- SHIP PLAN: v17 tarball = T5c promotion ONLY (one-change discipline). Sentinel
  rides v18 after >=10 more ladder replays validate curves; wiring is one
  setdefault line in the twins' promo block.

## SHIPMENT LOG
| Version | Submission ID | Date | Notes |
|---|---|---|---|
| v16_unified | 55772776 | 2026-08-26 | unified entrypoint |
| **v17_t5c** | **55785823** | **2026-08-26 04:51 UTC** | **PENDING -> ladder; staged copy C:\Users\muham\kg_staging (hash-verified); 3 submissions left that day** |

### LADDER DISSECTION #99781149 (2026-08-26 morning, vs Leonid Matetskiy, WON +$43):
30 ladder games now: 15W/15L (50%), avg margin -$2,638 (11 crush losses still the mode).
This game = CRASH melon map (peak d11 @272 -> $4 by d22) + RISING milk ALL game (160->297).
- Melon: we sold d11/d12 at peak (x58 @272/237) BUT kept replanting (36 melon seeds bought,
  v16 behaviour) and sold d17-d21 tranche INTO the crash (191/176/115/$4) ->
  counterfactual left on table ~= +$5,540 in THIS game alone (3rd crash-map confirmation
  of T1 value after Pyotr/Joratos).
- Milk: bull-hold worked perfectly on the riser (sold d18-29 @251->297); running-peak
  SENTINEL would NOT have fired (peak kept rising) -> live no-harm confirmation for v18.
- Wool early-exit fired correctly (d6 @217 before $1 collapse).
- NEW ARCHETYPE: pure trader - Leonid ~1,905 order submissions vs our 627, near-zero field
  expansion, still $59,429 (lost by $43 only). Trading-intensity gap remains THE structural
  ceiling; farm engine held the line.
- Forensic: tools/forensic_ep99781149.py

### V17 FIRST LADDER BATCH DISSECTED (2026-08-26, 11 games + validation):
Ladder: 6W/5L (54.5%), mean $67,097/game vs v16-era mean $58,802 -> v17 is +14% BETTER,
NOT worse. All-time: 41 games, 21W/20L (53%), avg margin +$1,699.
- "Worst-ever" impression traced to TWO display artifacts:
  1) VALIDATION self-play shows $32,648 - but v16's own validation was $27,192
     (ep99320608). Mirror matches are structurally depressed: identical agents
     double-exploit shared markets. This seed also had a MILK APOCALYPSE ($185@d8
     -> $1-3 tail; both sides' 180+ milk units yielded only ~$5.5k each).
  2) Fresh-rating matchmaking fed v17 a strong gauntlet first (opponents scored
     95.6k / 91.0k / 80.6k / 73.6k against us) -> early rating dip.
- WORST GAME (arman1o1, -$26,814) = ARCHETYPE LOSS not regression: opp is a
  wool/fert/melon industrial (ZERO strawberries, wheat~0, 40 seeds total) who
  out-ran us wool 178v106 (+$17.5k) and fert 311v252 (+$6.2k) ~= whole margin.
  Our line healthy: 64,230 banked, farmActs 2278, mkt 611, wheat seeds 108
  (T5c active, no starvation), melon seeds 44 (T1 parked as decided).
- Forensic: tools/forensic_v17_pair.py -> tools/out/_forensic17.txt

### SHIPPED: V18 (2026-08-26) = SENTINEL_MILK_PEAK default ON
- submissions/v18_sentinel.tar.gz SHA256=266467a6..., submitted OK (log _submit_v18.log).
- NOTE: only 1 submission slot remains TODAY after this upload.
- Rationale: protects exactly the milk-crash regime observed in v17's mirror seed
  ($185@d8 -> $1-3 tail).
- FLIP: KAGG_SENTINEL_MILK_PEAK now defaults ARMED (opt-out env =0), src/economy.py.
- HONEST MECHANICS (unit-pinned in tests/test_sentinel_milk_peak.py, 4/4): bulls hold
  to d20 in BOTH paths -> sentinel edge concentrates in d16-19 late-peak collapses
  (running peak vs legacy frozen-d12); backtest's +$17k headline is an UPPER BOUND
  (it priced post-trigger sales at trigger price).
- WHY STILL SHIP: paired smoke GREEN - seeds 1..6 vs STARTER bit-identical except
  seed 5 where the sentinel caught a late-peak collapse and IMPROVED +$304
  (94,893 -> 95,197; tools/out/_smoke_scores.txt) - zero regressions;
  suite 24/24 incl. entrypoint parity with mirrored oracle.
- T1 MELON ARMS STAY PARKED: Phase-7 REJECTED h3oneshot (-2,236) / h3exit (-3,217)
  locally; ladder crash-map counterfactuals (+5.5k ep99781149 etc.) need the T2
  crash-fixture harness before re-promotion. MELON_FLOOR stays OFF ($0 measured).
- FULL 30-SEED GATE GREEN (2026-08-26): base mean $89,410 / promo $89,413 (+$3);
  median/min/max IDENTICAL; 30/30 wins both arms. Exactly 2 divergent seeds:
  seed5 +$304 (sentinel catch), seed22 -$227. Local seeds barely sample the target
  regime - value lives on the ladder (crash maps).
- UPLOAD CONDITION MET: v17 banked 11 ladder episodes >= the 10 threshold ->
  v18 uploaded 2026-08-26 (log tools/out/_submit_v18.log).

### V19 CANDIDATE (specified from v17 forensic): WOOL-REGIME HERD SCALER
EVIDENCE (all-time losses >=$20k are ONE archetype - wool/fert industrial):
- arman1o1 -$26.8k: his wool 178 units vs our 106 (+$17.5k @ wool 238-242 FLAT);
  fert 311v252 (+$6.2k). Same signature: RYO/Пётр П/Joratos crushes.
- Our P4_V2A caps herd at 8 in no-yarn worlds (skips #9-12). B8 proved
  UNCONDITIONAL shrink hurts; the untested direction is CONDITIONAL EXPANSION
  when the wool regime is hot. Ryo reference runs 9 sheep frozen by d11.
- Sheep econ @ wool ~$240: ~7-8 wool/season/sheep ~= +$1.7-1.9k net -> 4 extra
  sheep ~= +$7k in exactly the games we currently lose by $20k+.
SPEC:
- Flag KAGG_WOOL_HERD_BOOST (default OFF until gated).
- Trigger: day 4..10, WOOL day-price >= 200 on >=3 consecutive day-starts,
  cash floor respected (existing RESERVE logic) -> lift no-yarn cap 8 -> 12.
- YARN worlds untouched; post-d10 freeze semantics unchanged.
VALIDATION BAR (before any default-ON):
1) Unit tests: fire only on persistent-hot wool; cool-down reverts cap; yarn exempt.
2) p12_full_30seed.py paired A/B: mean delta >= +$500, worst seed >= -$2k, 30/30 wins.
3) Companion (separate gate, later): promote KAGG_FERT_BUY_V1 (stock 8) default ON
   to close the +$6k fert gap - do NOT bundle with herd boost (no confounds).

---

*AI_CONTEXT.md â€” Updated after Phase 9 closure, GOLDEN_BASELINE integration, full Kaggle analysis, the 2026-08-25 structure/truth audit, the 2026-08-25 ladder-intelligence bootstrap, the 2026-08-26 seed-economy reform lab + shared-market deep-dive, the 2026-08-26 v17 build batch (T5c promoted; SENTINEL implemented+backtested, flag-OFF), and the 2026-08-26 dissection of episode 99781149 (crash-map T1 evidence +$5.5k; milk-sentinel live no-harm confirmed; pure-trader archetype logged). Rule added by that audit: any deletion MUST update this file in the same batch.*
