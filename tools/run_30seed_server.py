"""Re-baseline the canonical 30-seed gate on SERVER price curves (step-0).

Wraps tools/p12_full_30seed.py but activates the engine server patch first, so
every `make()` in the gate builds worlds priced with the server hinge curves
(CARROT/TOMATO/EGG) instead of the old installed linear/log curves.

This is a MEASUREMENT-SPACE change: the numbers produced here are NOT directly
comparable to the historic 30-seed baselines (which ran on the old curves).
Use this to learn how much the historical mean shifts under server pricing.

Run:  python tools/run_30seed_server.py
"""
import os
import sys

sys.path.insert(0, ".")

# activate before ANY make() — must precede importing the gate body
import engine_server_patch as esp  # noqa: E402
esp.activate()
print("ENGINE=server-curves (hinge CARROT/TOMATO/EGG) activated", flush=True)

# tokkan: run the canonical gate body in this process
_code = open(os.path.join("tools", "p12_full_30seed.py"), encoding="utf-8").read()
exec(compile(_code, "tools/p12_full_30seed.py", "exec"))