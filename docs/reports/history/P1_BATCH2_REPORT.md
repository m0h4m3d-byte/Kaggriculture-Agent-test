# BATCH 2 REPORT — P1 Engine #2: fertilizer working-stock buyer

**Date:** 2026-08-24 · **Arm:** GOLDEN_BASELINE (+P3 constants) ·
**Verdict: 🔴 RED — NOT MERGED (toggle stays default OFF)**

## 1) Engine specification (as implemented)

Toggle: `FERT_BUY_ENGINE_V1` in `src/economy.py`, default **OFF**;
benchmark arms flip it via env `KAGG_FERT_BUY_V1=1` (no source divergence
between arms). When ON:

* Sell reserve for shed fertilizer: 2 -> `FERT_STOCK_TARGET` (8)
* BUY block (runs LAST in `build_orders`): refill shed to target via
  `BUY_PRODUCT FERTILIZER`, capped `FERT_BUY_CAP_PER_DAY`=6/day,
  only day<=26, price<=130, post-purchase cash >= $800

Rationale: planner emits daily strawberry `FERTILIZE` jobs (ongoing crop:
watered+fertilized doubles scheduled yield) while v11 sells fert down to
2 units; ladder leader-2 applies fert (5-16/day) instead of selling.

## 2) Mechanism probe (tools/p1_mechanism_probe.py, full games, seeds 3+6)

**Finding A — the buyer never fires.** `MK:BUY_PRODUCT FERTILIZER` = 0
in every ON game: animal collection alone (~263-307 collects/game)
keeps the shed at/above the stock target, and early-game cash sits
below the $800 floor. The buy half of the engine is dead code under
current economics.

**Finding B — the sell-reserve change alone is catastrophic.**

| seed | OFF | ON | delta |
|---|---|---|---|
| 3 | $100,710 | $67,297 | **-$33,413** |
| 6 | $108,290 | $52,140 | **-$56,150** |

Cascade observed in action counts (seed 6): PASS 279->793, FEED
305->140, CARE 316->147, COLLECT_FERTILIZER 307->137, PLANT 146->435.
Interpretation: with >2 fert in the shed, units repeatedly take the
prio-5 FERTILIZE job, walk to the shed, PICKUP up to 6 fert, never get
to apply it (WATER/HARVEST prio-2 jobs always outrank), then re-deposit
it - a pickup/deposit labor loop that starves feeding and harvesting,
kills plants and animals, and wrecks the run. Note `FERTILIZE`
applications = 0 in BOTH arms: the prio-5 job is structurally starved
in v11's allocator, making the whole premise of engine #2 moot until
the priority problem is solved first.

## 3) Gates run for the record (sequential, Batch-1 protocol)

**Gate A — G0 toggle-off parity: ✅ PASS bit-exact.**
`p1_parity.json` vs pristine `g0_parity_golden.json`: 10/10 identical
trajectory fingerprints and scores. The OFF path is proven inert.

**Gate B — A/B starter, toggle ON: 🔴 FAIL floor catastrophically.**
mean **$54,803.17** vs GB reference $85,022.03 (**-$30,219**), median
$54,908, min $46,485, max $67,297. Paired per-seed: ON worse on
**30/30** seeds; ON's best seed is still -$6,488 (seed 30); worst seed
6 at -$56,150.

**Gate C — A/B random, toggle ON: 🔴 same regression.**
mean **$54,308.40** vs GB-vs-random $83,240 (-$28,932), min $33,310.
Paired: ON worse on **29/30** seeds (only seed 13 marginally better,
+$1,079); worst seed 9 at -$60,148.

(Starter JSON was recovered from its log via `p1_recover_starter.py`
after an unrelated runner bug crashed summary writing post-games;
the bug - `dict(args.set)` on "K=V" strings - was fixed in
`phase0_ab_runner.py` and the random suite ran clean end-to-end.)

## 4) Decision

Engine #2 is **REJECTED** under the pre-declared gates. The OFF path
remains bit-exact by construction and by G0 test; the ON path is a
documented dead experiment kept behind the default-OFF toggle (repo
convention for reverted levers). No merge to any active line.

Lessons for P5/P2/P4:
* Any candidate that changes SHED CONTENTS interacts with the planner's
  pickup/deposit loops - probe the mechanism on 2 seeds BEFORE suites
  (`p1_mechanism_probe.py` is reusable).
* The fertilize lever requires a PLANNER change (priority boost or
  dedicated carrier role) - FERTILIZE applications are structurally 0
  in v11's allocator regardless of fertilizer supply. Different risk
  class than market-side engines.
* The env-toggle plumbing (`--set K=V`) works and stays: P5 will reuse
  it for the regime-adaptive release gate.

