# KG LEADER FORENSICS — Replay Deep-Dive vs Our v20 Agent (2026-08-29)

> Owner-decision input. Read-only forensic analysis; NO src/ changes and NO
> upload were made (rule 9). Artifacts: `tools/out/_forensic_leader.txt`,
> `tools/out/_forensic_ours.txt`, `tools/kg_replay_forensic.py`.

## 1. Sources

| role | episode | teams | seed | final reward |
|---|---|---|---|---|
| Leader pair | 101126945 | Ryo Hasegawa (105,860) vs Crop Dusta (101,181) | 913,832,730 | ~105.9k / ~101.2k |
| Our v20 pair | 101133799 | M0h4m3d-Byte (67,675) vs syunsuke (77,160) | 567,213,646 | ~67.7k / ~77.2k |

Both pulled via `kaggle competitions replay <id>` (official Kaggle replay store).
Extractor: `tools/kg_replay_forensic.py` — per-day ledger of money/unlock/hire/
plants/field-ops/market-orders for BOTH seats.

**Scale caveat (honesty first):** the replay `reward` field equals end-of-game
money, and the leaderboard score is a *different* number (leader 3111.4 at
analysis time, 3021.4 on the 2026-08-29 refresh - scores decay; our best
674.0 ≈ 4.5-4.6x gap on the board; this episode pair is 1.56x in money). The
4.6x claim in AI_CONTEXT refers to the board score; the behavioral deltas
below are measured on raw money in these two specific episodes and are
directionally informative, not a proof of a 4.6x money gap.

## 2. Head-to-head (key days)

| day | Ryo money | our money | Ryo plants | our plants |
|---|---|---|---|---|
| 0 | 138 | 22 | 11 MELON + 6 WHEAT, 4 pastures, 5 hires, 2COW+2SHEEP | 12 MELON + 8 WHEAT, 6 pastures, 3 hires, 2COW+2SHEEP |
| 5 | 182 | 26 | +10 WHEAT, unlock→2 quadrants | +5 WHEAT |
| 6 | 1,382 | 2,182 | sell fert 6 + wool 10 | sell fert 5 + wool 10 (WE LEAD d6) |
| 10 | **13,176** | 230 | **SELL MELON 66 @ peak (~230-267)** | sells 25 MELON only on d11 |
| 11 | 13,909 | 5,135 | steady wheat replant | d11 mass STRAWBERRY:65 |
| 15 | 23,695 | 7,677 | 17 fert + 18 milk + 20 wool + WHEAT 9 | slow strawberry cadence |
| 18 | 37,518 | 18,008 | milk/wool/berry continuous | first big milk sell d18 (39) |
| 20 | 50,706 | — | — | — |
| 29 | 105,860 | 67,675 | TOMATO:56 + WHEAT:81 liquidation | fertilizer/wool dribble |

## 3. Structural deltas (measured, ranked by $ impact in these games)

### D1 — Ready-wheat dependency: 69 vs 310 BUY_PRODUCT:WHEAT  <- biggest leak
### D2 — Animal fleet + care intensity: 12 vs 9 animals
- Leader: 6 COW + 6 SHEEP; ours: 6 COW + 3 SHEEP (P4_V2A caps herd at 8 in
  no-YARN worlds — this world IS no-YARN: no YARN_STORE on our shop list).
- Feed/care volume: leader feed 265 + care 239; ours feed 207 + care 210 —
  with MORE animals, leader still over-cares; ours under-feeds vs its fleet.
- With wool and milk at END-WORLD highs in our game (WOOL 247, MILK 236 at d29),
  the missed marginal units would have been the highest-priced in our sample.
- IMPORTANT: `KAGG_WOOL_HERD_BOOST` (the direct "raise cap 8→12" flag) was
  gated RED on both tiers (V19 STEP 2). The lever here is NOT sheep count
  alone; it is the cash/food flow that can support a bigger fleet — which
  points back to D1 (self-wheat) + fert economics. Do NOT re-propose the boost.

