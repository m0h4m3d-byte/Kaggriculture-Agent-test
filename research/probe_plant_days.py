"""probe_plant_days.py - Phase 5C mechanism probe (read-only, offline).

Reproduces _state_derived_plant_days on synthetic duck-typed states to
isolate WHY seed6 d12 MELON6 produced planting=[] while ~3 slots looked
free. No production change; no game run."""
import io
import sys
import contextlib

sys.path.insert(0, ".")

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    import kaggle_environments.envs.kaggriculture as m  # noqa: F401
    from src.coord.evaluation import _state_derived_plant_days


class T:
    def __init__(self, v):
        self.value = v


class S:
    def __init__(self, day, free, live):
        self.day = T(day)
        self.free_tiles_exact = T(free)
        self.plant_count = T(live)
        self.crop_tiles = [object()] * live


out = []
try:
    import inspect
    _sym = getattr(m, "Kaggriculture", None) or getattr(
        m, "kaggriculture", None)
    out.append("ENVFILE %s" % (inspect.getfile(_sym) if _sym
                               else getattr(m, "__file__", "?")))
except Exception as e:
    out.append("ENVFILE lookup failed: %r" % (e,))

for free in (0, 3, 10):
    out.append("MELON d12 free=%d -> %s"
               % (free, _state_derived_plant_days(S(12, free, 33),
                                                  "MELON", 6)))
for free in (0, 8):
    out.append("WHEAT d14 free=%d -> %s"
               % (free, _state_derived_plant_days(S(14, free, 45),
                                                  "WHEAT", 8)))
out.append("STRAW d13 free=8 live=36 -> %s"
           % _state_derived_plant_days(S(13, 8, 36), "STRAWBERRY", 10))
with open("research/output/p5c_probe.txt", "w") as f:
    f.write("\n".join(out))
print("WROTE", len(out), "lines")
