# NEXT COMPETITIVE BOTTLENECK ANALYSIS — V2

Status: DISCOVERY AND RANKING ONLY. No implementation. No validation experiment was run.
Evidence base: 20-seed full action streams + per-hour prices + per-day farm tile scans (`fert1_base.json`), re-derived market-inventory reconstruction from env price mechanics, and direct env-source verification of market and production rules.
Baseline: commit `2d6c2143656be86e07200818e803c3b74f59615e` (tag `stage-3-final`), CRIT 5.46, Stage 3 CLOSED, 20-seed starter mean 69,985 (median 71,232, min 44,955 seed 7, max 91,032 seed 14).

---

## 1. Executive Summary

Five genuinely new findings emerge from the richer evidence:

1. **SHEEP OVER-BUY vs PLACEMENT STALL (new, structural, highest confidence).** The agent buys 12 sheep but places only ~4.2; ~5.5–7.7 sit in the shed from day 14–20 onward and ~2.25 per game eventually escape for lack of feed. The dead capital is ~$2,800–3,850/game, the unplaced animals occupy ~8–9% of the shed (a direct contributor to 26 of the 29 force-dump events), and the escaped sheep cost another ~$1,100–2,000. Estimated marginal: **+$3,000–4,500/game**.
2. **STRAWBERRY EARLY-SALE PRICE LOSS (new measurement, timing class).** The first strawberry mass (d13, ~86 units) realizes ~$181–194 while the same product sells for ~$233 at the end of the season. Estimated theoretical marginal: **+$2,000–4,500/game**. This is a timing change and carries the WP3-A systemic-risk class.
3. **ANIMAL ESCAPES via feed starvation of sheep (new).** The cows are fed first (~100% of feed days), sheep ~32%; ~2.25 sheep/game escape (bought 12 − placed 4.2 − shed 5.55 = 2.25). Secondary to candidate 1; the sheep over-buy both creates the demand and the feed dilution. Marginal **+$1,100–2,000/game** if the sheep herd is reduced.
4. **MELON HOLD-TO-NEXT-MORNING (v1 C2, revised).** The v1 "+$17.7/unit morning-reset gap" was overstated: the recorded fill prices are post-dump levels, not realized prices. The true realized gap (morning quote vs realized dump average) is **~$8–12/unit**, total ~$2,700–4,100/game. This is the WP3-A class (intraday timing, market-state-dependent) and remains **not recommended** as an implementation without a controlled validation, per the WP3-A precedent.
5. **MELON PLAN-SIZE MARGINAL (C6 confirmation).** Melon's end-of-season marginal price is ~$217–229 vs strawberry ~$233 and milk ~$245–253. The melon block's last units are the weakest producers; reallocation value is small: **+$80–320/game**.

Negative findings that close previously open hypotheses: the animal production cap (`max_held`) never binds at a production moment (clamp loss = 0); idle labor is NOT a bottleneck (~1 idle hand-step/game/day); cash starvation at d6–10 does not throttle production (demoted); weed deaths = 0; wheat intraday timing is structurally ~$0.

**Ranking (for controlled validation, in order):**
1. Sheep over-buy / placement-stall block (buy-gate or herd-size patch) — structural, isolatable.
2. Strawberry planting/harvest timing shift — high marginal, timing-class risk.
3. Feed-buffer / sheep-starvation escapes — overlaps #1; standalone only if #1 is declined.
4. Melon hold-to-morning — WP3-A class; only via a controlled validation with closure wrapper.

---

## 2. Baseline and Evidence Base

- Baseline: Stage 3 final, CRIT 5.46, 20/20 wins vs starter, mean 69,985 / median 71,232.
- New evidence: `fert1_base.json` (20 seeds, ~14,400 steps each: day/hour, prices, money, shed, seeds, full farmer+hands+market action streams, hires; per-day tile scans; rewards).
- Env source re-read for: market price model (`market_price`, `_refresh_prices`, `_commit_unit`, `_process_market`), animal day-end production (`_daily_refresh_animals`), market initialization (`_new_market`, `MARKET_PARAMS`, `MARKET_I0 = 10000`, `PRICE_FLOOR = 1`).
- All measurements are direct reads from the recorded streams or exact inversions of the env price model; no production run was executed, no parameter was changed.

