# KAWASHIGI Behavioral Clone

A pure behavioral clone of the `KAWASHIGI` player from the two Kaggle
"LEADER DATA" replays, built and validated at the *decision level* only.
It never runs the environment, never compares scores, and is not derived
from any other player's data or from "OUR DATA".

## 1. Objective

Reproduce, as closely as the evidence allows, the *decisions* the
KAWASHIGI agent makes in every hour of a game, and document exactly how
close the clone gets, with every rule tagged by its provenance:

- **MEASURED** — extracted verbatim from the leader replays (identical in
  both seats on the tagged days).
- **INFERRED** — consistent with both replays but not uniquely determined
  by them; an assumption of the model.
- **UNKNOWN** — not determinable from the replays alone.
- **ENV** — game constants copied from the kaggriculture environment.

The clone must never be updated from any source other than the two
LEADER DATA files listed below.

## 2. Data and provenance

| File | Seat | Identity | Score |
|------|------|----------|-------|
| `replays/LEADER DATA/0KAWASHIGI.json` | P0 | カワシギ | 67,433 |
| `replays/LEADER DATA/1KAWASHIGI.json` | P1 | カワシギ | 118,513 |

Both files contain the full 720-step observation/action history
(30 days x 24 hours) of the KAWASHIGI seat. Everything in this package
comes from these two files (the `ENV` constants come from the
kaggriculture environment source, which is game knowledge, not player
data).

## 3. Extraction method

1. **Hourly snapshot builder** — every step's observation was reduced to
   a compact row (day, hour, money, hands, hires, seed inventory, shed
   stock, plant/animals/weed tiles, market orders of both seats).
2. **Market-order extraction** — every `BUY_*`, `HIRE`, `SELL`,
   `BUILD_*` order was counted per day from the *market order list* of
   the leader's seat (not from the opponent's observation of it).
3. **Field-op extraction** — `PLANT` / `FERTILIZE` / `DIG` / `BUILD`
   farmer operations were counted per day from the leader's `farmer`
   + `hands` op lists.
4. **Cross-seat comparison** — the two games were compared day by day;
   identical values became MEASURED, disagreements became UNKNOWN.
5. **Rule synthesis** — the daily quantities were grouped into schedules
   (hires, animals, seeds, wheat feed, sells) and operating rules, all
   stored in `config/schedule.py` and `policy/decisions.py`.

## 4. Provenance classification

- **MEASURED**: days 0-15 are script-identical in both seats for every
  decision (hires, animals, seeds, wheat feed, land, day-0 opener).
  Additional measured points: day 11 animals (2), day 14 hires (8),
  day 16+ wheat seed replanting, late carrot seed buys (game 0 values),
  melon dump days 10-11, first milk/wheat sell days, fertilize start
  day 14, day 29 hires (8) and final liquidation.
- **INFERRED**: worker maintenance at 12 from day 10; the 3.5-day wheat
  feed buffer after day 15; the wheat field target; daily sell *set*
  (item + presence); daily fertilize target up to 20.
- **UNKNOWN**: exact sell *quantities* and hours (the leader submits
  small repeated SELL orders all day; many are rejected), wool sell
  days after day 12, some dig days, and the carrot seed days in game 1.

## 5. The decision model (files and roles)

```
leader_behavioral_clone/
  agent.py                 agent entry: FarmState -> plan -> hourly orders
  state/farm_state.py      observation wrapper (money, tiles, stock, seeds)
  config/schedule.py       every parameter + provenance tag
  policy/decisions.py      DayPlan (hires/land/animals/seeds/feed/sells)
  actions/encoder.py       turns the plan into concrete farmer/hands/market ops
  validation/analyze_replay.py  leader decisions from a replay
  validation/decision_trace.py  clone plans vs leader decisions (no env run)
  tests/test_encoder.py    unit tests for the encoder
```

Pipeline: `agent(obs)` wraps the observation in `FarmState`, `plan_day()`
produces the day plan (recomputed at hour 0), and `Encoder` converts it
into the farmer, hands and market order lists for the current hour.

## 6. The extracted policies

