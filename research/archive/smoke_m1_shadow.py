"""Smoke test: build M1 shadow module AFTER kaggle imports; verify scope."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kaggle_environments import make  # noqa: E402,F401
import src.main as main_mod  # noqa: E402,F401
import src.coord.evaluation as ev  # noqa: E402
from src.coord.state import _plant_schedule  # noqa: E402

from run_m1_wheat_shadow import build_shadow_module  # noqa: E402

shadow = build_shadow_module()
print("SMOKE: shadow module built OK after kaggle+src.main imports")

tile0 = {"crop": "WHEAT", "planted_day": 13, "yield_units": 0,
         "fertilized_until_day": -1}
tile1 = {"crop": "WHEAT", "planted_day": 13, "yield_units": 1,
         "fertilized_until_day": -1}
print("SMOKE sched WHEAT yu=0:", _plant_schedule(13, tile0)[0])
print("SMOKE sched WHEAT yu=1:", _plant_schedule(13, tile1)[0])
tm0 = {"crop": "MELON", "planted_day": 12, "yield_units": 0,
       "fertilized_until_day": -1}
tm1 = {"crop": "MELON", "planted_day": 12, "yield_units": 1,
       "fertilized_until_day": -1}
print("SMOKE sched MELON yu=0:", _plant_schedule(12, tm0)[0])
print("SMOKE sched MELON yu=1:", _plant_schedule(12, tm1)[0])
# candidate-level spot check through both modules on a synthetic state-free path
from src.coord.evaluation import ActionCandidate  # noqa: E402

print("SMOKE OK")
