"""Analyze V15 Fixed Kaggle loss vs ArmanVardanyan07."""
import json, os, sys
from collections import defaultdict

REPLAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "replays", "OUR DATA", "v15_fixed.json")

with open(REPLAY, encoding="utf-8") as f:
    replay = json.load(f)

steps = replay.get("steps", [])
print(f"Total steps: {len(steps)}")

# Find our player by checking first action pattern (our agent hires + buys immediately)
p0_first = steps[0][0].get("action", {})
p1_first = steps[1][0].get("action", {})

def has_hire(action):
    if not isinstance(action, dict):
        return False
    for o in action.get("market", []):
        if isinstance(o, list) and o and o[0] == "HIRE":
            return True
    return False

if has_hire(p0_first):
    OUR, OPP = 0, 1
elif has_hire(p1_first):
    OUR, OPP = 1, 0
else:
    OUR, OPP = 0, 1

print(f"Our agent = Player {OUR} | Opponent = Player {OPP}")

# Final rewards
for i in [OUR, OPP]:
    r = steps[-1][i].get("reward", 0)
    print(f"Player {i}: ${r:,}")

our_r = steps[-1][OUR].get("reward", 0)
opp_r = steps[-1][OPP].get("reward", 0)
gap = our_r - opp_r
print(f"Gap: {gap:+,.0f} {'WIN' if gap > 0 else 'LOSS'}")

# Track everything per day
daily_money = {OUR: {}, OPP: {}}
daily_actions = {OUR: defaultdict(lambda: defaultdict(int)), OPP: defaultdict(lambda: defaultdict(int))}
field_snapshots = {OUR: {}, OPP: {}}
sell_by_item = {OUR: defaultdict(int), OPP: defaultdict(int)}

for step_idx, step in enumerate(steps):
    day = step_idx // 24
    hour = step_idx % 24

    for player in [OUR, OPP]:
        st = step[player]
        obs = st.get("observation", {})
        if isinstance(obs, str):
            try:
                obs = json.loads(obs)
            except:
                continue

        farms = obs.get("farms", [])
        if not farms or len(farms) <= player:
            continue
        me = farms[player]
        money = me.get("money", 0)
        tiles = me.get("tiles", [])

        # Money at h0
        if hour == 0:
            daily_money[player][day] = round(money)

            if day % 3 == 0:  # every 3 days snapshot field
                counts = {"straw": 0, "wheat": 0, "melon": 0, "empty": 0, "weeds": 0, "animals": 0}
                shed_items = {}
                private = obs.get("private", {})
                if isinstance(private, dict):
                    shed_items = private.get("shed", {})
                for row in tiles:
                    if isinstance(row, list):
                        for t in row:
                            if t is None:
                                counts["empty"] += 1
                            elif isinstance(t, dict):
                                kind = t.get("kind", "")
                                crop = t.get("crop", "")
                                if kind == "WEED":
                                    counts["weeds"] += 1
                                elif crop == "STRAWBERRY":
                                    counts["straw"] += 1
                                elif crop == "WHEAT":
                                    counts["wheat"] += 1
                                elif crop == "MELON":
                                    counts["melon"] += 1
                                elif "animal" in t:
                                    counts["animals"] += 1
                shed_sellable = sum(v for k, v in shed_items.items() if k not in ("COW","SHEEP","GOOSE"))
                field_snapshots[player][day] = {
                    **counts, "money": round(money),
                    "shed_total": sum(shed_items.values()),
                    "shed_straw": shed_items.get("STRAWBERRY", 0),
                    "shed_wheat": shed_items.get("WHEAT", 0),
                    "shed_milk": shed_items.get("MILK", 0),
                    "shed_wool": shed_items.get("WOOL", 0),
                    "shed_fert": shed_items.get("FERTILIZER", 0),
                    "shed_melon": shed_items.get("MELON", 0),
                }

        # Record actions
        action = st.get("action")
        if isinstance(action, dict):
            farmer_ops = action.get("farmer", [])
            if isinstance(farmer_ops, list) and farmer_ops:
                op = farmer_ops[0] if isinstance(farmer_ops[0], str) else str(farmer_ops[0])
                daily_actions[player][day][op] += 1
            for h in action.get("hands", []):
                if isinstance(h, list) and h:
                    daily_actions[player][day][h[0]] += 1
            for o in action.get("market", []):
                if isinstance(o, list) and len(o) >= 2:
                    key = f"{o[0]}_{o[1]}" if o[0] in ("SELL", "BUY_SEED") else o[0]
                    daily_actions[player][day][key] += 1
                    if o[0] == "SELL" and len(o) > 2:
                        sell_by_item[player][o[1]] += int(o[2])

