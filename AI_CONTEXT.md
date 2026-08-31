# AI_CONTEXT.md â€” Kaggriculture Agent Operation Context

> **Read this file FIRST before any work in this project.**
> **Also read `docs/overview/overview.txt` — mandatory reference for game rules and specs.**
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
  overview/                 <- game docs folder (restructured 2026-08-30)
    overview.txt            <- game specification (MANDATORY READ)
    README.md               <- full game rules: crops/animals/actions/price fn/turn order
    AGENTS.md               <- agent I/O contract + local testing + Kaggle CLI workflow
    Competition Rules.txt   <- official competition rules (copy; original in reference/)
  reference/                <- competition rules (original)
  reports/active/           <- current reference reports
  reports/history/         <- closed-phase reports incl. GOLDEN_BASELINE batches (P0-P7)
tests/
  test_*_parity.py         <- baseline parity suites
  monolith_ref.py          <- frozen oracle reference
  opponents.py             <- scripted test opponents
leader_behavioral_clones/  <- DELETED 2026-08-29 (owner decision; replaced by
                              scripted tests/opponents.py + replay forensics)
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
9. **NO PUSH / NO UPLOAD without explicit owner authorization.** `git push`,
   Kaggle submission upload, or any external publishing requires a per-action
   explicit approval from the owner (M0h4m3d-Byte). Local commits and local
   runs are allowed by default; nothing leaves the machine without consent.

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

## V19 STEP 1 (2026-08-26): `KAGG_WOOL_HERD_BOOST` IMPLEMENTED flag-OFF

- Files: `src/economy.py` (flags block after P4-V3, MarketEngine.reset latch
  state, `_wool_boost_tick()`, target-lift hook after the P4 cap block,
  RESERVE-fenced buy floor for expansion units only) +
  `tests/test_wool_herd_boost.py` (8 focused unit tests).
- Semantics: d4..d10 window; WOOL >= trigger ($200 tunable) on 3 consecutive
  day-starts -> latch lifts the no-yarn sheep target 8 -> 12 (tunables
  `KAGG_WOOL_BOOST_{PRICE,STREAK,TARGET}`). Non-hot day inside the window
  resets the streak; the latch persists after d10; live YARN_STORE sighting
  blocks it AND a belt-and-suspenders lift check keeps yarn worlds untouched.
  Expansion units beyond the shipped 8-cap are bought with the EXISTING
  RESERVE logic (`buy(floor=RESERVE)`); base demand stays floor=0 bit-exact;
  cadence (1/day post-d0) unchanged. Default OFF = byte-identical shipped path.
- Unit status: 8/8 passed (latch timing, cool-down revert, hard window close,
  yarn interference-free pin ON-vs-OFF equality, cash-floor direction pair).
- GATE to default-ON (unchanged bar): p12_full_30seed.py PAIRED A/B -
  mean delta >= +$500 AND worst seed >= -$2k. NOT RUN yet this round; a
  synthetic-mock shortcut is CLOSED forever (STEP 0 verdict).
- Rule 9 reminder: nothing pushed/uploaded; src/ remains gate-sealed until
  the paired A/B verdict lands in this log.

### V19 STEP 1.5 (2026-08-26): REALITY GATE — opponents from REAL replays, server-hinge engine
- WHY: user challenge accepted - the starter-only 30-seed gate measures regression,
  NOT competition. Reality gap measured: locally 30/30 W ($89k mean) vs the REAL
  v18 ladder harvest ~52% W (+$7.7k margin) vs real rivals; hinge exposure provably
  invisible vs starter (bit-equal server-curve re-run). Local best engine parity
  stays 91.13% (P0 doc).
- NEW INSTRUMENT: `tools/reality_gate.py` - paired A/B (BASE=flag0 vs BOOST=flag1)
  per seed per opponent, one ISOLATED SUBPROCESS per match (leader_clone_sim
  pattern), SERVER-HINGE patch ON by default (`--stock-engine` opts out), CSV out.
- OPPONENTS: behavioural clones with REAL-replay provenance ONLY -
  `KAWASHIGI.agent` + `Ryo_Hasegawa.agent_function`. The synthetic
  WOOL_INDUSTRIAL mock is EXCLUDED by design (STEP-0 unstable-instrument verdict).
- ROLE: complementary reality-tier gate for V19-class flags; the canonical p12
  30-seed paired A/B bar remains REQUIRED (unchanged).
- Pilot VALIDATED end-to-end (HALF-SEASON runs, seeds single, engine=SERVER-HINGE;
  log tools/out/_rg_pilot_half.txt; full-720 run achievable with default args):
  * KAWASHIGI s6: BASE $6,953 == BOOST $6,953 (delta +0, bit-identical as
    unit-pinned - non-hot wool world, flag correctly inert).
  * Ryo_Hasegawa s6: BASE $5,012 -> BOOST $4,512 = **-$500 PAIRED DELTA**
    -> FIRST REAL-OPPONENT NEGATIVE SIGNAL for the herd scaler: buying beyond
    cap-8 can starve cash horizon on real-rival worlds where the starter-only
    gate showed nothing. Exact reasons need the full-720 paired sweep before
    ANY promotion talk; treat p30 bar (+$500/worst -$2k) PLUS reality-gate
    review as joint conditions.
- CAVEAT: half-season margins vs clones are NOT representative (clone cash $7/$630);
  this pilot validated the INSTRUMENT, not agent ranking.

### V19 STEP 3 (2026-08-26): DECISION ENGINE — self-governing sign-off layer SHIPPED DEFAULT-OFF
- WHY (philosophy session outcome): the simulator grades ONLY the end-of-season bank number (docs/overview/overview.txt:48)
  and Kaggle has NO human in the loop during an episode; continuous/dynamic governance must therefore live INSIDE
  the agent as a closed loop PLAN->ACT->OBSERVE(realized money)->RECONCILE->REWEIGHT. User mandate honored:
  the engine SIGNS the episode output - when enabled, nothing can bypass it (wired at the LAST line of __call__).
- WHAT (src/decision_engine.py):
    * Historian  : append-only jsonl intent/outcome journal under KAGG_LOG_DIR; exception-guarded
                   silent no-op without it (Kaggle-safe; zero leaderboard risk).
    * DecisionEngine: authority ladder PROBATION->VETO earned AUTONOMOUSLY from the farm's OWN observed
      median daily income (>=6 reconciled days AND median>=KAGG_MIN_MEDIAN=150 AND last day non-negative);
      instant circuit-breaker demotion on any single-day loss <=-$5000; auto re-earn on measured recovery.
      ONE veto power v1: carry-horizon guard drops BUY_ANIMAL orders whose cost exceeds
      brake_share * projected_free_income for the remaining season (the MEASURED s14/s8 BOOST failure class).
      BUY_LAND / every SELL / seeds are NEVER touched; d>=LIQUIDATE_DAY window stands down.
- MODES (KAGG_ENGINE_MODE, read at import, T5c style): off(default) -> engine object never constructed,
  legacy path allocation-free BYTE-EXACT | passive -> journals field data, proposal returned untouched
  | auto -> ladder live | sovereign -> reserved alias pending its own gate.
- WIRED: src/main.py == root main.py (md5 pinned by test_entrypoint_parity) via import + reset() lazy None +
  decide() sign-off replacing the legacy return line. tools/build_submission.py MEMBERS += src/decision_engine.py.
- VALIDATION: pytest GREEN 43 total = DE unit suite 7 (default-off/passive-passthrough/earned-veto/
  brake-selectivity/circuit-breaker+auto-re-earn/historian/promotion-threshold) + entrypoint byte & REAL-episode
  trajectory parity 3 + market/strategy/planner-behavior/navigation/sentinel/wool parity 33;
  submissions/v19_step3.tar.gz built (SHA256 b32176853df6..., members now 9).
- PROMOTION GATE (NOT yet run): p30 paired A/B auto-vs-off seeds 1..30 vs STARTER requiring mean>=+$500 &
  worst seed >=-$2k, THEN reality layer (KAWASHIGI/Ryo_Hasegawa replayed opponents). Default flips only on RED->GREEN.

### V19 STEP 4 (2026-08-26): PLANT_SLOT_V1 HARD GATE EXECUTED — VERDICT RED (flag stays OFF)
- User's labor-distance law implemented: `src/planner.py` pre-pass reserves manhattan ring <=2 from nearest
  shed tile for STRAWBERRY ONLY (high-touch ongoing crop); melon/wheat emission untouched behind an explicit
  exclusion set (zero double-PLANT possible). Flag `KAGG_PLANT_SLOT_V1` default OFF = bit-exact.
- IMPLANT INCIDENT (disclosed): parallel edits duplicated import block / LAST_PLAYABLE_DAY /
  expected_ready_day def with empty body -> IndentationError; CAUGHT by suite chain + git-diff forensics,
  repaired precisely. Final state: 16 unit/safety + 7 parity suites GREEN.
