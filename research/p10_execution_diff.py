"""
p10_execution_diff.py — Turn-by-turn execution diagnostic (READ-ONLY)
Simplified: runs normally, extracts data from env.steps afterward.
"""
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "output", "p10_execution_diff.json")
OUT_MD = os.path.join(HERE, "output", "P10_EXECUTION_DIFF.md")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kaggle_environments import make
from src.main import agent_function
from src.main import agent_function

TURNS = 720

LEADER_TARGETS = {
    "wheat_tiles_d25": 28,
    "strawberry_tiles_peak": 30,
}

def run_game(seed):
    """Run one game normally, extract all data from env.steps."""
    # Reset agent
    import src.main as mm
    mm.agent.reset()

    env = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([agent_function, "starter"])

    final = env.steps[-1]
    reward = final[0].reward if final[0].reward is not None else 0

    # Extract per-day data from steps
    daily_money = {}
    daily_field = {}

    for step_idx, step in enumerate(env.steps):
        if step[0].status == "DONE":
            break
        obs = step[0].observation
        if not hasattr(obs, 'day') and not isinstance(obs, dict):
            continue

        if isinstance(obs, dict):
            day = obs.get("day", 0)
            hour = obs.get("hour", 0)
            farms = obs.get("farms", [{}])
        else:
            day = getattr(obs, "day", 0)
            hour = getattr(obs, "hour", 0)
            farms = getattr(obs, "farms", [])

        if hour != 0 or day not in daily_money:
            me = farms[0] if len(farms) > 0 else {}
            money = me.get("money", 0) if isinstance(me, dict) else getattr(me, "money", 0)

            if hour == 0:
                daily_money[day] = money

                # Field state
                tiles = me.get("tiles", []) if isinstance(me, dict) else getattr(me, "tiles", [])
                planted = {"STRAWBERRY": 0, "MELON": 0, "WHEAT": 0}
                empty = 0
                weeds = 0
                animals = 0
                for row in tiles:
                    if isinstance(row, list):
                        for t in row:
                            if t is None:
                                empty += 1
                            elif isinstance(t, dict):
                                kind = t.get("kind", "")
                                crop = t.get("crop", "")
                                if kind == "WEED":
                                    weeds += 1
                                elif crop in planted:
                                    planted[crop] += 1
                                elif "animal" in t:
                                    animals += 1
                            elif t == "LOCKED":
                                pass

                daily_field[str(day)] = {
                    "strawberry": planted["STRAWBERRY"],
                    "wheat": planted["WHEAT"],
                    "melon": planted["MELON"],
                    "empty": empty,
                    "weeds": weeds,
                    "animals": animals,
                }

    return {
        "seed": seed,
        "reward": reward,
        "daily_money": {k: round(v) for k, v in sorted(daily_money.items())},
        "daily_field": daily_field,
    }

def analyze(results):
    findings = []
    summaries = []

    for r in results:
        seed = r["seed"]
        reward = r["reward"]
        field = r["daily_field"]

        # Wheat endgame
        w25 = field.get("25", {}).get("wheat", 0)
        w20 = field.get("20", {}).get("wheat", 0)
        w15 = field.get("15", {}).get("wheat", 0)

        # Strawberry peak
        straw_values = []
        for d in range(5, 20):
            sv = field.get(str(d), {}).get("strawberry", 0)
            straw_values.append(sv)
        max_straw = max(straw_values) if straw_values else 0

        # Weed accumulation
        weed_d20 = field.get("20", {}).get("weeds", 0)
        weed_d25 = field.get("25", {}).get("weeds", 0)

        # Empty tiles at critical points
        empty_d10 = field.get("10", {}).get("empty", "?")
        empty_d15 = field.get("15", {}).get("empty", "?")
        empty_d20 = field.get("20", {}).get("empty", "?")

        # Animals
        animals_d15 = field.get("15", {}).get("animals", 0)
        animals_d29 = field.get("29", {}).get("animals", 0)

        summary = {
            "seed": seed,
            "reward": round(reward),
            "wheat_d15": w15,
            "wheat_d20": w20,
            "wheat_d25": w25,
            "max_strawberry": max_straw,
            "weeds_d20": weed_d20,
            "weeds_d25": weed_d25,
            "empty_d10": empty_d10,
            "empty_d15": empty_d15,
            "empty_d20": empty_d20,
            "animals_d15": animals_d15,
            "animals_d29": animals_d29,
        }
        summaries.append(summary)

        # Findings
        if w25 < LEADER_TARGETS["wheat_tiles_d25"]:
            gap = LEADER_TARGETS["wheat_tiles_d25"] - w25
            findings.append({
                "seed": seed,
                "type": "WHEAT_ENDGAME_GAP",
                "detail": f"W@25={w25} vs leader ~28 → gap={gap} tiles",
                "impact": f"~${gap * 150:,.0f}",
            })

        if max_straw < LEADER_TARGETS["strawberry_tiles_peak"]:
            gap = LEADER_TARGETS["strawberry_tiles_peak"] - max_straw
            findings.append({
                "seed": seed,
                "type": "STRAWBERRY_SCALE",
                "detail": f"Peak strawberry={max_straw} vs leader ~30 → gap={gap}",
                "impact": f"~${gap * 480:,.0f}",
            })

        if weed_d20 > 10:
            findings.append({
                "seed": seed,
                "type": "WEED_ACCUMULATION",
                "detail": f"Weeds at d20={weed_d20}",
                "impact": f"~${weed_d20 * 100:,.0f} lost field capacity",
            })

        if empty_d10 > 10:
            findings.append({
                "seed": seed,
                "type": "FIELD_UNDERUTILIZATION",
                "detail": f"{empty_d10} empty tiles at d10",
                "impact": f"~${empty_d10 * 200:,.0f} unrealized production",
            })

    return results, summaries, findings

