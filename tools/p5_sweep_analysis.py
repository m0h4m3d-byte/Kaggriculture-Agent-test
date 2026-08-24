#!/usr/bin/env python3
"""P5 sweep analysis: correlate shop composition with animal-product regimes."""
import json

data = json.load(open("tools/out/p5_obs_sweep.json"))


def day_rec(payload, day):
    days = payload["days"]
    return next((d for d in days if d["day"] == day), None)


def wool_path_stats(payload):
    wools = [(d["day"], d["WOOL"]) for d in payload["days"]
             if d.get("WOOL") is not None]
    if not wools:
        return None, None
    late = [w for d, w in wools if d >= 20]
    return wools[-1][1], (min(late) if late else None)


rows = []
for seed_str, payload in data.items():
    seed = int(seed_str)
    if "error" in payload:
        continue
    rec = {"seed": seed, "score": payload["score"]}
    d9, d13, d20 = day_rec(payload, 9), day_rec(payload, 13), day_rec(payload, 20)
    last = payload["days"][-1]
    rec["shops_d9"] = len(d9["shops"]) if d9 else -1
    rec["milkshops_d9"] = d9["milkshops"] if d9 else -1
    rec["yarn_ever"] = max(d["yarn"] for d in payload["days"])
    rec["yarn_d13"] = d13["yarn"] if d13 else -1
    rec["wool_end"], rec["wool_min_late"] = wool_path_stats(payload)
    rec["milk_end"] = last["MILK"]
    rows.append(rec)

print(f"{'seed':>4} {'score':>7} {'shp@9':>5} {'mlk@9':>5} {'yarn':>4} "
      f"{'woolEnd':>7} {'woolMin20+':>10} {'milkEnd':>7}")
for r in sorted(rows, key=lambda r: r["score"]):
    print(f"{r['seed']:>4} {r['score']:>7,} {r['shops_d9']:>5} "
          f"{r['milkshops_d9']:>5} {r['yarn_ever']:>4} "
          f"{str(r['wool_end']):>7} {str(r['wool_min_late']):>10} "
          f"{str(r['milk_end']):>7}")

# Group comparison: zero-YARN worlds vs some-YARN
z = [r for r in rows if r["yarn_ever"] == 0]
s = [r for r in rows if r["yarn_ever"] > 0]
def m(rs, k):
    vals = [r[k] for r in rs if isinstance(r.get(k), (int, float))]
    return sum(vals) / len(vals) if vals else float("nan")
print("\n--- YARN=0 worlds ---")
if z:
    print(f"n={len(z)} | score avg {m(z,'score'):,.0f} | "
          f"woolEnd avg {m(z,'wool_end'):.0f} | milkEnd avg {m(z,'milk_end'):.0f}")
print("--- YARN>=1 worlds ---")
if s:
    print(f"n={len(s)} | score avg {m(s,'score'):,.0f} | "
          f"woolEnd avg {m(s,'wool_end'):.0f} | milkEnd avg {m(s,'milk_end'):.0f}")
