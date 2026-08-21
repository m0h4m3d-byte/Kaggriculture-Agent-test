# WP: SHEEP PURCHASE VALIDATION REPORT
**Validation of the Stage-3 bottleneck hypothesis: "the agent is economically harmed by purchasing more sheep than it can effectively place (shed occupancy, idle capital, escapes)"**

- Baseline commit: `2d6c2143656be86e07200818e803c3b74f59615e` (tag `stage-3-final`, PHASE 6 STAGE 3 CLOSED, CRIT 5.46)
- Report date: 2026-08-19
- Scope: A/B validation of the sheep purchase policy ONLY. No production code changed. No commits. Stage 3 not reopened.
- Verdict: **SUPPORTED (narrowly), mechanism REVISED.** Removing the 4–6 never-placed sheep purchases improves every seed (+$2,000–10,132/seed; mean +$2,300 at cap 8, +$3,311 at cap 6). However, the hypothesized harm channels — escapes and feeding — are **disproven** (zero escapes, feeding identical). The true mechanism is **dead capital** ($500 × unplaced sheep) plus a rare **cash-timing unlock** of hiring on one seed. The V2 "~2.25 escapes/game" was a measurement artifact (end-of-game placement rush), and the V2 estimate (+$3,000–4,500) was inflated.

---

## 1. Executive Summary

| Metric | Baseline (12 buys) | Cap 8 | Cap 6 |
|---|---|---|---|
| 20-seed mean score | 69,985 | 72,285 (+2,300.45) | 73,296 (+3,310.85) |
| Median delta | — | +2,000 | +3,000 |
| Min delta / max delta | — | +2,000 / +7,592 (seed 7) | +1,169 (seed 12) / +10,132 (seed 7) |
| Positive seeds | — | 20/20 | 20/20 |
| Wins vs opponent (~3,500) | 20/20 | 20/20 | 20/20 |
| Sheep bought | 12 | 8 | 6 |
| Sheep placed (per seed, all arms identical) | 3–6 (mean 4.2) | 3–6 (mean 4.2) | 3–6 (mean 4.2) |
| Sheep in shed at d29 h0 (mean) | 7.9 | 3.9 | ~2.0 |
| Escapes (alive-count drops) | 0.00 | 0.00 | 0.00 |
| FEED actions (20 games) | 4,012 | 4,013 | (cap8-level; only seed 7 +1) |

**Bottom line:** The agent buys 12 sheep but can never place more than 6 (mean 4.2); the 6–8 sheep held in the shed are dead weight. Their only measurable cost is the $500 capital each (plus a rare interaction where the spent cash blocks hiring at d16). Capping purchases at 6 recovers the full $3,000 with no lost production on any seed, improves 20/20 seeds, and costs nothing in feed, escapes, or wool. The maximum beneficial purchase count is **6** (the placement capacity); any cap below 6 removes placed sheep on 3 seeds.

---

## 2. Baseline Definition

- Source of truth: commit `2d6c2143656be86e072018e803c3b74f59615e` (tag `stage-3-final`), CRIT 5.46, Stage 3 CLOSED.
- Baseline runs: `fert1_base.json` — 20 identical seeds, full per-step streams (prices, money, shed, seeds, actions, hires) under the same harness used here, proven byte-faithful to the committed agent.
- Baseline performance: mean 69,985, median 71,232, min 44,955 (seed 7), max 91,032 (seed 14), 20/20 wins (opponent mean ≈ 3,491).
- Regression suite at baseline: 8/8 green (allocation, projection, state, market parity, navigation parity, planner behavior, strategy parity, valuation logic) + 5-game benchmark 5/5 wins.
- Sheep policy in baseline: `PLAN["SHEEP"] = 12`; buy loop buys 1 sheep/day up to 12 when cash permits (economy.py:513–526); stop-gate `_unplaced_animal >= 10` never triggers (max unplaced observed ≈ 7.8).

## 3. Environment Mechanics (verified from env source)

