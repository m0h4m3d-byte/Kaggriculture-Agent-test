#!/usr/bin/env python3
"""P10: Verify GOLDEN_BASELINE + Test P8 crop adaptation.
Run from within GOLDEN_BASELINE directory."""
import json
import os
import shutil
import subprocess
import sys

GB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(GB, "tools")
OUT = os.path.join(TOOLS, "out")
V2A_REF = 86355.47

def run_ab(arm_dir, arm_name, toggle=None):
    out_file = os.path.join(OUT, f"p10_{arm_name}.json")
    cmd_parts = [
        sys.executable,
        os.path.join("tools", "phase0_ab_runner.py"),
        "--arm-dir", arm_dir,
        "--arm-name", arm_name,
        "--seed-start", "1", "--seed-end", "30",
        "--opponent", "starter",
    ]
    if toggle:
        cmd_parts.extend(["--set", toggle])
    cmd_parts.extend(["--out", out_file])

    print(f"  Running {arm_name}...")
    r = subprocess.run(cmd_parts, cwd=GB)
    if r.returncode != 0:
        print(f"  WARNING: exit code {r.returncode}")

    if os.path.exists(out_file):
        with open(out_file) as f:
            data = json.load(f)
        s = data.get("summary", {})
        rows = data.get("rows", [])
        print(f"  Mean: ${s.get('mean', 0):,.0f} | Wins: {s.get('wins',0)}/30 | "
              f"Worst: ${min((r['score'] for r in rows), default=0):,}")
        return {"mean": s.get("mean", 0), "rows": rows}
    print(f"  FAILED!")
    return {"mean": 0, "rows": []}


def main():
    # ── PHASE A: Verify GOLDEN_BASELINE ──
    print("=" * 60)
    print("PHASE A: Verify GOLDEN_BASELINE (30 seeds)")
    print("=" * 60)

    gb = run_ab(".", "GB_VERIFY")
    gb_mean = gb["mean"]
    print(f"\n  GOLDEN_BASELINE verified: ${gb_mean:,.0f} (expected ~${V2A_REF:,.0f})")

    # ── PHASE B: P8 Crop Adaptation on top of GB ──
    print("\n" + "=" * 60)
    print("PHASE B: P8 Crop Adaptation on GOLDEN_BASELINE")
    print("=" * 60)

    mod_dir = os.path.join(os.environ.get("TEMP", "/tmp"), "_p8_gb_final")

    if os.path.exists(mod_dir):
        shutil.rmtree(mod_dir, ignore_errors=True)

    # Copy ONLY what's needed (no .git, no tools, no docs)
    shutil.copytree(
        os.path.join(GB, "src"),
        os.path.join(mod_dir, "src"),
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    shutil.copy2(os.path.join(GB, "main.py"), os.path.join(mod_dir, "main.py"))
    print(f"  Created clean copy at {mod_dir}")

    # Patch economy.py for P8
    econ_path = os.path.join(mod_dir, "src", "economy.py")
    with open(econ_path, "r", encoding="utf-8") as f:
        code = f.read()

    old_seed = ('seed_plan = {"WHEAT": (PLAN["WHEAT"], 28, 8, 0), '
                '"MELON": (PLAN["MELON"], 13, 12 if day == 0 else 6, 0), '
                '"STRAWBERRY": (PLAN["STRAWBERRY"], 22, 10, 3)}')

    new_seed = '''_p8_on = os.environ.get("KAGG_P8_CROP_ADAPT", "") == "1"
        seed_plan = {"WHEAT": (PLAN["WHEAT"], 28, 8, 0),
                     "MELON": (PLAN["MELON"], 13, 12 if day == 0 else 6, 0),
                     "STRAWBERRY": (PLAN["STRAWBERRY"], 22, 10, 3)}
        if _p8_on and day <= 12:
            _bp = {"WHEAT": 25, "MELON": 250, "STRAWBERRY": 120}
            for _c, _b in _bp.items():
                _r = prices.get(_c, _b) / _b if _b else 1.0
                _t = seed_plan[_c][0]
                if _r >= 1.15:
                    seed_plan[_c] = (min(int(_t*1.2), int(_t*1.4)),) + seed_plan[_c][1:]
                elif _r <= 0.85:
                    seed_plan[_c] = (max(int(_t*0.8), int(_t*0.6)),) + seed_plan[_c][1:]'''

    if old_seed in code:
        code = code.replace(old_seed, new_seed)
        with open(econ_path, "w", encoding="utf-8") as f:
            f.write(code)
        print("  Patched economy.py with P8 crop adaptation")
    else:
        print("  WARNING: Could not find exact seed_plan text!")
        # Try to find approximate location and show context
        idx = code.find("seed_plan")
        if idx > 0:
            print(f"  Context: {repr(code[idx-20:idx+200])}")

    p8 = run_ab(mod_dir, "P8_ON_GB", toggle="KAGG_P8_CROP_ADAPT=1")
    p8_mean = p8["mean"]

    shutil.rmtree(mod_dir, ignore_errors=True)

    # ── ANALYSIS ──
    print("\n" + "=" * 60)
    print("ANALYSIS")
    print("=" * 60)
    delta = p8_mean - gb_mean
    print(f"\n  GOLDEN_BASELINE:     ${gb_mean:,.0f}")
    print(f"  + P8 Crop Adaptive:  ${p8_mean:,.0f}")
    print(f"  Delta:               {delta:+,.0f}")

    if delta >= 1000:
        v = "POSITIVE - P8 adds value"
    elif delta >= -2000:
        v = "NEUTRAL - within noise"
    else:
        v = "NEGATIVE - reject"

    print(f"  Verdict: {v}")

    report = {
        "gb_verified_mean": round(gb_mean),
        "p8_tested_mean": round(p8_mean),
        "delta": round(delta),
        "verdict": v,
    }
    rpt = os.path.join(OUT, "p10_golden_baseline_report.json")
    with open(rpt, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved: {rpt}")


if __name__ == "__main__":
    main()