- HARD REALITY GATE (tools/reality_gate_hard.py, owner directive "worst conditions, strongest rivals"):
  real clones KAWASHIGI + Ryo_Hasegawa x hostile cluster {8,12,13,14,20,23} x SERVER-HINGE curves,
  paired SLOTOFF/SLOTON, WOOL_HERD_BOOST pinned 0:
  * KAWASHIGI  : pair-mean -$3,623 | median -$2,238 | worst -$9,601 (s14) | best +$2,116;
                 OFF-arm absolute mean $91,794 (clone self-banks to ~$7 => near-solo worlds).
  * Ryo        : pair-mean +$1,079 | median +$2,809 | worst -$17,570 (s14!) | best +$16,710;
                 OFF-arm absolute mean $67,318; 12/12 WINS BOTH ARMS vs a real rival (floor ~$51k).
  * Combined 12-pair mean -$1,272 -> advisory bar (+$500 / worst >=-$2k) FAILED.
- PATTERN CONFIRMED THIRD TIME: s14 is a cross-gate repeat offender (BOOST -$11.5k / DE era / here -$9.6k & -$17.6k):
  near-shed reallocation misfires exactly where the hostile economics already bite.
- DECISION: law stays DEFAULT-OFF; NO promotion, NO upload (rule 9). Evidence: tools/out/_rg_hard_full.txt,
  tools/out/reality_slot_hard.csv, launcher tools/_launch_rg_hard.ps1 (superseded by --flag generalization;
  launcher removed).

### V18_PLUS (2026-08-26): OWNER 3-PATCH REQUEST — behind KAGG_V18_PLUS (default OFF), registered for testing
- req1 (strategy.py): day-gated sells REPLACED when flag ON by adaptive peak-triggers: per-product rolling
  7-day price history (V18_PLUS_PEAK_WINDOW), sell when price >= 80% of running historical peak
  (V18_PLUS_PEAK_SELL_FRACTION=0.80) regardless of the day number.
- req2 (planner.py): final-5-days focus (day>24, flag ON): job pool filtered to
  HARVEST/FEED/CARE/DEPOSIT/PLACE only — no expansion hauls while the season closes.
- req3 (economy.py): NO new land buys after day 15 (flag ON): liquidity preserved for labor + fast production
  against the auto-debt spiral documented in ladder losses.
- INCIDENT (disclosed): first planner patch corrupted the file (inline edits) -> restored from HEAD (which also
  dropped the RED-judged PLANT_SLOT pre-pass + its test), then req2 re-applied cleanly; test_plant_slot.py
  removed with the feature (re-implementable on request).
- VALIDATION: pytest full suite **44 passed (9.59s)** incl. entrypoint byte-parity + market/strategy/planner
  parity; tarball submissions/v18_plus_test.tar.gz (35,979 B)
  SHA256=c279f2800e9cb91ab92e529095c08e2c69b514dd3e5bb46faf9bccb59c099fe6 verified: 9 members,
  main.py==src/main.py, V18_PLUS markers present in all three patched modules.
- GATE EXECUTED (reality_gate_hard.py generalized with --flag; 24/24 matches, 0 errors, server-hinge ON,
  WOOL_HERD_BOOST=0 & ENGINE_MODE=off pinned in both arms):
  * KAWASHIGI    : pair-mean **+$2,670** | median +$3,522 | worst -$9,050 (s8) | best +$21,054 (s23)
  * Ryo_Hasegawa : pair-mean **+$2,092** | median +$1,672 | worst -$10,388 (s20) | best +$15,878 (s8)
  * COMBINED 12-pair pooled mean **+$2,381** -> mean bar (>= +$500) GREEN on BOTH opponents — first flag in
    project history to pass the mean bar on the hard tier (PLANT_SLOT was -$1,272; BOOST -$3,681/0).
  * worst-pair bar (>= -$2k) RED: s20 -$10,388 / s8(KAWA) -$9,050 -> joint advisory bar NOT met; flag stays
    default-OFF; decision escalated to owner (behavior is owner-mandated, gate is advisory evidence).
  * All 24 matches WON vs the real clones in BOTH arms; absolute arm means: KAWA-off $77,670, Ryo-off $60,526.
  * Damage mechanism on s8/s20 NOT identified — journal forensics required before any promotion talk.
  Evidence: tools/out/_rg_hard_plus_full.txt, tools/out/reality_v18_plus_hard.csv,
  durable copy docs/reports/active/V18_PLUS_GATE.md.
- TEST PACKAGE for owner (rule 9: I do NOT upload): submissions/v18_plus_test.tar.gz (35,979 B, 9 members,
  byte-equal to src at commit time) SHA256=c279f2800e9cb91ab92e529095c08e2c69b514dd3e5bb46faf9bccb59c099fe6.
- LOCAL COMMIT dbd142d only; remote NOT pushed; Kaggle NOT touched.

### V18_PLUS FORENSIC SESSION (2026-08-27): two patch bugs found & fixed; gate re-run VALID -> verdict RED (flag stays OFF)
- TRIGGER: owner-facing question "why did s8/s20 lose?" -> tools/forensic_v18_plus_s8s20.py (paired per-day
  telemetry: prices/sells/cash/land/field-ops, s8xKAWA + s20xRyo, both arms).
- BUG #1 (economy.py land gate, CRITICAL): req3 was `if V18_PLUS and (day<=15 and ...)` -> flag OFF
  silently disabled ALL land purchases (OFF arm bought ZERO land on s8/s20!) -> **the v1 hard-gate result
  (+$2,381 pooled) was INVALID**: OFF was not the shipped baseline. Fixed to
  `if (due) and (not V18_PLUS or day<=15)`; archived as *_v1_INVALID.
- BUG #2 (planner.py endgame filter): the 5-type allow-list dropped COLLECT_FERTILIZER (53-55 units
  stranded in d25-29), BUILD_PASTURE (PLACE then starved: 26->14 placements), WATER (18 drops) while
  BUY_ANIMAL continued to d24 -> shed-clog force-dump cascade. Fixed allow-list: +BUILD_PASTURE,
  +COLLECT_FERTILIZER, +WATER (PLANT/FERTILIZE/DIG still excluded = true wind-down).
- AUDIT FINDINGS (no code change): strategy.py peak-sell code is DEAD (live path is economy.py
  peak_track, season-max, opens-only `gate=0`); baseline SELL_HOLD_DAY is all-0 (P8) so the peak gate
  can only break the MILK_BULL d12-20 hold; P7 wool regime is NOT default-on -> wool no-op.
- REGRESSION TESTS: tests/test_v18_plus_gates.py (11 cases): land gate OFF=due-buys fire / ON=d16+
  blocked; endgame OFF=full baseline / ON keeps care-chain+housing+water, drops PLANT/FERTILIZE/DIG,
  ON subset of OFF. NOTE: test_market_parity.py is a manual CLI script (no test_ functions) -> the
  44-test suite never covered BUY_LAND step-parity; that blind spot is why bug #1 survived the suite.
- VALIDATION: full suite **55 passed (8.19s)**. Package rebuilt from fixed src:
  submissions/v18_plus_test.tar.gz SHA256=c90a794a4d2d05ca67912dbc7d408e48444d89b39ec24a1f1dc625dac9d7525f
  (9 members, byte-equal to src; v16_unified artifact restored after build_submission touched it).
- GATE v2 (VALID, 24/24, server-hinge ON, same hostile cluster): KAWASHIGI mean **-$3,261** |
  median -$1,714 | worst -$13,393 (s14); Ryo_Hasegawa mean **+$700** | median -$122 | worst -$1,207 (s13);
  pooled 12-pair mean **-$1,281** -> mean bar FAIL (KAWA) AND worst-pair bar FAIL (KAWA s14/s8) ->
  **VERDICT RED: KAGG_V18_PLUS stays default-OFF.**
- FORENSIC v2 ATTRIBUTION: s20 delta **$0 exactly** (bit-identical both arms - non-bull world, lands all
  <=d12: the fixed patches are provably neutral off bull-worlds). s8 (bull world, d12=$220): OFF holds
  d12-18 then SENTINEL-dumps 60 units at the $248 peak; ON sells through the run at ~$219 -> bull-break
  ~-$1.7-2k + minor endgame leaks (9 d25-27 wheat plants forgone). v1's catastrophic cascade (53 fert,
  12 placements) is GONE (cfert 41 vs 40, place 35 vs 36).
- DECISION: flag remains OFF pending owner call; the honest evidence is now: Ryo ~neutral (+$700),
  KAWA bull-worlds carry all the damage. Options for owner: ship as-is for a live ladder probe (rule 9
  approval needed), or re-spec req1 (e.g. peak-sell that never breaks the bull hold). No upload.