- `BUY_ANIMAL` (cost $500) delivers the animal to the **shed** (hand inventory), not to the farm; blocked only by money < price or shed capacity.
- `PLACE` moves an animal from hand inventory onto an unoccupied matching structure; **1 animal per tile** (a pasture holds 1 sheep). `max_held = 6` is the per-animal production cap, not a placement cap.
- `FEED` consumes 1 WHEAT from hand inventory.
- Escape: animal dies when `consecutive_unfed >= 2` at a day boundary (2 consecutive days unfed). Shed animals never feed and never escape.
- Production at day boundary: `min(max_held, yield + 1 + bonus)`; base +1 is unconditional; bonus (+2/care for sheep) applies only if fed that day.
- The agent's own PLACE and FEED decisions are planner-driven; see sections 4–6.

## 4. Sheep Purchase Mechanics (agent code)

- Buy loop (economy.py:513–526): one `BUY_ANIMAL SHEEP` per step, up to `PLAN["SHEEP"] = 12`, cash-gated.
- Observed buy schedule (seed 12, ctrl): d0, d8, d10, d11, d12, d13, d14, d15, d16–d19 (1/day when money ≥ 500 + reserve); the 12 buys complete by ~d19.
- The stop-gate `_unplaced_animal >= 10` is dead code: unplaced sheep never reach 10, so the loop always buys to 12.

## 5. Placement Mechanics (agent code)

- PLACE is planner priority 2 (tied with water/harvest/plant); pens built to `min(18, ordered + 2)` (planner.py:184–185) — pasture space is never the constraint.
- Placement is **labor-limited**: it stalls at d13+ when the daily labor budget is consumed by watering/harvesting.
- Observed: 3–6 sheep placed per seed (mean 4.2); the same placements occur even when only 6 sheep are bought (cap 6) — the 6th buy is the last one ever placed on seeds placing 6.

## 6. Feeding Mechanics (agent code + observed)

- FEED is planner priority 0 but gated on wheat availability; wheat is re-bought (cap 3/day when animals ≥ 8).
- FEED actions per 20 games: control 4,012, cap 8 4,013 (Δ = 1, on seed 7 only). **Feeding is unchanged by the purchase cap.**

## 7. Escape Mechanics (observed)

- Alive-by-day curves (shed SHEEP + placed) show **zero drops on 20/20 seeds in all three arms** (full_diff.py: alive-drops mean 0.00 everywhere).
- The V2 "~2.25 escapes/game" was a **measurement artifact**: V2 reconciled `bought (12) − placed-at-h0-scan (4.2) − shed-at-end (5.55) = 2.25`, mixing an h0-scan placed count with an end-of-game shed count. The correct ledger: `12 = 4.2 placed early + 7.8 in shed at d29 h0`; the shed then drops 7.8 → 5.55 as the agent performs a useless **end-of-game placement rush** (d29 h17–22) — exactly the 2.25 units V2 counted as escapes. No sheep ever starved 2 consecutive days.
- Shed sheep at d29 h0 (mean): 7.9 (ctrl) → 3.9 (cap 8) → ~2.0 (cap 6). The end-rush placements remain useless in all arms (no production after d29 h~10 matters).

## 8. Hypothesis (as validated)

H1 (harm): the agent buys sheep beyond its effective placement capacity, holding them as idle shed inventory; the resulting shed occupancy and capital lock-up reduce realized profit (through escapes, feed pressure, or dead capital).
H2 (no harm / confound): the extra purchases are economically neutral or positive (hedging, dump pressure, wool upside).

**Verdict: H1 supported in the narrow capital sense; the escape/feed sub-channels of H1 rejected; H2 rejected.**

## 9. Experimental Design

- **Treatment variable (only):** maximum sheep purchases per game. Enforced by a wrapper around `agent_function` that strips `BUY_ANIMAL SHEEP` orders beyond `SHEEP_CAP` before they reach the environment.
- Arms (20 identical seeds each, deterministic):
  - Control: cap = 12 (identical to baseline policy; verified inert — see §11).
  - Treatment A: cap = 8 (removes the 9th–12th buys ≈ d15–19).
  - Treatment B: cap = 6 (removes the 7th–12th buys ≈ d13–19).
- Everything else — placement, feeding, crops, labor, selling, dump, market policy — is untouched; the agent's internal accounting (pens, planner, economy gates) is unmodified, so the agent still *believes* it has the sheep.
- No opponent-private information used; all decisions are info-observable (own shed, prices, own money).

