#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Structural probe of a Kaggle episode replay JSON (kaggriculture).
Local-only read-only analysis. Prints: top-level keys, info, team names,
number of steps, per-agent step schema, final rewards, reward timeline sample.
"""
import json, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

PATH = sys.argv[1] if len(sys.argv) > 1 else r"tools\out\kg_ep101126945\episode-101126945-replay.json"

with open(PATH, "r", encoding="utf-8") as f:
    d = json.load(f)

print("TOP KEYS:", sorted(d.keys()))
for k, v in d.items():
    if isinstance(v, list):
        print(f"  {k}: list[{len(v)}]")
    elif isinstance(v, dict):
        print(f"  {k}: dict keys={sorted(v.keys())[:20]}")
    else:
        print(f"  {k}: {type(v).__name__} = {str(v)[:120]}")

info = d.get("info", {})
print("TeamNames:", info.get("TeamNames"))
print("other info:", {k: v for k, v in info.items() if k != "TeamNames"})

steps = d.get("steps", [])
print("NUM STEPS:", len(steps))
if steps:
    print("AGENTS PER STEP:", len(steps[0]))
    for i, ag in enumerate(steps[1]):
        if isinstance(ag, dict):
            print(f"agent{i} keys:", sorted(ag.keys()))
            for k in ("action", "reward", "status"):
                if k in ag:
                    s = json.dumps(ag[k]) if not isinstance(ag[k], str) else ag[k]
                    print(f"   {k}:", s[:300])
    # reward timeline
    print("REWARD TIMELINE (step, a0, a1):")
    for t in range(0, len(steps), max(1, len(steps) // 40)):
        row = steps[t]
        rr = []
        for ag in row:
            r = ag.get("reward") if isinstance(ag, dict) else None
            rr.append(r)
        print(f"  t={t}: {rr}")
    last = steps[-1]
    print("FINAL:", [ag.get("reward") for ag in last])