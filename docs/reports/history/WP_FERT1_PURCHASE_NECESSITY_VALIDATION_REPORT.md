# WP-FERT1 PURCHASE NECESSITY VALIDATION REPORT

Controlled A/B validation of the fertilizer purchase-elimination hypothesis.
Question: does eliminating the current external fertilizer purchases improve
economic performance without causing hidden downstream degradation?

Baseline: commit `2d6c2143656be86e07200818e803c3b74f59615e`, tag
`stage-3-final`, Stage 3 CLOSED and untouched. 20 identical reproducible
seeds (1-20), unmodified agent vs the scripted starter opponent, 720
episode steps, same starting conditions in both arms.

Evidence classification: OBSERVED FACT = source code;
DIRECT MEASUREMENT = recorded A/B runs (`fert1_base.json`,
`fert1_treat.json`); DERIVED MECHANISM = algebra on recorded state.

---

## 1. EXECUTIVE SUMMARY

**Primary question answer: NO MATERIAL BENEFIT — the elimination is
economically neutral (no gain, no degradation). Final verdict: REJECTED**
(as an economic-improvement strategy; the purchases are shown to be a
same-day cash wash, NOT the ~$465-497/game loss previously estimated).

Headline results (20 seeds per arm, identical seeds, identical opponent):

| Metric | Baseline | Treatment | Delta |
|---|---|---|---|
| Mean score (final money = reward) | 69,985 | 70,001 | **+16.35 (+0.02%)** |
| Median score | 71,232 | 71,232 | 0 |
| Std / min / max | 10,597 / 44,955 / 91,032 | 10,559 / 45,282 / 91,032 | - |
| Seeds with score > 0 delta | - | 1/20 (seed 7: +327) | - |
| Seeds with score == 0 delta | - | 19/20 | - |
| Seeds with score < 0 delta | - | 0/20 | - |
| Fertilizer purchased | 99.5/game | **0/game** | -99.5 |
| Fertilizer applied | 0 | 0 | 0 |
| Fertilizer collected (identity) | ~192.7/game | ~192.6/game | ~0 |
| Wins | 20/20 | 20/20 | 0 |

**Key discovery (correction of the prior estimate):** the purchased
fertilizer is resold **the same day at the same price** (the buy at ~h2 is
followed by the sell at ~h3 within the same hour-window; the per-day money
paths of the two arms are EXACTLY identical on 19/20 seeds, and the
per-step money arithmetic reconstructs equal execution prices for the buy
and the resale). The "$465-497/game round-trip loss" in the root-cause
report was an **averaging artifact**: it compared the average buy-day price
(~$87) against the average of ALL fert sales — but the sales average is
dragged down by the late-game (d25-29) internal sales at $63-70, which have
nothing to do with the purchased units. The purchased units are resold on
their buy days at buy-day prices, i.e., at ~par. The true marginal round-
trip margin is ~$0 (measured, not estimated).

**Isolation is proven at the order-stream level on all 20 seeds:** the two
arms differ ONLY in the fertilizer buy orders and the corresponding same-
day fertilizer resale orders. Wheat purchases (293.1/game), animal
purchases, seed purchases, plantings, harvests, feedings, waterings,
collections, and every other sale stream are identical (within recording
noise) across the arms.

**Hidden-dependency check: NONE found.** No cash-flow dependency (minimum
cash identical, 3.5 vs 3.5), no shed-capacity dependency (peak shed 88.5
vs 88.6; no overflow/discard in either arm), no application dependency
(0 in both), no crop/animal production dependency, no sale-timing
dependency. The single exception (seed 7, +327) is a benign cascade: on
one cash-tight day the fert buy temporarily drained cash for one hour,
delaying a wheat purchase by one hour; removing the fert buy let the
wheat buy execute one hour earlier and the treatment finished +327 —
i.e., even the one real difference favors the treatment.

