"""Deep analysis of ALL 5 Kaggle losses: compare our agent vs opponent behavior."""
import json, os, sys
from collections import defaultdict

REPLAYS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "replays", "OUR DATA")

def identify_our_player(steps):
    """Our agent is the LOSER. Find which player has lower reward."""
    r0 = steps[-1][0].get("reward", 0) or 0
    r1 = steps[-1][1].get("reward", 0) or 0
    return (0, 1) if r0 < r1 else (1, 0)

def analyze_game(filepath):
    with open(filepath, encoding="utf-8") as f:
        replay = json.load(f)
    steps = replay.get("steps", [])
    our_p, opp_p = identify_our_player(steps)

    daily = {"ours": {}, "opp": {}}
    sells = {"ours": defaultdict(int), "opp": defaultdict(int)}
    buys_seed = {"ours": defaultdict(int), "opp": defaultdict(int)}
    buys_product = {"ours": defaultdict(int), "opp": defaultdict(int)}
    actions_daily = {"ours": defaultdict(lambda: defaultdict(int)),
                     "opp": defaultdict(lambda: defaultdict(int))}
    field_evol = {"ours": {}, "opp": {}}
    prices_hist = {}

    for step_idx, step in enumerate(steps):
        day = step_idx // 24
        hour = step_idx % 24

        # Market prices at h0
        if hour == 0:
            obs0 = step[0].get("observation", {})
            if isinstance(obs0, str):
                try: obs0 = json.loads(obs0)
                except: obs0 = {}
            market = obs0.get("market", {})
            if isinstance(market, dict):
                p = market.get("prices", {})
                if p: prices_hist[day] = dict(p)

        for player in [0, 1]:
            role = "ours" if player == our_p else "opp"
            st = step[player]
            obs = st.get("observation", {})
            if isinstance(obs, str):
                try: obs = json.loads(obs)
                except: continue

            farms = obs.get("farms", [])
            if not farms or len(farms) <= player: continue
            me = farms[player]
            money = me.get("money", 0)

            if hour == 0:
                daily[role][day] = round(money)

                tiles = me.get("tiles", [])
                counts = defaultdict(int)
                for row in tiles:
                    if isinstance(row, list):
                        for t in row:
                            if t is None: counts["empty"] += 1
                            elif isinstance(t, dict):
                                kind = t.get("kind","")
                                crop = t.get("crop","")
                                if kind == "WEED": counts["weeds"] += 1
                                elif crop == "STRAWBERRY": counts["strawberry"] += 1
                                elif crop == "WHEAT": counts["wheat"] += 1
                                elif crop == "MELON": counts["melon"] += 1
                                elif "animal" in t: counts["animals"] += 1
                private = obs.get("private", {})
                if isinstance(private, dict):
                    shed_items = private.get("shed", {})
                else:
                    shed_items = {}
                shed_total = sum(shed_items.values())
                field_evol[role][day] = {
                    **counts, "money": round(money), "shed_total": shed_total,
                    "shed_straw": shed_items.get("STRAWBERRY",0),
                    "shed_wheat": shed_items.get("WHEAT",0),
                    "shed_milk": shed_items.get("MILK",0),
                    "shed_wool": shed_items.get("WOOL",0),
                    "shed_fert": shed_items.get("FERTILIZER",0),
                    "shed_melon": shed_items.get("MELON",0),
                    "hires_today": me.get("hires_today", 0),
                }

        # Actions
        for player, action_pair in [(our_p, steps[step_idx][our_p].get("action")),
                                     (opp_p, steps[step_idx][opp_p].get("action"))]:
            role = "ours" if player == our_p else "opp"
            if not isinstance(action_pair, dict): continue

            farmer_ops = action_pair.get("farmer", [])
            if isinstance(farmer_ops, list) and farmer_ops:
                op = farmer_ops[0] if isinstance(farmer_ops[0], str) else str(farmer_ops[0])
                actions_daily[role][day][op] += 1
            for h in action_pair.get("hands", []):
                if isinstance(h, list) and h:
                    actions_daily[role][day][h[0]] += 1
            for o in action_pair.get("market", []):
                if isinstance(o, list) and len(o) >= 2:
                    key = f"M_{o[0]}_{o[1]}" if len(o) > 2 else f"M_{o[0]}"
                    actions_daily[role][day][key] += 1
                    if o[0] == "SELL" and len(o) > 2:
                        sells[role][o[1]] += int(o[2])

    return {
        "our_reward": steps[-1][our_p].get("reward", 0),
        "opp_reward": steps[-1][opp_p].get("reward", 0),
        "daily": daily, "sells": {k: dict(v) for k, v in sells.items()},
        "seed_buys": {k: dict(v) for k, v in buys_seed.items()},
        "actions_daily": {k: {str(d): dict(v) for d, v in days.items()}
                          for k, days in actions_daily.items()},
        "field_evol": field_evol,
        "prices": prices_hist,
    }

