# Behavioral Clones (umbrella)

All leader behavioral clones live in this one folder, one self-contained
subpackage per replay source:

```text
leader_behavioral_clones/
├── KAWASHIGI/        clone of replays/LEADER DATA/{0,1}KAWASHIGI.json (historical)
└── Ryo_Hasegawa/     clone of replays/LEADER DATA/Ryo Hasegawa-8-22-2026.json
```

## Rules

1. **One clone = one provenance chain.** Each subpackage cites exactly its
   own replay file(s) and must never be updated from any other source
   (other replays, leaderboard stats, or "OUR DATA").
2. **No cross-imports between clones.** Every clone carries its own
   `state / config / policy / actions / validation / tests` layers.
   This is deliberate: KAWASHIGI is a frozen, parity-validated historical
   artifact, and Ryo's single-game provenance differs fundamentally
   (one observation, no cross-seat confirmation). Sharing code would
   entangle two artifacts with different evidence standards; the only
   duplicated file is the env-contract observation adapter (`farm_state.py`),
   which encodes environment schema knowledge, not player behavior.
3. **Provenance tags everywhere:** MEASURED / INFERRED / UNKNOWN / ENV,
   defined in each package's `config/schedule.py`.
4. **Research/benchmark only.** Clones never ship, never touch `src/`,
   and are not derived into production strategy by construction.

## Why the folder was reorganized

The old layout had `leader_behavioral_clone/` at the repo root with no
`__init__.py`. Its tests therefore collected under the bare module name
`tests.test_encoder`, colliding with the root `tests/` package: whichever
pytest collected first hijacked `sys.modules['tests']`, and the other
side failed collection with `ModuleNotFoundError: No module named
'tests.test_...'` (9 errors on a full `pytest --collect-only`). Moving
both clones under this umbrella package with proper `__init__.py` files
makes every module path unique and fixes those collection errors at the
root cause, without touching `src/` or root `tests/`.

## Usage

```bash
# KAWASHIGI (two-replay provenance; encoder/validation layers exist HERE only)
python -m leader_behavioral_clones.KAWASHIGI.tests.test_encoder
python -m leader_behavioral_clones.KAWASHIGI.validation.decision_trace

# Ryo_Hasegawa - REBUILT on the proven production architecture
#   (agent.py + ryo_engine.py + ryo_planner.py, MarketEngine/FarmPlanner
#    pattern; NO encoder/validation layers. See
#    docs/reports/active/RYO_FIDELITY_CLOSURE_REPORT.md.)
# 2026-08-25 audit: removed stale commands that referenced modules deleted
# by that rebuild (Ryo tests/test_encoder, Ryo validation/decision_trace,
# research/smoke_ryo_clone.py) - none exist in the tree.
python tools/run_m30_vs_clones.py     # both clones vs our agent, dev seeds
python tools/leader_clone_sim.py      # subprocess-isolated matches -> tools/out/
```
