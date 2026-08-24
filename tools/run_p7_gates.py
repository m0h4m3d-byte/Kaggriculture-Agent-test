#!/usr/bin/env python3
"""P7 batch gates: G0 parity → A/B starter → A/B random.

Tests KAGG_P7_SELL_V1 (price-adaptive wool sell timing) against the
shipped V2A default ($86,355 mean on 30 seeds).

GREEN: G0 PASS + mean >= 86,355 + no new negative seeds.
RED:   any gate fails.
"""
import json
import os
import subprocess
import sys

GB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(GB, "tools")
OUT = os.path.join(TOOLS, "out")
GOLDEN_REF = os.path.join(OUT, "g0_parity_golden.json")
V2A_MEAN = 86355.47

def run(cmd, label):
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")
    r = subprocess.run(cmd, cwd=GB, shell=(os.name == "nt"))
    if r.returncode != 0:
        print(f"  !! {label} exited with code {r.returncode}")
    return r.returncode

def main():
    # ── Step 1: G0 Parity (toggle OFF must be bit-exact with golden) ──
    g0_out = os.path.join(OUT, "p7_parity.json")
    rc = run(
        [sys.executable, os.path.join(TOOLS, "g0_parity.py"),
         "--arm-dir", GB,
         "--arm-name", "P7_G0_OFF",
         "--seed-start", "1", "--seed-end", "10",
         "--out", g0_out],
        "Step 1/4 — G0 Isolation Parity (OFF vs golden reference)"
    )

    # Check parity result
    parity_pass = False
    if os.path.exists(g0_out):
        with open(g0_out) as f:
            g0 = json.load(f)
        parity_pass = g0.get("parity_pass", False)
        print(f"\n  G0 PARITY: {'PASS' if parity_pass else 'FAIL'}")

    if not parity_pass:
        print("\n❌ G0 FAILED — toggle OFF does not reproduce golden. ABORT.")
        sys.exit(1)

    # ── Step 2: A/B vs Starter (30 seeds, toggle ON) ──
    ab_starter_out = os.path.join(OUT, "p7_ab_starter.json")
    rc = run(
        [sys.executable, os.path.join(TOOLS, "phase0_ab_runner.py"),
         "--arm-dir", GB,
         "--arm-name", "P7_ON_STARTER",
         "--seed-start", "1", "--seed-end", "30",
         "--set", "KAGG_P7_SELL_V1=1",
         "--opponent", "starter",
         "--out", ab_starter_out],
        "Step 2/4 — A/B vs Starter (30 seeds, P7 ON)"
    )

    # ── Step 3: A/B vs Random (30 seeds, toggle ON) ──
    ab_random_out = os.path.join(OUT, "p7_ab_random.json")
    rc = run(
        [sys.executable, os.path.join(TOOLS, "phase0_ab_runner.py"),
         "--arm-dir", GB,
         "--arm-name", "P7_ON_RANDOM",
         "--seed-start", "1", "--seed-end", "30",
         "--set", "KAGG_P7_SELL_V1=1",
         "--opponent", "random",
         "--out", ab_random_out],
        "Step 3/4 — A/B vs Random (30 seeds, P7 ON)"
    )

    # ── Step 4: Analysis ──
    print(f"\n{'='*60}")
    print(f"  Step 4/4 — Analysis")
    print(f"{'='*60}")

    starter_data = {}
    random_data = {}
    if os.path.exists(ab_starter_out):
        with open(ab_starter_out) as f:
            starter_data = json.load(f)
    if os.path.exists(ab_random_out):
        with open(ab_random_out) as f:
            random_data = json.load(f)

    s_mean = starter_data.get("summary", {}).get("mean", 0)
    s_median = starter_data.get("summary", {}).get("median", 0)
    s_min = starter_data.get("summary", {}).get("min", 0)
    s_max = starter_data.get("summary", {}).get("max", 0)
    s_wins = starter_data.get("summary", {}).get("wins", 0)

    r_mean = random_data.get("summary", {}).get("mean", 0)
    r_wins = random_data.get("summary", {}).get("wins", 0)

    delta_vs_v2a = s_mean - V2A_MEAN

    print(f"\n  V2A baseline mean:     ${V2A_MEAN:,.0f}")
    print(f"  P7 ON vs starter mean: ${s_mean:,.0f} ({delta_vs_v2a:+,.0f})")
    print(f"  P7 ON median:          ${s_median:,.0f}")
    print(f"  P7 ON min:             ${s_min:,.0f}")
    print(f"  P7 ON max:             ${s_max:,.0f}")
    print(f"  P7 ON wins vs starter: {s_wins}/30")
    print(f"  P7 ON vs random mean:  ${r_mean:,.0f} wins {r_wins}/30")

    # Per-seed comparison
    print(f"\n  Per-seed detail:")
    v2a_ref = json.load(open(os.path.join(OUT, "promo_default_starter.json")))
    v2a_by_seed = {row["seed"]: row["score"] for row in v2a_ref.get("rows", [])}
    p7_rows = starter_data.get("rows", [])

    negative_new = 0
    for row in p7_rows:
        seed = row["seed"]
        p7_score = row["score"]
        v2a_score = v2a_by_seed.get(seed, 0)
        d = p7_score - v2a_score
        flag = " ← NEW NEG" if d < -3000 and v2a_score > 0 else ""
        if d < -3000:
            negative_new += 1
        print(f"    seed {seed:>3}: P7={p7_score:>8,}  V2A={v2a_score:>8,}  Δ={d:>+8,}{flag}")

    # Final verdict
    print(f"\n{'='*60}")
    green = (
        parity_pass
        and delta_vs_v2a >= 0
        and negative_new == 0
        and s_wins == 30
    )
    verdict = "🟢 GREEN — P7 promoted to default" if green else "🔴 RED — P7 rejected"
    print(f"  {verdict}")
    print(f"{'='*60}")

    # Save batch report
    report = {
        "batch": "P7",
        "toggle": "KAGG_P7_SELL_V1",
        "g0_parity": {"pass": parity_pass, "file": g0_out},
        "ab_starter": {
            "mean": round(s_mean), "median": round(s_median),
            "min": s_min, "max": s_max, "wins": s_wins,
            "delta_vs_v2a": round(delta_vs_v2a),
            "file": ab_starter_out,
        },
        "ab_random": {"mean": round(r_mean), "wins": r_wins, "file": ab_random_out},
        "negative_new_seeds": negative_new,
        "verdict": "GREEN" if green else "RED",
    }
    report_path = os.path.join(OUT, "p7_batch_report.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    md_path = os.path.join(GB, "docs", "active", "P7_BATCH_REPORT.md")
    md = f"""# Batch 7 — Price-Adaptive WOOL Sell Timing (KAGG_P7_SELL_V1)

**Date**: 2026-08-24
**Verdict**: {'🟢 GREEN' if green else '🔴 RED'}

## G0 Isolation
- Toggle OFF reproduces golden bit-exact: **{'PASS' if parity_pass else 'FAIL'}**

## A/B vs Starter (30 seeds)

| Metric | V2A Baseline | P7 ON | Delta |
|---|---|---|---|
| Mean | ${V2A_MEAN:,.0f} | ${s_mean:,.0f} | {delta_vs_v2a:+,.0f} |
| Median | $88,335 | ${s_median:,.0f} | — |
| Min | $60,011 | ${s_min:,.0f} | — |
| Max | $108,290 | ${s_max:,.0f} | — |
| Wins | 30/30 | {s_wins}/30 | — |

## A/B vs Random

| Metric | Value |
|---|---|
| Mean | ${r_mean:,.0f} |
| Wins | {r_wins}/30 |

## New Negative Seeds (Δ < -$3,000)

{f'{negative_new} found' if negative_new else 'None'}

## Verdict

{'V2A remains optimal. P7 rejected.' if not green else 'P7 promoted to default.'}
"""
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"\nBatch report: {md_path}")
    print(f"JSON report: {report_path}")

if __name__ == "__main__":
    main()
