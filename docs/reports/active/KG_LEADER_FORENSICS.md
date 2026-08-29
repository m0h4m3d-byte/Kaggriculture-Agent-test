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
money, and the leaderboard score is a *different* number (leader 3111.4 vs our
best 674.0 = 4.6x on the board; this episode pair is 1.56x in money). The 4.6x
claim in AI_CONTEXT refers to the board score; the behavioral deltas below are
measured on raw money in these two specific episodes and are directionally
informative, not a proof of a 4.6x money gap.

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
- Market laws (docs/overview.txt): premium goods (base>100: MELON/STRAWBERRY/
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