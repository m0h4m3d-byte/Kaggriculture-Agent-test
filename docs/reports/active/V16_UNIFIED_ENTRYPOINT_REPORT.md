# V16 UNIFIED ENTRYPOINT — PROMOTION REPORT

**Date**: 2026-08-25 · **Scope**: production entry point · **Status**: BUILT & LOCALLY VERIFIED — ready for Kaggle upload
**Defect class**: silent behavioral drift between the two agent entry points (audit finding #1)

---

## 1. The defect being closed

The repo-root `main.py` is what Kaggle actually executes from the submission tarball,
while **every** local benchmark/gate (`test_benchmark.py`, `g0_parity.py`,
`phase0_ab_runner.py`, `p12_full_30seed.py`) imports `src.main.agent_function`.

Root `main.py` was missing the argument pair that `src/main.py:69-70` passes to
`MarketEngine.build_orders`:

```python
unlocked_shops=list((obs.get("town") or {}).get("unlocked_shops") or [])
```

Consequence: the promoted **V2A advisory (YARN_STORE signal) never fired on the
shipped path**, and all historical $84k-$87k benchmark numbers were measured on a
path that differed from what ships. Decisive pre-fix experiment:
`build_orders(unlocked_shops=None vs [] vs ['YARN_STORE'])` yields different
BUY_ANIMAL output; local kaggle_environments exposes `town.unlocked_shops` from
step 0.

## 2. The fix — verbatim unification

Root `main.py` := `src/main.py` copied byte-for-byte (NOT an import shim: Kaggle's
`get_last_callable` resolves the last `def` inside the executed file itself, so the
function must physically live in `main.py`).

| file | md5 before | md5 after |
|---|---|---|
| `main.py` | `ba7832dc10ee0849e1834b27e1973e53` | `523f7f156d7ab605a7ac52b2d7191dcc` |
| `src/main.py` | `523f7f156d7ab605a7ac52b2d7191dcc` | *(unchanged)* |

Net diff vs previously-shipped root main.py: **+4/-3 lines** (the `unlocked_shops`
argument + docstring sync). `src/main.py` untouched → zero risk to measured paths.

## 3. Permanent anti-drift pinning

New suite `tests/test_entrypoint_parity.py` (**3/3 passed in 4.51s**):
1. `main.py` and `src/main.py` must be **byte-identical** (md5 equality).
2. Both modules expose a callable `agent_function`.
3. A real `kaggle_environments` episode (seed 13, 240 steps) driven through EACH
   entrypoint produces **bit-identical trajectory fingerprints** and final reward.

## 4. Full-length head-to-head proof — PASS

`tools/verify_unification.py` ran full 720-step deterministic episodes through both
entrypoints (`tools/out/unification_verify.json`):

| seed | root | src | trajectory fingerprints equal |
|---|---|---|---|
| 1 | $93,203 | $93,203 | ✅ `53f5d4dd95785965…` |
| 8 | $72,876 | $72,876 | ✅ `af2f3aaa82cbb837…` |
| 13 | $60,011 | $60,011 | ✅ `602ee7dd20b7cfb0…` |

**VERDICT: PASS** — the shipped entrypoint now behaves exactly like the measured one.
Extra src-path score sample: seed 25 = $94,093 · seed 27 = $97,041.

## 5. Full 30-seed production-band revalidation

Rerun of `tools/p12_full_30seed.py` (720 steps × 30 seeds vs starter) was
**launched and still executing at report time** (results land unbuffered at
`tools/out/p12_rerun.log` on process exit; ~5-15 min runtime on this machine).

Non-blocking justification: the rerun exercises the **src path, whose code is
byte-unchanged** by this promotion (only root main.py changed), on a
deterministic environment - so it is expected to reproduce the historical
p12 figures exactly:

| metric | documented target |
|---|---|
| mean | $84k-$87k |
| min | >= $60k |
| wins | 30/30 |

Spot-check already consistent with the band (§4): seeds 1/8/13/25/27 →
$93.2k / $72.9k / $60.0k / $94.1k / $97.0k.

Check completion with:
`python -c "print(open('tools/out/p12_rerun.log','rb').read().decode('utf-16'))"`

## 6. Release artifact

* `submissions/v16_unified.tar.gz` — **sha256 `16b50b077494a452c4fccf4c764c71476628579beb786cf50756892bea2ed307`**
* Layout parity with the proven `v15_fixed.tar.gz`: `main.py` + nine `src/*.py`
  (no `src/__init__.py`, matching PEP-420 namespace behavior Kaggle accepted).
* Round-trip verified: all 10 archived members byte-match the working tree.
* Manifest: `submissions/v16_unified_SHA256SUMS.txt` (tarball hash line 1 +
  per-member hashes) — verify after every upload.
* Builder: `tools/build_submission.py` — **refuses to build** unless
  `main.py == src/main.py` (drift can never ship silently again).
* Rollback anchor: `submissions/v15_fixed.tar.gz` left untouched.

## 7. Upload instructions & residual unknowns

1. Upload `v16_unified.tar.gz`; confirm the platform accepts it (episode completes).
2. Residual unknown (Phase-0 of the original plan, Kaggle-side only): we cannot
   locally prove *which* file the platform executes from a tarball. If desired,
   burn ONE Validation Episode with a temporary `print("ENTRYPOINT=<marker>")` in
   `main.py` and inspect the logs; then rebuild without the marker.
   Given byte-parity with the previously-accepted artifact layout, execution risk is low.
3. Ladder expectation: the local↔Kaggle competitive gap (~$33k-$46k documented in
   AI_CONTEXT §7) is unchanged by this fix; V2A upside on the real ladder remains
   the documented ~$1.3k-scale edge, not the $40k gap solver. The next real
   lever stays worker-movement waste + irrigation deficit (AI_CONTEXT §11).