---

## 3. Scope and Method

- Audit domains: resources (mass balance), production (plants/animals), market (price mechanics, timing, self-impact), planning (PLAN constants), economy (gates), coordination (placement/feed/water/harvest scheduling), temporal (price paths by day and hour), competitive (opponent interaction).
- Rules honored: OBSERVED FACT vs INFERENCE vs HYPOTHESIS vs CAUSAL MECHANISM vs VALIDATED OPPORTUNITY are separated; no correlation-as-causation; marginal (not gross) economics; mass balance before claiming waste; no opponent-private information; Stage 3 ownership checks; isolation checks without changing Stage 3 contracts; negative findings and rejected hypotheses documented; no candidate promoted merely on ceiling size.
- Realized prices were reconstructed from money deltas at pure single-sell steps (steps with exactly one SELL order and no other money movement) and cross-checked against the per-unit quote model.

---

## 4. Information-Availability Classification

- A (directly observable by the agent): market prices, own shed/seeds/money, own tile state, own labor.
- B (derivable): own production capacity, mass balances, market equilibrium level and T-slope (invertible from price observations), day-reset behavior.
- C (offline only): opponent action streams, full market inventory trajectory, score paths.
- D (opponent-private, EXCLUDED): the starter's internal strategy, future actions, hidden state. No candidate in this report conditions on D.
- The market-price inversion (recovering market inventory from quoted prices) is B-class; the agent could in principle exploit it, but no candidate requires it as a mechanism — the day-reset is simply visible as the daily h0 price.

---

## 5. Economic System Overview

Revenue drivers per game (from realized sell streams): strawberry ~183 units (~$36–39k, ~40%+ of final money), milk ~147 units (~$31–34k), wool ~102 units (~$20–22k), melon ~79 units (~$19k, ~16%), fertilizer net ~$14–15k, wheat net slightly negative (feed cost). The score = final money; the sheep over-buy ties ~$3,850 of capital in unplaced animals that never convert to money.

---

## 6. Resource Mass Balance (Reconciliation)

- WHEAT: bought 293/game + harvested ~125 ≈ feed 204 + sold 204 + carried ~10; balance check 0.0 on all 20 seeds (previously verified). Feed is a TRUE SHORTAGE that is shortfall-gated and symmetric; no anomaly.
- FERTILIZER: produced ~199 + bought ~99.5 ≈ sold ~292; balanced; the buy path is a same-day wash (WP-FERT1, REJECTED).
- STRAWBERRY: sold 183.1/game ≈ max theoretical production of the 45-plant block (~180). Balanced.
- MELON: sold 79.3/game; production 12 plants × up to 6 = ~72–79. Balanced.
- MILK/WOOL: sold 147.4/101.6 per game vs theoretical cow block (~26/cow, 6 cows) and placed-sheep block (~24/placed sheep, ~4.2 placed). The milk block runs at ~full capacity; the sheep block is limited by PLACEMENT, not production.
- No un-reconciled shortage or waste remains except the sheep over-buy (capital) and the sheep escapes (animals), both fully reconciled by buy−placed−shed−escaped accounting: 12.0 − 4.2 − 5.55 − 2.25 = 0.

---

## 7. Production Capacity Audit

