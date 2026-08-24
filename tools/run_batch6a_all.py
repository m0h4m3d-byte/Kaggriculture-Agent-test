#!/usr/bin/env python3
"""BATCH-6a master: navigation probe FIRST, then promotion gates."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable

STAGES = [
    ("nav_probe", [PY, "tools/nav_probe.py"]),
    ("promo_chain", [PY, "tools/run_promotion_gates.py"]),
]

for label, argv in STAGES:
    print(f"[batch6a] START {label}", flush=True)
    out_log = os.path.join(HERE, "tools", "out", f"{label}_main.log")
    err_log = os.path.join(HERE, "tools", "out", f"{label}_main_err.log")
    with open(out_log, "w") as fo, open(err_log, "w") as fe:
        rc = subprocess.run(argv, cwd=HERE, stdout=fo, stderr=fe).returncode
    print(f"[batch6a] END   {label} rc={rc}", flush=True)
    if rc != 0:
        print(f"[batch6a] STOP on {label}", flush=True)
        break
print("[batch6a] DONE", flush=True)