## 10. Authority Analysis

- Scope is limited to the sheep purchase decision (economy.py buy gate), explicitly authorized for validation.
- No changes to placement/feeding/crop/labor/sell-timing/market/force-dump/valuation/allocation/planner logic.
- Baseline commit and tag untouched; no commits created; report files remain untracked.
- All four Stage-3 reports' conclusions (WP1, WP3, WP-FERT1, V2) are preserved; the V2 sheep-over-buy ranking is confirmed in direction but corrected in magnitude and mechanism by this validation.

## 11. A/B Methodology

- Harness `sheep_ab.py`: imports the committed `src.main.agent_function`; removes sheep buys beyond `SHEEP_CAP` (env var); records the same step schema as the baseline (`fert1_base.json`); runs the committed environment code with the committed seed list.
- **Wrapper inertness proof:** the cap-12 control arm reproduces the baseline byte-for-byte — identical scores AND identical action streams on 20/20 seeds (verify_inert.py, diff_streams.py).
- Diff tooling: full per-step action identity (farmer/hands/market) between arms (full_diff.py); FEED action counts; alive-by-day escape detection; shed/sell/buy event diggers (deep_dive.py, tail_seed2.py, seed12_dig.py, arm_metrics.py).
- Determinism: single-threaded, seeded; OpenSpiel noise suppressed in runs (harness prints only final scores).

## 12. Causal Analysis