- CLOSED (2026-08-27, owner option 1): **FLAG REJECTED PERMANENTLY.** Code retained behind
  KAGG_V18_PLUS (default OFF -> bit-identical shipped path) per project convention (BOOST/PLANT_SLOT
  precedent); no entrypoint setdefault exists -> it can never activate on Kaggle (leak check: zero
  KAGG_V18_PLUS references in main.py/src/main.py; default empty string at economy.py:184). Test
  package archived DO-NOT-SUBMIT in its SHA256SUMS file. Chapter closed; no further gating scheduled
  unless the owner re-specs req1 (peak-sell that never breaks the bull hold).

### C1 (SELF-WHEAT SUPPLY) — VERDICT RED (2026-08-27): 5th documented rejection (flag stays OFF)
- Owner re-spec of the wheat/fert leak (D1: ~310 sheaf-wheat BUY vs leader ~69 self-grown):
  grow wheat ONLY within Chebyshev-1 of the shed + strict Time Guard that never lets the
  planting clash with pending strawberry care (KAGG_SELF_WHEAT_BERRY_LOAD=1 default "safety zone").
- Implementation: src/planner.py (only file) + 8 unit tests (tests/test_self_wheat_supply.py);
  suite 63 passed. commit e43b1af.
- HARD REALITY GATE (against KAWASHIGI + Ryo_Hasegawa real clones, server-hinge ON,
  hostile cluster {8,12,13,14,20,23}, 24/24 matches, log tools/out/_c1_hard_full.txt):
  * KAWASHIGI pool mean **-$9,538** | median -$9,420 | worst **-$29,169 (s14)** | best +$3,237.
    (NOTE: KAWASHIGI self-bankrupts to ~$7-9 here -> quasi-solo worlds; NOT a real competitor bar.)
  * Ryo_Hasegawa mean **-$837** (unstable: +18,478 / +23,385 wins vs -20,344 / -21,162 losses).
  * Pooled 12-pair mean **-$5,187** -> mean bar FAIL AND worst-pair FAIL -> **VERDICT RED**.
- Root pattern (3rd time across gates, now s14): the adversarial seed cluster repeatedly
  punishes any early-plant/early-buy mechanic. s14 kills every flag so far.
- DECISION (owner, option 2): C1 **REJECTED** and documented as the 5th closed line
  (BOOST -> PLANT_SLOT -> V18_PLUS -> C1). Code retained behind KAGG_SELF_WHEAT_SUPPLY
  (default OFF => shipped v18 path bit-identical). No upload (rule 9).

### C2 (PEAK BATCH SELL) — HARD GATE VERDICT RED (2026-08-29) — REJECTED, flag stays OFF
- MOTIVATION (leader forensics D3): Ryo batch-sells ~66 melons in ONE day at the
  d10-d11 peak (~$13k), while we dribble 25/30/5/25/10 and ride MELON down to $4.
  PHASE5B C2 proved the melon gate is non-binding (price sits >=30 in every measured
  game) -> the leak is SELL TIMING, not the gate.
- Implementation (src/economy.py only, 3 surgical blocks): KAGG_PEAK_BATCH_SELL default
  OFF; track a running melon peak (self.c2_melon_peak, reset-per-episode); HOLD melon
  while climbing; BATCH-DUMP the WHOLE shed tranche in ONE order on a >=15% retreat
  (C2_PK_FRACTION=0.85) OR on/after C2_MELON_FORCE_DAY=12 (never ride a slow riser).
- EXPLICIT GUARDS (learned from predecessors, all pinned):
  * MILK / SENTINEL bull-hold path is NEVER touched -> unit test proves identical
    MILK orders under both arms in a bull world.
  * force_dump (shed pressure overflow) always wins -> the hold cannot clog the shed.
  * default OFF => bit-identical v18 baseline (test_off_sells_melon_on_sight_like_v18).
- TESTS: tests/test_peak_batch_sell.py (6 direct `_sell` tests). FULL SUITE **69 passed
  in 6.74s** (63 prior + 6 new; zero regression).
- NEXT GATE: reality_gate_hard on the hostile cluster {8,12,13,14,20,23} against
  KAWASHIGI + Ryo_Hasegawa real clones, paired KAGG_PEAK_BATCH_SELL ON/OFF, before any
  promotion talk. NO upload until owner approval (rule 9).
- GATE EXECUTED (2026-08-29, `tools/reality_gate_hard.py --flag KAGG_PEAK_BATCH_SELL`,
  24/24 paired matches, ~5.5min; opponents = scripted fallbacks after the clone-package
  deletion - paired same-seed deltas remain internally valid):
  * KAWASHIGI arm : mean **-$820** | median -$2,040 | worst **-$8,910** (s12) | best +$10,070 (s14)
  * Ryo arm       : mean **-$1,716** | median -$925 | worst **-$6,505** (s14) | best +$1,575 (s20)
  * POOLED (12)   : mean **-$1,268** vs bar >= +$500 -> FAIL; worst -$8,910 vs >= -$2k
    -> FAIL on BOTH opponents.
  * VERDICT: **RED / REJECTED** - 6th closed line (BOOST -> PLANT_SLOT -> V18_PLUS ->
    C1 -> C2). The >=15%-retreat trigger by construction sells after the peak gave back
    15%, and the day-12 force-sell can fire into a local dip (s12/s20 wipeouts);
    variance is seed-dominated (+$10,070..-$8,910) with negative central tendency.
    Note: the s14-KAWASHIGI no-harm bar PASSED (+$10,070 - it fixed s14) but created
    new s12/s20 losses -> the flag is a per-seed coin-flip, not an edge.
    `KAGG_PEAK_BATCH_SELL` stays default-OFF (code retained, DO-NOT-SUBMIT).
    Full report: docs/reports/active/C2_PEAK_BATCH_GATE.md. No upload (rule 9).

### V19 STEP 2 (2026-08-26): BOTH GATES EXECUTED — VERDICT RED (flag stays OFF)
- CANONICAL P30 PAIRED A/B: `tools/gate_ab_p30.py` (isolated subprocess per match,
  STOCK local engine curves, STARTER opponent, seeds 1..30 x arms BASE/BOOST;
  log `tools/out/_p30_full.txt`, smoke `_p30_smoke.txt`, CSV `gate_ab_p30.csv`).
  * pairs complete 30/30 | BASE mean $89,413 (30/30 W) | BOOST mean $88,077.
  * paired mean **-$1,336** (bar >= +$500 -> FAIL) | median $0 |
    worst **-$11,506** (bar >= -$2k -> FAIL) | best +$2,747 | moved 14/30 seeds.
  * Damage cluster s8 -10,904 / s12 -6,285 / s13 -2,964 / s14 -11,506 /
    s20 -4,798 / s23 -5,312: expansion buys land in worlds where the extra
    wool never repays within season. Seed-1 smoke (+$2,747 GREEN) was noise.
- REALITY TIER (full 720-turn sweep): `tools/reality_gate.py --start 5 --seeds 3`,
  SERVER-HINGE curves, REAL clones; log `_rg_full.txt`, CSV `reality_seed567.csv`.
  * KAWASHIGI: foe-mean $8 (clone self-bankrupts ~ solo world). PAIRED deltas:
    s6 -9,118, s7 -1,925, s5 +0 -> mean **-$3,681**: BOOST hurts even near-solo
    on server-hinge curves => the p30 RED is NOT an opponent artifact.
  * Ryo_Hasegawa: all 3 pairs bit-equal +0 (flag inert there); margin healthy
    both arms (+$29,230 mean-margin, 3/3 W) => OFF ships zero regression risk.
  * STEP 1.5 half-season "-$500 pilot signal" UPGRADED to confirmed direction:
    herd-scaling past cap-8 degrades the cash horizon on real-seeded worlds.
- DECISION: `KAGG_WOOL_HERD_BOOST` remains default-OFF; production path stays
  byte-identical to shipped v18; NO promotion, NO upload. Bar unmet on BOTH
  tiers simultaneously. Flag retained for future re-gating only if trigger /
  cap / payoff semantics change materially (e.g. fert-companion synergy gate).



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

### SERVER-CURVE RE-BASELINE GATE (2026-08-25 evening) — patch PROVEN live, outcome-neutral vs starter
- Canonical 30-seed gate re-run under `tools/run_30seed_server.py` (engine_server_patch active):
  mean $89,413 / median $91,405 / min $63,051 / max $111,360, 30/30 W — BIT-EQUAL to the
  historical stock gate (milk-sentinel promo arm, _gate18_promo.log = same number).