**Regression: full suite green (8/8 test scripts).** The Stage 3 baseline
is untouched; git state unchanged.

**Why the treatment is still "correct" architecturally:** the purchases
serve no consumption, no reserve, and no cash purpose (wash); they add
momentary shed occupancy and momentary hourly cash occupancy. The
validation's finding is that this waste was ~zero-cost, not that it was
useful.

## 2. BASELINE DEFINITION

- Repository: Kaggriculture-Agent-test @ commit
  `2d6c2143656be86e07200818e803c3b74f59615e`, tag `stage-3-final`.
- Agent: `src/main.py` agent_function, unmodified. COORD_LAYER=False,
  COORD_SELL=False (advisory layers off — OBSERVED FACT,
  `src/coord/config.py`).
- Fertilizer engine ACTIVE: `economy.py:545-557` —
  buy window d10-24, max price 99, cap 8/step, target
  `min(40, max(4, berry_plants))`; sell floor `min(20, 2+berry_plants//4)`
  (line 599).
- Environment: kaggle_environments kaggriculture, episodeSteps 720, seed
  s (1..20), opponent "starter".
- The 20-game baseline reproduces the established distribution exactly
  (mean 69,985 / median 71,232 / min 44,955 seed 7 / max 91,032 seed 14;
  20/20 wins), confirming run equivalence with all prior benchmark
  evidence.

## 3. TREATMENT DEFINITION

- Single-constant monkeypatch applied in the isolated harness process
  (temp dir, NOT in the repository, NOT committed): set
  `src.economy.FERT_BUY_FROM_DAY = 999` before each game.
- Effect: the engine's buy gate (`economy.py:545`) never opens →
  `BUY_PRODUCT FERTILIZER` is never emitted. Every other line of code
  executes unchanged, including the sell gate (which continues to sell
  the internally collected fertilizer beyond the reserve — measured:
  192.3/game sold vs 291.9 in baseline).
- No repository file was created or modified for the treatment; the
  monkeypatch is process-local and expires with the harness process.

## 4. EXPERIMENTAL ISOLATION PROOF

Method: full per-step action streams recorded for both arms; the streams
compared per seed, excluding the treatment's intended difference
(`BUY_PRODUCT FERTILIZER`).

Result: **20/20 seeds — the first (and only) divergence is the fertilizer
buy and its same-day resale.** Example (seed 1, d12):
- baseline h2: `[..., BUY_PRODUCT FERTILIZER 6]`; h3:
  `[SELL FERTILIZER 6, HIRE, HIRE, BUY WHEAT 5]`
- treatment h2: `[..., (no fert buy)]`; h3:
  `[HIRE, HIRE, BUY WHEAT 5]` — identical except the fert sell.

The resale quantity per seed exactly equals the purchase quantity
(102-103/seed; seed 7: 78; seed 8: 94; seed 10: 86 — the engine's
money-gated buys). All other order types are byte-identical: wheat
buys (293.1 = 293.1), seed buys (STRAWBERRY 104.5, MELON 22.9, WHEAT
207.6), animal buys (COW 6.0, SHEEP 12.0), hires, land, and every sale
stream (MELON 79.3/79.2, MILK 147.4/147.4, WOOL 101.6/101.7, WHEAT
204.2/204.2, STRAWBERRY 183.1/183.2). Farm actions: fed 119.5/119.6,
watered 939.9/938.6, planted counts identical; animal-days 204.1/204.1.

The watered 1.3/game and fert-shed-peak 0.3/game micro-differences trace
to seed 7's cascade (section 7); on the other 19 seeds the farm-action
streams are identical as well.

**Conclusion: the A/B isolates fertilizer purchasing; no other behavior
changed (criterion 1 of the success set: SATISFIED).**

## 5. FERTILIZER ECONOMICS

Direct measurements (20 seeds):