def main():
    seeds_to_test = [4, 7]  # best and worst holdout
    print(f"Running execution diff on seeds {seeds_to_test}...")

    results = []
    for seed in seeds_to_test:
        print(f"  seed {seed}...")
        r = run_game(seed)
        results.append(r)
        print(f"  reward: {r['reward']:.0f}")

    results, summaries, findings = analyze(results)

    # Print comparison table
    print("\n=== FIELD EVOLUTION ===")
    header = f"{'Seed':<6} {'Day':<5} {'Straw':>6} {'Wheat':>6} {'Melon':>6} {'Empty':>6} {'Weeds':>6} {'Money':>8}"
    print(header)
    print("-" * 55)
    for r in results:
        for d in ["0", "5", "10", "15", "20", "25", "29"]:
            fd = r["daily_field"].get(d, {})
            money = r["daily_money"].get(int(d) if d.isdigit() else 0, 0)
            print(f"{r['seed']:<6} {d:<5} {fd.get('strawberry',0):>6} {fd.get('wheat',0):>6} "
                  f"{fd.get('melon',0):>6} {fd.get('empty',0):>6} {fd.get('weeds',0):>6} {money:>8}")
        print()

    print("=== FINDINGS ===")
    for f in findings:
        print(f"\n[{f['type']}] Seed {f['seed']}: {f['detail']}")
        print(f"  Est. Impact: {f['impact']}")

    out = {
        "leader_targets": LEADER_TARGETS,
        "summaries": summaries,
        "findings": findings,
        "daily_data": [{"seed": r["seed"], "field": r["daily_field"], "money": r["daily_money"]} for r in results],
    }

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    md = "# P10 Execution Diff\n\n## Performance\n\n| Seed | Reward |\n|---|---|\n"
    for s in summaries:
        md += f"| {s['seed']} | {s['reward']} |\n"

    md += "\n## Findings\n\n"
    for f in findings:
        md += f"### [{f['type']}] Seed {f['seed']}\n- {f['detail']}\n- **Impact:** {f['impact']}\n\n"

    md += "\n## Field Evolution\n\n"
    for r in results:
        md += f"\n### Seed {r['seed']} (Reward: {r['reward']:.0f})\n\n"
        md += "| Day | Strawberry | Wheat | Melon | Empty | Weeds | Money |\n|---|---|---|---|---|---|---|\n"
        for d in ["0", "5", "10", "15", "20", "25", "29"]:
            fd = r["daily_field"].get(d, {})
            money = r["daily_money"].get(int(d), 0)
            md += f"| d{d} | {fd.get('strawberry',0)} | {fd.get('wheat',0)} | {fd.get('melon',0)} | {fd.get('empty',0)} | {fd.get('weeds',0)} | ${money:,} |\n"

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"\nwrote {OUT_JSON} and {OUT_MD}")

if __name__ == "__main__":
    main()
