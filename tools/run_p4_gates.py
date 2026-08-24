#!/usr/bin/env python3
"""BATCH-4 (P4) gate runner - STRICTLY SEQUENTIAL.
Chain: G0 toggle-off parity -> A/B starter (ON) -> A/B random (ON).
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
MARKER = os.path.join(HERE, "tools", "out", "p4_gates_DONE.marker")

STAGES = [
    ("p4_parity_off", [PY, "tools/g0_parity.py", "--arm-dir", ".",
                       "--arm-name", "P4_TOGGLE_OFF",
                       "--seed-start", "1", "--seed-end", "10",
                       "--out", "tools/out/p4_parity.json"]),
    ("p4_ab_starter_on", [PY, "tools/phase0_ab_runner.py", "--arm-dir", ".",
                          "--arm-name", "P4_SHEEP_CAP_ON",
                          "--seed-start", "1", "--seed-end", "30",
                          "--opponent", "starter",
                          "--set", "KAGG_P4_SHEEP_CAP_V1=1",
                          "--out", "tools/out/p4_ab_starter.json"]),
    ("p4_ab_random_on", [PY, "tools/phase0_ab_runner.py", "--arm-dir", ".",
                         "--arm-name", "P4_SHEEP_CAP_ON",
                         "--seed-start", "1", "--seed-end", "30",
                         "--opponent", "random",
                         "--set", "KAGG_P4_SHEEP_CAP_V1=1",
                         "--out", "tools/out/p4_ab_random.json"]),
]


def main():
    def log(msg):
        print(msg, flush=True)
    for label, argv in STAGES:
        out_log = os.path.join(HERE, "tools", "out", f"{label}.log")
        err_log = os.path.join(HERE, "tools", "out", f"{label}_err.log")
        log(f"[p4-gates] START {label}")
        with open(out_log, "w") as fo, open(err_log, "w") as fe:
            rc = subprocess.run(argv, cwd=HERE, stdout=fo, stderr=fe).returncode
        log(f"[p4-gates] END   {label} rc={rc}")
        if rc != 0:
            log(f"[p4-gates] STAGE FAILED: {label} - stopping chain")
            break
    with open(MARKER, "w") as f:
        f.write("done\n")
    log("[p4-gates] ALL STAGES COMPLETE")


if __name__ == "__main__":
    main()
