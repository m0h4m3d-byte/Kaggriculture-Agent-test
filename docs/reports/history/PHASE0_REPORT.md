# PHASE 0 REPORT — GOLDEN_BASELINE Verification & Parity

> Status: **IN PROGRESS** — numbers land as runs complete.
> Workspace rule: everything below lives inside `GOLDEN_BASELINE/`.
> GOLDEN_BASELINE git repo initialized this phase:
> `69a65fa` PRISTINE (byte-exact fe45c47) → `e94388e` PHASE-0 tooling.

## 1) Identity & provenance (PROVEN FROM CODE)

| File | Blob | Matches |
|---|---|---|
| src/economy.py | `902b8479…` | commit `fe45c47` (Phase 12) exactly |
| src/planner.py | `7d53a183…` | v14-confirm→Phase12 lineage |
| main.py | `8eb8fe53…` | same lineage src/main.py |
| strategy/constants/actions/task/gamestate/navigation | identical to HEAD working tree |

Historical record (83-game vs starter, contemporaneous): **$85,212 avg / 100% wins ×9** (v14), $85,517 (v15), $83,907 (v16).

## 2) Protocol (identical to tests/test_benchmark.py)

```
make("kaggriculture", configuration={"episodeSteps": 720, "seed": N}, debug=False)
env.run([agent_function, "starter"])
score = env.steps[-1][0].reward     # final money
```

Seeded episodes → deterministic (referee `resolve_episode_seed`). Arms run in
separate OS processes (each exposes its own top-level `src` package).
Runner: `tools/phase0_ab_runner.py`. Oracle: `tools/g0_parity.py`.

## 3) G0 Replay Parity — **PASS**

Double-run, seeds 1–10, bit-identical trajectory fingerprints:

| Seed | Fingerprint | Score |
|---|---|---|
| 1 | `66b7de3b…` | $95,940 |
| 2 | `2b44a57b…` | $88,785 |
| 3 | `c1cb50a2…` | $100,710 |
| 4 | `784a079b…` | $102,336 |
| 5 | `e7cd48f5…` | $94,893 |
| 6 | `09c2bc6a…` | $108,290 |
| 7 | `e89be6b5…` | $77,300 |
| 8 | `cf612725…` | $61,982 |
| 9 | `1cac2409…` | $93,458 |
| 10 | `a621e722…` | $84,395 |

**Verdict: PASS — replay is bit-reproducible. Any future change with its
toggle OFF must reproduce these exact fingerprints.**
Sub-total seeds 1–10: mean **$90,809**, min $61,982, max $108,290.

## 4) A/B: GOLDEN_BASELINE vs HEAD (seeds 1–30, vs starter)

Executed 2026-08, both arms in parallel, identical protocol & seeds.
Artifacts: `tools/out/ab_golden.json`, `ab_head.json`, `ab_comparison.md`.

| Metric | GOLDEN_BASELINE | HEAD | Δ |
|---|---|---|---|
| Mean | **$85,022** | $68,544 | **+$16,478** |
| Median | $85,518 | $70,885 | +$14,633 |
| Min | $57,037 | $44,955 | +$12,082 |
| Max | $108,290 | $91,032 | +$17,258 |
| Std | $11,680 | $10,286 | — |
| Wins vs starter | 30/30 | 30/30 | — |
| Paired-seed wins | **24 / 30** | 6 / 30 | — |

Paired delta (GB − HEAD): mean **+$16,478**, median **+$18,422**,
range [−$14,119 … +$37,793].
Negative pairs (HEAD better): seeds **8, 13, 14, 15, 20, 30** (6 of 30).

> Terminology note: "negative seed" above means *paired regression vs the
> other arm*, NOT a loss to starter (both arms beat starter in every game).

### Cross-validation of history

GOLDEN_BASELINE's fresh seeded mean (**$85,022**) reproduces its
contemporaneous unseeded 83-game record ($85,212 ±) almost exactly.
**Environment-drift hypothesis is eliminated**: the old configuration
still scores ~$85k today. HEAD's drop to ~$68.5k is a real, current,
code-borne regression — fully consistent with earlier spot measurements
($69,985–$74,737).

Additionally, GB's A/B scores on seeds 1–10 match the G0 parity runs
bit-exactly ($95,940 / $88,785 / …) — three independent processes,
identical results.

## 5) Verdict & gate

| Gate | Criterion | Result |
|---|---|---|
| Reproducibility oracle | bit-identical double replay | ✅ PASS 10/10 |
| Baseline superiority | GB > HEAD on same seeds | ✅ PASS (+$16.5k mean, 24/30 pairs) |
| History consistency | today ≈ historical record | ✅ PASS ($85,022 ≈ $85,212) |
| Reference integrity | pristine commit untouched | ✅ `69a65fa` |

**PHASE 0 VERDICT: COMPLETE — GOLDEN_BASELINE confirmed as the correct
reference. Green light for Phase 1 (candidate extraction/classification)
and Phase 2 (incremental batches P3 → P1 → P2 → P4), each gated by this
harness and the ≥90% safety floor relative to $85,022 (= $76,520).**

