import json

with open("research/output/p12_best_vs_worst.json", encoding="utf-8") as f:
    data = json.load(f)

best = data["best_seed_6"]
worst = data["worst_seed_13"]

print("=== FIELD EVOLUTION ===")
hdr = "Day | BEST s6 ($108k)                        | WORST s13 ($60k)"
print(f"{'Day':>4} | {'Straw':>5} {'Wheat':>5} {'Melon':>5} {'Empty':>5} {'Weeds':>5} {'Money':>8} | {'Straw':>5} {'Wheat':>5} {'Melon':>5} {'Empty':>5} {'Weeds':>5} {'Money':>8}")
print("-" * 100)

for d in range(0, 30, 2):
    dk = str(d)
    b = best["daily_field"].get(dk, {})
    w = worst["daily_field"].get(dk, {})

    def fmt(field):
        if not field:
            return "    -     -     -     -     -        -"
        return (f"{field.get('strawberry',0):>5} {field.get('wheat',0):>5} "
                f"{field.get('melon',0):>5} {field.get('empty',0):>5} "
                f"{field.get('weeds',0):>5} {field.get('money',0):>8,.0f}")

    bf = fmt(b)
    wf = fmt(w)
    print(f"{d:>4} | {bf} | {wf}")

print("\n=== ACTION COUNTS (key days) ===")
for d in [5, 10, 13, 15, 20]:
    dk = str(d)
    ba = best["daily_actions"].get(dk, {})
    wa = worst["daily_actions"].get(dk, {})
    all_ops = sorted(set(list(ba.keys()) + list(wa.keys())))
    print(f"\nDay {d}:")
    for op in all_ops:
        bv = ba.get(op, 0)
        wv = wa.get(op, 0)
        diff_marker = " <<< DIFF" if abs(bv - wv) > 3 else ""
        print(f"  {op:<20s} best={bv:>3d}  worst={wv:>3d}{diff_marker}")