- Suspicion of dead-patch REFUTED by three probes (all in tools/, logs tools/out/_probe*,_micro,_journal):
  1) Micro numbers: with activate(), module-level EGG@inv200 = 130,765 (stock 640) -> patch writes DO land.
  2) Journal probe (`probe_journal.py`, seed5 FULL game): all 13,585 runtime pricing calls flow through
     engine.market_price; STOCK vs SERVER journals diverge at call #68 EXACTLY on CARROT base
     (36 -> 35 per server table); sha1 of trajectories differ ("TRAJECTORIES DIFFER").
  3) Yet final money identical seed-by-seed: re-priced hinge items (CARROT/TOMATO/EGG) are
     OBSERVATION-ONLY in this pairing (our policy never transacts them deep vs starter),
     so prices shift on screen while decisions/money stay deterministic-identical. Correct, not luck.
- IMPLICATION: local starter-gates are hinge-INSENSITIVE -> keep using stock-engine local numbers;
  server-curve exposure concentrates on LADDER opponents with deep inventories (already covered by
  P0 replay parity 91.13% and D0 twin). No baseline migration needed.

### V18 HARVEST COMPLETE (2026-08-25 evening)
- v18 episode set harvested: 51 eps total, 24 NEW rows appended to
  `tools/out/replays_v16/harvest.csv` (fails=0; full DB now 67 rows).
- Excluding SELF-PLAY rows: 12W/23L=52.2% | ours mean $53,527 / median $58,504 /
  min $17,623 / max $80,539 | opponents mean $45,832 | mean margin +$7,695.
- NOTE: opponent=="M0h4m3d-Byte" = OUR OWN TEAM name -> those 3 rows are internal
  self-play between our submissions (v18 vs our previous sub): 3W/3L->0L, +$5,073 avg.
  Episodes 99799463 & 99842797 have IDENTICAL finals (32,648 v 26,693) = same pairing
  re-seeded deterministically, NOT duplicate ids (DB verified 67 unique episode_ids).
- REAL-RIVALS pain table (full harvest DB):
  Team Rot-Weiß -$54,458 (1x) | IsaacJinyu -$28,154 (1x) | arman1o1 0W/3L mean -$16,520
  | Baligh -$15,921 (1x). Positive outliers: Ali Ali G +$55,738, 白井孝太郎 +$19,039.
  Wool/fert industrial archetype (V19 target) == arman1o1 signature confirmed again.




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
STEP 0 (2026-08-25, CLOSED - local only):
- INFRA SHIPPED: tests/opponents.py `WOOL_INDUSTRIAL` policy archetype (+ optional
  `buy_fert` market key), paired runner tools/run_vs_wool_mock.py
  (--server-curve opt-in), and a forensic day-logger methodology
  (subclass-spy / jsonl-daily-record patterns live in git history only).
