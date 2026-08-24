#!/usr/bin/env python3
"""Aggregate the two PHASE-0 A/B arms into the decision table."""
import json
import os
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    with open(os.path.join(HERE, "out", name), encoding="utf-8") as f:
        return json.load(f)


gb = load("ab_golden.json")
hd = load("ab_head.json")

rows_by_seed = {r["seed"]: r for r in gb["rows"]}
head_by_seed = {r["seed"]: r for r in hd["rows"]}

deltas = []
lines = ["seed | GOLDEN_BASELINE | HEAD | delta GB-HEAD | winner",
         "---|---|---|---|---"]
for seed in sorted(rows_by_seed):
    g = rows_by_seed[seed]["score"]
    h = head_by_seed[seed]["score"]
    d = g - h
    deltas.append(d)
    lines.append(f"{seed} | ${g:,} | ${h:,} | {'+' if d >= 0 else ''}${d:,} "
                 f"| {'GB' if d > 0 else 'HEAD' if d < 0 else 'TIE'}")

neg = [(i + 1) for i, d in enumerate(deltas) if d < 0]
summary = {
    "seeds": len(deltas),
    "gb_mean": round(statistics.mean(rows_by_seed[s]["score"] for s in rows_by_seed), 2),
    "head_mean": round(statistics.mean(head_by_seed[s]["score"] for s in head_by_seed), 2),
    "delta_mean": round(statistics.mean(deltas), 2),
    "delta_median": statistics.median(deltas),
    "delta_min": min(deltas),
    "delta_max": max(deltas),
    "gb_wins_pairs": sum(1 for d in deltas if d > 0),
    "negative_seeds_for_GB": neg,
}
print("\n".join(lines))
print()
print(json.dumps(summary, indent=1))

with open(os.path.join(HERE, "out", "ab_comparison.md"), "w", encoding="utf-8") as f:
    f.write("## A/B per-seed table\n\n" + "\n".join(lines)
            + "\n\n## Summary\n\n```json\n"
            + json.dumps(summary, indent=1) + "\n```\n")