### D3 — Sell timing: one big batch at the price peak vs dribble into the crash
- Leader sold **66 MELON in a single day** (d10) at ~230-267 → the $2k→$13k
  jump. Our agent dribbled 25/30/5/25/10 units across d11-19 and then watched
  MELON crash to $4 (d24) in our world — a catastrophic net loser (~46 MELON
  seeds = $3,680 spent for near-zero late yield).
- Leader also batch-sells STRAWBERRY (281 units) during its 159-223 price band
  and liquidates WHEAT 328 + TOMATO at the end (d28-29, see D4).
- Market laws (docs/overview/overview.txt): premium goods (base>100: MELON/STRAWBERRY/
  MILK/WOOL) have above_target>1 → gluts drive them to the $1 floor hard.
  Batching at the day-peak is exactly the anti-dribble the price physics reward.
- This is the re-spec of V18_PLUS req1 (peak-sell). The V18_PLUS precedent
  failed because its gate fired against a holding MILK bull in KAWASHIGI worlds
  (s14 -13.4k). The re-spec must carry that lesson as a hard requirement.

### D4 — Late-game economy: TOMATO + second STRAWBERRY wave — ours runs DRY
- Leader and opponent BOTH bought TOMATO seeds (8 and 18) in d15-16 and cashed
  51 (Ryo) / 117 (Crop Dusta) units at ~$75-85 in d25-29 → **$3-9k** late ketch.
- TOMATO price in BOTH worlds trended UP monotonically (60→63→68→75→85 / 61…
  84) once shops unlocked ~d12-18 — the late crop is a demand-pull play.
- Our seed_plan has NO TOMATO and NO CARROT at all (PLAN + seed_plan =
  WHEAT/MELON/STRAWBERRY only). Our agent also stops planting after d15 and
  fields sit idle d20-29 while leader replants WHEAT into d26 (9/day).
- Our strawberry cohort is massed (65 plants on d11) vs leader's spread cadence
  (2@d4 … 13@d11) — consistent with our 154 yield off 96 plants vs leader's
  281 off 36 plants: cohort TIMING (and ongoing-care) beats sheer count.
  (Do NOT relaunch B3 "strawberry harvest priority" — rejected; the untested
  angle is cohort SPREAD/timing.)

### D5 — Land: 4th quadrant bought but dead
- Ours unlocks 100 tiles (4 quadrants, BUY_LAND=3 → $1k+2k+4k = $7k) yet rarely
  exceeds ~12 plantas/day; the d12 4th-quadrant $4,000 buy sits idle vs leader
  staying at 75 tiles and farming them densely. V18_PLUS req3 proposed a d15
  cap; that flag is permanently closed — but the baseline still over-pays for
  quadrant 4 in worlds where the extra land never repays.

## 4. What is NOT the gap (all already true in our baseline)
- Day-0 posture: agent builds pastures (6), buys 2COW+2SHEEP, hires workers,
  plants melon/wheat, buys ready wheat — mirrors the leader's opening.
- Workforce: our hires reach 12-13 by d10 and hold; the 58% movement-waste
  finding and worker-specialisation verdicts are closed (Phase 6 reverted).
- Milk/wool adaptive sell & sentinel (v18 shipped) are already live.

## 5. Bottom line for the owner
The 4.6x board gap decomposes into three testable policy families with
measured evidence in this single pair:
1. **Self-wheat supply loop** (D1) — biggest measured leak (~$7-9k/pair).
2. **Peak-batch sells that never break the bull hold** (D3) — re-spec of the
   one closed flag whose lesson is now explicit.
3. **Late tomato + spaced berry cohorts** (D4) — the empty endgame economy
   (~$3-9k/pair) — novel angle, no prior gate touched it.
Land cost (D5) is a knob, not a strategy. Animal-fleet expansion (D2) was
already gated RED; fold its financing into #1, never into a herd flag.

