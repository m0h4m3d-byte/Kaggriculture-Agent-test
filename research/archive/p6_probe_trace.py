"""Probe baseline trace JSON structure."""
import json

for name in ("wh_seed6_trace_traces.json", "wh_seed6_trace.json"):
    p = f"research/output/{name}"
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception as e:
        print(name, "ERR", e)
        continue
    if isinstance(d, dict):
        print(name, "dict keys:", sorted(d.keys())[:20])
        for k, v in list(d.items())[:3]:
            print(" ", k, "->", type(v).__name__,
                  (len(v) if hasattr(v, "__len__") else v))
    elif isinstance(d, list):
        print(name, "list len:", len(d))
        s = d[10] if len(d) > 10 else d[0]
        print("  step keys:", sorted(s.keys()))
        print("  hands:", len(s.get("pos", {}).get("hands", [])),
              "plants:", len(s.get("plants", [])),
              "animals:", len(s.get("animals", [])))
