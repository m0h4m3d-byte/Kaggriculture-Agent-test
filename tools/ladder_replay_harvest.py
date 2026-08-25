"""Harvest ladder replays for a submission: download -> extract facts -> delete JSON.

Usage: python tools/ladder_replay_harvest.py <episode_id> [<episode_id> ...]
Appends one row per episode to tools/out/replays_v16/harvest.csv (idempotent).
"""
import csv
import glob
import json
import os
import subprocess
import sys

TEAM = "M0h4m3d-Byte"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "tools", "out", "replays_v16")
CSV_PATH = os.path.join(OUT_DIR, "harvest.csv")

FIELDS = [
    "episode_id",
    "opponent",
    "our_money",
    "opp_money",
    "margin",
    "win",
    "steps",
    "our_moves",
    "our_care",
    "our_farm_acts",
    "our_market_orders",
    "opp_moves",
    "opp_market_orders",
]

MOVES = {"NORTH", "SOUTH", "EAST", "WEST"}


def done_ids():
    if not os.path.exists(CSV_PATH):
        return set()
    with open(CSV_PATH, newline="", encoding="utf-8") as fh:
        return {row["episode_id"] for row in csv.DictReader(fh)}


def append_row(row):
    new_file = not os.path.exists(CSV_PATH)
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        w.writerow(row)


def count_actions(steps, idx):
    moves = care = farm = market = 0
    for s in steps[1:]:
        try:
            act = s[idx].get("action") or {}
        except (IndexError, TypeError):
            continue
        if not isinstance(act, dict):
            continue
        for hand in act.get("hands") or []:
            if isinstance(hand, list) and hand:
                tok = str(hand[0]).upper()
                if tok in MOVES:
                    moves += 1
                elif tok == "CARE":
                    care += 1
                else:
                    farm += 1
        mk = act.get("market")
        if isinstance(mk, list):
            market += len(mk)
    return moves, care, farm, market


def extract(path, eid):
    with open(path, encoding="utf-8") as fh:
        r = json.load(fh)
    teams = r.get("info", {}).get("TeamNames") or []
    rewards = r.get("rewards") or []
    my_idx = next((i for i, t in enumerate(teams) if TEAM in t), None)
    if my_idx is None:
        raise ValueError(f"team {TEAM} not in {teams}")
    opp_idx = 1 - my_idx
    our_money = float(rewards[my_idx] or 0)
    opp_money = float(rewards[opp_idx] or 0)
    om, oc, of_, ok_mkt = count_actions(r["steps"], my_idx)
    pm, _, _, pk_mkt = count_actions(r["steps"], opp_idx)
    return {
        "episode_id": eid,
        "opponent": teams[opp_idx],
        "our_money": our_money,
        "opp_money": opp_money,
        "margin": round(our_money - opp_money, 1),
        "win": int(our_money > opp_money),
        "steps": len(r.get("steps") or []),
        "our_moves": om,
        "our_care": oc,
        "our_farm_acts": of_,
        "our_market_orders": ok_mkt,
        "opp_moves": pm,
        "opp_market_orders": pk_mkt,
    }


def harvest(eid):
    before = set(glob.glob(os.path.join(ROOT, "episode-*-replay.json")))
    res = subprocess.run(
        ["kaggle", "competitions", "replay", str(eid)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=240,
    )
    new = [f for f in glob.glob(os.path.join(ROOT, "episode-*-replay.json")) if f not in before]
    if not new:
        return f"{eid}: DOWNLOAD_FAILED rc={res.returncode}"
    path = new[0]
    try:
        row = extract(path, eid)
        append_row(row)
        return (
            f"{eid}: {'WIN ' if row['win'] else 'LOSS'} vs {row['opponent']} "
            f"{row['our_money']:.0f} vs {row['opp_money']:.0f} "
            f"(mv={row['our_moves']} care={row['our_care']} farm={row['our_farm_acts']} mkt={row['our_market_orders']} "
            f"| opp mv={row['opp_moves']} mkt={row['opp_market_orders']})"
        )
    finally:
        os.remove(path)


def main():
    ids = [a for a in sys.argv[1:] if a.isdigit()]
    already = done_ids()
    todo = [i for i in ids if i not in already]
    print(f"todo={len(todo)} skipped={len(ids) - len(todo)}", flush=True)
    fails = 0
    for eid in todo:
        try:
            print(harvest(eid), flush=True)
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"{eid}: ERROR {exc}", flush=True)
    print(f"DONE fails={fails}", flush=True)


if __name__ == "__main__":
    main()