Next step: owner selects which family(ies) to pursue; each becomes a new
default-OFF `KAGG_*` flag behind the standard p30 paired A/B + hard-reality
gate before any promotion/upload.
- Our agent bought **310** ready wheat units (~ $9-10k at ~$30 avg); leader **69**.
- Leader instead grew wheat: WHEAT seeds 144 (harvest 328) vs our 96 seeds.
- BUY_PRODUCT is quoted at post-buy inventory and wheat is the feeder input
  (feed + fert + brunch recipes); buying it is a permanent margin leak and it
  produces nothing. Self-grown wheat ALSO banks fertilizer: COLLECT_FERTILIZER
  267 (leader) vs 203 (ours), sold 188 vs 203 fert at often high early prices.
- Estimated avoidable gap this pair: **~$7-9k** (buy-vs-grow delta + fert).
- Our P30 baseline already plants ~8 wheat/day; leader plants ~8-10/day but for
  a longer window (d16-26 continuous replant vs our stall ~d15).

## 6. 2026-08-29 REFRESH — new #1 episode 102161315 (Crop Dusta vs Milan Leonard)

Pulled live via `kaggle competitions team-submissions 16714457` → `episodes
55829779` → `replay 102161315`. (`logs` returns HTTP 403 for opponent seats —
owner-only — but the replay JSON carries every action, so nothing is lost.)

| role | episode | teams | seed | final money |
|---|---|---|---|---|
| #1 vs #2 pair | 102161315 | Crop Dusta (86,431) vs Milan Leonard (93,357) | 1,125,041,264 | 86.4k / 93.4k |

Board context at pull time: #1 Crop Dusta 3021.4 (sub 55829779, 2026-08-28),
#2 Milan Leonard 3009.5, our M0h4m3d-Byte 682.2 (rank 3750, 2026-08-28) →
4.43x. NOTE: Milan out-earned Crop Dusta in THIS pair; the board is a
multi-episode average — both seats play the same archetype, which is the point.

Full per-day ledger: `tools/out/_forensic_leader2.txt`; replay JSON:
`tools/out/kg_ep102161315/episode-102161315-replay.json`.

### The #1 playbook (30-day measured constants, both seats)
1. **Hiring cadence is the engine**: HIRE total 293 (CD) / 276 (Milan) ≈
   9-12/day sustained from d0; land ladders 25→50 (d5) →75 (d8), BUY_LAND=2
   total, then capex STOPS — everything after d8 is labor, not land.
2. **Wheat throughput is the #1 revenue line**: CD sells 965 WHEAT and
   prod-buys 456 (Milan 382/124) — buy-ready-wheat is a *conversion/trading*
   lever here (feed 14 animals → milk/eggs + shop sales), NOT the pure leak
   D1 implied from the older pair. The constant is volume + replant to d26.
3. **Sell every day, 6-7 lines in parallel**: from d16 the daily SELL block is
   WHEAT + STRAWBERRY + MILK + EGG + WOOL + FERTILIZER (+CARROT at the end) —
   inventory is never held overnight; the only "batch" is waiting for the
   day's price peak inside a commodity's window.
4. **Commodity windows are respected, not fought**: MELON only inside the
   250-267 window (12 seeds, 72 sold, zero after the d12 crash to 91); WOOL
   dumped before the d18 collapse to $1 (90 units, none after); MILK heavy at
   the endgame V (d27 SELL MILK:40 into the 186→227 spike, 24 more on d29).
5. **Fertilizer is a surplus business**: collect_fertilizer 313 → 152 sold
   (Milan 299 → 282) at the 100→25 declining price; applying (161 CD / 40
   Milan) is capped at what ready crops actually absorb.
6. **d29 total liquidation**: no planting, no hiring, harvest 22, then
   SELL WHEAT:86 + MILK:24 + everything else including the herd. End money IS
   the score.
