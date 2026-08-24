#!/usr/bin/env python3
"""BATCH-2 (P1) gate runner - STRICTLY SEQUENTIAL (Batch-1 lesson).

Chain: G0 toggle-off parity -> A/B starter (ON) -> A/B random (ON).
Each stage runs in its own subprocess, one after another.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
MARKER = os.path.join(HERE, "tools", "out", "p1_gates_DONE.marker")

STAGES = [
    # (label, argv)
    ("g0_parity_off", [PY, "tools/g0_parity.py", "--arm-dir", ".",
                       "--arm-name", "P1_TOGGLE_OFF",
                       "--seed-start", "1", "--seed-end", "10",
                       "--out", "tools/out/p1_parity.json"]),
    ("ab_starter_on", [PY, "tools/phase0_ab_runner.py", "--arm-dir", ".",
                       "--arm-name", "P1_ENGINE2_ON",
                       "--seed-start", "1", "--seed-end", "30",
                       "--opponent", "starter",
                       "--set", "KAGG_FERT_BUY_V1=1",
                       "--out", "tools/out/p1_ab_starter.json"]),
    ("ab_random_on", [PY, "tools/phase0_ab_runner.py", "--arm-dir", ".",
                      "--arm-name", "P1_ENGINE2_ON",
                      "--seed-start", "1", "--seed-end", "30",
                      "--opponent", "random",
                      "--set", "KAGG_FERT_BUY_V1=1",
                      "--out", "tools/out/p1_ab_random.json"]),
]


def main():
    def log(msg):
        print(msg, flush=True)
    for label, argv in STAGES:
        out_log = os.path.join(HERE, "tools", "out", f"p1_{label}.log")
        err_log = os.path.join(HERE, "tools", "out", f"p1_{label}_err.log")
        log(f"[p1-gates] START {label}")
        with open(out_log, "w") as fo, open(err_log, "w") as fe:
            rc = subprocess.run(argv, cwd=HERE, stdout=fo, stderr=fe).returncode
        log(f"[p1-gates] END   {label} rc={rc}")
        if rc != 0:
            log(f"[p1-gates] STAGE FAILED: {label} - stopping chain")
            break
    with open(MARKER, "w") as f:
        f.write("done\n")
    log("[p1-gates] ALL STAGES COMPLETE")


if __name__ == "__main__":
    main()
