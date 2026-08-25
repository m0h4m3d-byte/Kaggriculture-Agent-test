import sys, os, statistics
sys.path.insert(0, ".")
from kaggle_environments import make
from src.main import agent_function

results = {}
wins = 0
for seed in range(1, 31):
    import src.main as mm
    mm.agent.reset()
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([mm.agent_function, "starter"])
    r = int(env.steps[-1][0].reward or 0)
    opp = int(env.steps[-1][1].reward or 0)
    results[seed] = r
    won = "W" if r > opp else "L"
    wins += 1 if r > opp else 0  # FIX: counter was dead (always printed 0/30)
    print(f"seed {seed:>3}: ${r:>8,} [{won}]")

scores = list(results.values())
mean = statistics.mean(scores)
print(f"\nMean: {mean:,.0f}")
print(f"Median: {statistics.median(scores):,.0f}")
print(f"Min: {min(scores):,}")
print(f"Max: {max(scores):,}")
print(f"Wins: {wins}/30")
print(f"Target $90k+: {'ACHIEVED' if mean >= 90000 else 'NOT YET'}")
