"""Test wheat trading fix directly (no sandbox subprocess issues)."""
import shutil, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

# 1. Backup
shutil.copy2("src/economy.py", "src/economy.py.bak")
print("1. Backed up")

# 2. Patch economy.py: sell ALL wheat immediately
with open("src/economy.py", encoding="utf-8") as f:
    code = f.read()

old_wheat = """        wheat = shed.get("WHEAT", 0)
        sell_wheat_min = 0 if force_dump else animals_now + FEED_RESERVE
        if wheat > sell_wheat_min and (force_dump or prices.get("WHEAT", 25) >= 25):
            sell_capped("WHEAT", wheat - sell_wheat_min, 150)"""

new_wheat = """        # WHEAT TRADING FIX: sell ALL wheat immediately as cash crop
        wheat = shed.get("WHEAT", 0)
        if wheat > 0:
            sell_capped("WHEAT", wheat, 150)"""

if old_wheat in code:
    code = code.replace(old_wheat, new_wheat)
    print("2. Patched: wheat sells immediately (no feed reserve)")
else:
    print("ERROR: marker not found!")
    exit(1)

with open("src/economy.py", "w", encoding="utf-8") as f:
    f.write(code)

# 3. Clear cache to force reimport
for d in ["src/__pycache__"]:
    if os.path.exists(d):
        import shutil
        shutil.rmtree(d)

# Reimport fresh
for mod_name in list(sys.modules.keys()):
    if mod_name.startswith("src"):
        del sys.modules[mod_name]

from kaggle_environments import make
from src.main import agent_function

OLD = {3: 100710, 6: 108147, 12: 89185, 4: 104187, 7: 77647}

print("\n3. Testing wheat trading fix:")
results = {}
for seed in [3, 6, 12, 4, 7]:
    import src.main as mm
    mm.agent.reset()
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=False)
    if hasattr(env, "info"):
        env.info["seed"] = seed
    env.run([mm.agent_function, "starter"])
    r = int(env.steps[-1][0].reward or 0)
    results[seed] = r
    old = OLD[seed]
    d = r - old
    tag = "BETTER" if d > 500 else ("WORSE" if d < -500 else "same")
    print(f"   seed {seed}: OLD={old:,} NEW={r:,} delta={d:+,} {tag}")

mean_new = sum(results.values()) / len(results)
mean_old = sum(OLD.values()) / len(OLD)

print(f"\n4. OLD mean: {mean_old:,.0f}")
print(f"   NEW mean: {mean_new:,.0f}")
print(f"   Delta: {mean_new-mean_old:+,.0f}")

improved = sum(1 for seed in results if results[seed] > OLD[seed])
print(f"   Improved: {improved}/5")

if mean_new > mean_old:
    verdict = "SUPPORTED"
elif mean_new > mean_old - 3000:
    verdict = "NEUTRAL"
else:
    verdict = "REJECTED"
print(f"   Verdict: {verdict}")

# 5. Restore original
shutil.copy2("src/economy.py.bak", "src/economy.py")
os.remove("src/economy.py.bak")

# Verify restore
import importlib
importlib.reload(sys.modules["src.economy"])
print("\n5. Restored original economy.py")