# Print money trajectory
print(f"\n{'='*80}")
print(f"MONEY TRAJECTORY")
print(f"{'='*80}")
all_days = sorted(set(list(daily_money[OUR].keys()) + list(daily_money[OPP].keys())))
for d in all_days:
    ours = daily_money[OUR].get(d, "?")
    theirs = daily_money[OPP].get(d, "?")
    gap_s = ""
    if isinstance(ours, (int, float)) and isinstance(theirs, (int, float)):
        g = ours - theirs
        gap_s = f"{g:+,.0f}"
    print(f"  d{d:>2}: ours=${ours:>10,} opp=${theirs:>10,} gap={gap_s:>10}")

# Field evolution comparison
print(f"\n{'='*80}")
print(f"FIELD EVOLUTION")
print(f"{'='*80}")
for kd in sorted(set(list(field_snapshots[OUR].keys()) + list(field_snapshots[OPP].keys()))):
    of = field_snapshots[OUR].get(kd, {})
    pf = field_snapshots[OPP].get(kd, {})
    print(f"\n  {kd}:")
    print(f"    OURS: straw={of.get('straw',0):>3d} wheat={of.get('wheat',0):>3d} melon={of.get('melon',0):>3d} "
          f"empty={of.get('empty',0):>3d} weeds={of.get('weeds',0):>3d} animals={of.get('animals',0):>3d} "
          f"shed={of.get('shed_total',0):>3d}/100 ${of.get('money',0):>8,.0f}")
    print(f"          shed: straw={of.get('shed_straw',0):>2d} wheat={of.get('shed_wheat',0):>2d} "
          f"milk={of.get('shed_milk',0):>2d} wool={of.get('shed_wool',0):>2d} fert={of.get('shed_fert',0):>2d} melon={of.get('shed_melon',0):>2d}")
    print(f"    OPP:  straw={pf.get('straw',0):>3d} wheat={pf.get('wheat',0):>3d} melon={pf.get('melon',0):>3d} "
          f"empty={pf.get('empty',0):>3d} weeds={pf.get('weeds',0):>3d} animals={pf.get('animals',0):>3d} "
          f"shed={pf.get('shed_total',0):>3d}/100 ${pf.get('money',0):>8,.0f}")

# SELL analysis
print(f"\n{'='*80}")
print(f"SELL QUANTITY BY ITEM")
print(f"{'='*80}")
all_items = set(list(sell_by_item[OUR].keys()) + list(sell_by_item[OPP].keys()))
for item in sorted(all_items):
    ours_q = sell_by_item[OUR].get(item, 0)
    opp_q = sell_by_item[OPP].get(item, 0)
    print(f"  {item:<15s} ours={ours_q:>5d}  opp={opp_q:>5d}  diff={ours_q - opp_q:>+5d}")

# Action comparison at critical days
print(f"\n{'='*80}")
print(f"ACTION COMPARISON AT CRITICAL DAYS")
print(f"{'='*80}")
for d in [12, 14, 16, 18, 20]:
    oa = dict(daily_actions[OUR].get(d, {}))
    pa = dict(daily_actions[OPP].get(d, {}))
    all_ops = sorted(set(list(oa.keys()) + list(pa.keys())))
    print(f"\n  Day {d}:")
    for op in all_ops:
        ov = oa.get(op, 0)
        pv = pa.get(op, 0)
        marker = " <<<" if abs(ov - pv) > 3 else ""
        print(f"    {op:<25s} ours={ov:>3d}  opp={pv:>3d}{marker}")
