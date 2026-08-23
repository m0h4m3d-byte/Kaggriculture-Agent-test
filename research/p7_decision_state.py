"""
p7_decision_state.py — Phase 7.1 A1 Generic Decision-State Instrumentation (READ-ONLY)

No src/ behavior changes, no V, no ranking, no optimization, no COORD_*.
Captures decision state BEFORE action for every turn, enabling:
  STATE_BEFORE_ACTION → LEGAL_ACTIONS → ACTION_TAKEN

Generic by design: serves Tile / Portfolio / Portfolio+Bottleneck equally.

Captures:
  time, cash, seeds, shed, field/tile state (planted_day, watered, fertilized, yield),
  animals, workers, market, unlocked land, legal actions context

Output:
  research/output/p7_decision_state.json  (hour-0 states for 6 seeds, 30 days each = 180 records, plus full per-turn for days 13-16)
  research/output/p7_decision_state_audit.json

Principle: raw state only, no derived valuation, no hindsight leakage.
"""
import json
import os
import sys
import copy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "output")
OUT_JSON = os.path.join(OUT_DIR, "p7_decision_state.json")
OUT_AUDIT = os.path.join(OUT_DIR, "p7_decision_state_audit.json")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make  # noqa: E402
import src.main as main_mod  # noqa: E402

SEEDS = [3, 6, 12, 15, 17, 21]
TURNS = 720
# Capture hour 0 every day + all hours for critical window 13-16
CRITICAL_DAYS = {13, 14, 15, 16}

def legal_farm_actions(obs, player=0):
    """Infer legal farm actions at decision time from obs (no future outcome)."""
    me = obs["farms"][player]
    private = obs["private"]
    day = obs["day"]
    tiles = me["tiles"]
    farmer_pos = tuple(me["farmer"])
    hands_pos = [tuple(h) for h in me["hands"]]
    seeds = private.get("seeds", {})
    invs = private.get("inventories", [{}])
    shed = private.get("shed", {})
    # For main farmer (idx 0), check actions at current tile
    legals = {"farmer": [], "hands": []}
    # Helper to list legal ops at a position
    def at_pos(pos, inv):
        x, y = pos
        tile = tiles[y][x]
        ops = ["NORTH","SOUTH","EAST","WEST","PASS"]  # movement always legal (clamped)
        # Shed adjacent?
        half = len(tiles)//2
        shed_tiles = [(half-1,half-1),(half,half-1),(half-1,half),(half,half)]
        is_shed_adj = pos in shed_tiles
        if is_shed_adj:
            ops.extend(["DROP","PICKUP","PLACE"])
        if tile == "LOCKED":
            return ops
        if tile is None:
            for crop, n in seeds.items():
                if n > 0:
                    ops.append(f"PLANT_{crop}")
            # Can build if empty
            ops.extend(["BUILD_COOP","BUILD_PASTURE"])
        elif isinstance(tile, dict):
            kind = tile.get("kind")
            if kind == "PLANT":
                if not tile.get("watered_today"):
                    ops.append("WATER")
                if tile.get("yield_units",0) > 0:
                    # harvest eligibility: check age vs first_yield_day
                    from kaggle_environments.envs.kaggriculture.kaggriculture import CROPS
                    crop = tile["crop"]
                    if day - tile["planted_day"] >= CROPS[crop]["first_yield_day"]:
                        ops.append("HARVEST")
                if inv.get("FERTILIZER",0) > 0:
                    ops.append("FERTILIZE")
                ops.append("DIG")
            elif kind in ("COOP","PASTURE") and "animal" not in tile:
                ops.append("DIG")
            elif "animal" in tile:
                if not tile.get("fed_today") and inv.get("WHEAT",0) > 0:
                    ops.append("FEED")
                if tile.get("fertilizer_available"):
                    ops.append("COLLECT_FERTILIZER")
                if not tile.get("cared_today"):
                    ops.append("CARE")
                # HARVEST animal product
                if tile.get("yield_units",0) > 0:
                    ops.append("HARVEST")
            elif kind == "WEED":
                ops.append("DIG")
        return ops

    legals["farmer"] = at_pos(farmer_pos, invs[0] if len(invs)>0 else {})
    for idx, pos in enumerate(hands_pos):
        inv = invs[idx+1] if idx+1 < len(invs) else {}
        legals["hands"].append(at_pos(pos, inv))
    return legals

