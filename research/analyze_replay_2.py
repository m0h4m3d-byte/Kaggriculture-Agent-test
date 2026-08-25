"""Analyze the LATEST Kaggle replay (M0h4m3d-Byte.json) to find why we lost."""
import json, os, sys
from collections import defaultdict

REPLAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "replays", "OUR DATA", "M0h4m3d-Byte.json")

with open(REPLAY, encoding="utf-8") as f:
    replay = json.load(f)

steps = replay.get("steps", [])
print(f"Total steps: {len(steps)}")

# Find final rewards
if steps:
    for i, st in enumerate(steps[-1]):
        r = st.get("reward", 0)
        s = st.get("status", "?")
        print(f"Player {i}: ${r:,} status={s}")

# Determine which player is our agent by checking rewards
# Our agent should have the characteristic MarketEngine action pattern
p0_first_action = steps[0][0].get("action", {})
p1_first_action = steps[1][0].get("action", {})

print(f"\nPlayer 0 first action: {json.dumps(p0_first_action, default=str)[:200]}")
print(f"Player 1 first action: {json.dumps(p1_first_action, default=str)[:200]}")

# Track both players
daily_money = {0: {}, 1: {}}
daily_actions = {0: defaultdict(lambda: defaultdict(int)), 1: defaultdict(lambda: defaultdict(int))}
field_snapshots = {0: {}, 1: {}}
sell_by_day = {0: defaultdict(int), 1: defaultdict(int)}
buy_seed_by_day = {0: defaultdict(int), 1: defaultdict(int)}