7. **NO TOMATO in this pair** despite 60→137 price rise — the wheat engine
   outcompeted it for labor. (D4's tomato wave was the OLD pair's leader
   habit; treat tomato as opportunistic, not mandatory.)

### Market price trajectory (day-start, this seed)
WHEAT 25→30→40→40→42→37 · MELON 250→267→169→91→106→118 · STRAWBERRY
120→161→188→195→76→141 · MILK 160→181→103→78→186→227 · WOOL 200→217→137→5→1→1
· FERTILIZER 100→91→74→55→39→25 · EGG 50→51→56→61→65→68 · TOMATO 60→…→137.
Shops: BRUNCH_SPOT+BAKERY (d6) → +PIZZA_SHOP (d12) → +SMOOTHIE_SHOP (d18).

### What this changes in the gap math
- The board gap (4.43x) still decomposes into the D1/D3/D4 families, but the
  NEW pair revises D1: ready-wheat BUY is neutral-to-positive when converted
  (animals/shops) — our leak was buying WITHOUT conversion+volume. Our v20
  sold a fraction of the leaders' 965/382 wheat volume.
- Our hire cadence and d29 liquidation remain the two cheapest behavioral
  copies: 9-12 hires/day sustained, and a hard "sell everything on d29" rule
  (our agent historically holds herd+inventory to the whistle).
- C2 PEAK BATCH SELL (`src/economy.py`, default OFF) is directly validated by
  rules 3+4; its hard-gate CSV is `tools/out/reality_peak_batch_sell_hard.csv`.

Artifact note: `tools/out/_forensic_leader2.txt` is UTF-8 (regenerated with
`python tools/kg_replay_forensic.py <replay.json> | Out-File ... -Encoding utf8`).
## 7. 2026-08-29 OWNER DECISION — DOCS-ONLY ROUND + NEXT-ROUND PRIORITIES

Decision (owner, after sections 5-6): **no src/ work, no packaging, no upload
(rule 9)** — this round is documentation and priority-setting only. The
corrections below and the ladder are the round's deliverable.

### Concept corrections forced by the two-pair evidence
1. **D1 revised** — ready-wheat BUY is a conversion/trading lever (CD 456,
   Milan 124, both profitable), not the leak C1 assumed. Our real wheat gap is
   volume + replant horizon (leaders: 965/382 sold, replant to d26 vs our
   ~d15 stall).
2. **C2 split** — the principle (sell at the day peak inside a commodity
   window) is validated by both seats; the peak-retreat DUMP mechanism was the
   failure (seed-variance coin-flip: pooled mean -$1,268, worst -$8,910). Any
   successor must be day-anchored staged exits.
3. **C3 downgraded** — the new pair planted ZERO tomato (60→137 rise ignored;
   wheat engine outcompeted it for labor) while the old pair's leader ran a
   profitable tomato wave and the new pair used CARROT d25-26 instead. Late
   crops are CONDITIONAL on idle labor, never a calendar obligation.

### Next-round priority ladder (cheapest first; one flag per gate)
Bars: p30 paired A/B (mean >= +$500, worst >= -$2k) then
`tools/reality_gate_hard.py` on hostile cluster {8,12,13,14,20,23},
server-hinge ON. Full text: AI_CONTEXT.md "NEXT-ROUND PRIORITY LADDER".

