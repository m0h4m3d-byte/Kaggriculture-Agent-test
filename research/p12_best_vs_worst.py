#!/usr/bin/env python3
"""Compare best vs worst seeds to find where value diverges."""
import sys, os, json
sys.path.insert(0, ".")
from kaggle_environments import make
from src.main import agent_function

def run_and_track(seed):
    """Run one game and track everything per day."""
    import src.main as mm
    mm.agent.reset()

    daily = {}
    actions_by_day = {}

    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed

    # Wrap agent to record actions
    orig_fn = agent_function
    def tracking_fn(obs):
        day = obs.get("day", 0)
        hour = obs.get("hour", 0)
        action = orig_fn(obs)
        if day not in actions_by_day:
            actions_by_day[day] = {"PLANT": 0, "HARVEST": 0, "WATER": 0,
                                    "FEED": 0, "CARE": 0, "SELL": 0,
                                    "BUY_SEED": 0, "HIRE": 0, "FERTILIZE": 0}
        farmer_op = action.get("farmer", ["PASS"])[0]
        if farmer_op in actions_by_day[day]:
            actions_by_day[day][farmer_op] += 1
        for o in action.get("market", []):
            op = o[0] if o else ""
            if op in actions_by_day[day]:
                actions_by_day[day][op] += 1
        return action

    env.run([tracking_fn, "starter"])
    final = env.steps[-1]
    reward = int(final[0].reward) if final[0].reward is not None else 0

    # Extract per-day data from env.steps
    for step in env.steps:
        obs = step[0].observation
        if isinstance(obs, dict):
            day = obs.get("day", 0)
            hour = obs.get("hour", 0)
            farms = obs.get("farms", [{}])
        else:
            day = getattr(obs, "day", 0)
            hour = getattr(obs, "hour", 0)
            farms = getattr(obs, "farms", [])

        me = farms[0] if len(farms) > 0 else {}
        tiles = me.get("tiles", []) if isinstance(me, dict) else getattr(me, "tiles", [])
        money = me.get("money", 0) if isinstance(me, dict) else getattr(me, "money", 0)

        if hour == 0 and str(day) not in daily:
            counts = {"STRAWBERRY": 0, "WHEAT": 0, "MELON": 0, "empty": 0, "weeds": 0, "animals": 0}
            for row in tiles:
                if isinstance(row, list):
                    for t in row:
                        if isinstance(t, dict):
                            kind = t.get("kind", "")
                            crop = t.get("crop", "")
                            if kind == "WEED":
                                counts["weeds"] += 1
                            elif crop in counts:
                                counts[crop] += 1
                            elif "animal" in t:
                                counts["animals"] += 1
                        elif t is None:
                            counts["empty"] += 1
            daily[str(day)] = {**counts, "money": round(money)}

    return {
        "seed": seed, "reward": reward,
        "daily_field": daily, "daily_actions": {str(k): v for k, v in sorted(actions_by_day.items())},
    }

def main():
    print("Running best seed (6)...")
    best = run_and_track(6)
    print(f"  Reward: ${best['reward']:,}")

    print("\nRunning worst seed (13)...")
    worst = run_and_track(13)
    print(f"  Reward: ${worst['reward']:,}")

    # Side-by-side comparison
    print("\n" + "=" * 80)
    print(f"{'':5s} {'─'*25} BEST (s6=${best['reward']:,}) {'─'*25} {'─'*25} WORST (s13=${worst['reward']:,})")
    print(f"{'Day':>4s} {'Straw':>5s} {'Wheat':>5s} {'Melon':>5s} {'Empty':>5s} {'Weeds':>5s} {'Money':>8s} │ "
          f"{'Straw':>5s} {'Wheat':>5s} {'Melon':>5s} {'Empty':>5s} {'Weeds':>5s} {'Money':>8s}")
    print("-" * 100)

    for d in range(0, 30, 2):
        dk = str(d)
        b = best["daily_field"].get(dk, {})
        w = worst["daily_field"].get(dk, {})
        bm = best["daily_money"].get(dk, "?") if isinstance(best["daily_money"], dict) else "?"
        wm = worst["daily_money"].get(dk, "?") if isinstance(worst["daily_money"], dict) else "?"
        print(f"{d:>4d} {b.get('strawberry',0):>5d} {b.get('wheat',0):>5d} {b.get('melon',0):>5d} "
              f"{b.get('empty',0):>5d} {b.get('weeds',0):>5d} ${bm:>7,} │ "
              f"{w.get('strawberry',0):>5d} {w.get('wheat',0):>5d} {w.get('melon',0):>5d} "
              f"{w.get('empty',0):>5d} {w.get('weeds',0):>5d} ${wm:>7,}")

    # Action comparison for critical days
    print(f"\n{'='*80}")
    print("ACTION COUNTS (key days)")
    print(f"{'='*80}")
    for d in [5, 10, 13, 15, 20]:
        dk = str(d)
        ba = best["daily_actions"].get(dk, {})
        wa = worst["daily_actions"].get(dk, {})
        all_ops = sorted(set(list(ba.keys()) + list(wa.keys())))
        print(f"\n  Day {d}:")
        for op in all_ops:
            bv = ba.get(op, 0)
            wv = wa.get(op, 0)
            marker = " <<<" if abs(bv - wv) > 2 else ""
            print(f"    {op:<20s} best={bv:>3d}  worst={wv:>3d}{marker}")

    # Save
    out = {"best_seed_6": best, "worst_seed_13": worst}
    with open("research/output/p12_best_vs_worst.json", "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\nSaved: research/output/p12_best_vs_worst.json")

if __name__ == "__main__":
    main()