**Days 0-9 — scripted expansion (MEASURED).**
- Hires: 5, 0, 4, 5, 5, 4, 4, 8, 11, 12.
- Animals: d0 2 COW+2 SHEEP, d3 1 COW, d5 1 COW, d7 2 COW+2 SHEEP,
  d9 2 COW.
- Land: d6 unlock NE, d11 unlock SW (SE never unlocked).
- Seeds: melon 12 + wheat 7 on d0; wheat 7 on d4; strawberry 4 on d5;
  strawberry 3 + carrot 8 on d6; strawberry 1 + wheat 4 on d7;
  strawberry 11 + wheat 5 on d8; wheat 2 on d9.
- Wheat feed: 9, 5, 4, 0, 6, 2, 6, 2, 14, 11.

**Days 10-15 (MEASURED script; one-day divergences only).**
- Wheat feed: 42, 16, 9, 8, 8, 8.
- Seeds: wheat 1 on d10; strawberry 23 + wheat 11 on d11; wheat 3 on d12;
  nothing on d13 (the leftover day-11 strawberry seeds are planted);
  wheat 1 on d14; wheat 9 on d15.
- Melon dump: the entire melon stock is sold on d10 (peak price ~270)
  and the remainder on d11.
- Milk sells: d8 (opening yield), then daily from d11. Wheat sells: d0
  (3), d5, d9, d10, then daily from d13; d11-12 are sell-free days.

**Days 16-29 — operating rules (INFERRED, with MEASURED anchors).**
- Wheat seeds: MEASURED schedule 5, 1, 3, 3, 6, 5, 8, 6, 3, 16, 7, 11
  (d16-27); the dying strawberry field is progressively replanted.
- Carrot seeds (MEASURED game-0): 1, 2, 3, 1 on d22, 23, 25, 27.
- Wheat feed: `max(0, int(herd * 3.5) - shed_wheat)` from d16.
- Fertilize: every day from d14 up to 20 strawberry tiles, after
  collecting the daily animal fertilizer; sell excess (no sell on d2, d11).
- Digging: weeds and dead crops are cleared from d17 to d28 (never
  before d17, never on the final day).
- Final day: 8 hires, sell everything (WHEAT, MILK, WOOL, STRAWBERRY,
  CARROT, FERTILIZER).

## 7. UNKNOWN-level behaviors

- **Sell quantities** — the leader's SELL orders are small (<= 7 units)
  and repeated hourly; many are rejected when the shed cannot cover
  them. The daily total tracks the stock available at the sell moment,
  which cannot be predicted at day level.
- **Wool sell days** — from d13 wool is sold on most odd days and some
  even days, with day-12, 16, 20 skipped in both games and a few
  game-specific skips; no rule explains the skips (they are not price
  driven: wool is sold even at price 1).
- **Dig days** — d21/23/24/25 in one game each show no dig despite
  weeds; the leader skips clearing on heavy selling days.
- **Carrot seeds in game 1** — the days differ (21, 22, 24, 25 instead
  of 22, 23, 25, 27), although the total quantity is the same (~15).
- **Game-1-only buys** — 2 wheat seeds bought on d28 (game 0 bought
  none); fertilizer sold on d22 (game 0 sold none).

## 8. Validation methodology

`validation/decision_trace.py` compares, for every day of both replays,
the leader's observed decisions against the plan the clone would produce
from the same day-0 observation. No environment is run; each category
is scored per day:

- `hires(exact)` on scripted days, `hires(+/-3)` otherwise;
- `animals(exact)` on animal days, `animals(none)` otherwise;
- `land` on d6/d11; `plant` presence (including leftover-seed planting);
- `seeds.<crop>(exact)` on scripted seed days, `(presence)` after d16;
- `wheat_buy(exact)` on d0-15, magnitude (factor < 4) after;
- `sell.<item>` presence per day;
- `fertilize` presence from d14; `dig` presence from d17.

## 9. Validation results

Two games x 30 days = 60 day-pairs.

