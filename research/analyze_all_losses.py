"""Analyze ALL 5 losing replays to find consistent patterns."""
import json, os, sys
from collections import defaultdict

REPLAYS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "replays", "OUR DATA")

def identify_players(steps):
    """Identify which player is ours based on first-turn HIRE action."""
    p0_first = steps[0][0].get("action", {})
    p1_first = steps[1][0].get("action", {})
    
    def has_hire(action):
        if not isinstance(action, dict): return False
        for o in action.get("market", []):
            if isinstance(o, list) and o and o[0] == "HIRE": return True
        return False
    
    if has_hire(p1_first):
        return 1, 0  # our=1, opp=0
    elif has_hire(p0_first):
        return 0, 1
    return 0, 1  # default

def analyze_replay(filepath):
    with open(filepath, encoding="utf-8") as f:
        replay = json.load(f)
    
    steps = replay.get("steps", [])
    our_player, opp_player = identify_players(steps)
    
    result = {
        "file": os.path.basename(filepath),
        "our_reward": steps[-1][our_player].get("reward", 0),
        "opp_reward": steps[-1][opp_player].get("reward", 0),
        "daily_money": {our_player: {}, opp_player: {}},
        "field_evolution": {our_player: {}, opp_player: {}},
        "sell_by_item": {our_player: defaultdict(int), opp_player: defaultdict(int)},
        "actions_by_day": {our_player: defaultdict(lambda: defaultdict(int)), 
                          opp_player: defaultdict(lambda: defaultdict(int))},
        "prices_by_day": {},
    }
    
    prev_inventory = None
    
    for step_idx, step in enumerate(steps):
        day = step_idx // 24
        hour = step_idx % 24
        
        for player in [0, 1]:
            st = step[player]
            obs = st.get("observation", {})
            if isinstance(obs, str):
                try: obs = json.loads(obs)
                except: continue
            
            farms = obs.get("farms", [])
            if not farms or len(farms) <= player: continue
            me = farms[player]
            money = me.get("money", 0)
            
            # Money at h0
            if hour == 0:
                role = our_player if player == our_player else opp_player
                daily_money_result = result["daily_money"][role]
                daily_money_result[day] = round(money)
                
                # Field state every day
                tiles = me.get("tiles", [])
                counts = {"strawberry": 0, "wheat": 0, "melon": 0, "empty": 0, "weeds": 0, "animals": 0}
                shed_items = {}
                private = obs.get("private", {})
                if isinstance(private, dict):
                    shed_items = private.get("shed", {})
                
                for row in tiles:
                    if isinstance(row, list):
                        for t in row:
                            if t is None: counts["empty"] += 1
                            elif isinstance(t, dict):
                                kind = t.get("kind", "")
                                crop = t.get("crop", "")
                                if kind == "WEED": counts["weeds"] += 1
                                elif crop == "STRAWBERRY": counts["strawberry"] += 1
                                elif crop == "WHEAT": counts["wheat"] += 1
                                elif crop == "MELON": counts["melon"] += 1
                                elif "animal" in t: counts["animals"] += 1
                
                shed_sellable = sum(v for k,v in shed_items.items() if k not in ("COW","SHEEP","GOOSE"))
                field_snapshots_result = result["field_evolution"][role]
                field_snapshots_result[day] = {
                    **counts, "money": round(money),
                    "shed_total": sum(shed_items.values()),
                    "shed_straw": shed_items.get("STRAWBERRY", 0),
                    "shed_wheat": shed_items.get("WHEAT", 0),
                    "shed_milk": shed_items.get("MILK", 0),
                    "shed_wool": shed_items.get("WOOL", 0),
                    "shed_fert": shed_items.get("FERTILIZER", 0),
                    "shed_melon": shed_items.get("MELON", 0),
                }
        
        # Market prices at h0
        obs0 = step[0].get("observation", {})
        if isinstance(obs0, str):
            try: obs0 = json.loads(obs0)
            except: obs0 = {}
        market = obs0.get("market", {})
        prices = market.get("prices", {}) if isinstance(market, dict) else getattr(market, "prices", {})
        if prices and day not in result["prices_by_day"]:
            result["prices_by_day"][day] = dict(prices)
        
        # Record actions and sells
        action_p0 = step[0].get("action")
        action_p1 = step[1].get("action")
        
        for player, action in [(0, action_p0), (1, action_p1)]:
            if not isinstance(action, dict): continue
            role = our_player if player == our_player else opp_player
            
            market_orders = action.get("market", [])
            for o in market_orders:
                if isinstance(o, list) and len(o) >= 3:
                    if o[0] == "SELL":
                        result["sell_by_item"][role][o[1]] += int(o[2])
            
            farmer_ops = action.get("farmer", [])
            if isinstance(farmer_ops, list) and farmer_ops:
                op = farmer_ops[0] if isinstance(farmer_ops[0], str) else str(farmer_ops[0])
                result["actions_by_day"][role][day][op] += 1
            for h in action.get("hands", []):
                if isinstance(h, list) and h:
                    result["actions_by_day"][role][day][h[0]] += 1
    
    return result