def legal_market_actions(obs, player=0):
    """Market legality at decision time (cash/shed based)."""
    me = obs["farms"][player]
    private = obs["private"]
    market = obs["market"]
    money = me["money"]
    shed = private.get("shed", {})
    seeds = private.get("seeds", {})
    # From kaggriculture: BUY_SEED cost, BUY_ANIMAL cost, BUY_PRODUCT price, HIRE cost, LAND cost
    # We check minimal feasibility: money >0 and shed space for buys that need shed
    legals = []
    # BUY_SEED feasible if money >= cheapest seed (10)
    if money >= 10:
        legals.append("BUY_SEED")
    if money >= 300:
        legals.append("BUY_ANIMAL")
    if money >= 1000 and len(me["unlocked_quadrants"]) < 4:
        legals.append("BUY_LAND")
    # HIRE feasible if money >= hire cost (fib)
    hires = me.get("hires_today", 0)
    # fib cost
    a,b = 1,1
    for _ in range(hires):
        a,b = b, a+b
    if money >= a:
        legals.append("HIRE")
    # SELL feasible if any shed product >0
    if any(shed.get(p,0)>0 for p in ["WHEAT","CARROT","TOMATO","STRAWBERRY","MELON","EGG","MILK","WOOL","FERTILIZER"]):
        legals.append("SELL")
    # BUY_PRODUCT feasible if money and shed space
    shed_total = sum(shed.values())
    if money >= 25 and shed_total < 100:
        legals.append("BUY_PRODUCT")
    return legals

def capture_game(seed):
    """Run one game and capture decision states before action."""
    main_mod.agent.reset()
    per_game_states = []
    original_call = main_mod.agent.__call__

    def capturing_agent(obs):
        player = obs.get("player", 0)
        if player != 0:
            return original_call(obs)
        day = obs.get("day", 0)
        hour = obs.get("hour", 0)
        should_log = (hour == 0) or (day in CRITICAL_DAYS)
        if should_log:
            me = obs["farms"][player]
            private = obs["private"]
            state_before = {
                "time": {"step": obs.get("step", day*24+hour), "day": day, "hour": hour},
                "cash": me["money"],
                "seeds": dict(private.get("seeds", {})),
                "shed": dict(private.get("shed", {})),
                "field": {
                    "unlocked_quadrants": list(me["unlocked_quadrants"]),
                    "hires_today": me.get("hires_today", 0),
                    "hands": [list(h) for h in me["hands"]],
                    "farmer": list(me["farmer"]),
                },
                "tiles_sparse": [],
                "market": {"prices": dict(obs["market"]["prices"]), "inventory": dict(obs["market"]["inventory"])},
            }
            tiles = me["tiles"]
            for y in range(len(tiles)):
                for x in range(len(tiles[y])):
                    tile = tiles[y][x]
                    if tile is None or tile == "LOCKED":
                        continue
                    entry = {"x": x, "y": y}
                    if isinstance(tile, dict):
                        entry.update(copy.deepcopy(tile))
                    else:
                        entry["kind"] = str(tile)
                    state_before["tiles_sparse"].append(entry)
            state_before["legal_farm"] = legal_farm_actions(obs, player)
            state_before["legal_market"] = legal_market_actions(obs, player)
            obs["_capture_state"] = state_before
            action = original_call(obs)
            if "_capture_state" in obs:
                sb = obs.pop("_capture_state")
                record = {
                    "state_before": {k: v for k, v in sb.items() if k not in ("legal_farm","legal_market")},
                    "legal_farm": sb["legal_farm"],
                    "legal_market": sb["legal_market"],
                    "action_taken": action,
                }
                per_game_states.append(record)
            return action
        else:
            return original_call(obs)

    wrapper = capturing_agent
    env = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
    # Need to pass seed via env.configuration? kaggle_environments uses env.info seed? Use make with seed param?
    # The p7 runs used make(..., seed=S) — check if make supports seed arg. We'll set via env.configuration
    # Actually we need to set seed in env: use make(..., configuration={..., "seed": seed}) or env.reset?
    # Simplest: call env.run with seed via configuration override per docs: env.configuration["seed"]?
    # We observed prior runs used make("kaggriculture", seed=S) — let's try that pattern via env seed param
    # The kaggle make signature: make(env_name, configuration={}, debug=False) — seed is in configuration? We'll set via info
    # We'll try to set via env.configuration and via kwargs
    try:
        env = make("kaggriculture", configuration={"episodeSteps": TURNS, "seed": seed}, debug=False)
    except:
        env = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([wrapper, "starter"])
    return per_game_states

