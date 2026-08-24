# SEED REGIME DEEP DIVE — seed 6 ($108,290) vs seed 13 ($57,037)

> Forensic comparison of the best/worst GOLDEN_BASELINE seeds (protocol:
> seeded 720-step games vs starter). Tooling: `tools/seed_deep_dive.py`,
> raw data: `tools/out/deepdive_seed{6,13}.json`, tables:
> `tools/out/deepdive_6_vs_13.md`. All referee claims verified in
> `kaggriculture.py`.

## 1) Headline: identical play, divergent luck

| Metric | seed 6 | seed 13 |
|---|---|---|
| Final money | **$108,290** | **$57,037** |
| Est. gross revenue | $188,991 | $125,048 |
| HIRE orders | 307 | 307 |
| Animals bought | 17 (13 sheep + 6 cows) | 17 (13 sheep + 6 cows) |
| Land purchased | 3 | 3 |
| Pastures built | 18 | 18 |
| Seeds (wheat/melon/straw) | 204 / 46 / 88 | 208 / 42 / 97 |

**Production capacity and expansion were effectively IDENTICAL.**

## 2) Where the $51.3k gap lives (est. revenue by product)

| Product | seed 6 | seed 13 | Δ |
|---|---|---|---|
| **MILK** | **$60,261** (204u @ ~$295) | **$27,324** (195u @ ~$140) | **+$32,937** |
| **WOOL** | **$47,370** (197u @ ~$240) | **$13,189** (165u @ ~$80) | **+$34,181** |
| MELON | $28,178 | $28,903 | −$725 |
| STRAWBERRY | $22,392 | $27,000 | −$4,608 |
| FERTILIZER | $22,280 | $20,841 | +$1,439 |
| WHEAT | $8,510 | $7,791 | +$719 |

**MILK+WOOL alone explain +$67k — more than the entire final gap.**
The crop side actually favoured seed 13 slightly. This is an
animal-product PRICE REGIME story, not a production story.

## 3) Mechanism (PROVEN FROM CODE)

* `market_price(item, inv)` (referee L179-193): price = base ± f(|inv−I0|),
  I0 = 10,000, floored at $1. Selling ADDS to inventory (L647); buying
  product REMOVES (L658, 730-734).
  - MILK: base $160, T=122, **linear** above-I0 decay ×1.60 → each unit
    sold above I0 permanently cuts ~$1.31 off price until drained.
  - WOOL: base $200, T=105, **quadratic** above-decay ×3.20 → slow at
    first, then cliff. Check: net +135 above I0 ⇒ 640·(135²/105²) ≈
    $1,058 cut ⇒ floor $1. Observed seed-13 WOOL: **$1–5 late game**. ✓
* **The ONLY market drain is town shops** (`_town_consume`, L715-736):
  every 4 steps each unlocked shop consumes its products (single-product
  shops consume ×2 — `YARN_STORE` = 2 WOOL/4 steps = 12/day!),
  town center −1/product/24 steps.
* **Which shops unlock is seeded RNG** (`_end_of_day`, L856-878):
  `Random((seed*1_000_003) ^ day).choice(SHOPS)` every 3 days,
  max 8 instances, drawn WITH replacement.

⇒ **Shop draws are exogenous per-seed luck**: seed 6 rolled milk/wool
consumers (PIZZA/ICE_CREAM/SMOOTHIE/YARN…) → animal-product inventory
stayed scarce → prices ROSE (milk $160→$283, wool pinned ~$240 > base).
Seed 13 rolled crop shops → nothing drained milk/wool → our own output
flooded the market → collapse (milk →~$120, wool →$1).

Timeline confirms exogeneity: both seeds sold identical 12 milk on d9,
yet d10 prices diverged ($218 vs $156) before any behavioural split.

## 4) Behavioural gap that AMPLIFIED the luck (seed 13's leak)

Seed 13 kept selling wool into its own collapsing market:
d19-d29 it dumped ~111 wool units at avg ~$20-50 (incl. 32 units on
d28 at $5!), earning ~$13.2k for 165 units. At seed-6-style prices those
same units would fetch ~$40k. **Value destroyed by pacing, not production.**
Seed 6's release pattern was luckier AND better shaped (concentrated
releases into strength, e.g. d18: 48 milk @$282 = +$13.5k in one day;
money jumped $6.5k→$25.7k).

## 5) Lessons (candidate levers — NOT yet part of the plan)

1. **Regime signal already exists in obs**: `obs.town.unlocked_shops`
   reveals exactly which products the town will drain. Combined with a
   short price history, the agent can classify MILK/WOOL regimes within
   days 3-9.
2. **Bearish-regime gate (biggest lever)**: when animal-product price is
   collapsing and no consuming shop is unlocked → STOP selling that
   product (shed cap 100 gives days of buffer; animals keep producing,
   CARE banks bonuses). Selling wool at $1 destroys value that holding
   preserves for free.
3. **Bullish-regime release**: when a consumer shop unlocks / price
   rises above base → concentrate releases (sell bigger lots sooner);
   scarcity pricing rewards earlier volume.
4. **Crop side is regime-robust** (melon/strawberry/fertilizer/wheat
   revenues nearly equal across seeds) — no action needed there.
5. **Benchmarking discipline**: identical play spans $57k-$108k across
   seeds (1.9×). Paired-seed A/B (as in PHASE-0) is mandatory; medians
   matter; single-seed results are noise.
6. Priority note for V15: the "negative seeds" population lives almost
   entirely in bearish-animal-regime worlds → an adaptive-release gate
   targets exactly the tail that threatens the 0-negative criterion.

## 6) Plan status

No change to the approved sequence. Batch 1 remains P3
(`CROP_CONFIG.max_yield_day` fix). Items L1-L3 are recorded as a NEW
candidate hypothesis (P5: regime-adaptive animal-product release) to be
designed and A/B-tested AFTER the planned batches, under the same gates
(toggle-off parity + ≥90% floor + full A/B).
