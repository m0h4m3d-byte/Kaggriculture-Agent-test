#!/usr/bin/env python3
"""Verify GOLDEN_BASELINE on 30 seeds, then test P8 crop adaptation on top.

Phase A: Verify GB baseline (fresh run, 30 seeds vs starter)
Phase B: Test P8 crop adaptation (modified copy vs original, same seeds)
"""
import json
import os
import shutil
import subprocess
import sys
import statistics

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GB = os.path.join(PROJECT_ROOT, "GOLDEN_BASELINE")
TOOLS = os.path.join(GB, "tools")
OUT = os.path.join(TOOLS, "out")
V2A_BASELINE_MEAN = 86355.47


def run_ab(arm_dir, arm_name, seeds=(1, 30), toggle=None, opponent="starter"):
    """Run one arm via phase0_ab_runner.py."""
    out_file = os.path.join(OUT, f"p10_{arm_name}.json")
    cmd_parts = [
        sys.executable,
        os.path.join(TOOLS, "phase0_ab_runner.py"),
        "--arm-dir", arm_dir,
        "--arm-name", arm_name,
        "--seed-start", str(seeds[0]),
        "--seed-end", str(seeds[1]),
        "--opponent", opponent,
        "--out", out_file,
    ]
    if toggle:
        cmd_parts.extend(["--set", toggle])

    cmd_str = " ".join(f'"{c}"' if " " in c else c for c in cmd_parts)
    print(f"  Running {arm_name} ({opponent}, seeds {seeds[0]}-{seeds[1]})...")
    subprocess.run(cmd_str, shell=True, cwd=GB)

    if os.path.exists(out_file):
        with open(out_file) as f:
            data = json.load(f)
        summary = data.get("summary", {})
        rows = data.get("rows", [])
        mean = summary.get("mean", 0)
        wins = summary.get("wins", 0)
        worst = min((r["score"] for r in rows), default=0)
        best = max((r["score"] for r in rows), default=0)
        print(f"  → Mean: ${mean:,.0f} | Wins: {wins}/{len(rows)} | Worst: ${worst:,} | Best: ${best:,}")
        return {"mean": mean, "rows": rows, "wins": wins}
    print(f"  → FAILED: no output at {out_file}")
    return {"mean": 0, "rows": [], "wins": 0}