- Labor: ~31.5 idle hand-steps per seed (~1.05/day) → labor is effectively fully utilized; idle labor is NOT a bottleneck (negative finding).
- Land: 10×10, ~100 tiles; crop blocks (wheat 140 cells, strawberry 45, melon 12, tomato 20) plus structures fit; land is not binding.
- Plants: WHEAT (single, max 6), CARROT (unused), TOMATO (unused), STRAWBERRY (max 4, +2 when watered+fertilized), MELON (max 6, single). Production runs at ~full yield (mass balance above); weed deaths = 0.
- Animals: max_held caps (COW 6, SHEEP 6) NEVER bind at a production moment — the morning "cap-days" are pickup artifacts; the true clamp loss is **0** (measured: zero full-overnight cap mornings across all 20 seeds). This closes the earlier cap-loss hypothesis.
- **Placement is the binding animal constraint**: cows ramp to 5.7 placed by d13–14; sheep stall at ~3.5 placed from d12–19 and reach only 4.2 by d29. Buys continue ~1 sheep/day through d19 regardless. (OBSERVED FACT; causal mechanism: buy schedule not gated on placement capacity/labor.)

---

## 8. Market Structure and Price Mechanics (new, verified from env source + data)

- Price model: `price = base ± amp·shape(|inv − I0|)`, `I0 = 10000`, per-item T and shape; `PRICE_FLOOR = 1`. Inventory starts at I0; SELL +1 per unit (price>1), BUY_PRODUCT −1.
- **Per-unit lockstep**: each sell unit is quoted at the current inventory; a dump's own units walk the price down during the step; the recorded fill price is the post-dump level, not the realized average. Realized averages were recovered from money deltas.
- **Day-reset (verified)**: the h0 price each morning returns to the pre-dump level; within-day price impact of the agent's own sells is transient. The melon h0 price is ~248.8 every day d14–23 despite daily dumps depressing intraday quotes to ~232–240. The v1 "morning reset" is real, but the v1 gap magnitude was wrong (see §14).
- Seasonal trends (h0 prices, means): MELON 250 (d0) → 272 (d12) → 245 (d13) → 241–246 (d14–23) → 217–229 (d24–29) — DECAYING; STRAWBERRY 120 → 187 (d13) → 206–220 (d20–23) → 233 (d25–29) — RISING; MILK 160 → 200 (d13) → 243–253 (d20–29) — RISING; WOOL 200 → 215–225 (d10–23) → 178–196 (d24–29) — FALLING at the end.
- Self-suppression per dump (realized vs morning quote): melon ~$10–16/unit; milk ~$7–23/unit; strawberry ~$6–13/unit; wool ~$10–20/unit.
- Realized sell averages (pure sell steps): STRAWBERRY 194.5, MILK 233.0, WOOL 214.9, MELON 256.0 (early season), FERTILIZER 82.8.

---

## 9. Planning Audit

PLAN: COW 6, SHEEP 12, MELON 12, STRAWBERRY 45, WHEAT 140; HIRE_TARGET 12. The sheep component (12) exceeds the realized placement capacity (~4–6) and the feed budget the economy actually allocates (~7 feed-days/day vs ~9.9 animals). The cow block (6) is delivered essentially as planned (5.7 placed, ~full milk). The PLAN itself is a Stage 3 constant; a plan-level patch is a candidate validation, not a Stage 3 reopening.

---

## 10. Economy Audit

- Fertilizer: target-stock buy gate (d10–24, ≤99, cap 8) vs lower sell floor; purchases are a same-day wash (WP-FERT1 REJECTED). Root-cause map (classification A) stands.
- Wheat: shortfall-gated buys, symmetric sell floor; no anomaly.
- Feed allocation: cows fed first (~165 of ~204 feed-days, ~100% of cow need), sheep fed last (~39 of ~122 sheep feed-days, ~32%). The feed reserve (FEED_RESERVE=4) is ~0.4 day of consumption; the wheat pipeline is never short (balance 0.0), so the starvation is an allocation consequence of the oversized sheep herd, not a wheat shortage.
- Animal buys: un-gated on placement capacity; the only economy gate on animal purchases is cash availability.

---

## 11. Coordination Audit (placement, feed, harvest)

