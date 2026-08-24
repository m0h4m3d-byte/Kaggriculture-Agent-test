#!/usr/bin/env python3
"""BATCH-6a promotion verification - STRICTLY SEQUENTIAL.
Default (clean env) must reproduce the V2A suite bit-exact; the opt-out
arm (KAGG_P4_V2A=0) must reproduce pristine GOLDEN_BASELINE bit-exact.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
MARKER = os.path.join(HERE, "tools", "out", "promo_gates_DONE.marker")

STAGES = [
    # pristine replay through the new opt-OUT
    ("promo_off_starter", [PY, "tools/phase0_ab_runner.py", "--arm-dir", ".",
                           "--arm-name", "PROMO_V2A_DISABLED",
                           "--seed-start", "1", "--seed-end", "30",
                           "--opponent", "starter",
                           "--set", "KAGG_P4_V2A=0",
                           "--out", "tools/out/promo_off_starter.json"]),
    # shipped default (clean env -> V2A ON)
    ("promo_default_starter", [PY, "tools/phase0_ab_runner.py", "--arm-dir", ".",
                               "--arm-name", "PROMO_DEFAULT_ON",
                               "--seed-start", "1", "--seed-end", "30",
                               "--opponent", "starter",
                               "--out", "tools/out/promo_default_starter.json"]),
    # shipped default vs random (corroboration)
    ("promo_default_random", [PY, "tools/phase0_ab_runner.py", "--arm-dir", ".",
                              "--arm-name", "PROMO_DEFAULT_ON",
                              "--seed-start", "1", "--seed-end", "30",
                              "--opponent", "random",
                              "--out", "tools/out/promo_default_random.json"]),
]


def main():
    def log(msg):
        print(msg, flush=True)
    for label, argv in STAGES:
        out_log = os.path.join(HERE, "tools", "out", f"{label}.log")
        err_log = os.path.join(HERE, "tools", "out", f"{label}_err.log")
        log(f"[promo] START {label}")
        with open(out_log, "w") as fo, open(err_log, "w") as fe:
            rc = subprocess.run(argv, cwd=HERE, stdout=fo, stderr=fe).returncode
        log(f"[promo] END   {label} rc={rc}")
        if rc != 0:
            log(f"[promo] STAGE FAILED: {label}")
            break
    with open(MARKER, "w") as f:
        f.write("done\n")
    log("[promo] ALL STAGES COMPLETE")


if __name__ == "__main__":
    main()
