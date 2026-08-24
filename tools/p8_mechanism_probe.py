#!/usr/bin/env python3
"""P8 mechanism probe — uses file-based output, no capture_output."""
import json
import os
import shutil
import subprocess
import sys

GB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(GB, "tools")
OUT = os.path.join(TOOLS, "out")

def run_arm(arm_dir, arm_name, toggle_env=None):
    """Run one arm via phase0_ab_runner.py."""
    out_file = os.path.join(OUT, f"p8_probe_{arm_name}.json")
    cmd_parts = [
        sys.executable,
        os.path.join(TOOLS, "phase0_ab_runner.py"),
        "--arm-dir", arm_dir,
        "--arm-name", arm_name,
        "--seed-start", "1",
        "--seed-end", "5",
        "--opponent", "starter",
    ]
    if toggle_env:
        cmd_parts.extend(["--set", toggle_env])
    cmd_parts.extend(["--out", out_file])

    print(f"  Running {arm_name}...")
    # Use shell string approach (same as P7 which worked)
    cmd_str = " ".join(f'"{c}"' if " " in c else c for c in cmd_parts)
    r = subprocess.run(cmd_str, shell=True, cwd=GB)

    if os.path.exists(out_file):
        with open(out_file) as f:
            data = json.load(f)
        mean = data.get("summary", {}).get("mean", 0)
        rows = data.get("rows", [])
        print(f"  Mean: {mean:,.0f}")
        for row in rows:
            print(f"    seed {row['seed']}: {row['score']:,}")
        return mean, rows
    else:
        print(f"  WARNING: output file not found!")
        return 0, []


def main():
    mod_dir = os.path.join(os.environ.get("TEMP", "/tmp"), "_p8_test_arm")

    # ── Step 1: Baseline ──
    print("=== Step 1: Baseline (V2A) ===")
    base_mean, base_rows = run_arm(GB, "P8_BASELINE")

    # ── Step 2: Create modified copy ──
    print("\n=== Step 2: Creating modified copy ===")
    if os.path.exists(mod_dir):
        shutil.rmtree(mod_dir, ignore_errors=True)

    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".git",
                                     ".gitignore", "docs", "tools", "*.md")
    shutil.copytree(GB, mod_dir, ignore=ignore)
    print(f"  Copied to {mod_dir}")

    econ_path = os.path.join(mod_dir, "src", "economy.py")
    with open(econ_path, "r", encoding="utf-8") as f:
        code = f.read()

    old_marker = '        self._on_day(day)\n        orders = []'
    new_marker = '''        self._on_day(day)

        _p8_on = os.environ.get("KAGG_P8_CROP_ADAPT", "") == "1"
        _p8_ovr = {}
        if _p8_on and day <= 10:
            for _crop, _bp in (("STRAWBERRY",120),("WHEAT",25),("MELON",250)):
                _cur = prices.get(_crop, _bp)
                _ratio = _cur / _bp if _bp > 0 else 1.0
                _orig = {"STRAWBERRY":45,"WHEAT":140,"MELON":12}.get(_crop,0)
                if _ratio >= 1.2:
                    _p8_ovr[_crop] = min(int(_orig*1.25), int(_orig*1.5))
                elif _ratio <= 0.8:
                    _p8_ovr[_crop] = max(int(_orig*0.75), int(_orig*0.5))

        orders = []'''
    code = code.replace(old_marker, new_marker)

    old_seed = '''        seed_plan = {"WHEAT": (PLAN["WHEAT"], 28, 8, 0), "MELON": (PLAN["MELON"], 13, 12 if day == 0 else 6, 0),
                     "STRAWBERRY": (PLAN["STRAWBERRY"], 22, 10, 3)}
        for crop, (target, last_day, cap, start_day) in seed_plan.items():'''
    new_seed = '''        seed_plan = {"WHEAT": (PLAN["WHEAT"], 28, 8, 0), "MELON": (PLAN["MELON"], 13, 12 if day == 0 else 6, 0),
                     "STRAWBERRY": (PLAN["STRAWBERRY"], 22, 10, 3)}
        if _p8_ovr:
            for crop, nt in _p8_ovr.items():
                if crop in seed_plan:
                    ot = seed_plan[crop]
                    seed_plan[crop] = (nt, ot[1], ot[2], ot[3])
        for crop, (target, last_day, cap, start_day) in seed_plan.items():'''
    code = code.replace(old_seed, new_seed)

    with open(econ_path, "w", encoding="utf-8") as f:
        f.write(code)

    if "_p8_ovr" in code:
        print("  Patch OK")
    else:
        print("  ERROR: Patch failed!")
        return

    # ── Step 3: Run modified ──
    print("\n=== Step 3: P8 Adaptive ===")
    on_mean, on_rows = run_arm(mod_dir, "P8_ADAPTIVE",
                                toggle_env="KAGG_P8_CROP_ADAPT=1")

    # Cleanup
    shutil.rmtree(mod_dir, ignore_errors=True)

    # ── Step 4: Analysis ──
    print(f"\n{'='*50}")
    deltas = {}
    for br in base_rows:
        seed = br["seed"]
        b = br["score"]
        o = next((r["score"] for r in on_rows if r["seed"] == seed), 0)
        d = o - b
        deltas[seed] = d
        tag = "+" if d > 500 else ("-" if d < -500 else "~")
        print(f"  seed {seed}: OFF={b:>8,}  ON={o:>8,}  d={d:>+8,} {tag}")

    md = sum(deltas.values()) / len(deltas) if deltas else 0
    imp = sum(1 for d in deltas.values() if d > 500)
    print(f"\nMean delta: {md:+,.0f}")
    print(f"Improved (>+500): {imp}/{len(base_rows)}")
    green = md >= 0 and imp >= 3
    print(f"Verdict: {'GREEN' if green else 'RED'}")


if __name__ == "__main__":
    main()
