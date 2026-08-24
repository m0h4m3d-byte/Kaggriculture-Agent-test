import json

ref = {r["seed"]: r["score"]
       for r in json.load(open("tools/out/ab_golden.json"))["rows"]}
rows = json.load(open("tools/out/p4v2a_ab_starter.json"))["rows"]
deltas = sorted([(r["seed"], r["score"] - ref[r["seed"]]) for r in rows],
                key=lambda t: t[1])
worse = [(s, x) for s, x in deltas if x < 0]
print("all worse seeds:", [(s, f"{x:+,}") for s, x in worse])
print("best three:", [(s, f"{x:+,}") for s, x in deltas[-3:]])