| # | line | status | evidence anchor |
|---|---|---|---|
| 1 | `KAGG_CAPEX_STOP_D8` | built flag-OFF; p30 RED (+$414) BUT **reality-hard +$3,003 (8/12, worst -$5,505)** → **reality-endorsed conditional** | const 1: BUY_LAND=2, capex stops after d8 — the ONLY candidate whose leader constant the hostile layer rewards (REALITY_HARD_GATE 2026-08-31) |
| 2 | `KAGG_D29_LIQUIDATE` | **PROMOTED** (§13.2, default ON) | const 6: total d29 liquidation; p30 +$1,945 / hard KAWASHIGI +$2,381 / Ryo +$1,601 |
| 3 | promote `KAGG_SENTINEL_MELON_FLOOR` | built flag-OFF; p30 RED (3/29, +$1,838); reality-hard $0/12 **inert** (no melon-crash world in cluster) — dormant | const 4: zero melon buys after the d12 crash |
| 4 | hiring-model measurement | measure-only, no code | 276-294 HIRE orders (~9-12/day) vs our 12-13 stock by d10 — live-env worker mechanics unmeasured |
| 5 | `KAGG_WHEAT_THROUGHPUT` (D1-revised) | built flag-OFF; **RED BOTH layers** (-$652 p30 / -$639 reality, 0/12) — CLOSED as default | const 2: volume + replant to d26; the gap is a design problem, not a knob |
| 6 | C3 re-spec (conditional late crop) | not built | old pair tomato / new pair carrot — both conditional on idle labor |
| 7 | C2 successor (staged exits) | parked, last resort | rules 3+4 validated; mechanism must not be a retreat dump |

Standing caveats: herd/wool flags permanently RED (financing lever, not herd);
post-clone-deletion hard gates run scripted fallbacks (paired same-seed deltas
remain internally valid, absolute ladder realism weaker). Repo state at
decision time: 69 tests green, main ahead of origin by 2 (C2 verdict + gate
fix), nothing uploaded.

## 8. 2026-08-31 REFRESH — NEW #1 "A Poor Vul" (2914.9), TOP-3 CONVERGENCE

Pulled live: `team-submissions 16656514` → `episodes 55895152` → replays
**103770498** (Vul $127,865 vs Yusuke Hayashi $99,938; hot end-world) and
**103743661** (tiki tiki tiki $64,126 vs Vul $66,964; hostile world —
FERTILIZER $1 / MILK $19 / STRAWBERRY $9 late). Extractors:
`tools/kg_replay_forensic.py` (+ per-day ledgers `tools/out/_forensic_vul_1/2.txt`)
and NEW `tools/kg_move_stats.py` (`tools/out/_kg_move_stats.txt`).

### The meta is now ONE playbook
#1 (A Poor Vul) and #2 (tiki tiki tiki) are behaviorally the same bot — per-day
schedules and season totals nearly identical (seeds 187W/12M/44S; COW9+SHEEP5;
sells FERT 326 / MILK 270 / MELON 72 / STRAW 269; HIRE 290; BUY_LAND 2 at d6+d11);
#3 Yusuke matches the shape. All V19-STEP-4 measured constants (§3/§6) survive on
the new #1, including the melon single-batch dump (60 units d10 + 12 d11, zero
melon buys after) and the d29 wheat dump (88-112 units).

### Movement gap quantified (vs our v20 pair, ep101133799)
| seat | moves | tile_ops | ops/move | move% | money |
|---|---|---|---|---|---|
| A Poor Vul | 3,465 / 3,474 | 3,278 / 3,276 | 0.95 / 0.94 | 47.7% / 47.8% | $127,865 / $66,964 |
| Yusuke / tiki / Milan | 2,963 / 3,145 / 2,988 | 3,084 / 3,230 / 3,026 | 1.04 / 1.03 / 1.01 | 43-43% | $99.9k / $64.1k / $93.4k |
| Crop Dusta | 3,953 | 3,136 | 0.79 | 53.8% | $86,431 |
| **WE (v20)** | **4,060** | **2,616** | **0.64** | **58.4%** | **$67,675** |

We make the MOST moves and the FEWEST productive ops; our pickup count (343 vs
elite 114-184) is the shed-logistics churn fingerprint, matching the local
move_audit ping-pong/phantom findings. HIRE and WATER gaps are CLOSED (311 vs
~290; 1,043 vs ~1,150); the remaining ladder is unchanged from §7 with
MELON_FLOOR promotion as the cheapest next step.
