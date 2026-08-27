# P0 — ENGINE SERVER PARITY — STATUS: DONE (pricing aligned, SELL follow-up)

Date: 2026-08-25 · Owner: Kaggriculture competitive program
Artifacts:
- `tools/engines/kaggriculture_server.py`  (vendored GitHub-master reference)
- `tools/engine_server_patch.py`           (activate/deactivate monkey-patch)
- `tools/engine_server_parity.py`          (parity gate over ladder replays)

## 1. Problem
The installed site-packages kaggriculture engine ships the OLD pricing shapes
(CARROT/TOMATO/EGG use linear/log). The Kaggle SERVER (and GitHub-master)
uses the `hinge` shape for those three (see D0 report §2-L2). Every local BATCH
gate (30-seed, T5c, A/B) therefore optimised against NON-server price curves.
Goal of step-0: make local gates price like the server.

## 2. What was built
1. **Vendored reference** — `tools/engines/kaggriculture_server.py`, downloaded
   from GitHub-master, provenance header + SHA256
   (`BC8A54...653E`). It differs from site-packages ONLY by hinge.
2. **Patch module** — `tools/engine_server_patch.py` swaps the loaded engine
   module's `MARKET_PARAMS`, `_shape`, and `market_price` for the server
   versions. Idempotent, reversible (`activate()`/`deactivate()` + a
   `server_pricing` context manager). For default-config worlds,
   `_new_market(params=None)` resolves `params = MARKET_PARAMS` (module-global
   identity) ⇒ patched curves are used automatically. Override worlds go
   through `_resolve_market_params` which reads the patched globals too.
3. **Parity gate** — `tools/engine_server_parity.py` recomputes each recorded
   turn's pre-trade price from the recorded inventory snapshot under both PATCHED
   and OLD params and compares with the recorded server price.

## 3. Gate results (8 replays × 719 turns × 9 products = 51,768 cells)
| arm     | total mismatch cells | accuracy |
|---------|----------------------|----------|
| **PATCHED** (server/hinge) | 4,594 | **91.13%** |
| OLD (installed)            | 10,452 | 79.70% |

Per hinge product (the server-only shape):

| product | cells | patched_bad | old_bad | verdict |
|---------|-------|-------------|---------|---------|
| CARROT  | 5752  | **151**     | **5515**| hinge decisively correct (94% → 4%) |
| TOMATO  | 5752  | **205**     | 413     | hinge better (×2) |
| EGG     | 5752  | **236**     | 579     | hinge better (×2.5) |
| WHEAT/MILK/... (control) | — | identical | identical | params unchanged as designed |

Why not 100%: the gate deliberately skips mid-turn trade processing, so any
product traded during turn k moves its price vs the pre-trade snapshot — that
cell is counted as a mismatch in BOTH arms equally (controls are identical).
The bit-exact oracle that DOES process trades is `econ_twin_validate.py`
(D0, best episode 98.5-99% price accuracy; residual = unmodeled production).

## 4. Integration contract for the 30-seed gate
Before `make("kaggriculture", ...)` in any local-gate harness:
```python
import tools.engine_server_patch as esp  # or engine_server_patch when tools on path
esp.activate()
```
This is a PRICING-only alignment. The server's SELL-from-hands (shed_adj)
behaviour is NOT in either engine copy; it is modelled in `tools/econ_twin.py`
and remains a separate, documented follow-up for the gate harness.

## 5. ADDENDUM (2026-08-25 evening): end-to-end propagation PROOF + starter-neutrality
Follow-up #1 below was executed (`tools/run_30seed_server.py`) and then audited with a
three-probe chain after the re-baseline reproduced the stock gate bit-exactly
(mean $89,413 == _gate18_promo.log), which had raised a dead-patch suspicion:

| probe | file | result |
|---|---|---|
| numerics | `tools/probe_micro_chain.py` | with activate(): EGG@inv200 = 130,765 (stock 640), CARROT@9000 = 531 (43) — patch writes land in-module |
| runtime routing | `tools/probe_journal.py` seed5 full game | ALL 13,585 interpreter pricing calls flow through engine.market_price; STOCK/SERVER journals diverge at call #68 exactly on CARROT base 36→35; sha1 differs |
| outcome | same run | final money identical seed-by-seed |

**Resolution:** patch is live end-to-end; hinge-repriced products are observation-only
in our-policy-vs-starter playouts, so outcomes stay deterministic-identical.
Re-baseline numbers therefore stand as BOTH stock- AND server-curve measurements for this
pairing — no baseline migration required; server-curve risk remains ladder-concentrated
(§3 parity study / D0 twin).

## 6. Follow-ups (not in this scope)
- Wire `esp.activate()` into the canonical 30-seed gate entry point(s). — **DONE 2026-08-25**
  via `tools/run_30seed_server.py`; see §5 addendum.
- (Optional) fold shed_adj SELL into a forked engine for FULL server parity in
  local playouts — higher risk, tracked in D0 §4.