def main():
    files = sorted([f for f in os.listdir(REPLAYS_DIR) if f.endswith(".json")])
    print(f"Analyzing {len(files)} replays...\n")
    
    all_results = []
    for filepath in files:
        full_path = os.path.join(REPLAYS_DIR, filepath)
        print(f"Analyzing {filepath}...")
        r = analyze_replay(full_path)
        all_results.append(r)
        gap = r["our_reward"] - r["opp_reward"]
        print(f"  Our=${r['our_reward']:,} Opp=${r['opp_reward']:,} Gap={gap:+,}")
    
    # ═══ CROSS-GAME ANALYSIS ═══
    print("\n" + "=" * 70)
    print("CROSS-GAME PATTERN ANALYSIS")
    print("=" * 70)
    
    # 1. Money at key days across all games
    print("\n--- Money at key days (ours vs opponent) ---")
    for d in [10, 15, 20, 25]:
        ours_list = [r["daily_money"]["ours"].get(d) for r in all_results]
        opp_list = [r["daily_money"]["opp"].get(d) for r in all_results]
        valid = [(o, p) for o, p in zip(ours_list, opp_list) if o is not None and p is not None]
        if valid:
            avg_ours = statistics.mean([v[0] for v in valid]) if valid else 0
            avg_opp = statistics.mean([v[1] for v in valid]) if valid else 0
            ahead = sum(1 for o, p in valid if o > p)
            print(f"  d{d:>2}: avg_ours=${avg_ours:>10,.0f} avg_opp=${avg_opp:>10,.0f} ahead={ahead}/{len(valid)}")
    
    # 2. Strawberry count comparison
    print("\n--- Strawberry plants at key days ---")
    for d in [12, 15, 20]:
        our_straw = []
        opp_straw = []
        for r in all_results:
            role_ours = "ours"
            f = r["field_evolution"]
            # field_evolution keys are "ours"/"opp"
            for key in f:
                pass
        # Simplified: just show per-game
        for i, r in enumerate(all_results):
            fe = r["field_evolution"]
            our_s = fe.get("ours", {}).get(str(d), {}).get("strawberry", "?")
            opp_s = fe.get("opp", {}).get(str(d), {}).get("strawberry", "?")
            if our_s != "?":
                our_straw.append(our_s)
                opp_straw.append(opp_s)
        if our_straw:
            print(f"  d{d}: ours={statistics.mean(our_straw):.1f} opp={statistics.mean(opp_straw):.1f}")
    
    # 3. Sell quantities comparison
    print("\n--- Total sell quantity by item (across all games) ---")
    total_sell_ours = defaultdict(int)
    total_sell_opp = defaultdict(int)
    for r in all_results:
        for item, qty in r["sell_by_item"]["ours"].items():
            total_sell_ours[item] += qty
        for item, qty in r["sell_by_item"]["opp"].items():
            total_sell_opp[item] += qty
    for item in sorted(set(list(total_sell_ours.keys()) + list(total_sell_opp.keys()))):
        oq = total_sell_ours[item]
        pq = total_sell_opp[item]
        print(f"  {item:<15s} ours={oq:>5d} opp={pq:>5d} diff={oq-pq:>+5d}")
    
    # 4. Weeds comparison
    print("\n--- Weeds accumulation ---")
    for d in [15, 20, 25]:
        our_weeds = []
        opp_weeds = []
        for r in all_results:
            fo = r["field_evolution"].get("ours", {}).get(str(d), {})
            fp = r["field_evolution"].get("opp", {}).get(str(d), {})
            if fo: our_weeds.append(fo.get("weeds", 0))
            if fp: opp_weeds.append(fp.get("weeds", 0))
        if our_weeds:
            print(f"  d{d}: ours={statistics.mean(our_weeds):.1f} opp={statistics.mean(opp_weeds):.1f}")
    
    # Save full results
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "output", "p14_all_losses_analysis.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    
    # Convert defaultdicts for JSON serialization
    def clean(obj):
        if isinstance(obj, defaultdict):
            return {k: clean(v) for k, v in obj.items()}
        if isinstance(obj, dict):
            return {k: clean(v) for k, v in obj.items()}
        return obj
    
    with open(out_path, "w") as f:
        json.dump(clean(all_results), f, indent=2, ensure_ascii=False, default=str)
    print(f"\nSaved: {out_path}")

if __name__ == "__main__":
    from collections import defaultdict
    import statistics
    main()