- VERDICT: synthetic-opponent preflight FAILED after 7 controlled iterations.
  Deterministic-vs-starter scores ranged $11.2k -> $36 -> $3 across rebalances;
  root causes are ENV CLIFFS, not tuning: per-tile PASTURE capacity (1 animal
  each, hard placement bottleneck), Fibonacci wage curve (~57 cash by d30),
  land plot pricing 1000/2000/4000, and silent exception swallowing (#2)
  confounding diagnosis. A yesterday-strong config is NOT reproducible once
  any init-path detail changes => the instrument itself is unstable.
- DECISION: do NOT gate KAGG_WOOL_HERD_BOOST on this mock. The promotion gate
  stays the repo-proven instrument: p12_full_30seed.py PAIRED A/B (validation
  bar above). If a strong fleece opponent is still wanted later, derive it
  from a REAL replay forensics chain (leader_behavioral_clones/ deleted
  2026-08-29), not synthesis.
- No src/ touch yet; no push/upload without owner approval (rule 9).

---

*AI_CONTEXT.md â€” Updated after Phase 9 closure, GOLDEN_BASELINE integration, full Kaggle analysis, the 2026-08-25 structure/truth audit, the 2026-08-25 ladder-intelligence bootstrap, the 2026-08-26 seed-economy reform lab + shared-market deep-dive, the 2026-08-26 v17 build batch (T5c promoted; SENTINEL implemented+backtested, flag-OFF), and the 2026-08-26 dissection of episode 99781149 (crash-map T1 evidence +$5.5k; milk-sentinel live no-harm confirmed; pure-trader archetype logged). Rule added by that audit: any deletion MUST update this file in the same batch.*
---

## V19 STEP 4 (2026-08-29): LEADER FORENSICS — 3 CANDIDATE FLAGS FOR OWNER DECISION

Replays pulled via official `kaggle competitions replay`:
- Leader pair `101126945` (Ryo Hasegawa 105,860 / Crop Dusta 101,181).
- Our v20 pair `101133799` (M0h4m3d-Byte 67,675 / syunsuke 77,160).
- 2026-08-29 refresh: leaderboard #1 Crop Dusta (3021.4, sub 55829779)
  latest episode `102161315` vs Milan Leonard (#2, 3009.5) ->
  `tools/out/_forensic_leader2.txt` (same extractor).
- Full per-day ledgers: `docs/reports/active/KG_LEADER_FORENSICS.md` +
  `tools/out/_forensic_leader.txt` / `_forensic_ours.txt` (extractor:
  `tools/kg_replay_forensic.py`).

SCALE NOTE: replay `reward` == end money. The board score is a DIFFERENT
number; on the 2026-08-29 refresh the board reads leader Crop Dusta 3021.4 vs
our best 682.2 (rank 3750) = 4.43x on the board, while the measured episode
pairs are 1.56x (old pair) and 1.08x-against (new pair: Milan 93,357 vs Crop
Dusta 86,431) in raw money. The board score is a multi-episode average;
behavioral deltas are measured pairwise on raw money, directionally
informative, NOT proof of a 4.43x money gap.

MEASURED DELTAS (leader vs ours, this pair):
1. Ready-wheat BUY_PRODUCT: WHEAT 69 vs **310** (~$9-10k leak) + own-wheat
   seeds 144 vs 96 + fert collection 267 vs 203. Biggest single leak (~$7-9k).
2. Herd 12 (6COW+6SHEEP) vs 9 (6COW+3SHEEP, P4_V2A no-YARN cap): wool 149 vs
   104, milk 171 vs 162 — BUT KAGG_WOOL_HERD_BOOST is gated RED permanently;
   the lever is financing (wheat/fert), NOT a herd flag.
3. Sell shape: leader batch-sells 66 MELON in ONE day at the ~230-267 peak;
   we dribble 25/30/5/25/10 across d11-19 then watch MELON crash to $4. This
   is the re-spec of closed V18_PLUS req1 with the bull-hold lesson explicit.
4. Endgame: BOTH leaders buy TOMATO seeds d15-16 → 51/117 units at ~$75-85
   d25-29 (+$3-9k). Our seed_plan has NO TOMATO/CARROT and we stop planting
   after d15 (fields idle d20-29). Our strawberry cohort is massed (65@d11)
   vs leader's spread (2@d4..13@d11); yield 154/96 plants vs 281/36 plants.
5. Land: we buy quadrant-4 at d12 ($4k) and never farm it; leader stays at 75
   tiles and farms them densely. Knob, not strategy.

### CANDIDATE FLAG C1 — KAGG_SELF_WHEAT_SUPPLY (default OFF)
- Hypothesis: repair the feed/fert input chain by growing (not buying) wheat.
- Mechanism (economy.py seed_plan + planner): d8-27 wheat last_day 28→29,
  daily cap 8→10+ when shed WHEAT < feed+recipe demand and cash affords seeds;
  prune BUY_PRODUCT:WHEAT when own shed wheat covers the day's feed.
- Anchors: src/economy.py:16 PLAN / :617 seed_plan; monolith parity tests.
- Bar: p30 paired A/B mean >= +$500, worst >= -$2k; then hard-reality gate
  (tools/reality_gate_hard.py --flag self_wheat) on hostile cluster.

### CANDIDATE FLAG C2 — KAGG_PEAK_BATCH_SELL (default OFF) — RE-SPEC of V18_PLUS req1
- Hypothesis: one big sell at the day-peak (66 MELON pattern) beats dribbling.
- Hard requirements learned from V18_PLUS v2 RED: (a) NEVER override a live
  MILK bull hold (SENTINEL_MILK_PEAK and adaptive milk hold untouched);
  (b) fire only when shed stock >= batch threshold (e.g. 40) AND live price >=
  0.85 * rolling max(7d); (c) per-product only (MELON/STRAWBERRY), never MIlk.
- Anchors: src/economy.py:747 _sell; strategy.py peak tracker (keep separate
  from the rejected V18_PLUS gate code paths; new flag token).
- Bar: same p30 + hard-reality; MUST reproduce s14-KAWASHIGI no-harm before
  any promotion discussion.

### CANDIDATE FLAG C3 — KAGG_LATE_TOMATO_SPRINT (default OFF)
- Hypothesis: late demand-pull economy (~d25-29 rising tomato price) is real
  and our seed_plan simply never planted it.
- Mechanism: add TOMATO to seed_plan d14-16 (8 seeds, ~$400) + second spaced
  STRAWBERRY wave d12-15 (cap 4-6/day, NOT a mass) when land/labor free;
  harvest window d22-29 aligns with rising shop demand.
- Novel angle: no prior gate touched TOMATO or cohort-spread. B3 (harvest
  priority) stays closed; this is NOT a relaunch of B3.
- Anchors: src/economy.py:16 PLAN / :617 seed_plan; strategy.plant_target;
  planner maturity gate (max_yield_day 8).
- Bar: same p30 + hard-reality; watch the planner maturity gate interaction.

### OWNER DECISION MENU (2026-08-29, morning) — SUPERSEDED, record below
- Opt A: pursue C1 only (lowest risk, biggest measured leak).  -> C1 gated RED
- Opt B: C1 + C2.  -> both gated RED
- Opt C: all three C1+C2+C3.
- Opt D: none — park forensics; no src/ work scheduled.
(The menu predates the C1/C2 gates: C1 came back RED - 5th closed line -
and C2 came back RED - 6th closed line, pooled mean -$1,268, worst -$8,910.)

### OWNER DECISION — RESOLVED (2026-08-29, after the ep-102161315 refresh)
**DOCS-ONLY round: no src/ work, no packaging, no upload (rule 9).**
Deliverable = concept corrections + the next-round priority ladder. Flags
below ship default-OFF behind the proven entrypoint/env pattern when work
re-opens (KAGG_V18_PLUS precedent: no setdefault in main.py = unreachable
on Kaggle until promoted deliberately).

### NEXT-ROUND PRIORITY LADDER (cheapest first; both-pair forensic evidence)
Bars unchanged: p30 paired A/B (mean >= +$500, worst >= -$2k) then
tools/reality_gate_hard.py on hostile cluster {8,12,13,14,20,23}, server-hinge
curves ON, ONE flag per gate, no confounds. Full detail:
docs/reports/active/KG_LEADER_FORENSICS.md section 7.
1. PROMOTE `KAGG_SENTINEL_MELON_FLOOR` — already implemented flag-OFF in
   src/economy.py, backtested on recorded ladders; leader constant 4 matches
   it exactly (zero melon buys after the d12 crash, both pairs). Closest to
   ready: needs only the p30 + hard-reality pass.
2. `KAGG_D29_LIQUIDATE` (not built) — hard d29 sell-everything (no planting/
   hiring). 2026-08-30 owner verification: animals CANNOT be sold (rules docs),
   so scope = INVENTORY ONLY, herd stays as a capital asset (wool/milk/eggs).
   Constant 6 in BOTH seats; we historically hold to the whistle. Cheapest
   behavioral copy within the no-animal-sale rule.
3. `KAGG_CAPEX_STOP_D8` (not built) — forbid the 3rd land purchase. Leaders:
   BUY_LAND=2 (d5, d8) then capex stops forever; we buy quadrant-4 at d12 for
   $4k and never farm it. Knob, not strategy.
4. MEASURE-ONLY: hiring-model gap — leaders issue 276-294 HIRE orders
   (~9-12/day sustained) vs our 12-13 stock by d10 that just holds. Whether
   the live env consumes/refreshes workers is UNMEASURED; extract from replay
   JSONs before any hiring flag is designed.
5. `KAGG_WHEAT_THROUGHPUT` (D1-revised re-spec of closed C1) — extend wheat
   replant to ~d26 (we stall ~d15; leaders sell 965/382 units) and allow
   BUY_PRODUCT:WHEAT only when conversion exists (animals/shops). C1 treated
   ready-wheat as the leak; the new pair proves it is a conversion lever.
6. C3 `KAGG_LATE_TOMATO_SPRINT` RE-SPEC (unimplemented) — downgrade from
   mandatory wave to CONDITIONAL end-game crop (tomato d14-19 or carrot
   d25-26) only when land/labor idle; new pair planted ZERO tomato, old
   pair's leader profited, new pair used carrot instead. Opportunity, never
   a calendar obligation.
7. C2 SUCCESSOR (last resort, parked) — day-anchored staged exits, NOT
   peak-retreat dumps: the principle (sell at the day peak inside a commodity
   window) was validated by rules 3+4, the retreat mechanism was the seed-
   variance coin-flip that went RED (s13/s14 wins vs s12/s20 losses).
Standing caveats: herd/wool flags stay permanently RED (financing lever, not
herd); post-clone-deletion hard gates run scripted fallbacks (paired same-seed
deltas remain internally valid, absolute ladder realism weaker). Repo state at
decision time: 69 tests green, main ahead of origin by 2 (C2 verdict + gate
fix), nothing uploaded.

---

### DEAD-FLAG CLEANUP (2026-08-30, owner-ordered) — economy.py conflict audit
- REMOVED from `src/economy.py` (all gate-RED, default-OFF dead code):
  `KAGG_WOOL_HERD_BOOST`, `KAGG_C2_PEAK_BATCH_SELL`, `KAGG_V18_PLUS` blocks +
  helper state (`_wool_boost_tick`, `boost_*`, `peak_track`, `c2_melon_peak`,
  `_afloor`, day-15 land stop, C2 melon batch in `_sell`). Archival comments
  point to the gate reports in docs/reports/active/.
- RESIDUAL-SCAN CATCH: the `KAGG_V18_PLUS` final-5-days endgame filter was
  STILL LIVE in `src/planner.py` (get_jobs tail) after the economy removal —
  a dead flag that would have confounded any future un-gated A/B. Removed
  with an archival comment. Lesson: flag removals need a repo-wide scan, not
  just the file that owned the flag.
- `tools/reality_gate_hard.py`: dead pins (WOOL_HERD_BOOST/PLANT_SLOT/V18_PLUS/
  SELF_WHEAT) removed; default FLAG switched from the dead `KAGG_PLANT_SLOT_V1`
  to `KAGG_SENTINEL_MELON_FLOOR` (ON arm defaults to 100 for the float flag,
  "1" for boolean flags passed via --flag). `gate_ab_p30.py`/`reality_gate.py`
  were generalized (--flag/--onval) in the prior session. Docstring pointer in
  tests/test_decision_engine.py re-pointed to a live test file.
- ORPHANS git rm: tests/test_wool_herd_boost.py, tests/test_peak_batch_sell.py,
  tests/test_v18_plus_gates.py, tools/run_vs_wool_mock.py,
  tools/forensic_v18_plus_s8s20.py (dead V18_PLUS forensics; recoverable from
  git history; the V18_PLUS FORENSIC SESSION record above stays as history).
- VERIFICATION: py_compile RC=0 on planner/economy + all 3 gate tools;
  pytest **51 passed, 0 failed** (78 -> 51: the three orphaned flag-test files
  removed); entrypoint twins main.py == src/main.py (MD5 c0a9fa028b); default
  path A/B vs HEAD 23b72ae in a detached worktree: seeds 1/8/13 ->
  [96253, 75886, 63051] IDENTICAL on both sides, and seeds 1+8 also match the
  documented shipped-v18 references above. Default behavior byte-continuity
  proven, not just claimed.
- MELON_FLOOR VERDICT RECONCILIATION (blocked item, RESOLVED): the resumed
  summary's "p30 mean +$1,013 / worst -$1,343 (commit ae9b4d9)" has NO artifact:
  report `MELON_FLOOR_PROMOTION_GATE.md` sections 4/5 still say RUNNING and 6
  says PENDING; the numbers appear nowhere in the repo nor in any commit
  (`git log -S '1,013' --all` = empty); commit ae9b4d9 does not exist in this
  history. Only real data: local smokes bit-identical +$0 (the guard cannot
  fire on stock curves before d20) + partial first-run corroboration. STATUS:
  MELON_FLOOR promotion is NOT gate-verified — rerun
  `tools/gate_ab_p30.py --flag KAGG_SENTINEL_MELON_FLOOR --onval 100` + the
  hard gate before any flip; ship default stays OFF until then.
- Ladder rung-2 correction (owner-verified vs docs/overview/Competition Rules.txt +
  docs/overview/overview.txt): ANIMALS CANNOT BE SOLD, live or meat. Any
  `KAGG_D29_LIQUIDATE` design must liquidate INVENTORY ONLY and keep the herd
  (capital asset: wool/milk/eggs income only).
- No Kaggle upload (rule 9). Next rung: 2 — KAGG_D29_LIQUIDATE (inventory-only).

---

# 12. SESSION 2026-08-30 (evening): DOCS RESTRUCTURE + FULL MOVEMENT AUDIT + LADDER RUNG 2

## 12.1 DOCS RESTRUCTURE (owner-made; keep as-is)
- `docs/overview.txt` -> `docs/overview/overview.txt`; `docs/reference/AGENTS.md` ->
  `docs/overview/AGENTS.md`; NEW `docs/overview/README.md` = authoritative FULL game
  rules (object tables, actions, price function, turn order, obs format); copy of
  `docs/overview/Competition Rules.txt` added (original stays in `docs/reference/`).
- ALL path references updated: AI_CONTEXT (header + tree + 2 step records),
  src/decision_engine.py (x2), tools/exp_local_aware.py, main.py + src/main.py
  (AGENTS pointer), docs/reports/active/KG_LEADER_FORENSICS.md.
- For any rules question READ FIRST: docs/overview/README.md (full spec),
  docs/overview/AGENTS.md (obs/action contract + Kaggle CLI workflow).

## 12.2 FULL-COVERAGE MOVEMENT AUDIT (user-ordered; closes the NAV_ASSESSMENT gap)
- TOOL: `tools/move_audit.py` (NEW). The 2026-08-24 NAV_ASSESSMENT pinned its
  per-worker metrics to the FIRST observation (farmer only at t0) - hired hands were
  never measured. The new probe wraps FarmPlanner.unit_action/_step/
  _go_to_shed_and_pickup in-memory and audits EVERY unit EVERY turn + replays
  positions from env.steps.
- CALIBRATION LAW (tools/out/_calib_probe.py, 11/11 turns): kaggle stores
  `steps[k].action` = the action chosen by agent-call k-1; its effect is the movement
  obs[k-1] -> obs[k]. Validated on every audited seed: align move_violations=0,
  frame_pos_mismatch=0 (built-in self-check counters).
- RESULTS (seeds 1/8/13 vs starter; scores match the shipped refs EXACTLY
  [96253, 75886, 63051] -> instrument is pass-through):
  | metric / game | s1 | s8 | s13 |
  |---|---|---|---|
  | actions | 6623 | 6706 | 6690 |
  | moves | 3832 (57.9%) | 3901 (58.2%) | 3871 (57.9%) |
  | stuck / illegal moves | 0 | 0 | 0 |
  | arrive-no-act (stood on target, no op) | 0 | 0 | 0 |
  | pure reversals (aimless back-and-forth) | 76 | 77 | 66 |
  | target switches (abandoned steps) | 749 (1062) | 745 (1124) | 680 (888) |
  | shed-trip phantom arrivals | 318 | 288 | 287 |
  | shed ping-pong | 312 | 346 | 316 |
  | PASS-with-jobs (wheat-wait) | 212 | 251 | 248 |
  | convoy groups / waste steps (upper bound) | 491/3261 | 469/3288 | 494/3130 |
- VERDICT: movement PRIMITIVES are clean (zero illegal moves; the x-first stepper
  never dithers by itself). True aimless back-and-forth = 66-77/game (~1.8% of moves)
  - the same tie-dithering NAV_ASSESSMENT §5 shelved as a micro-optimization; still
  SHELVED (trajectory-changing; full gates for ~2% of moves is not worth it now).
  The 58% move mass is structural commute (pens/shed/field geography). Churn pockets
  are NOT pathing bugs:
  (a) wheat-pipeline waits (~250 PASS-with-jobs + ~300 shed trips that find no wheat):
      units wait for BUY_PRODUCT WHEAT to land - market timing, not movement;
  (b) shed-tile convergence: structural and harmless (units cannot block each other).
- FIX SHIPPED (audit-found defect, flag-OFF): DEPOSIT picked the shed tile by distance
  FROM THE ORIGIN (abs(sx)+abs(sy), no pos term) - every depositor in every quadrant
  walks to (4,4), up to +2 tiles from SE/SW. `KAGG_DEPOSIT_NEAREST=1` retargets the
  deposit to the unit's OWN nearest shed tile at dispatch. OFF = bit-identical.
  Tests: tests/test_deposit_nearest.py (3 pins). Needs p30 + hard gate before flip.

## 12.3 LADDER RUNG 2: KAGG_D29_LIQUIDATE (implemented flag-OFF)
- Constant 6 (KG_LEADER_FORENSICS §7): total d29 liquidation, both seats; we held to
  the whistle. Owner-verified rule: ANIMALS CANNOT BE SOLD - inventory only, herd kept.
- IMPLEMENTED (src/economy.py + src/planner.py, default OFF):
  * d29 feed-wheat BUY_PRODUCT stops (d30+ production can never exist = pure burn);
  * d29 BUY_LAND stops (a d29 quadrant cannot yield a single unit);
  * planner d29 job set = HARVEST + DEPOSIT + COLLECT_FERTILIZER only (FEED/CARE bank
    d30+ value; WATER/PLANT grow d30+ yield); hiring STAYS (d29 harvest labor pays
    back same-day);
  * selling is already covered every turn by the day>=27 shed-dump loop (all shed
    contents incl. the wheat reserve; animals excluded everywhere).
- Tests: tests/test_d29_liquidate.py (5 pins incl. day<29-untouched + never-sell-animals).
- GATES LAUNCHED: `tools/gate_ab_p30.py --flag KAGG_D29_LIQUIDATE --onval 1` +
  `tools/reality_gate_hard.py --flag KAGG_D29_LIQUIDATE --onval 1` (results:
  tools/out/_d29_p30.txt / _d29_hard.txt). Default stays OFF until both are GREEN.
  OUTCOME (2026-08-31): BOTH GREEN -> PROMOTED to shipped default (see §13.2).

## 12.4 GATE-TOOL FIX
- tools/reality_gate.py: the child subprocess had the flag name HARD-CODED
  (KAGG_SENTINEL_MELON_FLOOR) so --flag never reached it; run_match now takes the
  flag name and sets child_env[flag]. gate_ab_p30.py verified correctly wired.

## 12.5 VERIFICATION
- pytest **59 passed, 0 failed** (51 legacy + 5 D29 + 3 DEPOSIT).
- Movement-audit scores identical to the shipped references after all of today's src
  edits -> default path untouched (every change is flag-OFF).
- No Kaggle upload (rule 9).

# 13. SESSION 2026-08-31: MOVEMENT-PATCH REPAIR + D29 PROMOTION

## 13.1 REPAIR: the 2026-08-30 movement patch was BROKEN; rebuilt as KAGG_SHED_FLOW
- The uncommitted 2026-08-30 `unit_action` rewrite (never benchmarked, never
  committed) carried three fatal defects: (a) it returned a NESTED action format
  (`[["MOVE",[x,y]]]`) that the entrypoint contract (`docs/overview/AGENTS.md`)
  never emits - the referee would reject every action; (b) the legacy dispatch body
  below it was dead code; (c) its `_shed_claim` blocked the CLAIMANT ITSELF from
  its own pickup and was never released (shed pipeline starvation), and its
  `_free_step_target` returned step targets WITHOUT committing them (ghost walks
  bypassing unit_task/used_jobs).
- REBUILT as **KAGG_SHED_FLOW** (src/planner.py, default OFF = bit-identical):
  * one claimant per shed item (WHEAT/FERTILIZER/animal) per dispatch tick; the
    claimant passes its OWN claim (first-cut bug fixed);
  * the claim releases at PICKUP (_go_to_shed_and_pickup) and on day rollover
    (first-cut never-release bug fixed);
  * a blocked unit takes a PRODUCTIVE detour: nearest free EXECUTABLE non-shed job,
    committed via unit_task + used_jobs exactly like the legacy body (ghost-walk
    bug fixed); non-executable FEED/FERTILIZE/PLACE/DEPOSIT and shed-tile jobs are
    never detours; with no detour it holds ground - it never re-floods the
    contested shed tile (the §12.2 phantom-arrival/ping-pong source).
- DEAD speculative guards REMOVED before ever running (they fought the empirically
  best global-priority allocator; Phase-4/5/6.4 verdicts stand): _TILE_COOLDOWN,
  _TICKS_PER_WALK, _TICKS_PER_WORK, _COOLDOWN_MAX, _GHOST_IDLE, _WORKER_IDLE_TURNS.
- Tests: tests/test_shed_flow.py (12 pins: OFF-parity x2, claim lifecycle x3,
  blocked-unit detour/hold x4, hygiene x2, default tripwire).
- REAL-HARNESS CHECK (tools/move_audit.py --seeds 1; D29 default ON, SHED_FLOW OFF):
  SEED 1 score=$99,479, actions=6623, moves=3789 (57.2%), tile_ops=2542,
  move_violations=0, frame_pos_mismatch=0, stuck=0, arrive_noact=0 -> action
  format and engine sync fully restored after removing the broken selector; waste
  profile matches the §12.2 audit baseline (phantom=311, pingpong=290) as expected
  with the flag OFF (report: tools/out/_move_audit_repair.txt).
- KAGG_SHED_FLOW still needs the canonical gates (gate_ab_p30 + reality_gate_hard)
  before any default flip - NOT run yet (this session's budget went to the repair
  + the D29 promotion below).
- SHED_FLOW=ON READ-ONLY MEASUREMENT (3 seeds vs starter, tools/out/_wa_off.txt
  vs _wa_on.txt, 2026-08-31): the dedup WORKS on its target - shed ping-pong
  290/328/312 -> 117/105/106 (-63%) - but serialized shed runs trade congestion
  for idling: idle_pass_with_jobs 292/336/330 -> 569/541/516, tile_ops
  2542/2506/2509 -> 2336/2317/2357, scores s1 $99,479->$85,819 (-$13.7k),
  s8 $76,924->$58,333 (-$18.6k), s13 $63,407->$78,963 (+$15.6k). Root cause:
  the blocked unit's detour commitment is only sticky for the 4 affinity ops
  (FEED/CARE/COLLECT_FERTILIZER/HARVEST); WATER/PLANT detours drop unit_task,
  so next tick the pick re-evaluates to FEED -> blocked again -> churn.
  FLAG STAYS OFF; any gate round is unjustified until the detour commitment is
  made sticky (persist unit_task for detour ops too, or park the FEED
  interception while a detour is in flight).
- SHED_FLOW v2 (STICKY DETOUR, same session): implemented the documented fix -
  _shed_flow_detour now persists unit_task for EVERY detour op (the first cut
  popped it for WATER/PLANT). Re-measured 3 seeds (tools/out/_wa_v2_off.txt vs
  _wa_v2_on.txt): the sticky fix FLIPPED s8 (+$5,182 vs v1's -$18,591) and
  improved s13 (+$19,224, pingpong 312->112, idle_pass 488 vs v1's 516) but s1
  still bleeds (-$13,150, tile_ops 2542->2308): pooled mean +$3,752 on 3 seeds
  is above the p30 mean bar, but the worst-seed bar (>= -$2k) FAILS on s1.
  VERDICT: SHED_FLOW stays default OFF (tail risk); the dedup concept is now
  proven directionally - the residual s1 loss is the serialized wheat-run
  starving the FEED pipeline in dense-shed worlds. Next lever if reopened:
  allow floor(stock/per_pickup) concurrent claimants instead of 1.


## 13.2 LADDER RUNG 2 PROMOTED: KAGG_D29_LIQUIDATE default OFF -> ON
- BOTH canonical gates GREEN (tools/out/_d29_p30.txt / _d29_hard.txt):
  * p30 paired (seeds 1-30 vs starter, stock engine): mean +$1,945 (bar >= +$500),
    median +$1,808, worst -$671 (bar >= -$2k), seeds moved 30/30 -> VERDICT GREEN;
  * reality_gate_hard (adversarial clones): KAWASHIGI mean +$2,381 / worst +$982;
    Ryo_Hasegawa mean +$1,601 / worst +$661.
- src/economy.py: `KAGG_D29_LIQUIDATE` default flipped to "1"; opt-out
  `KAGG_D29_LIQUIDATE=0` kept for parity/replay harnesses; day<29 behaviour
  untouched (pinned). tests/test_d29_liquidate.py tripwire updated
  (test_default_is_on).
- NOTE: the §12.2 local smoke references [96253, 75886, 63051] predate this
  promotion; any new parity replay must set KAGG_D29_LIQUIDATE=0 to reproduce them.

## 13.3 VERIFICATION
- pytest **71 passed, 0 failed** (59 prior + 12 SHED_FLOW; D29 tripwire updated).
- Real-harness move-audit seed 1 clean (see §13.1) - no wasted-motion regression.
- No Kaggle upload (rule 9).

## 13.4 LEADERBOARD REFRESH 2026-08-31: NEW #1 FORENSICS + MOVEMENT GAP QUANTIFIED
- Board now (tools/out/_lb_now.txt): #1 **A Poor Vul 2914.9** (sub 55895152,
  2026-08-30), #2 tiki tiki tiki 2892.1, #3 Yusuke Hayashi 2888.7; the 08-29
  #1 Crop Dusta (3021.4) decayed off the top - scores decay, ratings drift daily.
- Discovery chain: `team-submissions 16656514` -> `episodes 55895152` ->
  replays 103770498 + 103743661 (both 2026-08-31). Forensics:
  tools/out/_forensic_vul_1.txt / _forensic_vul_2.txt; NEW movement extractor
  tools/kg_move_stats.py -> tools/out/_kg_move_stats.txt (moves/tile_ops/PASS/
  orders per seat; complements kg_replay_forensic.py which had no movement).
- RESULTS: ep103770498 Vul $127,865 vs Yusuke $99,938 (hot end-world: MILK 253,
  WOOL 236, TOMATO 278 d29); ep103743661 Vul $66,964 vs tiki $64,126 (hostile
  world: FERTILIZER $1, MILK $19, STRAWBERRY $9 d24-29).
- **TOP-3 CONVERGENCE**: #1/#2/#3 run the SAME playbook - Vul vs tiki totals are
  near-identical (seeds 187W/12M/44S, COW9+SHEEP5, sells FERT 326/MILK 270/
  MELON 72/STRAW 269, HIRE 290) and Yusuke matches the shape. The board top is
  ONE meta; per-day schedules coincide (12 MELON d0, SELL:MELON:60 d10 + 12 d11,
  care 14/day + collect_fert 14/day cadence, d29 WHEAT dump 88-112).
- Playbook constants reconfirmed on the NEW #1 (matches 08-29 forensics):
  HIRE ~273-294; BUY_LAND=2 (d6+d11, then capex stops); melon 12-seeds-d0
  single batch dumped d10-11 then ZERO melon buys; wheat engine 187-192 seeds +
  BUY_PRODUCT:WHEAT 124-142 + sells 369-437 (replant to d27+); fertilizer
  industrial: collect 299-338 + SELL 284-326 + BUY 38-62 (buy-side arbitrage);
  herd 12-14 financed by the engine; water 1,145-1,173/game; dig 41-48; d29
  total liquidation.
- **MOVEMENT GAP vs our v20 (ep101133799, $67,675)**: elite moves 2,963-3,474
  with tile_ops 3,026-3,278 (ops/move 0.79-1.04, move_share 42.9-53.8%); OURS:
  moves 4,060 (worst in the 8-seat sample), tile_ops 2,616, ops/move **0.64**,
  move_share **58.4%**, pickup=343 vs elite 114-184 - our shed-trip churn is the
  movement-inefficiency fingerprint (matches local move_audit ping-pong/phantom).
  Matching Vul's 0.94 ops/move at our op count would free ~1,277 moves/game
  (~+46% productive capacity at 1 op/turn).
- Gaps CLOSED since v20 forensics: HIRE (311 vs 273-294 - we hire MORE now),
  water (1,043 vs 1,145-1,173). Gaps REMAINING (ranked): melon discipline
## 13.5 GATE ROUND 2026-08-31: SHED_FLOW v2 + MELON/T1 GATES — VERDICTS
- SHED_FLOW v2 sticky-detour measured (tools/out/_wa_v2_off.txt / _wa_v2_on.txt):
  s1 $99,479->$86,329 (-$13,150), s8 $76,924->$82,106 (**+$5,182**, v1 was
  -$18,591), s13 $63,407->$82,631 (**+$19,224**, pingpong 312->112).
  Pooled +$3,752/3 seeds beats the mean bar but the s1 tail FAILS the
  worst-seed bar (>= -$2k). VERDICT: SHED_FLOW stays default OFF (tail risk);
  dedup is directionally proven - residual s1 loss = serialized wheat-run
  starving the FEED pipeline in dense-shed worlds. Next lever if reopened:
  allow floor(stock/per_pickup) concurrent claimants.
- KAGG_SENTINEL_MELON_FLOOR=100 p30 gate: **VERDICT RED** - paired mean
  +$1,838 (> +$500, PASS) BUT paired median/worst $0 with only **3/29 seeds
  moved** (the price floor fires only in the handful of crash worlds; the
  harness judges a 3-seed effect underpowered). Flag stays default OFF;
  the D12-crash defense remains unimplemented but the buy-side window itself
  (last_day=13) is tiny.
- KAGG_T1_MELON_D0=1 p30 gate: **VERDICT RED HARD** - paired mean **-$9,188**,
  median -$8,714, worst -$37,483 (bar >= -$2k), 30/30 seeds moved. Melon
  day-0-only starves the cash flow on average; the single-batch bloom idea is
  CLOSED as a default (do NOT revisit without a staged-exit sell redesign).
- Net: melon buy-side lines all RED (T1, MELON_FLOOR, prior C2). No melon flag
  promoted. The remaining melon leak is SELL-side (dribble into crash) and is
  parked as the C2 successor note in KG_LEADER_FORENSICS §7 (day-anchored
  staged exits, last resort).

### 13.6 GATE ROUND 2026-08-31 (COMPLETED, all 5 gates RED — nothing promoted)
- **FERT_BUY_V1=1: RED HARD** — paired mean **-$31,132** (best -$7,659), median
  -$32,321, worst -$55,365; BOOST mean $60,225. Buying fertilizer to apply
  starves the seed/animal engine badly on the local starter benchmark. The
  fertilizer EXPORT side (elite signature) stays what we already do; only the
  buy-to-apply arm is rejected. Field-fert remains OFF by default.
- **CAPEX_STOP_D8=1: RED** — mean +$414 (under +$500), median +$858 (slightly
  positive), worst -$17,450 (under -$2k): the $4k Q4 buy is, on average, NOT
  dead weight on the starter benchmark (unlike the leader worlds); capping it
  risks a big tail. Knob stays OFF; leader constant remains a ladder-specific
  insight, not a local promotion.
- **WHEAT_THROUGHPUT=1: RED** — mean -$652, worst -$2,153: restoring the full
  140-wheat pocket starves the cash flow (the T5C 0.5 squeeze was correctly
  promoted for a reason). Continuity lever stays OFF locally.
- NET GATE ROUND: zero promotions; every new or existing OFF flag stays OFF.
  The promoted defaults (D29_LIQUIDATE, T5C/T5B, P4_V2A, adaptive milk hold)
  remain the current best-known behavior; the ladder gaps that survived this
  round are real but their local gates say the starter benchmark does not
  reward copying them (the standing D8 caveat). No src/ flip, no upload (rule 9).
  (46 seeds + dribble-sells vs 12 seeds + d10 batch), wheat replant continuity
  (96 seeds / harvest 268 vs 192 seeds / harvest 458-467), fertilizer buy-side
  arbitrage (0 vs 38-62), herd 9 vs 12-14 (financing lever, NOT a cap flag),
  movement efficiency (0.64 vs ~1.0 ops/move).
- Board math honesty: in the hostile-world episode Vul scored $66,964 ~= our
  ladder $67,675; per-op value comparable ($20.4 vs $25.9/op). The 4.3x rating
  gap is accumulated hot-world blowouts ($100-128k) from the melon batch + engine
  volume, not per-op magic.
- Priority ladder CONFIRMED (KG_LEADER_FORENSICS §7): MELON_FLOOR promotion is
  the next cheapest step (constant 4 reconfirmed 3/3 top agents); D29_LIQUIDATE
  DONE (§13.2); capex-stop-d8 reconfirmed (BUY_LAND=2, d6+d11); wheat throughput
  next; movement-efficiency (sticky-detour redesign, §13.1) is the volume lever.
### 13.7 REALITY-HARD GATE 2026-08-31 (4 ladder candidates under real leader
### worlds, ~25 min wall — CAPEX_STOP_D8 FLIPS to reality-endorsed; others closed)
- Producer `python tools/reality_gate_hard.py --flag <F> --onval <V>`; hostile
  cluster {8,12,13,14,20,23} x KAWASHIGI + Ryo_Hasegawa (scripted policy
  fallbacks, tests/opponents.py — leader_behavioral_clones/ deleted 08-29);
  server-hinge curves ON; isolated subprocess; paired flag-OFF vs flag-ON on the
  same world (48 paired matches + 2 smoke).
- **KAGG_CAPEX_STOP_D8=1: reality mean +$3,003** (median +$2,609, worst -$5,505,
  8/12 positive, best +$17,171). The ONLY candidate that FLIPS vs its p30 verdict
  (+$414 RED): skipping the Q4 $4k land IS rewarded exactly on the hostile leader
  worlds — corroborates leader constant BUY_LAND=2. Still not a clean GREEN (worst
  -$5,505 < -$2k bar) so stays OFF by rule; status upgraded "reality-endorsed
  conditional" — promote only on hostile/mid ladder worlds (where Q4 is dead
  weight), retreat on worlds where Q4 is farmable. Best remaining gap-closer.
- **KAGG_WHEAT_THROUGHPUT=1: reality mean -$639** (0/12, worst -$700) — RED BOTH
  layers; full 140-wheat pocket costs ~$600 in EVERY world regardless of
  opponent. Line CLOSED as a default; wheat-volume gap is a design problem, not
  a knob.
- **KAGG_SHED_FLOW=1: reality mean -$5,294** (worst -$19,211 s12 KAWASHIGI,
  median -$5,238, best +$9,427) — RED hard BOTH layers; the sticky-detour is
  decisively harmful under hostile conditions (mirrors local s1 tail). Keep OFF;
  do NOT pursue the current detour design further.
- **KAGG_SENTINEL_MELON_FLOOR=100: $0 pairwise** — inert on the hostile cluster
  (contains NO melon-crash world; floor only fires in crash worlds). Neutral on
  this layer; p30 RED (3/29 underpowered). Dormant.
- Absolute BASE (all flags OFF) on hostile worlds: KAWASHIGI mean $81,854 /
  Ryo_Hasegawa $81,987 / combined ≈ $81,920 vs starter p30 mean $91,357 →
  hostile worlds cost ~$9.4k avg (up to ~$30k on s20).
- Honest caveat: scripted policy foes score $0..$969 on the hostile cluster (NOT
  a solvent proxy for the real #1) — "margin vs clone" is NOT meaningful; the
  valid signal is the exact paired delta. Full table + deltas:
  docs/reports/active/REALITY_HARD_GATE_2026-08-31.md. No src/ flip, no upload
  (rule 9).

### 13.8 MOVE-DISCIPLINE (owner-requested worker-movement repair): CODE + 2 FULL MEASUREMENTS — STAYS OFF

Owner directive (2026-08-31): "fix worker movement for real - no aimless
moves, no idle standing, no wasted round trips." Implemented as a single
opt-in package **KAGG_MOVE_DISCIPLINE** (src/planner.py, default OFF =
bit-identical legacy; +14 pins tests/test_move_discipline.py; suite 98
passed). Three levers were built and measured on the FULL-COVERAGE audit
(tools/move_audit.py, real engine, seeds 1/8/13; tools/out/md_off,
md_on, md_on2):

  L1 STICKY COMMITMENT ALL-OPS  : legacy persists unit_task only for
    FEED/CARE/COLLECT_FERTILIZER/HARVEST, so an en-route WATER/PLANT/DIG/
    BUILD unit re-picks the freshest job every tick (ghost switches).
    ON = persist every op; the stale (tile,op) auto-ignores once the job
    stops emitting (no ghost lock).
  L2 SHED-TILE SCATTER          : a shed trip targets the nearest shed
    tile not already claimed this tick (used_jobs) - spreads the 4 centre
    tiles instead of funneling everyone onto (4,4). A unit ALREADY on a
    shed tile always picks up in place (never walks AWAY from the shed).
  L3 SHED CAPACITY (stock//qty) : tried first, DROPPED after v1.

  OFF baseline (md_off): s1 $99,479 / s8 $76,924 / s13 $63,407 = $239,810
  v1 (L1+L2+L3):         s1 $77,633 / s8 $53,869 / s13 $83,618 = $215,120
                          net -$24,690/3 (-10.3%). Capacity (L3) serialized
                          the FEED/wheat pipeline -> herd starvation:
                          tile_ops -1,031 total, idle_pass +575, and while
                          pingpong won (-257) and phantom won (-98), moves
                          ROSE +367 and reversals +71. L3 removed.
  v2 (L1+L2, 2026-08-31):      s1 $87,255 / s8 $76,296 / s13 $76,535 =
                          $240,086 -> net +$276/3 (break-even, s13 +$13.1k
                          vs s1 -$12.2k). Movement metrics vs OFF:
                          reversals 76/81/71 -> 127/126/102 (WORSE);
                          switches 721/744/714 -> 997/887/957 (WORSE);
                          phantom 311/286/282 -> 304/251/300 (flat/minor);
                          pingpong 290/328/312 -> 276/311/270 (mild win);
                          tile_ops 2542/2506/2509 -> 2099/2123/2094 (BIG
                          DROP -1,241); idle_pass 292/336/330 -> 552/629/515
                          (BIG RISE +738).

  VERDICT (matches the whole experimental history - SHED_FLOW v1/v2, JIT
  pastures, dead-end task clear, worker specialization, center-out plant -
  all measured negative and reverted): ANY dispatch-layer interference
  costs more farm economics than it saves in walking. The "wasted"
  movement the audit flags is largely PRODUCTION-STRUCTURAL commute
  (pens <-> shed <-> fields: the leader's own pickup counts are only
  2-3x lower, and they too carry 40-48% of actions as walks); the ONLY
  non-structural buckets (pingpong/phantom ~600/game) also partially
  serve throughput (extra runners = faster refill). Flag stays OFF by the
  measured-truth rule; the code, 14 pins and both dumps are retained as
  ammunition for a SHED-BATCHING redesign (multi-purpose shed runs: on one
  trip deposit + wheat + fertilizer instead of one item per trip) - the
  ONE untried lever with real theory support (directly attacks the 2-3x
  pickup gap, not the walk quality).
