"""P8 quick test — direct PLAN manipulation, no file changes needed."""
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)

from kaggle_environments import make
from src.main import agent, agent_function
from src.economy import PLAN

ORIGINAL_PLAN = dict(PLAN)
print(f"Original PLAN: {ORIGINAL_PLAN}")

def run_batch(label):
    results = {}
    for seed in [3, 6, 12]:
        agent.reset()
        env = make("kaggriculture", configuration={"episodeSteps": 720}, debug=False)
        if hasattr(env, "info"):
            env.info["seed"] = seed
        env.run([agent_function, "starter"])
        r = int(env.steps[-1][0].reward) if env.steps[-1][0].reward else 0
        results[seed] = r
        print(f"   {label} seed {seed}: {r:,}")
    return results

# ── Step 1: Run BASELINE with original PLAN ──
print("\n=== Step 1: BASELINE (original PLAN) ===")
PLAN.clear()
PLAN.update(ORIGINAL_PLAN)
base_results = run_batch("BASE")

# ── Step 2: Simulate price-responsive adjustment ──
# Based on typical seed-3 prices at d0: straw ~$128 (+7%), wheat ~$25 (base), melon ~$250 (base)
# Boost strawberry target by +25% (price ratio > 1.0 for premium crop)
print("\n=== Step 2: ADJUSTED PLAN (+25% strawberry, +25% wheat) ===")
ADJUSTED = dict(ORIGINAL_PLAN)
ADJUSTED["STRAWBERRY"] = int(ORIGINAL_PLAN["STRAWBERRY"] * 1.25)  # 45 → 56
ADJUSTED["WHEAT"] = int(ORIGINAL_PLAN["WHEAT"] * 1.25)             # 140 → 175
PLAN.clear()
PLAN.update(ADJUSTED)
print(f"Adjusted PLAN: {PLAN}")

p8_results = run_batch("P8")

# ── Step 3: Try different adjustment — boost melon instead ──
print("\n=== Step 3: MELON BOOST (+50% melon, same rest) ===")
MELON_BOOST = dict(ORIGINAL_PLAN)
MELON_BOOST["MELON"] = int(ORIGINAL_PLAN["MELON"] * 1.5)  # 12 → 18
PLAN.clear()
PLAN.update(MELON_BOOST)
print(f"Melon boost PLAN: {PLAN}")

melon_results = run_batch("MELON")

# ── Step 4: Restore original ──
PLAN.clear()
PLAN.update(ORIGINAL_PLAN)
print(f"\nRestored PLAN: {PLAN}")

# ── Step 5: Analysis ──
KNOWN = {3: 78430, 6: 80705, 12: 76742}

print("\n" + "=" * 60)
print("RESULTS COMPARISON")
print("=" * 60)

for label, res in [("BASELINE", base_results), ("STRaw+25%", p8_results), ("MELON+50%", melon_results)]:
    mean = sum(res.values()) / len(res.values())
    print(f"\n{label}:")
    for seed in sorted(res):
        known_delta = res[seed] - KNOWN.get(seed, 0)
        print(f"  seed {seed}: {res[seed]:,} (vs known: {known_delta:+,})")
    print(f"  Mean: {mean:,.0f}")

print("\n--- Deltas vs baseline ---")
for label, res in [("P8_STRaw", p8_results), ("P8_MELON", melon_results)]:
    deltas = [res[s] - base_results[s] for s in sorted(base_results)]
    mean_d = sum(deltas) / len(deltas)
    print(f"{label}: per-seed deltas = {[f'{d:+,.0f}' for d in deltas]}, mean = {mean_d:+,.0f}")
