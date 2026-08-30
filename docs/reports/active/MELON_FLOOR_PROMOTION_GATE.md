# MELON_FLOOR PROMOTION GATE — ROUND LOG (2026-08-29)

**Round:** ladder rung 1 of 7 (`KG_LEADER_FORENSICS.md` §7 / `AI_CONTEXT.md` ladder).
**Candidate:** `KAGG_SENTINEL_MELON_FLOOR=100` (promote OFF → ON in `src/economy.py`).
**Scope discipline:** tools + tests + docs ONLY this round until verdicts; `src/`
untouched (default stays `0.0`); **NO push, NO Kaggle upload** (rule 9).

## 0. Candidate definition (economy.py:662-664, pinned by unit tests)
```python
if (SENTINEL_MELON_FLOOR > 0 and crop == "MELON" and day >= 12
        and prices.get("MELON", 250) < SENTINEL_MELON_FLOOR):
    continue
```
Effective window: the **d12-13 tail** of the melon seed window (d0..d13,
cap 6/day after d0). It is a BUY-side crash guard matching leader constant 4
(zero melon seed buys after the d12 crash in both recorded leader pairs).
Honest scope note: the ladder backtest (5 recorded games) measured ZERO saved
seeds there — the value claim is *insurance in worlds where melon crashes
before d12/d13 while we are still below seed target* (shared/server markets,
documented: ladder 113@d15→1@d18; leader world 91@d12). The SELL-side leak
(-$12,737 sub-floor) is harvest-side and stays parked (MELON_EARLY_EXIT).

## 1. Mechanical fix required BEFORE any gate (tools only)
Both gate tools hardcoded arms `("0","1")`. For a price-floor flag, ON="1"
means "fire if MELON < $1" = **never fires** = the gate would measure nothing
by construction. Fixed:
- `tools/gate_ab_p30.py`: `--flag` + `--onval` args, dynamic `FLAG_NAME` env
  injection, banner prints the real flag name.
- `tools/reality_gate_hard.py`: `--onval` arm override + banner shows arms.

## 2. Unit pins (tests/test_sentinel_melon_floor.py — NEW, 7 tests)
`MarketEngine.build_orders` on a bare synthetic farm (empty shed/seeds/invs,
no animals, money 20000; only the sentinel can decide differently):
| pin | result |
|---|---|
| d12, MELON=91 < floor=100 → melon buy suppressed, WHEAT plan continues | PASS |
| d13, MELON=91, floor=100 → suppressed | PASS |
| d12, MELON=250 ≥ floor → top-up kept | PASS |
| d11 pre-window (even at 91) → legacy buy | PASS |
| floor=0 (OFF) at d12 crash → legacy buy (the counterfactual) | PASS |
| d14 beyond window → no melon buy on ANY path (sentinel never extends season) | PASS |
| shipped default still `0.0` (silent-flip tripwire) | PASS |
Full suite: **76 passed in 22.70s** (69 pre-existing + 7 new).

## 3. Toolchain smoke (seeds 1-2, vs starter, local stock engine)
BASE and BOOST **bit-identical** ($96,253 / $91,963, delta +0 both).
Expected and documented: local stock curves never break MELON before d20, so
the d12-13 guard never fires locally. Seed-1 BASE $96,253 matches the shipped
v18 reference in AI_CONTEXT — historical continuity intact.

## 4. CANONICAL P30 PAIRED GATE (seeds 1..30, stock engine, starter)
> RUNNING — this section is completed when the gate prints its verdict.
> PASS bar (value flags): mean ≥ +$500 AND worst ≥ −$2k. For this insurance
> rail the decisive bar is the worst-seed (no-harm) one; mean $0 + zero moved
> seeds = "provably harmless locally", which is the promotion-grade outcome
> the MILK_PEAK round already set precedent for (+$3 mean, shipped on
> ladder-backtest value evidence).

## 4.5 OPERATIONAL INCIDENT (documented for future gate rounds)
First launch used `Start-Process -NoNewWindow`: the gate subprocesses shared
the agent shell's console, and a subsequent foreground command console-close
killed children mid-run (rc=3221225786 = 0xC000013A STATUS_CONTROL_C_EXIT:
p30 seed-12 BASE, hard seed-20 flagon). Both runs died before verdict.
**Fix (now standard): relaunch with `-WindowStyle Hidden`** — each gate gets
its own console, immune to agent-shell teardown. Polling is done exclusively
via file reads, never via console commands. Partial first-run data still
usable as corroboration: KAWASHIGI seeds 8/12/14 deltas $+0, p30 seeds 1-11
all base==reference values.

## 5. HARD REALITY GATE (leader clones, server-hinge curves ON, seeds {8,12,13,14,20,23})
> RUNNING — this section is completed when the gate prints its verdict.
> This is where the sentinel can actually FIRE (server curves crash MELON
> from d12+) — the only layer that can show real positive deltas.

## 6. Verdict + decision request (filled at the end)
> PENDING.