"""Sanity checks for the clone's action format (no environment run).

Run:  python -m leader_behavioral_clone.tests.test_encoder
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from leader_behavioral_clones.KAWASHIGI.state.farm_state import FarmState
from leader_behavioral_clones.KAWASHIGI.policy.decisions import plan_day
from leader_behavioral_clones.KAWASHIGI.actions.encoder import Encoder

VALID_OPS = {
    "PASS", "NORTH", "SOUTH", "EAST", "WEST", "DROP", "PICKUP", "PLACE",
    "PLANT", "WATER", "HARVEST", "FERTILIZE", "DIG", "BUILD_COOP",
    "BUILD_PASTURE", "FEED", "COLLECT_FERTILIZER", "CARE",
}
VALID_MARKET = {"HIRE", "BUY_LAND", "BUY_SEED", "BUY_PRODUCT", "BUY_ANIMAL", "SELL"}
ITEMS = {"WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL",
         "FERTILIZER", "COW", "SHEEP", "GOOSE"}


def make_obs(day=0, hour=0, money=3000.0, tiles=None, shed=None, seeds=None,
             hands=0, farmer=(4, 4), market=None):
    tiles = tiles or [[None if (y < 5 and x < 5) else "LOCKED" for x in range(10)] for y in range(10)]
    return {
        "player": 0,
        "day": day,
        "step": hour,
        "farms": [{
            "money": money,
            "tiles": tiles,
            "farmer": list(farmer),
            "hands": [list((4, 4)) for _ in range(hands)],
            "unlocked_quadrants": ["NW"],
        }],
        "private": {
            "shed": dict(shed or {}),
            "seeds": dict(seeds or {}),
            "inventories": [{}] + [{} for _ in range(hands)],
        },
        "market": market or {"inventory": {}, "prices": {
            "MILK": 160, "WOOL": 200, "WHEAT": 25, "FERTILIZER": 100,
            "STRAWBERRY": 120, "CARROT": 35, "MELON": 250,
        }},
    }


def check(cond, msg):
    if not cond:
        print(f"FAIL: {msg}")
        sys.exit(1)
    print(f"ok: {msg}")


def test_day0():
    obs = make_obs()
    state = FarmState(obs)
    plan = plan_day(state)
    enc = Encoder(plan, state)
    check(plan.hires == 5, f"day0 hires = 5 (got {plan.hires})")
    check(plan.animals == {"COW": 2, "SHEEP": 2}, f"day0 animals (got {plan.animals})")
    check(plan.seeds.get("MELON") == 12, f"day0 melon seeds (got {plan.seeds})")
    check(plan.wheat_product == 9, f"day0 wheat product (got {plan.wheat_product})")
    act = enc.encode(state)
    check(act["farmer"][0] in VALID_OPS, f"farmer op valid (got {act['farmer']})")
    check(act["hands"] == [], "day0 hour0: no hands yet")
    for o in act["market"]:
        check(o[0] in VALID_MARKET, f"market op valid (got {o})")
    check(len(act["market"]) <= 10, f"market orders <= 10 (got {len(act['market'])})")
    hires = sum(1 for o in act["market"] if o[0] == "HIRE")
    check(hires == 5, f"day0 h0 market: 5 HIRE orders (got {hires})")
    # A day with more than 10 orders must spill into the next hour (e.g. day 11:
    # 12 hires + land + 2 animals + strawberry seeds + wheat product = 17).
    obs11 = make_obs(day=11, hour=0, money=30000.0, shed={"WHEAT": 60, "MELON": 8},
                     hands=0,
                     market={"inventory": {}, "prices": {
                         "MILK": 230, "WOOL": 151, "WHEAT": 25, "FERTILIZER": 100,
                         "STRAWBERRY": 120, "CARROT": 35, "MELON": 250}})
    st11 = FarmState(obs11)
    enc11 = Encoder(plan_day(st11), st11)
    a0 = enc11.encode(st11)
    a1 = enc11.encode(FarmState(make_obs(day=11, hour=1, money=30000.0,
                                         shed={"WHEAT": 60, "MELON": 8})))
    check(len(a0["market"]) == 10, f"day11 h0: exactly 10 orders (got {len(a0['market'])})")
    check(bool(a1["market"]), f"day11 h1: spillover orders present (got {a1['market']})")


def test_day10_melon_dump():
    tiles = [[None if (y < 5 and x < 5) else "LOCKED" for x in range(10)] for y in range(10)]
    melon = {"kind": "PLANT", "crop": "MELON", "planted_day": 0,
             "watered_today": True, "yield_units": 6, "fertilized_until_day": -1,
             "max_lifespan_step": -1}
    tiles[4][0] = melon
    shed = {"MELON": 60, "WHEAT": 40, "FERTILIZER": 30, "MILK": 10, "WOOL": 6}
    obs = make_obs(day=10, hour=0, money=2000.0, tiles=tiles, shed=shed, hands=4)
    state = FarmState(obs)
    plan = plan_day(state)
    check("MELON" in plan.sell_items, "day10: melon in sell items")
    enc = Encoder(plan, state)
    # Drain the morning orders first (hires spill across h0/h1), then sell.
    enc.encode(state)  # h0: 10 HIRE
    enc.encode(FarmState(make_obs(day=10, hour=1, money=2000.0, tiles=tiles, shed=shed, hands=4)))  # h1: 2 HIRE
    act12 = enc.encode(FarmState(make_obs(day=10, hour=12, money=2000.0, tiles=tiles, shed=shed, hands=4)))
    melon_orders = [o for o in act12["market"] if o[0] == "SELL" and o[1] == "MELON"]
    check(bool(melon_orders), f"day10 h12: melon sell order present (got {act12['market']})")


def test_day11_animal_mix():
    # MILK cheaper than WOOL -> sheep.
    obs = make_obs(day=11, hour=0, money=10000.0, shed={"WHEAT": 60}, hands=10,
                   market={"inventory": {}, "prices": {
                       "MILK": 133, "WOOL": 161, "WHEAT": 25, "FERTILIZER": 100,
                       "STRAWBERRY": 120, "CARROT": 35, "MELON": 250}})
    state = FarmState(obs)
    plan = plan_day(state)
    check(plan.animals == {"SHEEP": 2}, f"day11 low milk -> sheep (got {plan.animals})")
    # MILK above WOOL -> cows.
    obs["market"]["prices"]["MILK"] = 230
    obs["market"]["prices"]["WOOL"] = 151
    plan2 = plan_day(FarmState(obs))
    check(plan2.animals == {"COW": 2}, f"day11 high milk -> cows (got {plan2.animals})")


def test_full_episode_shapes():
    """Run the encoder through a synthetic 30-day episode; actions stay valid."""
    for day in range(30):
        obs = make_obs(day=day, hour=0, money=5000.0, shed={"WHEAT": 50}, hands=10)
        state = FarmState(obs)
        plan = plan_day(state)
        enc = Encoder(plan, state)
        for hour in (0, 1, 12, 16, 20):
            a = enc.encode(FarmState(make_obs(day=day, hour=hour, money=5000.0,
                                              shed={"WHEAT": 50}, hands=10)))
            check(a["farmer"][0] in VALID_OPS, f"d{day} h{hour} farmer op")
            for h in a["hands"]:
                check(h[0] in VALID_OPS, f"d{day} h{hour} hand op (got {h})")
            for o in a["market"]:
                check(o[0] in VALID_MARKET, f"d{day} h{hour} market op (got {o})")
                if len(o) > 1:
                    check(o[1] in ITEMS, f"d{day} h{hour} market item (got {o})")


if __name__ == "__main__":
    test_day0()
    test_day10_melon_dump()
    test_day11_animal_mix()
    test_full_episode_shapes()
    print("ALL TESTS PASSED")
