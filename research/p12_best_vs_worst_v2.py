import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kaggle_environments import make

def run_and_track(seed):
    import src.main as mm
    mm.agent.reset()
    daily = {}
    actions_by_day = {}

    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed

    orig_fn = mm.agent_function
    def tracking_fn(obs):
        day = obs.get("day", 0)
        action = orig_fn(obs)
        if day not in actions_by_day:
            actions_by_day[day] = {"PLANT": 0, "HARVEST": 0, "WATER": 0,
                                    "FEED": 0, "CARE": 0, "SELL": 0,
                                    "BUY_SEED": 0, "HIRE": 0}
        farmer_op = action.get("farmer", ["PASS"])[0]
        if farmer_op in actions_by_day[day]:
            actions_by_day[day][farmer_op] += 1
        for o in action.get("market", []):
            op = o[0] if o else ""
            if op in actions_by_day[day]:
                actions_by_day[day][op] += 1
        return action

    env.run([tracking_fn, "starter"])
    reward = int(env.steps[-1][0].reward) if env.steps[-1][0].reward is not None else 0

    daily = {}
    for step in env.steps:
        obs = step[0].observation
        if isinstance(obs, dict):
            day = obs.get("day", 0); hour = obs.get("hour", 0); farms = obs.get("farms", [{}])
        else:
            day = getattr(obs, "day", 0); hour = getattr(obs, "hour", 0); farms = getattr(obs, "farms", [])
        me = farms[0] if len(farms) > 0 else {}
        money = me.get("money", 0) if isinstance(me, dict) else getattr(me, "money", 0)
        tiles = me.get("tiles", []) if isinstance(me, dict) else getattr(me, "tiles", [])

        if hour == 0 and str(day) not in daily:
            counts = {"strawberry": 0, "wheat": 0, "melon": 0, "empty": 0, "weeds": 0, "animals": 0}
            for row in tiles:
                if isinstance(row, list):
                    for t in row:
                        if t is None: counts["empty"] += 1
                        elif isinstance(t, dict):
                            if t.get("kind") == "WEED": counts["weeds"] += 1
                            elif t.get("crop") in ("STRAWBERRY","WHEAT","MELON"): counts[t["crop"].lower()] += 1
                            elif "animal" in t: counts["animals"] += 1
            daily[str(day)] = {**counts, "money": round(money)}

    return {"seed": seed, "reward": reward, "daily_field": daily,
            "daily_actions": {str(k): v for k, v in sorted(actions_by_day.items())}}

def main():
    print("Running seed 6 (best ~$108k)...")
    best = run_and_track(6)
    print(f"  Reward: ${best['reward']:,}")
    print("Running seed 13 (worst ~$60k)...")
    worst = run_and_track(13)
    print(f"  Reward: ${worst['reward']:,}")

    # Print comparison table
    print("\nDay | BEST s6 ($108k)                        | WORST s13 ($60k)")
    print("    | Straw Wheat Melon Empty Weeds Money   | Straw Wheat Melon Empty Weeds Money")
    print("-" * 100)

    for d in range(0, 30, 2):
        dk = str(d)
        b = best["daily_field"].get(dk, {})
        w = worst["daily_field"].get(dk, {})
        bm = b.get("money", 0)
        wm = w.get("money", 0)
        print(f"{d:>4} | {b.get('strawberry',0):>5} {b.get('wheat',0):>5} {b.get('melon',0):>5} "
              f"{b.get('empty',0):>5} {b.get('weeds',0):>5} {bm:>8,} | "
              f"{w.get('strawberry',0):>5} {w.get('wheat',0):>5} {w.get('melon',0):>5} "
              f"{w.get('empty',0):>5} {w.get('weeds',0):>5} {wm:>8,}")

    # Action comparison
    print("\n=== ACTION COUNTS ===")
    for d in [5, 10, 13, 15, 20]:
        dk = str(d)
        ba = best["daily_actions"].get(dk, {})
        wa = worst["daily_actions"].get(dk, {})
        all_ops = sorted(set(list(ba.keys()) + list(wa.keys())))
        print(f"\nDay {d}:")
        for op in all_ops:
            bv = ba.get(op, 0)
            wv = wa.get(op, 0)
            marker = " <<< DIFF" if abs(bv - wv) > 3 else ""
            print(f"  {op:<20s} best={bv:>3d} worst={wv:>3d}{marker}")

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "output", "p12_best_vs_worst.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump({"best_seed_6": best, "worst_seed_13": worst}, f, indent=2)
    print(f"\nSaved: {out_path}")

if __name__ == "__main__":
    main()
