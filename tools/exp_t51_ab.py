"""T5/T1 PAIRED A/B orchestrator: runs two arms in separate processes
(flags are import-time env reads -> one process per arm), then pairs
per-seed rewards and dead-seed capital.

Usage:  python tools/exp_t51_ab.py [armA] [armB] [n_seeds]
        defaults: baseline vs treatment (full T5+T1); also supports 'lite'.
Baseline reference (p12 rerun 2026-08-25): mean $86,355, min $60,011, 30/30 W.
Promotion bar (house rule): paired mean delta >= +$500 AND no tail collapse.
"""
import json
import statistics
import subprocess
import sys

ARM_A = sys.argv[1] if len(sys.argv) > 1 else "baseline"
ARM_B = sys.argv[2] if len(sys.argv) > 2 else "treatment"
N = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3].isdigit() else "30"

for arm in (ARM_A, ARM_B):
    print(f"=== running arm: {arm} ===", flush=True)
    subprocess.run([sys.executable, "tools/exp_t51_gate.py", arm, N], check=True)

base = json.load(open(f"tools/out/_t51_{ARM_A}.json", encoding="utf-8"))
treat = json.load(open(f"tools/out/_t51_{ARM_B}.json", encoding="utf-8"))

pairs = [(treat["results"][str(s)] - base["results"][str(s)]) for s in base["results"]]
dpair_dead = [(base["dead_capital"][str(s)] - treat["dead_capital"][str(s)])
              for s in base["results"]]
wins = sum(1 for d in pairs if d > 0)
losses = sum(1 for d in pairs if d < 0)
ties = len(pairs) - wins - losses

print("\n================ PAIRED VERDICT ================")
print(f"reward   : treatment-baseline mean {statistics.mean(pairs):+,.0f} "
      f"(median {statistics.median(pairs):+,.0f})  W/L/T {wins}/{losses}/{ties}")
print(f"dead $   : rescued mean {statistics.mean(dpair_dead):+,.0f} per game")
print(f"means    : base ${base['mean']:,.0f} -> treat ${treat['mean']:,.0f}")
print(f"floors   : base ${base['min']:,} -> treat ${treat['min']:,}")
verdict = ("PROMOTE CANDIDATE"
           if statistics.mean(pairs) >= 500 and treat["min"] >= base["min"] - 8000
           else "NO PROMOTION")
print(f"--> {verdict}")
with open("tools/out/_t51_verdict.json", "w", encoding="utf-8") as fh:
    json.dump({"paired_delta": statistics.mean(pairs), "median_delta": statistics.median(pairs),
               "wlt": [wins, losses, ties], "dead_rescued_mean": statistics.mean(dpair_dead),
               "base_mean": base["mean"], "treat_mean": treat["mean"],
               "base_min": base["min"], "treat_min": treat["min"], "verdict": verdict}, fh, indent=1)
