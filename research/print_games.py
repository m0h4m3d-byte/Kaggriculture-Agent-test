import json

games = [
    {"file": "0M0h4m3d", "our": 46464, "opp": 37358},
    {"file": "1M0h4m3d", "our": 51053, "opp": 53612},
    {"file": "2M0h4m3d", "our": 30235, "opp": 30094},
    {"file": "3M0h4m3d", "our": 46464, "opp": 37358},
    {"file": "4M0h4m3d", "our": 70396, "opp": 50948},
]

print("=== ALL 5 KAGGLE GAMES ===")
wins = 0
total_ours = 0
total_opp = 0
for g in games:
    gap = g["our"] - g["opp"]
    result = "WIN" if gap > 0 else "LOSS"
    if gap > 0:
        wins += 1
    total_ours += g["our"]
    total_opp += g["opp"]
    print(f"  {g['file']}: us=${g['our']:,} opp=${g['opp']:,} gap={gap:+,} [{result}]")

mean_ours = total_ours / len(games)
mean_opp = total_opp / len(games)

print(f"\nWins: {wins}/5 | Losses: {len(games)-wins}/5")
print(f"Our mean: ${mean_ours:,.0f}")
print(f"Opp mean: ${mean_opp:,.0f}")
print(f"Average advantage: +${(total_ours-total_opp)/len(games):,.0f}")

# Identify patterns
print("\n=== KEY OBSERVATIONS ===")
best_game = max(games, key=lambda g: g["our"])
worst_game = min(games, key=lambda g: g["our"])
closest_game = min(games, key=lambda g: abs(g["our"] - g["opp"]))
print(f"Best game: {best_game['file']} (${best_game['our']:,})")
print(f"Worst game: {worst_game['file']} (${worst_game['our']:,})")
print(f"Closest game: {closest_game['file']} (gap={closest_game['our']-closest_game['opp']:+,})")
