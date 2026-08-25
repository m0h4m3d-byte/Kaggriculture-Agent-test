# Batch 6a — V2A Promotion to Default (final gate)

**Date**: 2026-08-24 · **State**: V2A now shipped default (`KAGG_P4_V2A` default `"1"`)

## What was decided
Per user instruction, `KAGG_P4_V2A` (sheep-floor 8 in no-YARN worlds) is **now the default ON** in
`GOLDEN_BASELINE/src/economy.py` (line 291: `os.environ.get("KAGG_P4_V2A", "1")`). The pristine baseline
remains reachable via opt-out `KAGG_P4_V2A=0` (no code deleted). P3 (crop constants = referee) stays merged.

## Gates run (sequential, same tools)

### G0 isolation — opt-out arm reproduces pristine GB bit-exact
`KAGG_P4_V2A=0`, 30 seeds vs starter:
mean **85,022.03** · median 85,517.5 · min 57,037 · max 108,290 · wins 30/30
→ byte-identical to Phase-0 reference (mean 85,022.03…). Full isolation of the toggle.

### A/B — shipped default (V2A on, clean env) vs starter
mean **86,355.47** · median 88,335.0 · min 60,011 · max 108,290 · wins 30/30
→ matches Batch-5 V2A **exactly** (86,355.47 / 60,011): +$1,333 vs GB, min raised by +$2,974 (seed-8 flip kept).

### A/B corroboration vs random
mean **85,695.8** · median 87,486.0 · min 56,975 · max 112,076 · wins 30/30 (260 s)
→ corroborates the starter curve; positive mean and 30/30 wins held under non-deterministic opponent.

## Verdict
- No conflict with P3 (opt-out = pristine incl. P3 corrected constants; default recovers V2A numbers exactly).
- Starter is the deterministic, decision-grade evidence: **GREEN on promotion of V2A to default.**
- Enjoyed determinism: all three arms from identical clean checkout — totals and tails reproducible.

## Files
- tools/run_promotion_gates.py (chain, strictly sequential)
- tools/out/promo_off_starter.json / promo_default_starter.json / promo_default_random.json + .log
- tools/nav_probe.py + tools/out/nav_assessment.json (Batch-6 nav gate)