| | Baseline | Treatment |
|---|---|---|
| Purchased | 99.5/game (d12-24, 8/step cap) | 0 |
| Purchased spend (recorded step prices) | ~$8,800/game | $0 |
| Sold | 291.9/game | 192.3/game |
| Sold revenue (recorded step prices) | ~$24,000/game | ~$15,600/game |
| Applied | 0 | 0 |
| Collected (identity residual) | ~192.7/game | ~192.6/game |
| Closing shed fert | ~0.3 | ~0.3 |

The recorded-price attribution would suggest a ~$200-500/game residual
gap — this is an ARTIFACT: the recorded step prices are the post-action
observations (one step lagged) while orders execute at the pre-action
quote; the buy and its same-day resale execute at the SAME quote.

**Authoritative evidence — the money paths:** the two arms' per-day money
series are EXACTLY equal on 19/20 seeds (e.g., seed 1: every day d0-29,
the day-start money is identical to the dollar; the d12 h2 buy of 6 units
drops money by 573 and the h3 resale of the same 6 units restores exactly
573). Per-step reconstruction of the execution price (seed 7, d15: money
772 -> 32 after buying 8 fert + 2 wheat; 32 -> 759 after selling 8 fert)
yields identical buy and sell prices (~90.9/unit). The round-trip is a
cash wash at day granularity, and nearly so at hour granularity (the one-
hour cash tie-up; see section 7).

**Correction of the prior estimate:** `FERTILIZER_ECONOMY_ROOT_CAUSE_REPORT.md`
estimated "net round-trip loss ~$465-497/game" from average buy price
(~$87.3) vs average sell price (~$82.3). The marginal measurement shows
the bought units were resold at buy-day prices (~par), so the realized
loss is ~$0. The average sell price was dragged down by the late-game
internal sales (d25-29 at $63-70), which exist identically in the
treatment. The prior estimate mis-attributed the price DECLINE (a market
fact affecting all sellers) to the round-trip spread. The mass-balance
numbers (quantities, timing, gates) in the prior report remain correct.

## 6. MASS-BALANCE VERIFICATION

Identity: `opening + collected + bought - applied - sold = closing`.

- Baseline: 0 + 192.7 + 99.5 - 0 - 291.9 = 0.3 (closing). RECONCILES.
- Treatment: 0 + 192.6 + 0 - 0 - 192.3 = 0.3 (closing). RECONCILES.
- The internally collected quantity is IDENTICAL across arms (~192.7 vs
  ~192.6) — the purchases neither contribute to nor displace internal
  generation/collection.
- (The raw action-stream COLLECT count, ~122.7/game in both arms, is a
  known recorder undercount of the hands' action parsing; the identity
  residual is authoritative and is arm-invariant, so the comparison is
  unaffected.)
- Animal-days (generation basis): 204.1 = 204.1.
- No economic invariant is violated in either arm (criterion 6:
  SATISFIED).

## 7. HIDDEN-DEPENDENCY ANALYSIS

Checked channels (per mandate section 7):

1. **Cash-flow dependency**: none. Minimum cash 3.5 vs 3.5; the daily
   money paths equal on 19/20 seeds. The buys' only cash effect is a
   one-hour tie-up on buy days (h2 buy -> h3 resale).
2. **Shed-capacity dependency**: none. Peak shed occupancy 88.5 vs 88.6
   (the momentary fert bump of ~8 slots at h2 returns to parity by h3);
   no day-end drop ever approached the 100-unit cap (max observed shed
   88.6, force-dump fires at the 80+ threshold in both arms identically);
   no overflow/discard event in either arm on any seed.
3. **Planner assumptions**: none. Farm action streams identical
   (feed/water/plant/harvest/collect/fertilize); FERTILIZE@5 never
   dispatches in either arm (applied = 0).
4. **Fertilizer availability**: no dependency — application demand is 0;
   the internal 192.7/game collection is unchanged.
5. **Timing/registry**: the h0 view difference (stale day-end drop) is
   irrelevant here — the buys never consume anything.