def main():
    files = sorted([f for f in os.listdir(REPLAYS_DIR) if f.endswith(".json")])
    all_games = []

    for fp in files:
        full_path = os.path.join(REPLAYS_DIR, fp)
        print(f"Analyzing {fp}...", end=" ", flush=True)
        try:
            r = analyze_game(full_path)
            r["file"] = fp
            all_games.append(r)
            gap = r["our_reward"] - r["opp_reward"]
            print(f"gap={gap:+,}")
        except Exception as e:
            print(f"ERROR: {e}")

    # ═══ CROSS-GAME COMPARISON ═══
    print("\n" + "=" * 70)
    print("CROSS-GAME ANALYSIS")
    print("=" * 70)

    # Aggregate sell quantities
    print("\n--- SELL QUANTITIES (total across 5 games) ---")
    total_sell_ours = defaultdict(int)
    total_sell_opp = defaultdict(int)
    for g in all_games:
        for item, qty in g["sells"]["ours"].items():
            total_sell_ours[item] += qty
        for item, qty in g["sells"]["opp"].items():
            total_sell_opp[item] += qty
    all_items = sorted(set(list(total_sell_ours.keys()) + list(total_sell_opp.keys())),
                       key=lambda x: total_sell_opp.get(x,0) + total_sell_ours.get(x,0), reverse=True)
    for item in all_items:
        oq = total_sell_ours[item]
        pq = total_sell_opp[item]
        diff = oq - pq
        marker = " <<< WE UNDERSELL" if diff < -50 else (" <<< WE OVERSELL" if diff > 50 else "")
        print(f"  {item:<15s} ours={oq:>5d} opp={pq:>5d} diff={diff:>+5d}{marker}")

    # Field evolution comparison at key days
    print("\n--- FIELD EVOLUTION AT KEY DAYS (avg across games) ---")
    for d in [10, 15, 20, 25]:
        metrics = ["strawberry", "wheat", "melon", "empty", "weeds", "animals",
                   "shed_total", "money"]
        print(f"\n  Day {d}:")
        for m in metrics:
            ours_vals = []
            opp_vals = []
            for g in all_games:
                fo = g["field_evol"]["ours"].get(d, {})
                fp = g["field_evol"]["opp"].get(d, {})
                if fo: ours_vals.append(fo.get(m, 0))
                if fp: opp_vals.append(fp.get(m, 0))
            if ours_vals and opp_vals:
                avg_o = statistics.mean(ours_vals)
                avg_p = statistics.mean(opp_vals)
                diff = avg_o - avg_p
                flag = " <<<" if abs(diff) > max(abs(avg_o), abs(avg_p)) * 0.3 else ""
                fmt_val = f"${avg_o:,.0f}" if m == "money" else f"{avg_o:.0f}"
                fmt_opp = f"${avg_p:,.0f}" if m == "money" else f"{avg_p:.0f}"
                print(f"    {m:<12s} ours={fmt_val:>10s} opp={fmt_opp:>10s} diff={diff:>+10.0f}{flag}")

    # Price analysis at key days
    print("\n--- MARKET PRICES AT KEY DAYS ---")
    for d in [5, 10, 15, 20, 25]:
        if d not in all_games[0]["prices"]:
            continue
        prices = all_games[0]["prices"][d]
        interesting = ["WHEAT", "STRAWBERRY", "MELON", "MILK", "WOOL", "FERTILIZER"]
        p_str = ", ".join(f"{item}=${prices.get(item,'?')}" for item in interesting if item in prices)
        print(f"  d{d}: {p_str}")

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "output", "p14_deep_analysis.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    # Clean data for JSON serialization
    def clean(obj):
        if isinstance(obj, defaultdict): return {k: clean(v) for k,v in obj.items()}
        if isinstance(obj, dict): return {str(k): clean(v) for k,v in obj.items()}
        return obj

    with open(out_path, "w") as f:
        json.dump(clean(all_games), f, indent=2, ensure_ascii=False, default=str)
    print(f"\nSaved: {out_path}")

if __name__ == "__main__":
    from collections import defaultdict
    import statistics
    main()