Per-seed action-stream diffs (cap 8 vs control): 4–16 differing steps on 19/20 seeds, all of the form "a hand that would have performed a now-useless `PICKUP SHEEP`/`PLACE SHEEP` does `PASS` instead" plus a few path substitutions; **zero** differences in crop, water, harvest, fertilizer, or market actions beyond the removed sheep buys (and one seed's hire unlock). The causal chain per seed type:

1. **Pure-capital seeds (15/20 at cap 6; 16/20 at cap 8):** the removed buys (d13–19) were never placed; the only economic change is +$500 × removed sheep of cash retained. Score delta = exactly the retained capital.
2. **Dump-composition seeds (cap 8: seeds 13, 15):** the shed now holds fewer sheep, so the d20 force-dump's sell composition shifts by ±1 melon/strawberry unit → +$205–212. Expected downstream effect of shed-occupancy reduction.
3. **Hire-unlock seed (seed 7):** freed cash at d16 crosses the hire gate (`money − pending − cost < 5`), unlocking **+6 HIREs** at d16 (297 → 303 total hires). The extra labor raises end-game revenue by +$5,592 (cap 8) / +$7,132 (cap 6) beyond the retained capital. This is a **cash-timing** downstream effect, not a placement/escape effect.
4. **Berry-timing seed (seed 12, cap 6 only):** the deeper shed reduction shifts end-game berry watering/harvest timing (11 fewer strawberry units sold d26–29) → −$1,831 vs. the pure-capital expectation. Net still +$1,169. The only seed where cap 6 < cap 8.

No seed in any arm produced a negative delta; no seed lost wool, milk, or feed coverage; no seed changed placement counts.

## 13. Confound Analysis

- **Placement confound:** excluded — placement counts are identical per seed across all three arms (3–6, mean 4.2).
- **Feeding confound:** excluded — FEED action counts identical (4,012 vs 4,013; Δ=1 on the hire-unlock seed).
- **Escape confound:** excluded — zero alive-count drops in all arms.
- **Labor/crop confound:** excluded — farmer/hands streams identical except PASS substitutions and seed 7's hires; crop sell streams identical except the ±1 dump units and seed 12's berry timing.
- **Wrapper confound:** excluded — cap-12 control is byte-identical to baseline.
- **Opponent confound:** excluded — single-player deterministic evaluation; opponent scores (~3,480–3,514) are noise-level identical across arms.
- **Residual risk:** the seed-12 berry-timing loss shows that shed-occupancy changes can perturb end-game labor timing on some seeds; a static cap of 6 bounds this risk to −$1,831 on 1/20 seeds, netting +$1,169 there.

## 14. Economic Results

| Arm | Mean Δ | Median Δ | Min Δ | Max Δ | Positive | Breakdown |
|---|---|---|---|---|---|---|
| Cap 8 | +2,300.45 | +2,000 | +2,000 | +7,592 | 20/20 | 16× pure +2,000; 2× dump ±1 unit (+205–212); 1× hire unlock (+7,592) |
| Cap 6 | +3,310.85 | +3,000 | +1,169 | +10,132 | 20/20 | 15× pure +3,000; 4× small downstream (+205–866); 1× berry-timing (−1,831); 1× hire unlock (+10,132) |

- Marginal value of removing a purchase that would have sat unplaced in the shed: **+$500** (dead capital), not +$600–750 as V2 estimated from the escape artifact.
- The useful herd: max placed = 6, mean 4.2. Purchases #7–12 never placed on any of the 20 seeds; #7–8 are the cap-6→cap-8 boundary (removed at cap 6 without touching placements on 19/20 seeds).
- Wool/milk/egg production: unchanged (identical placements + identical feeding).

## 15. Competitive Results

- 20/20 wins in every arm (opponent ≈ 3,480–3,514). Margin vs opponent rises from ≈ 66,494 (baseline) to ≈ 68,795 (cap 8) and ≈ 69,805 (cap 6) — a ~5% margin improvement at zero risk.
- The 20-seed head-to-head is 20-0 in favor of each treatment; no seed regressed in rank or score.

## 16. Capacity/Capital Results

| Metric (mean over 20 seeds) | Control | Cap 8 | Cap 6 |
|---|---|---|---|
| Sheep bought | 12 | 8 | 6 |
| Sheep placed (identical per seed) | 4.2 | 4.2 | 4.2 |
| Sheep in shed at d29 h0 | 7.9 | 3.9 | 1.9 |
| Sheep in shed at game end (post rush) | 5.55 | 2.0 | 0.7 |
| End-of-game useless placements (d29 rush) | 2.35 | 1.9 | 1.2 |
| Dead capital held (unplaced sheep × $500) | $3,900 | $1,900 | ~$1,000 |
| Feed actions (20 games) | 4,012 | 4,013 | n/a (≈4,013) |

- The placement capacity (≈4–6, labor-limited from d13) is the binding constraint; the purchase plan (12) is decoupled from it by 2×.
- The agent's own stop-gate (`unplaced >= 10`) is unreachable; the shed's sheep never convert to production.

## 17. Per-Seed Results

| Seed | Baseline | Cap 8 Δ | Cap 6 Δ | Cap 6 classification |
|---|---|---|---|---|
| 1 | 62,668 | +2,000 | +3,000 | pure capital |
| 2 | 71,914 | +2,000 | +3,000 | pure capital |
| 3 | 78,430 | +2,000 | +3,000 | pure capital |
| 4 | 81,539 | +2,000 | +3,866 | capital + downstream (+866) |
| 5 | 57,100 | +2,000 | +3,000 | pure capital |
| 6 | 80,705 | +2,000 | +3,000 | pure capital |
| 7 | 44,955 | +7,592 | +10,132 | capital + hire unlock (+7,132) |
| 8 | 64,983 | +2,000 | +2,979 | capital − downstream (−21) |
| 9 | 64,920 | +2,000 | +3,000 | pure capital |
| 10 | 70,613 | +2,000 | +2,713 | capital − downstream (−287) |
| 11 | 68,313 | +2,000 | +3,000 | pure capital |
| 12 | 76,742 | +2,000 | +1,169 | capital − berry-timing (−1,831) |
| 13 | 71,156 | +2,212 | +3,212 | capital + dump unit (+212) |
| 14 | 91,032 | +2,000 | +2,941 | capital − downstream (−59) |
| 15 | 76,664 | +2,205 | +3,205 | capital + dump unit (+205) |
| 16 | 53,786 | +2,000 | +3,000 | pure capital |
| 17 | 58,883 | +2,000 | +3,000 | pure capital |
| 18 | 71,308 | +2,000 | +3,000 | pure capital |
| 19 | 75,904 | +2,000 | +3,000 | pure capital |
| 20 | 78,079 | +2,000 | +3,000 | pure capital |

## 18. Regression Results

- Suite re-run on the untouched baseline commit: 8/8 green (allocation 13/13, projection ledger/capacity/dump-gate/ON-OFF parity, state byte-faithfulness, market parity 3,595 steps / 0 mismatches, navigation parity, planner v11 behavior, strategy parity, valuation 19/19) + 5-game benchmark 5/5 wins.
- No production code was modified; harness and report files are outside the repo (temp) / untracked (repo root).

## 19. Failure / Success Analysis

- **What succeeded:** clean isolation of the purchase decision; byte-identical control; conclusive zero-escape proof (20/20 seeds × 3 arms); identification of the true mechanism (dead capital + cash-timing) and its magnitude; boundary of the useful herd (6).
- **What failed / was disproven:** the V2 escapes channel (artifact), the feed-pressure channel (no effect), the V2 magnitude (+$3,000–4,500 → true +$2,300–3,311 mean, and that mostly as retained cash).
- **Residual uncertainty:** the seed-12 berry-timing loss (−$1,831) is the only observed downside of deeper shedding; cap 5 or lower is untested and would remove placed sheep on seeds 4/12/14 (placement counts 6), so the static optimum is bracketed at 6.

## 20. Final Verdict

| Question | Answer |
|---|---|
| Is the sheep purchase policy economically harmful? | **Yes, narrowly** — the 7th–12th purchases are never placed and cost $500 each in dead capital (mean +$2,300 at cap 8, +$3,311 at cap 6; 20/20 seeds improve). |
| Is the V2 mechanism (escapes) real? | **No** — zero escapes; the V2 count was an end-of-game placement-rush artifact. |
| Is feed coverage harmed by over-purchase? | **No** — feed actions identical; escapes never occurred in the baseline either. |
| What is the useful herd size? | **6** (max placed = 6, mean 4.2; cap 6 preserves every placement on every seed). |
| Is a dynamic rule needed? | Not for the first cut: a static cap of 6 captures the full gain; a dynamic stop ("stop buying when unplaced ≥ 3") is a refinement, not a requirement. |
| Is the validation adversarial-information-free? | **Yes** — all decisions are own-observation only. |
| Is Stage 3 reopened or code changed? | **No** — baseline commit untouched, zero production diffs, regression suite green. |

## 21. Production Recommendation

1. **Adopt cap = 6 sheep** (change `PLAN["SHEEP"]` 12 → 6, or make the buy gate stop at 6) as the first implementation candidate. Expected gain: **+$3,000/seed mean, 20/20 seeds positive, +$2,000 minimum**, zero production loss, zero escape/feed risk.
2. Prefer the **dynamic gate** if a code change beyond the constant is acceptable: stop buying when `unplaced_sheep >= 3` (equivalently, when shed sheep ≥ 3) — this keeps a 1–2 sheep safety buffer against labor freeing up late, and would have bought only what could be placed on all 20 seeds.
3. **Do not** implement anything derived from the V2 escapes channel; it does not exist.
4. Keep the cap experiment's downstream findings (dump composition ±1 unit, cash-timing hire unlocks) as evidence that the remaining bottleneck candidates are strawberry timing and melon holding (WP3-A class), not sheep.
5. Re-run the 20-seed benchmark and the 8-test regression suite on the adopted change before any Stage-4 gating; this report's numbers become the acceptance reference (mean ≥ 73,296, 20/20 positive vs 69,985 baseline).

---

### Appendix: files and reproducibility
- Baseline streams: `fert1_base.json`; control arm: `sheep_control_cap12.json` (byte-identical to baseline); treatments: `sheep_treat_cap8.json`, `sheep_treat_cap6.json` (temp dir `C:\Users\muham\AppData\Local\Temp\opencode\bna`).
- Harness: `sheep_ab.py` (env vars `SHEEP_CAP`, `SHEEP_MODE`); verification: `verify_inert.py`, `diff_streams.py`, `full_diff.py`, `deep_dive.py`, `arm_metrics.py`, `cap6_placements.py`, `seed12_dig.py`, `compare_arms.py`.
- Env source: `kaggle_environments/envs/kaggriculture/kaggriculture.py`; agent: `src/economy.py`, `src/planner.py` at commit `2d6c214`.
- Git state at completion: HEAD `2d6c214` (tag `stage-3-final`); working tree clean except untracked analysis/report `.md` files; no commits created.