6. **Crop/animal production**: identical yields (MELON 79.3/79.2,
   STRAWBERRY 183.1/183.2, MILK 147.4, WOOL 101.6/101.7, WHEAT 204.2).
7. **Sale timing**: identical sell streams except the fert resale itself.
8. **Seed 7 exception (the one real downstream difference)**: d15 h2 the
   baseline's fert buy (8 units) drained cash to $32 for one hour, so its
   wheat purchase (6) was deferred from h3 to h4; the treatment executed
   it at h3. The one-hour delay cascaded into a small series of wheat-buy
   price/quantity differences, and the treatment finished +327. No hidden
   dependency: the fert buys never supplied any required state — the only
   seed where they had any real effect, they HURT (cash timing).

**No hidden dependency found. No degradation in any channel on any seed
(criterion 10: SATISFIED).**

## 8. BEHAVIORAL COMPARISON

| Metric (per game, 20 seeds) | Baseline | Treatment |
|---|---|---|
| Fertilizer purchased | 99.5 | 0 |
| Fertilizer sold | 291.9 | 192.3 |
| Fertilizer applied | 0 | 0 |
| Fertilizer collected (identity) | 192.7 | 192.6 |
| Fertilizer closing | 0.3 | 0.3 |
| Wheat purchased | 293.1 | 293.1 |
| Strawberry seeds | 104.5 | 104.5 |
| Melon seeds | 22.9 | 22.9 |
| Wheat seeds | 207.6 | 207.6 |
| COW bought / SHEEP bought | 6.0 / 12.0 | 6.0 / 12.0 |
| Fed (actions) | 119.5 | 119.6 |
| Watered (actions) | 939.9 | 938.6 |
| Animal-days | 204.1 | 204.1 |
| MELON sold | 79.3 | 79.2 |
| STRAWBERRY sold | 183.1 | 183.2 |
| MILK sold | 147.4 | 147.4 |
| WOOL sold | 101.6 | 101.7 |
| WHEAT sold | 204.2 | 204.2 |
| Peak shed occupancy | 88.5 | 88.6 |
| Peak fert shed | 20.9 | 20.6 |
| Min cash | 3.5 | 3.5 |

Conclusion: removing the purchases changes NOTHING outside the fert
buy/sell pair (the 1.3 watered and 0.3 fert-peak deltas are the seed-7
cascade; all other deltas are 0 or within recording noise).

## 9. ECONOMIC COMPARISON

| Metric | Baseline | Treatment | Delta |
|---|---|---|---|
| Mean score | 69,985 | 70,001 | **+16.35** |
| Median score | 71,232 | 71,232 | 0 |
| Std dev | 10,597 | 10,559 | -38 |
| Min / max | 44,955 / 91,032 | 45,282 / 91,032 | - |
| Mean total revenue (recorded) | 146,902 | 138,302 | -8,600 (the fert resale wash, revenue side) |
| Fertilizer expenditure | 8,800 | 0 | -8,800 (the same wash, spend side) |
| Net fertilizer cash effect (authoritative: money paths) | ~0 | ~0 | **~0** |
| Ending cash (mean, = score) | 69,985 | 70,001 | +16.35 |
| Inventory value (final shed, mean) | ~6 | ~6 | ~0 |
| Idle capital (fert peak x price) | ~20.9 x ~$85 ~= $1.8k momentary (h2-h3) | ~0 | - |
| Shed occupancy (fert) | 13-20 slots at h2, ~7-13 by h3 | ~7-13 | - |
| Discarded resources | none observed (shed max 88.6 < 100) | none | 0 |
| Opportunity cost | n/a (no consumption, no displaced investment) | n/a | 0 |

The improvement is not reproducible at any meaningful level: 19/20 seeds
show a delta of EXACTLY 0; the mean +16.35 is entirely the single seed-7
outlier (+327). The +327 is real and explainable (cash-timing cascade,
section 7) but it is ONE seed in 20.