- Placement: cows 1→5.7 (d0–14); sheep 1 (d0–8) → 3.5 (d12–19) → 4.2 (d29). The sheep placement stalls while sheep buys continue at ~1/day through d19 (OBSERVED FACT). The stall coincides with the d13+ harvest season (labor saturation); placements never catch up.
- Feed: ~7 fed/day vs ~9.9 animals; sheep starve; ~2.25 sheep/game escape (bought − placed − shed reconciliation).
- Harvest: strawberry first mass sold d13 (~86 units); melon first mass d13 (~76 units); both forced by plant caps, but the strawberry sale lands at the season's low price (see §12).
- Force-dump: 29 events (1.45/game), 26 at d20–25, 1 at d12, 1 at d13, 1 at d27; contents include milk 9–33, strawberry 0–17, melon 0.6–34, WOOL 1–11.5, SHEEP 7.6–9.4, COW 0.4–0.6, plus wheat/fertilizer. The unplaced sheep contribute ~8–9 of the ~80+ shed units that trigger the dump; without them the d20–25 sheds would mostly sit at ~70–77 (below the 80 trigger).

---

## 12. Temporal Analysis

- Strawberry: d13 sale at realized ~181–194 vs d25–29 sales at ~233. The same production sold later would realize materially more. Because production is continuous (cap 4/plant) and shed capacity is 100, the early sale is partly forced; the lever is the planting/harvest schedule shift, which re-times the same ~180 units into higher-priced days (theoretical +$2,000–4,500). This is a TIMING change: it is the WP3-A risk class (systemic interactions with labor/water/fert schedules) and is NOT validated.
- Melon: realized dump average ~235–244 vs next-morning quote ~248.8 (gap ~$8–12/unit); holding to next morning would capture ~$8–12/unit on ~20 units/day for ~$2,700–4,100/game — but the WP3-A experiment showed local timing gains made the system worse (MAE 6.42 > 5.46 under the closure wrapper); this remains the same class.
- Wool: price FALLS at the end (215–225 → 178–196); the force-dump wool sales at d20–25 actually realize MORE than end-season wool. Wool is not a dump-loss item.
- Wheat: h1 fill ~$39.6 vs h3–5 ~$48.8 on a tiny volume (~7.5 units); timing value ~$70/game, structural (harvest arrives intraday), effectively zero.

---

## 13. Competitive Analysis

- The starter (opponent) is the only other market participant; its demand is only WHEAT/FERTILIZER (BUY_PRODUCT is restricted to those). All other products' inventory is sell-only, so season trends reflect the starter's production schedule (B-class, derivable, not D).
- The agent's own volume moves prices transiently (self-suppression) and the melon supply permanently (melon price decays with cumulative supply). No opponent-private information is used or required by any candidate.

---

## 14. Previously Rejected Hypotheses (preserved, not re-proposed)

- WP3-A intraday sell-window: rejected by controlled experiment (system worse). The melon hold candidate is the same class; it is NOT re-proposed as an implementation, only re-ranked with revised numbers.
- Fertilizer-buy elimination: REJECTED (WP-FERT1; wash, Δscore mean +$16.35, 19/20 seeds 0). The earlier ~$465–497/game round-trip figure is corrected to ~$0.
- Quantity-toggle experiments: rejected class.
- v1 candidate #1 (fertilizer application engine ceiling ~+$30–40k): THEORETICAL ONLY, not actionable (Phase-14 crashed 68,219 → 51,791). Not re-ranked.

---

## 15. New Candidates