| category               | matched | total | pct  |
|------------------------|---------|-------|------|
| animals(exact)         |      14 |    14 | 100% |
| animals(none)          |      46 |    46 | 100% |
| dig                    |      20 |    24 |  83% |
| fertilize              |      60 |    60 | 100% |
| hires(+/-3)            |      36 |    36 | 100% |
| hires(exact)           |      24 |    24 | 100% |
| land                   |      60 |    60 | 100% |
| plant                  |      60 |    60 | 100% |
| seeds.CARROT           |      10 |    10 | 100% |
| seeds.CARROT(exact)    |      22 |    22 | 100% |
| seeds.CARROT(presence) |      24 |    28 |  86% |
| seeds.MELON            |      38 |    38 | 100% |
| seeds.MELON(exact)     |      22 |    22 | 100% |
| seeds.STRAWBERRY       |      38 |    38 | 100% |
| seeds.STRAWBERRY(exact)|      22 |    22 | 100% |
| seeds.WHEAT            |      10 |    10 | 100% |
| seeds.WHEAT(exact)     |      22 |    22 | 100% |
| seeds.WHEAT(presence)  |      27 |    28 |  96% |
| sell.CARROT            |      60 |    60 | 100% |
| sell.FERTILIZER        |      59 |    60 |  98% |
| sell.MELON             |      60 |    60 | 100% |
| sell.MILK              |      60 |    60 | 100% |
| sell.STRAWBERRY        |      60 |    60 | 100% |
| sell.WHEAT             |      60 |    60 | 100% |
| sell.WOOL              |      51 |    60 |  85% |
| wheat_buy(exact)       |      32 |    32 | 100% |
| wheat_buy(magnitude)   |      28 |    28 | 100% |

Days with any mismatch: 16/60. All mismatches are in the UNKNOWN
categories of section 7; every MEASURED and INFERRED decision matches.

## 10. Where the clone matches and where it does not

**Matches exactly (100%):** everything on days 0-15 in both games —
hires, animals, land, all seed buys, all wheat feed buys, melon dump,
day-0 opener; plus daily sell *presence* for MILK, WHEAT, STRAWBERRY,
CARROT and MELON in all 60 day-pairs; plus plant, fertilize, and final
day behavior.

**Does not fully match:** the *quantities* of daily sells (not
predictable at day level), wool sell presence (85%), dig presence (83%),
carrot seed days in game 1 (86% presence), one d28 wheat-seed buy, and
the d22 fertilizer sell of game 1. These are all UNKNOWN-level and are
documented as the leader's own variability rather than model errors.

## 11. Limitations and assumptions

- **Decision-level only.** The validation proves the clone *decides*
  like the leader; it says nothing about the resulting score (a score
  comparison was deliberately excluded).
- **Sell quantities are not modeled.** The leader's stock-aware hourly
  sell loop is approximated by "sell the full stock of the chosen items
  at the sell hour".
- **Fixed schedules for days 0-15.** The leader's script is assumed
  constant; a different opponent could change its reaction.
- **Game-0 preference.** Where the two games disagree (carrot days,
  d22 fertilizer), the game-0 behavior was chosen.
- **INFERRED parameters** (worker target 12, feed buffer 3.5 days, field
  targets, fertilize cap 20) reproduce the observations but are not
  proven optimal or unique.

## 12. Usage

```bash
# unit tests for the encoder (farmer/hands/market op generation)
python -m leader_behavioral_clones.KAWASHIGI.tests.test_encoder

# decision-level validation vs the two LEADER DATA replays
python -m leader_behavioral_clones.KAWASHIGI.validation.decision_trace

# use the clone as an agent
from leader_behavioral_clones.KAWASHIGI.agent import agent, reset
```

Validation is deterministic: the same output is produced every run
(days with any mismatch: 16/60).

## 13. Package location note

This package was moved verbatim from `leader_behavioral_clone/` to
`leader_behavioral_clones/KAWASHIGI/` (umbrella folder for all clones).
Only mechanical path fixes were applied: this README's usage commands,
the absolute-import prefix in `tests/test_encoder.py`, the repo-root
computation in `validation/decision_trace.py`, and the added
`__init__.py` files that make the pytest module path unique
(`leader_behavioral_clones.KAWASHIGI.tests...` instead of a colliding
bare `tests.*`). No behavioral file was changed.