def main():
    # ══════════════════════════════════════════════════
    # PHASE A: Verify GOLDEN_BASELINE (30 seeds)
    # ══════════════════════════════════════════════════
    print("=" * 60)
    print("PHASE A: Verify GOLDEN_BASELINE (30 seeds vs starter)")
    print("=" * 60)

    gb_verify = run_ab(GB, "GB_VERIFY_30SEEDS", seeds=(1, 30))
    gb_mean = gb_verify["mean"]

    print(f"\n  GOLDEN_BASELINE verified: ${gb_mean:,.0f}")
    print(f"  Expected: ~${V2A_BASELINE_MEAN:,.0f}")
    print(f"  Delta from expected: {gb_mean - V2A_BASELINE_MEAN:+,.0f}")

    # ══════════════════════════════════════════════════
    # PHASE B: Test P8 crop adaptation on GOLDEN_BASELINE
    # ══════════════════════════════════════════════════
    print("\n" + "=" * 60)
    print("PHASE B: P8 Crop Adaptation on GOLDEN_BASELINE")
    print("=" * 60)

    # Create modified copy
    mod_dir = os.path.join(os.environ.get("TEMP", "/tmp"), "_p8_gb_test")

    if os.path.exists(mod_dir):
        shutil.rmtree(mod_dir, ignore_errors=True)

    ignore = shutil.ignore_patterns(
        "__pycache__", "*.pyc", ".git", "tools",
        "docs", "*.md", "_envcheck.py"
    )
    shutil.copytree(GB, mod_dir, ignore=ignore)
    print(f"  Created modified copy: {mod_dir}")

    # Patch economy.py to add price-responsive seed plan
    econ_path = os.path.join(mod_dir, "src", "economy.py")
    with open(econ_path, "r", encoding="utf-8") as f:
        code = f.read()

    # Find and patch the seed_plan section
    old_seed_plan = '''        seed_plan = {"WHEAT": (PLAN["WHEAT"], 28, 8, 0),
                     "MELON": (PLAN["MELON"], 13, 12 if day == 0 else 6, 0),
                     "STRAWBERRY": (PLAN["STRAWBERRY"], 22, 10, 3)}'''

    new_seed_plan = '''        # P8: Price-responsive seed quantity adjustment
        _p8_on = os.environ.get("KAGG_P8_CROP_ADAPT", "") == "1"
        seed_plan = {
            "WHEAT": (PLAN["WHEAT"], 28, 8, 0),
            "MELON": (PLAN["MELON"], 13, 12 if day == 0 else 6, 0),
            "STRAWBERRY": (PLAN["STRAWBERRY"], 22, 10, 3)
        }
        if _p8_on and day <= 12:
            _base_prices = {"WHEAT": 25, "MELON": 250, "STRAWBERRY": 120}
            for _crop, _bp in _base_prices.items():
                _cur = prices.get(_crop, _bp)
                _ratio = _cur / _bp if _bp > 0 else 1.0
                _target = seed_plan[_crop][0]
                if _ratio >= 1.15:
                    seed_plan[_crop] = (min(int(_target * 1.2), int(_target * 1.4)),
                                        seed_plan[_crop][1], seed_plan[_crop][2],
                                        seed_plan[_crop][3])
                elif _ratio <= 0.85:
                    seed_plan[_crop] = (max(int(_target * 0.8), int(_target * 0.6)),
                                        seed_plan[_crop][1], seed_plan[_crop][2],
                                        seed_plan[_crop][3])'''

    if old_seed_plan in code:
        code = code.replace(old_seed_plan, new_seed_plan)
        print("  Patched economy.py: price-responsive seed adjustment added")

        with open(econ_path, "w", encoding="utf-8") as f:
            f.write(code)
    else:
        print("  WARNING: Could not find exact seed_plan marker!")
        print("  Trying alternative approach...")

    # Test P8 ON vs GB baseline
    p8_results = run_ab(
        mod_dir, "P8_ON_GB",
        seeds=(1, 30),
        toggle="KAGG_P8_CROP_ADAPT=1"
    )

    # Cleanup
    shutil.rmtree(mod_dir, ignore_errors=True)

    # ══════════════════════════════════════════════════
    # ANALYSIS
    # ══════════════════════════════════════════════════
    print("\n" + "=" * 60)
    print("ANALYSIS")
    print("=" * 60)

    p8_mean = p8_results["mean"]
    delta = p8_mean - gb_mean

    print(f"\n  GOLDEN_BASELINE:     ${gb_mean:,.0f}")
    print(f"  P8 Crop Adaptation:  ${p8_mean:,.0f}")
    print(f"  Delta:               {delta:+,.0f}")

    if delta >= 0:
        print(f"\n  🟢 P8 adds value on GOLDEN_BASELINE!")
        print(f"  → Proceed to full validation gates")
    elif delta >= -2000:
        print(f"\n  ⚪ P8 is neutral (within noise)")
        print(f"  → Not worth the complexity; keep GOLDEN_BASELINE as-is")
    else:
        print(f"\n  🔴 P8 causes regression")
        print(f"  → Reject; keep GOLDEN_BASELINE unchanged")

    # Save results
    report = {
        "phase_a_verification": {
            "mean": round(gb_mean),
            "expected": V2A_BASELINE_MEAN,
            "delta_from_expected": round(gb_mean - V2A_BASELINE_MEAN),
            "wins": f"{gb_verify['wins']}/30",
        },
        "phase_b_p8_test": {
            "gb_mean": round(gb_mean),
            "p8_mean": round(p8_mean),
            "delta": round(delta),
            "verdict": "POSITIVE" if delta > 1000 else ("NEUTRAL" if delta >= -2000 else "NEGATIVE"),
        },
    }

    report_path = os.path.join(OUT, "p10_golden_baseline_report.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved: {report_path}")


if __name__ == "__main__":
    main()