1. **Sheep over-buy vs placement stall** (NEW, structural). Evidence: buys 12.0/game; placed 4.2/game (max 5.5 seed 17); shed holds 5.55 at end-of-game (mean), ~7.5–9.4 during d18–29; escapes ~2.25/game. Causal: buy gate ignores placement capacity; placement stalls at d13+ (labor saturation). Marginal: dead capital ~$2,800–3,850 + avoided escapes ~$1,100–2,000 − forgone wool of last sheep ~$0–800 ≈ **+$3,000–4,500/game**. Confidence: HIGH on the observed facts; MEDIUM on the marginal (requires controlled validation).
2. **Strawberry early-season sale timing** (NEW measurement). Evidence: d13 sale ~86 units realized ~181–194 vs ~233 at d25–29. Marginal (theoretical): **+$2,000–4,500/game**. Confidence: MEDIUM; WP3-A risk class; validation would shift the planting schedule.
3. **Animal escapes via feed starvation of sheep** (NEW). Evidence: fed-days 204.1 vs animal-need ~287; cows ~100% fed, sheep ~32%; escapes 2.25/game. Marginal: **+$1,100–2,000/game**; overlaps candidate 1 (the herd reduction fixes the demand and the dilution). Confidence: HIGH observed, MEDIUM marginal.
4. **Melon hold-to-next-morning** (v1 C2 REVISED). Realized gap ~$8–12/unit (not $17.7); ~**+$2,700–4,100/game** theoretical; WP3-A class; NOT recommended without a controlled closure-wrapper validation.
5. **Melon plan-size marginal** (C6). Last melon units ~$217–229 vs strawberry ~$233; reallocation **+$80–320/game**; small; only as part of a plan-level study.
6. **Wheat intraday timing**: ~**+$70/game**; structural; effectively zero.

---

## 16. Causal Evidence

- Sheep over-buy: buys d0–19 at ~1/day (OBSERVED); placements stall at 3.5 (d12–19) (OBSERVED); shed animals grow 2.5 (d13) → 7.45 (d19) → 7.4–7.8 (d20–29) (OBSERVED). Mechanism: buy gate checks only cash; placement is labor-saturated at d13+; the shed absorbs the excess (INFERENCE from co-timing and balance).
- Escapes: buy − placed − shed = 2.25 (OBSERVED arithmetic); fed-days 204.1 vs need ~287; sheep fed last (OBSERVED allocation: cows ~100%, sheep ~32%). Mechanism: feed allocation prioritizes cows; sheep starve; unfed ≥2 → escape (env rule, verified).
- Strawberry timing: price path d13 ~187 → d25–29 ~233 (OBSERVED); d13 mass sale realized ~181–194 (OBSERVED via money deltas). Mechanism: plant cap forces first harvest; schedule places it at the season low (INFERENCE: same units, later days, higher realized).
- Force-dump trigger: shed ≥80 with sheep 7.6–9.4 + milk 9–33 + strawberry 0–17 + melon 0.6–34 (OBSERVED). Sheep occupancy is ~8–9 of the 80+; removing it leaves ~70–77 (INFERENCE, arithmetic on observed compositions).

---

## 17. Marginal Economic Estimates

