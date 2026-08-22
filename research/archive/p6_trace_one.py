"""Traceback driver: analyze + digest one replay file."""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from analyze_leader_replays import analyze_file, digest_file  # noqa: E402

try:
    res = analyze_file("KAWA#0", "replays/LEADER DATA/0KAWASHIGI.json", 0)
    print("analyze OK days:", len(res["days"]))
    lines = []
    digest_file(res, lines)
    print("digest OK lines:", len(lines))
except Exception:
    tb = traceback.format_exc()
    with open("research/output/p6_tb.log", "w", encoding="utf-8") as f:
        f.write(tb)
    print(tb[-1500:])
