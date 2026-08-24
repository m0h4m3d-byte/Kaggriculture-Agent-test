#!/usr/bin/env python3
"""P3 gate summary: print A/B summaries + safety-floor verdict."""
import json

FLOOR = 76520  # 90% of GOLDEN_BASELINE $85,022

for path, opp in (("tools/out/p3_ab_starter.json", "starter"),
                  ("tools/out/p3_ab_random.json", "random"),
                  ("tools/out/p3_ab_self.json", "self")):
    try:
        s = json.load(open(path))["summary"]
    except FileNotFoundError:
        print(f"{opp}: PENDING")
        continue
    verdict = "PASS" if s["mean"] >= FLOOR else "FAIL"
    print(f"{opp:>7}: mean=${s['mean']:,.0f} median=${s['median']:,.0f} "
          f"min=${s['min']:,} max=${s['max']:,} wins={s['wins']}/{s['n']} "
          f"floor(>={FLOOR}): {verdict}")