| Candidate | Mechanism change (holding everything else constant) | Theoretical marginal | Realizable? |
|---|---|---|---|
| Sheep over-buy | herd 12 → 6–8 (or buy-gate on placement backlog) | +$3,000–4,500/game | Yes, structural; measured components |
| Strawberry timing | planting schedule shift (same 45 plants, same labor total) | +$2,000–4,500/game | Uncertain; WP3-A class |
| Escapes | herd reduction (overlaps #1) | +$1,100–2,000/game | Yes, structural |
| Melon hold | sell at next-morning h0 instead of day's dump hour | +$2,700–4,100/game | WP3-A class; system-level unknown |
| Melon size | melon 12 → 10, strawberry 45 → 47 | +$80–320/game | Small; plan-level |

All margins are gross-of-risk and NOT validated; no margin is presented as an implemented improvement.

---

## 18. Ranking and Confidence

1. **Sheep over-buy block** — HIGH observed confidence; MEDIUM marginal; structural; isolatable.
2. **Strawberry timing** — MEDIUM; largest single theoretical margin; timing class; validation required.
3. **Escapes (feed buffer)** — HIGH observed; MEDIUM marginal; overlaps #1.
4. **Melon hold** — revised numbers; WP3-A class; controlled validation only.
5. **Melon plan size** — small; plan-level.
6. **Wheat timing** — ~zero; structural.

---

## 19. Stage Ownership

- Candidates 1 and 3: animal buy/feed logic and PLAN herd constants — outside V/S/T/d*/g/theorem invariants; the buy-gate and PLAN constants are Stage-4 territory, not Stage 3 contracts. No Stage 3 contract is touched by any candidate (verified: no change to V/S/T/d*, g-ranking, shadow-LP, capacity invariants, reconciliation, execution_cap, projection, R1/X2b, force-dump, raw occupancy, Q6, state semantics, ownership boundaries).
- Candidates 2 and 4: timing of sell/plant actions within the same contracts; same Stage 4 territory.
- No candidate reopens Stage 3.

---

## 20. Isolatability

- 1 & 3: single-constant patch (e.g., sheep buy target or placement-capacity gate; FEED_RESERVE) in the same style as the WP-FERT1 monkeypatch (isolated in a temp harness, same-seed A/B). Fully isolatable.
- 2: planting-schedule constant shift; isolatable but interacts with labor/water/fert schedules (WP3-A lesson: verify with closure wrapper).
- 4: sell-window patch; requires closure wrapper per WP3-A.
- 5: plan-size constant; isolatable at plan level.

---

## 21. Risks

- WP3-A systemic risk: candidates 2 and 4 are timing changes; the precedent shows local gains can make the whole system worse (MAE 6.42 > 5.46). Any validation of these must use the closure wrapper and compare CRIT-like end-to-end metrics.
- Capital-misallocation risk for #1: the sheep are bought early (d0–19) when cash is scarce; herd reduction frees cash that must be redeployed deliberately (validation must hold the rest of the pipeline constant).
- No opponent-risk: the starter's schedule is B-class; candidates do not condition on D.
- No Stage 3 risk: verified per §19.

---

## 22. Recommended Next Validation (NOT authorized — for explicit approval)

1. A/B (same seeds 1–20, temp harness, single-constant patch): sheep buy gate / herd 12 → 8 (or placement-capacity-gated buys). Measure: score delta, shed occupancy, dump count, escapes, wool revenue. This directly tests candidates 1 and 3.
2. If approved, a second A/B for strawberry planting-day shift (d10–12 → d13–15), with closure-wrapper end-to-end check for systemic regression (candidate 2).
3. Only after both: melon hold (candidate 4) under the closure wrapper.

No validation experiment has been run; none is authorized by this report.

---

## 23. Explicit Non-Recommendations

- Do NOT implement fertilizer-buy elimination (WP-FERT1 REJECTED).
- Do NOT reopen the fertilizer application engine (v1 #1; theoretical only; Phase-14 crash).
- Do NOT implement the melon hold without a controlled closure-wrapper validation.
- Do NOT promote any candidate to implementation on ceiling size alone.
- Do NOT change Stage 3 contracts.

---

## 24. Negative Findings

- Animal production cap (max_held): clamp loss = 0 (no full-overnight cap mornings on 20/20 seeds).
- Idle labor: ~31.5 idle hand-steps/seed (~1.05/day) — labor fully utilized; NOT a bottleneck.
- Cash starvation d6–10 (min cash $0–19): does not throttle production (no missed buys/seeds observed; demoted).
- Weed deaths: 0.
- Wheat intraday timing: ~$70/game (structural, ~zero).
- Melon within-day sell-hour: ~zero realizable value (price flat until the agent's own dump; the "hour gap" is a recording artifact, corrected in §8/§14).
- Wool force-dump sales: NOT a loss (end-season wool price is lower than d20–25 prices).

---

## 25. Final Verdict

The dominant new evidence points to a structural animal-block inefficiency: the sheep herd (12) is not gated on placement capacity or feed allocation, producing dead capital (~$2.8–3.9k/game), shed pressure that triggers most force-dumps, and ~2.25 escapes/game — an estimated **+$3,000–4,500/game** marginal, the highest-confidence finding in this analysis. The strawberry early-sale timing has the largest single theoretical margin (+$2,000–4,500) but belongs to the WP3-A risk class and requires a controlled validation. The melon hold (v1 C2) is revised down to ~$8–12/unit realized and remains a timing-class candidate only. All margins are unvalidated. Discovery and ranking are complete; STOPPING for explicit authorization before any validation or implementation.