# BATCH 1 REPORT — P3: `max_yield_day` aligned to referee

**Date:** 2026-08-24 · **Arm:** GOLDEN_BASELINE · **Verdict: ✅ MERGED**

## 1) Change specification

`src/constants.py::CROP_CONFIG` — three fields aligned to referee `CROPS`
(`kaggriculture.py` L11-17):

| Crop | before | after | referee |
|---|---|---|---|
| TOMATO | 11 | **8** | 8 |
| STRAWBERRY | 16 | **10** | 10 |
| MELON | 10 | **12** | 12 |

WHEAT(4)/CARROT(3) already correct.

## 2) Static latency proof (pre-edit consumer audit)

Within GOLDEN_BASELINE, `CROP_CONFIG` is consumed only by:
* `planner.py` L71/124/216 — reads `first_yield_day`, `is_ongoing` ONLY
* `economy.py` L439-453 (`crop_profit_estimate`) — reads
  `first_yield_day`, `seed_cost`, `base_price`, `max_yield`; never
  `max_yield_day`

No production-path reader of `max_yield_day` exists ⇒ change is latent
by construction. (`coord/` layer does not exist in this snapshot.)

## 3) Isolation gate — G0 toggle-off parity: ✅ PASS (bit-exact)

`tools/g0_parity.py` re-run post-edit (seeds 1-10, two runs each):
* run-to-run: 10/10 bit-identical (`p3_parity.json`, verdict PASS)
* **vs PRISTINE Phase-0 record** (`g0_parity_golden.json`,
  `check_toggleoff_parity.py`): 10/10 trajectory fingerprints AND
  scores identical — e.g. seed 6 `$108,290`, seed 8 `$61,982`.

## 4) Diversity A/B (seeds 1-30, protocol of tests/test_benchmark.py)

| Opponent | mean | median | min | max | wins | Floor ≥ $76,520 |
|---|---|---|---|---|---|---|
| starter | **$85,022.03** | $85,517.5 | $57,037 | $108,290 | 30/30 | ✅ PASS |
| random | $83,240.47 | $84,830 | $50,851 | $100,461 | 30/30 | ✅ (info) |
| self(mirror) | $45,021.03 | $44,348 | $6,747 | $67,951 | 21/30 | n/a* |

\* *The floor is defined on the STARTER benchmark (the Phase-0 anchor).
Mirror matches are not comparable in absolute money: two identical
agents double production into the same markets → structural price
collapse (see SEED_REGIME_DEEP_DIVE §3). Self-play here certifies
robustness: 30/30 games completed cleanly across all suites.*

**Ultimate equivalence check:** all 30 starter-protocol scores are
IDENTICAL to the Phase-0 pristine run (`ab_golden.json`) —
`p3_verify.py`: 30/30 IDENTICAL. Mean difference: $0.00.

## 5) Operational notes for next batches

1. Running the 4 suites in parallel caused heavy contention (~95s/game
   vs ~11s solo; total ≈55 min). Run future batch gates SEQUENTIALLY
   (~15-18 min total).
2. Reusable gate tooling added:
   - `tools/check_toggleoff_parity.py` (fingerprint diff vs baseline)
   - `tools/p3_gate_summary.py` (floor verdicts)
   - `tools/phase0_ab_runner.py --self` (mirror opponent support)
   - `tools/p3_verify.py` (per-seed diff vs ab_golden.json)

## 6) Decision

P3 merged into GOLDEN_BASELINE working tree as Batch-1. Constants now
match the referee exactly; behaviour proven unchanged. Next: Batch-2 =
P1 (fertilizer buy engine #2 behind its own toggle), per updated merge
order P3 → P1 → P5 → P2 → P4.
