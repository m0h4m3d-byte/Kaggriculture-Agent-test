#!/usr/bin/env python3
"""Recover p1_ab_starter.json from its log (runner crashed post-games,
pre-JSON due to the env_overrides dict bug - games themselves completed)."""
import json
import re

rows = []
pat = re.compile(
    r"\[P1_ENGINE2_ON\] seed\s+(\d+): \$([\d,]+)\.0 \(opp \$([\d,]+)\.0\) (W|L/T)")
with open("tools/out/p1_ab_starter_on.log", encoding="utf-8") as f:
    for line in f:
        m = pat.search(line)
        if m:
            seed = int(m.group(1))
            us = int(m.group(2).replace(",", ""))
            them = int(m.group(3).replace(",", ""))
            rows.append({"seed": seed, "score": us, "opp": them,
                         "win": m.group(4) == "W"})

assert len(rows) == 30, f"expected 30 rows, got {len(rows)}"
scores = [r["score"] for r in rows]
summary = {
    "arm": "P1_ENGINE2_ON",
    "arm_dir": "C:/Users/muham/OneDrive/Desktop/test-kaggriculture/GOLDEN_BASELINE",
    "opponent": "starter",
    "env_overrides": {"KAGG_FERT_BUY_V1": "1"},
    "turns": 720,
    "seed_range": [1, 30],
    "n": len(rows),
    "mean": round(sum(scores) / len(scores), 2),
    "median": sorted(scores)[15],
    "min": min(scores),
    "max": max(scores),
    "wins": sum(1 for r in rows if r["win"]),
}
json.dump({"summary": summary, "rows": rows,
           "recovered_from_log": True},
          open("tools/out/p1_ab_starter.json", "w"), indent=1)
print("RECOVERED:", json.dumps(summary))