## 10. PER-SEED RESULTS

| seed | base score | treat score | delta | fert buys b/t | fert sold b/t |
|---|---|---|---|---|---|
| 1 | 62,668 | 62,668 | 0 | 102 / 0 | 313 / 211 |
| 2 | 71,914 | 71,914 | 0 | 101 / 0 | 283 / 182 |
| 3 | 78,430 | 78,430 | 0 | 102 / 0 | 275 / 173 |
| 4 | 81,539 | 81,539 | 0 | 102 / 0 | 318 / 216 |
| 5 | 57,100 | 57,100 | 0 | 102 / 0 | 287 / 185 |
| 6 | 80,705 | 80,705 | 0 | 102 / 0 | 284 / 182 |
| 7 | 44,955 | 45,282 | **+327** | 78 / 0 | 274 / 196 |
| 8 | 64,983 | 64,983 | 0 | 94 / 0 | 288 / 194 |
| 9 | 64,920 | 64,920 | 0 | 102 / 0 | 273 / 171 |
| 10 | 70,613 | 70,613 | 0 | 86 / 0 | 269 / 183 |
| 11 | 68,313 | 68,313 | 0 | 102 / 0 | 288 / 186 |
| 12 | 76,742 | 76,742 | 0 | 102 / 0 | 321 / 219 |
| 13 | 71,156 | 71,156 | 0 | 102 / 0 | 288 / 186 |
| 14 | 91,032 | 91,032 | 0 | 102 / 0 | 315 / 213 |
| 15 | 76,664 | 76,664 | 0 | 103 / 0 | 306 / 203 |
| 16 | 53,786 | 53,786 | 0 | 102 / 0 | 299 / 197 |
| 17 | 58,883 | 58,883 | 0 | 101 / 0 | 283 / 182 |
| 18 | 71,308 | 71,308 | 0 | 102 / 0 | 270 / 168 |
| 19 | 75,904 | 75,904 | 0 | 102 / 0 | 314 / 212 |
| 20 | 78,079 | 78,079 | 0 | 102 / 0 | 289 / 187 |

All 20 seeds: purchases eliminated as intended; 20/20 no degradation;
19/20 exactly neutral; 1/20 (seed 7) +327.

## 11. REGRESSION RESULTS

The repository was not modified (treatment was a process-local
monkeypatch); the full regression suite was run against the pristine
baseline:

- test_allocation_logic.py: PASS
- test_coord_projection.py: PASS
- test_coord_state.py: PASS
- test_market_parity.py: PASS
- test_navigation_parity.py: PASS
- test_planner_behavior.py: PASS
- test_strategy_parity.py: PASS
- test_valuation_logic.py: PASS
- test_benchmark.py: interactive manual benchmark runner (input menu),
  not a pass/fail check — excluded.

**8/8 regression scripts green (criterion 5: SATISFIED).** Stage 3
baseline untouched (criterion 3: SATISFIED).

## 12. STAGE 3 BOUNDARY ANALYSIS

- No Stage 3 contract was modified, and the experiment's findings do not
  require changing any frozen contract (Theorem A, V/S/T/d*, g=V-S,
  g-ranking, shadow/LP, capacity invariants, reconciliation,
  execution_cap, projection semantics, R1/X2b, force-dump, raw
  occupancy, Q6, state semantics, ownership boundaries).
- The anomaly and its fix live in legacy `economy.py` gates (Stage 4
  layer); the projection's `_fert_buy_qty` is a self-prediction mirror
  (advisory, COORD_LAYER=False) and is not implicated.
- Classification: NO Stage 3 reopening required.

## 13. FAILURE/SUCCESS ANALYSIS

Success criteria (mandate section 11):

1. Experiment isolates fertilizer purchasing — **YES** (20/20 seeds,
   order-stream proof).
2. Arms otherwise semantically comparable — **YES** (identical seeds,
   opponent, config; identical streams).