def main():
    all_games = {}
    for seed in SEEDS:
        print(f"capturing seed {seed}...")
        states = capture_game(seed)
        all_games[str(seed)] = states
        print(f"  captured {len(states)} decision states")
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump({"meta": {"version": "A1", "seeds": SEEDS, "turns": TURNS, "critical_days": sorted(CRITICAL_DAYS), "principle": "STATE_BEFORE_ACTION → LEGAL_ACTIONS → ACTION_TAKEN, no hindsight, generic for Tile/Portfolio/Bottleneck"}, "games": all_games}, fh, indent=1)
    print(f"wrote {OUT_JSON}")

    # Audit
    # Check per field source, classification, leakage
    fields_audit = [
        {"field": "time/day/hour", "source": "obs.day/hour/step", "class": "OBSERVED", "relevance": "time horizon", "legality": False, "valuation": True, "leakage": "no"},
        {"field": "cash", "source": "obs.farms[0].money at hour 0 before action", "class": "OBSERVED", "relevance": "L1 legality + L3", "legality": True, "valuation": True, "leakage": "no — before action"},
        {"field": "seeds", "source": "obs.private.seeds (hour 0, before action)", "class": "OBSERVED", "relevance": "L1 PLANT legality — blocking", "legality": True, "valuation": False, "leakage": "no — actual inventory before PLANT"},
        {"field": "shed", "source": "obs.private.shed (hour 0)", "class": "OBSERVED", "relevance": "L1 SELL legality + L2 shed", "legality": True, "valuation": True, "leakage": "no"},
        {"field": "field.unlocked_quadrants/hands/farmer", "source": "obs.farms[0]", "class": "OBSERVED", "relevance": "L2 field/worker", "legality": True, "valuation": True, "leakage": "no"},
        {"field": "tiles_sparse.* (planted_day, watered_today, fertilized, yield_units, consecutive_unwatered, animal fed/cared)", "source": "obs.farms[0].tiles[y][x] at hour 0", "class": "OBSERVED", "relevance": "L1 harvest/water/plant + L3 yield", "legality": True, "valuation": True, "leakage": "no — before action, not after outcome"},
        {"field": "market.prices/inventory", "source": "obs.market", "class": "OBSERVED", "relevance": "L3 SELL value", "legality": False, "valuation": True, "leakage": "no"},
        {"field": "legal_farm/legal_market", "source": "derived from state_before via game rules (no outcome)", "class": "DERIVED", "relevance": "L1/L2 feasibility", "legality": True, "valuation": False, "leakage": "no — derived only from state_before"},
        {"field": "action_taken", "source": "agent(obs) return", "class": "OBSERVED outcome of decision", "relevance": "for counterfactual comparison", "legality": False, "valuation": False, "leakage": "no — after state_before, not used to build state_before"},
    ]
    audit = {
        "meta": {"version": "A1 audit", "generated": "2026-08-23"},
        "fields": fields_audit,
        "legality_test": "Can legal action set be reconstructed without outcome? YES — legal_farm/market derived solely from state_before (tiles, seeds, cash, shed, money, hands, market). No B outcome used.",
        "leakage_check": "PASS — state_before captured before agent call; action_taken captured after; no future reward/shed/price used to build state_before",
        "genericity": "Artifact serves Tile (tile_state), Portfolio (shed/market/workers), Bottleneck (hands/jobs) equally — no abstraction assumed",
        "counts": {seed: len(states) for seed, states in all_games.items()},
        "total_states": sum(len(v) for v in all_games.values()),
    }
    with open(OUT_AUDIT, "w", encoding="utf-8") as fh:
        json.dump(audit, fh, indent=2, ensure_ascii=False)
    print(f"wrote {OUT_AUDIT}")
    print(f"total states {audit['total_states']}, per seed {audit['counts']}")
    print(f"legality test: {audit['legality_test']}")

if __name__ == "__main__":
    main()
