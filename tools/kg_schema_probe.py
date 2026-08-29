#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Deep-dive schema probe: observation spec + one sample + per-day behavior
extraction skeleton for a kaggriculture replay JSON."""
import json, sys, io
from collections import Counter, defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
PATH = sys.argv[1] if len(sys.argv) > 1 else r"tools\out\kg_ep101126945\episode-101126945-replay.json"

with open(PATH, "r", encoding="utf-8") as f:
    d = json.load(f)

spec = d["specification"]
print("OBS SPEC:", json.dumps(spec.get("observation", {}))[:3000])
print()
print("ACTION SPEC:", json.dumps(spec.get("action", {}))[:2500])
print()
print("CONFIG:", json.dumps(d["configuration"], indent=1)[:1500])

steps = d["steps"]
obs = steps[1][1]["observation"]
print()
print("OBS TYPE:", type(obs).__name__)
if isinstance(obs, dict):
    print("OBS KEYS:", sorted(obs.keys()))
    for k, v in sorted(obs.items()):
        if isinstance(v, (int, float, str, bool)) or v is None:
            print(f"   {k} = {v}")
        elif isinstance(v, list):
            print(f"  {k}: list[{len(v)}] sample={json.dumps(v[:1])[:200]}")
        elif isinstance(v, dict):
            print(f"  {k}: dict keys={sorted(v.keys())[:25]}")