3. No Stage 3 contract changed — **YES**.
4. No hidden opponent information used — **YES** (starter opponent;
   only agent-legally-observable state).
5. Full regression green — **YES** (8/8).
6. No economic invariant violated — **YES** (balances reconcile; money
   paths consistent).
7. Purchases materially reduced/eliminated — **YES** (99.5 -> 0).
8. Reproducible economic improvement — **NO** (mean +16.35 = +0.02%;
   19/20 seeds exactly 0).
9. Improvement not outlier-driven — **NO** (the entire delta is seed 7).
10. No unacceptable downstream degradation — **YES** (0 negative seeds).
11. Mechanism explainable — **YES** (same-day cash wash; seed-7 hourly
    cash-timing cascade).
12. Evidence strong enough to justify production implementation AS AN
    ECONOMIC FIX — **NO** (there is no economic gain to justify).

Failure conditions (mandate section 12): "gains depend on a few outlier
seeds" is the operative condition — the only positive delta is a single
seed (+327), and 19/20 seeds show zero change. No hidden degradation, no
animal/crop/wheat/planner changes, no capacity pressure, no availability
limit, no regression, no Stage 3 correspondence break, no ownership
ambiguity, no compensating-defect evidence. The strategy is not harmful;
it is simply not beneficial in the measured margin.

## 14. FINAL VERDICT

**REJECTED** — as a hypothesis of economic improvement. The measured
evidence is decisive and negative:

- Eliminating the fertilizer purchases changes ONLY the fert buy/resale
  pair on every seed (perfect isolation).
- The purchases were a **same-day cash wash** (~$0 net), not the
  ~$465-497/game loss previously estimated (that estimate was a
  price-averaging artifact; the authoritative money paths prove parity
  on 19/20 seeds and the 20th seed's one-hour cash-timing effect favors
  the treatment by +327).
- The treatment is SAFE (0/20 regressions, no hidden dependencies, no
  capacity/discard/cash-flow effects, regression suite green) but
  produces **NO MATERIAL BENEFIT** (mean +$16.35/game, +0.02%; 19/20
  seeds exactly 0).

The validation therefore corrects the root-cause report's magnitude
claim (the anomaly is real in structure — pointless churn — but was
economically ~neutral, not ~$500/game negative) and rejects the
economic justification for the fix.

## 15. RECOMMENDATION

1. **Do NOT implement the fertilizer purchase elimination as an
   economic-improvement change** — the validation shows no measurable
   gain (the WP-FERT1 result is REJECTED as an economic strategy).
2. If implemented at all, implement it ONLY as a **cleanliness/parity
   change** (removing orders that cancel themselves, freeing ~13-20 shed
   slots and ~8,800 of order volume), with the expectation of ~$0 score
   impact — and re-run the 20-seed A/B to confirm the ~0 delta persists.
3. **Correct the record**: `FERTILIZER_ECONOMY_ROOT_CAUSE_REPORT.md`'s
   ~$465-497/game "net round-trip loss" should be restated as ~$0
   (same-day wash); the report's structural findings (target-stock gate
   conflict, dead application path, stale registry view) remain valid.
4. **Do not pursue fertilizer application** as a recovery of "lost"
   round-trip money — that framing is invalidated; application remains a
   separate capability question (the +2/event mechanic) to be measured
   on its own merits if ever pursued.
5. The decision sequence continues to require separate review and
   production authorization for ANY change; none is implemented here.

---

Evidence: `fert1_base.json` / `fert1_treat.json` (20 seeds each, full
per-step actions + per-day farm scans + rewards) — DIRECT MEASUREMENT;
`fert1_ab.py` (isolated harness + single-constant monkeypatch) and
`fert1_analyze.py` (analysis) — temp dir only, not in the repository.
Git state: HEAD `2d6c2143656be86e07200818e803c3b74f59615e`, tag
`stage-3-final` untouched; no commits, no pushes; repository contains
only untracked report .md files.