for step_idx, step in enumerate(steps):
    for player in [0, 1]:
        obs = step[player].get("observation", {})
        if isinstance(obs, str):
            try:
                obs = json.loads(obs)
            except:
                continue

        day = obs.get("day", step_idx // 24)
        hour = step_idx % 24

        farms = obs.get("farms", [])
        if not farms or len(farms) <= player:
            continue
        me = farms[player]
        money = me.get("money", 0)

        # Record money at hour 0
        if hour == 0 and day not in daily_money[player]:
            daily_money[player][day] = round(money)

            # Record field state at h0 every 5 days
            if day % 5 == 0:
                tiles = me.get("tiles", [])
                counts = {"strawberry": 0, "wheat": 0, "melon": 0, "empty": 0, "weeds": 0, "animals": 0}
                shed_items = {}
                private = obs.get("private", {})
                if isinstance(private, dict):
                    shed_items = private.get("shed", {})
                elif hasattr(obs, "private"):
                    priv_attr = getattr(obs, "private", {})
                    if isinstance(priv_attr, dict):
                        shed_items = priv_attr.get("shed", {})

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
                                elif crop in ("STRAWBERRY", "WHEAT", "MELON"):
                                    counts[crop.lower()] += 1
                                elif "animal" in t:
                                    counts["animals"] += 1
                shed_sellable = sum(v for k, v in shed_items.items()
                                    if k not in ("COW", "SHEEP", "GOOSE"))
                field_snapshots[player][f"d{day}"] = {
                    **counts,
                    "money": round(money),
                    "shed_total": sum(shed_items.values()),
                    "shed_straw": shed_items.get("STRAWBERRY", 0),
                    "shed_wheat": shed_items.get("WHEAT", 0),
                    "shed_milk": shed_items.get("MILK", 0),
                    "shed_wool": shed_items.get("WOOL", 0),
                    "shed_fert": shed_items.get("FERTILIZER", 0),
                }

        # Record actions
        action = step[player].get("action")
        if not action:
            continue
        if isinstance(action, dict):
            farmer_ops = action.get("farmer", [])
            if isinstance(farmer_ops, list) and farmer_ops:
                op = farmer_ops[0] if isinstance(farmer_ops[0], str) else str(farmer_ops[0])
                daily_actions[player][day][op] += 1
            for h in action.get("hands", []):
                if isinstance(h, list) and h:
                    op = h[0]
                    daily_actions[player][day][op] += 1
            market_orders = action.get("market", [])
            for o in market_orders:
                if isinstance(o, list) and len(o) >= 2:
                    op = o[0]
                    item = o[1] if len(o) > 1 else ""
                    key = f"{op}_{item}" if op in ("SELL", "BUY_SEED", "BUY_PRODUCT") else op
                    daily_actions[player][day][key] += 1
                    if op == "SELL":
                        sell_by_day[player][(day, item)] += int(o[2]) if len(o) > 2 else 0
                    if op == "BUY_SEED":
                        buy_seed_by_day[player][(day, item)] += int(o[2]) if len(o) > 2 else 0

# Determine who is us based on reward
final_rewards = {}
for i, st in enumerate(steps[-1]):
    final_rewards[i] = st.get("reward", 0)

# Our agent typically scores higher vs starter but might lose vs real opponents
# Check which player has more actions that match MarketEngine patterns (HIRE frequency)
hire_p0 = sum(daily_actions[0].get(d, {}).get("HIRE", 0) for d in daily_actions[0])
hire_p1 = sum(daily_actions[1].get(d, {}).get("HIRE", 0) for d in daily_actions[1])
our_player = 0 if hire_p0 >= hire_p1 else 1
opp_player = 1 - our_player

print(f"\n=== IDENTIFICATION ===")
print(f"P0 HIRE total: {hire_p0}, P1 HIRE total: {hire_p1}")
print(f"Our agent = Player {our_player} | Opponent = Player {opp_player}")
print(f"Our reward: ${final_rewards[our_player]:,.0f}")
print(f"Opponent reward: ${final_rewards[opp_player]:,.0f}")
gap = final_rewards[our_player] - final_rewards[opp_player]
print(f"Gap: {gap:+,.0f} {'WIN' if gap > 0 else 'LOSS'}")

# Money trajectory comparison
print(f"\n{'='*80}")
print(f"MONEY TRAJECTORY")
print(f"{'='*80}")
all_days = sorted(set(list(daily_money[our_player].keys()) + list(daily_money[opp_player].keys())))
for d in all_days:
    ours = daily_money[our_player].get(d, "?")
    theirs = daily_money[opp_player].get(d, "?")
    gap_str = ""
    if isinstance(ours, (int, float)) and isinstance(theirs, (int, float)):
        g = ours - theirs
        gap_str = f"{g:+,.0f}"
    print(f"  d{d:>2}: Ours=${ours:>10,}  Opp=${theirs:>10,}  Gap={gap_str}")

# Field evolution
print(f"\n{'='*80}")
print(f"FIELD EVOLUTION (Ours vs Opponent)")
print(f"{'='*80}")
key_days = ["d5", "d10", "d15", "d20", "d25"]
for kd in key_days:
    ours_f = field_snapshots[our_player].get(kd, {})
    opp_f = field_snapshots[opp_player].get(kd, {})
    print(f"\n  {kd}:")
    print(f"    OURS: straw={ours_f.get('strawberry',0):>3d} wheat={ours_f.get('wheat',0):>3d} "
          f"melon={ours_f.get('melon',0):>3d} empty={ours_f.get('empty',0):>3d} "
          f"weeds={ours_f.get('weeds',0):>3d} shed={ours_f.get('shed_total',0):>3d}/100 "
          f"${ours_f.get('money',0):>8,.0f}")
    print(f"         shed: straw={ours_f.get('shed_straw',0)} wheat={ours_f.get('shed_wheat',0)} "
          f"milk={ours_f.get('shed_milk',0)} wool={ours_f.get('shed_wool',0)} fert={ours_f.get('shed_fert',0)}")
    print(f"    OPP:  straw={opp_f.get('strawberry',0):>3d} wheat={opp_f.get('wheat',0):>3d} "
          f"melon={opp_f.get('melon',0):>3d} empty={opp_f.get('empty',0):>3d} "
          f"weeds={opp_f.get('weeds',0):>3d} shed={opp_f.get('shed_total',0):>3d}/100 "
          f"${opp_f.get('money',0):>8,.0f}")

# Sell analysis
print(f"\n{'='*80}")
print(f"SELL ANALYSIS (Our Agent)")
print(f"{'='*80}")
our_sells = sell_by_day[our_player]
by_item = defaultdict(lambda: {"qty": 0, "days": set()})
for (day, item), qty in our_sells.items():
    by_item[item]["qty"] += qty
    by_item[item]["days"].add(day)
for item, data in sorted(by_item.items(), key=lambda x: x[1]["qty"], reverse=True):
    print(f"  {item:<15s} qty={data['qty']:>4d} across {len(data['days'])} days")

# Seed purchase analysis  
print(f"\n{'='*80}")
print(f"SEED PURCHASES (Our Agent)")
print(f"{'='*80}")
our_seeds = buy_seed_by_day[our_player]
seed_totals = defaultdict(int)
for (day, crop), qty in our_seeds.items():
    seed_totals[crop] += qty
for crop, qty in sorted(seed_totals.items(), key=lambda x: x[1], reverse=True):
    print(f"  {crop:<15s} total seeds bought: {qty}")

# Key divergence analysis
print(f"\n{'='*80}")
print(f"KEY FINDINGS")
print(f"{'='*80}")

# Compare money at critical points
for d in [12, 15, 18, 20, 22]:
    ours = daily_money[our_player].get(d)
    theirs = daily_money[opp_player].get(d)
    if ours is not None and theirs is not None:
        ahead = "WE ARE AHEAD" if ours > theirs else "OPPONENT AHEAD"
        print(f"  d{d:>2}: ours=${ours:>10,} opp=${theirs:>10,} → {ahead}")

print(f"\nGap at end: {gap:+,.0f}")
