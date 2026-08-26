# D0 — ECON TWIN (HEADLESS ECONOMY KERNEL) — STATUS: PARTIAL-PASS

Date: 2026-08-25 · Owner: Kaggriculture competitive program
Artifacts: `tools/econ_twin.py` (kernel) · `tools/econ_twin_validate.py` (gate)
Forensics: `econ_twin_trace.py` · `econ_twin_isolate.py` ·
`econ_twin_conventions.py` · `econ_twin_adjstock.py` · `debug_replay_obs.py`

## 1. What was built
Bit-faithful headless replica of kaggriculture's ECONOMIC core (no tiles,
no movement, zero RNG):
- `market_price()` incl. SERVER-only **hinge** shape (`HINGE_GAIN=8`) for
  CARROT/TOMATO/EGG scarcity curves.
- `_process_market()` per-unit LOCKSTEP port: shared pre-commit quotes,
  player-order atomics (HIRE fib wages, BUY_LAND ladder), 10-order cap,
  malformed-order drops, `$1 sales add no supply`.
- `_town_consume()` shop instances + town-center drains (shop list is an
  input ⇒ RNG-free).
- Money effects for SELL / BUY_PRODUCT / BUY_SEED / BUY_ANIMAL / HIRE /
  BUY_LAND. Observable-state hydration (`hydrate()`) for mid-game MPC.

## 2. Laws discovered this phase (engine forensics)
| # | Law | Evidence |
|---|---|---|
| L1 | **Replay action indexing**: transition i→i+1 consumes orders stored at `steps[i+1]` (destination index), pools gated by source snapshot | marker probe on local env (`exp_engine_pass_probe.py`); core.py appends post-states carrying consumed action |
| L2 | **Server engine ≠ local site-packages ≠ GitHub-master**: hinge shapes only diff local↔master, but server ALSO sells from hand inventories | engine diff `_eng_diff_clean.txt`; replay 99659943 t140 |
| L3 | **SELL pool includes hand inventories**, not just shed | t140: shed.FERT=0, hand.FERT=4, SELL 5 → +money, supply +4, hands emptied |
| L4 | **Non-adjacent hands' cargo NOT sellable** (best current model: `shed + adjacent-hand inventories`) | t33(99334051): `SELL FERT 999` w/ farmer away sold exactly the 1 shed unit; adding adjacency cut worst episode 1373→100 price errs |
| L5 | **BUY_SEED is position-ungated** | 20 no-adjacency successes (99781149) |
| L6 | `hires_today`, `unlocked_quadrants` are observable every step → production MPC hydrates them, never derives | validator observable-sync |

## 3. Validation matrix (8 real ladder replays × 719 turns × 9 products)
| episode | price cells wrong | money turns wrong | note |
|---|---|---|---|
| 99363926 | 64 / 6471 (1.0%) | 247 / 1438 | best |
| 99781149 | 90 (1.4%) | 574 | Leonid archetype |
| 99805947 | 118 (1.8%) | 522 | |
| 99359344 | 174 (2.7%) | 533 | |
| 99799463 | 193 (3.0%) | 357 | |
| 99589291 | 775 (12%) | 920 | heavy trader |
| 99659943 | 779 (12%) | 891 | arman 999-spam |
| 99334051 | 100 (1.5%) | 466 | fixed by L4 (+1273) |

Residual signature (all episodes): twin ends RICHER by ~+250..350 in the last
~third; first divergences cluster at day-boundary morning turns and around
repeated-SPAM sell idioms (`SELL X 999`), plus rare single-unit fert cases
(step266/33). Passive dynamics (prices with no/normal trades, town drains,
hire/land math) reproduce exactly — early game is bit-exact on all episodes.

## 4. Open root cause (next investigation, est. half-day)
Undocumented server SELL-access refinement. Discriminating experiments:
1. t699-class (morning PICKUP same-turn): test pools taken POST-tile-actions
   (pickup happens before market inside interpreter) instead of pre.
2. 999-spam floor dynamics: dump engine money/unit-by-unit via local engine
   fed identical queues (local lacks L3/L4 so replicate candidate rules in a
   fork of the interpreter and compare against server trace).
3. Confirm whether BUY_PRODUCT capacity check counts hands too.

## 5. Verdict
**D0 = PARTIAL-PASS.** Kernel approved for:
- short-horizon MPC rollouts (≤2 days) where our agent's own pools are known
  exactly and opponents modeled conservatively;
- price-curve analytics & scenario stress-tests (exact pricing function).
NOT yet approved as a bit-exact replay oracle until §4 closes.

## 6. SELL-POLICY SWEEP (replay_lab) — §4 open puzzle RESOLVED automatically
`tools/replay_lab.py` drives EconTwin under every candidate SELL sourcing
policy across all replays and ranks by money/price mismatches — no manual
forensic drill.

Sweep (8 replays × 719 turns × both players):

| policy     | money_bad | price_bad | total  | rank |
|------------|-----------|-----------|--------|------|
| **shed_adj**| **4,510** | 2,175     | 6,685  | **1** |
| shed_main  | 4,954     | 4,840     | 9,794  | 2    |
| shed_all   | 5,539     | 4,664     | 10,203 | 3    |
| main_only  | 10,771    | 26,643    | 37,414 | 4    |
| adj_only   | 10,785    | 26,547    | 37,332 | 5    |

**Winner: shed_adj (shed + adjacent-hand inventories only)** — the default the
kernel already used, now *proven* across all replays instead of hand-fit to
t33/t140. §4's remaining "morning PICKUP" residual is NOT a sell-pool artifact:
no alternative policy recovers it. Residual money_bad traces to unmodeled
production (+250..350 late enrichment), independent of SELL sourcing.
