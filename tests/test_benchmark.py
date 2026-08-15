"""
test_benchmark.py - Comprehensive benchmark with advanced analysis.
✅ ENHANCED: Added detailed per-game telemetry for better insights.
✅ IMPROVED: Auto-cleanup old benchmark files (keeps last 1 by default)
✅ NEW: Shed usage analysis
✅ NEW: Crop timing analysis (when planted vs when harvested)
✅ NEW: Animal performance tracking
✅ NEW: Multi-stage testing with balanced total turns (~12,000 turns per test)
✅ NEW: Stability tests (33 and 83 games for 30 days)
✅ NEW: Reliability Score
✅ NEW: Market price telemetry (min/max/avg per product vs base price)
✅ NEW: Flip volume analysis (units bought vs sold -> wasteful round-trips)
✅ NEW: Harvest efficiency (harvested/planted per crop)
✅ NEW: Hire economics (hires per day, estimated Fibonacci cost)
✅ NEW: Field utilization (peak concurrent plants/animals, unlocked quadrants)
✅ NEW: Opponent activity summary (their farmer actions, sells, final money)
✅ NEW: Money trajectory (bank at day 0/5/10/15/20/25/29)
✅ NEW: CLI flags: --games N --days D --opponent X --keep N --clean (no menu needed)
✅ NEW: Official acceptance criteria - the archetypes (leader-balanced,
       wheat-machine) are first-class opponents, and every run is judged
       against ACCEPTANCE_CRITERIA:
         - vs starter:  100% wins AND $85k+ average final score
         - vs archetype: >= 85% wins
       `--suite` runs all three opponents back-to-back (83 games x 30 days
       by default) and prints a release-gate verdict.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

EXPORT_DIR = os.path.dirname(os.path.abspath(__file__))

from kaggle_environments import make
from src.main import agent_function
import statistics
import time
import json
import csv
import glob
from collections import Counter, defaultdict
from datetime import datetime


# Base (reference) sale prices per product, matching the engine defaults.
PRODUCT_BASE = {
    "WHEAT": 25, "CARROT": 35, "TOMATO": 60, "STRAWBERRY": 120, "MELON": 250,
    "EGG": 50, "MILK": 160, "WOOL": 200, "FERTILIZER": 100,
}

# Key days sampled for the money trajectory.
MONEY_MILESTONES = (0, 5, 10, 15, 20, 25, 29)

# Official acceptance criteria - the release gate for the project.
# "starter" is the kaggle-environments built-in no-op opponent (2-player
# empty farm); the archetypes are the scripted policies calibrated from
# real Kaggle replays (leader-balanced / wheat-machine). Every benchmark
# run reports a verdict against these thresholds.
ACCEPTANCE_CRITERIA = {
    "starter": {"win_rate": 100.0, "min_avg_score": 85000},
    "leader": {"win_rate": 85.0},
    "wheat": {"win_rate": 85.0},
}


def evaluate_acceptance(summary: dict, opponent: str) -> dict:
    """Judge a run's summary against the official acceptance criteria.
    Returns {"passed": bool, "metrics": [{metric, value, required, ok}]}."""
    criteria = ACCEPTANCE_CRITERIA.get(opponent, {})
    metrics = []
    for metric, required in criteria.items():
        if metric == "win_rate":
            value = summary.get("win_rate", 0.0)
            label = f"{value:.1f}% (required >= {required:.0f}%)"
        elif metric == "min_avg_score":
            value = summary.get("avg_score", 0.0)
            label = f"${value:,.0f} (required >= ${required:,.0f})"
        else:
            continue
        metrics.append({
            "metric": metric,
            "value": value,
            "required": required,
            "label": label,
            "ok": bool(value >= required),
        })
    return {"passed": all(m["ok"] for m in metrics), "metrics": metrics}


def print_acceptance_verdict(summary: dict, opponent: str):
    """Print the acceptance-criteria verdict for a finished run."""
    print("\n🎯 ACCEPTANCE CRITERIA")
    print("-" * 40)
    acc = evaluate_acceptance(summary, opponent)
    for m in acc["metrics"]:
        print(f"  {'✅' if m['ok'] else '❌'} {m['metric']}: {m['label']}")
    if acc["passed"]:
        print("  ✅ PASS - meets official criteria")
    else:
        print("  ❌ FAIL - does not meet official criteria")


def run_acceptance_suite(games: int = 83, days: int = 30, keep_last: int = 1):
    """Run the official acceptance suite: starter + archetypes (leader,
    wheat) back-to-back, then judge every leg against the criteria and
    print the release-gate verdict. Exports the full per-leg summaries to
    acceptance_suite_<timestamp>.json. Returns True when all legs pass."""
    turns = days * 24
    opponents = ["starter", "leader", "wheat"]
    results = {}
    for opponent in opponents:
        print("\n" + "#" * 80)
        print(f"# SUITE LEG: {opponent:8s} ({games} games x {days} days)")
        print("#" * 80)
        runner = AdvancedBenchmarkRunner(
            games=games, turns=turns, opponent=opponent, label=f"suite-{opponent}")
        summary = runner.run(keep_last=keep_last)
        print_acceptance_verdict(summary, opponent)
        results[opponent] = summary

    print("\n" + "=" * 80)
    print("🏁 ACCEPTANCE SUITE VERDICT")
    print("=" * 80)
    all_ok = True
    for opponent in opponents:
        summary = results[opponent]
        acc = summary.get("acceptance", {})
        marks = " ".join("✅" if m["ok"] else "❌" for m in acc.get("metrics", []))
        print(f"  {opponent:8s} win={summary['win_rate']:5.1f}%  "
              f"avg=${summary['avg_score']:8,.0f}  best=${summary['best_score']:8,.0f}  "
              f"worst=${summary['worst_score']:8,.0f}  {marks}")
        all_ok = all_ok and acc.get("passed", False)

    verdict = "✅ SUITE PASS - release gate open" if all_ok else "❌ SUITE FAIL - release gate closed"
    print("\n" + verdict)
    print("=" * 80)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(EXPORT_DIR, f"acceptance_suite_{timestamp}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"💾 Suite report exported to: {out}")
    return all_ok


def _fib_value(n):
    """Fibonacci with _fib_value(0)=1, _fib_value(1)=1, _fib_value(2)=2..."""
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def cleanup_old_benchmarks(keep_last: int = 1):
    """Delete old benchmark files, keep only the last N of each type.
    With keep_last=1 only the most recent run's files survive, so the
    workspace never accumulates stale exports after local tests."""
    csv_files = sorted(glob.glob(os.path.join(EXPORT_DIR, "benchmark_results_*.csv")))
    json_files = sorted(glob.glob(os.path.join(EXPORT_DIR, "benchmark_summary_*.json")))
    sales_files = sorted(glob.glob(os.path.join(EXPORT_DIR, "detailed_sales_*.csv")))
    purchases_files = sorted(glob.glob(os.path.join(EXPORT_DIR, "detailed_purchases_*.csv")))
    daily_files = sorted(glob.glob(os.path.join(EXPORT_DIR, "detailed_daily_*.csv")))
    shed_files = sorted(glob.glob(os.path.join(EXPORT_DIR, "detailed_shed_*.csv")))
    market_files = sorted(glob.glob(os.path.join(EXPORT_DIR, "detailed_market_*.csv")))
    hires_files = sorted(glob.glob(os.path.join(EXPORT_DIR, "detailed_hires_*.csv")))

    file_groups = {
        "benchmark_results": csv_files,
        "benchmark_summary": json_files,
        "detailed_sales": sales_files,
        "detailed_purchases": purchases_files,
        "detailed_daily": daily_files,
        "detailed_shed": shed_files,
        "detailed_market": market_files,
        "detailed_hires": hires_files,
    }

    deleted = 0
    for group_name, files in file_groups.items():
        if len(files) > keep_last:
            for f in files[:-keep_last]:
                try:
                    os.remove(f)
                    deleted += 1
                    print(f"🗑️ Deleted: {f}")
                except Exception:
                    pass
    return deleted


def cleanup_all_benchmarks():
    """Delete every benchmark/detail export file in the current directory."""
    patterns = [
        "benchmark_results_*.csv", "benchmark_summary_*.json",
        "detailed_sales_*.csv", "detailed_purchases_*.csv",
        "detailed_daily_*.csv", "detailed_shed_*.csv",
        "detailed_market_*.csv", "detailed_hires_*.csv",
    ]
    deleted = 0
    for pattern in patterns:
        for f in sorted(glob.glob(os.path.join(EXPORT_DIR, pattern))):
            try:
                os.remove(f)
                deleted += 1
                print(f"🗑️ Deleted: {f}")
            except Exception:
                pass
    print(f"🧹 Cleanup complete: {deleted} old file(s) removed.")
    return deleted


class AdvancedBenchmarkRunner:
    """
    Advanced benchmark runner with detailed analysis and timing.
    ✅ ENHANCED: Added detailed per-game telemetry.
    ✅ NEW: Shed usage tracking
    ✅ NEW: Crop timing analysis
    ✅ NEW: Multi-stage testing with balanced total turns
    ✅ NEW: Stability tests
    """
    
    def __init__(self, games: int = 20, turns: int = 720, opponent: str = "starter", label: str = ""):
        self.games = games
        self.turns = turns
        self.days = turns // 24
        self.opponent = opponent
        self.label = label
        self.results = []
        self.total_time = 0
        self.timing_data = []
        self.telemetry_enabled = True
        
        # Detailed tracking
        self.all_sales = []
        self.all_purchases = []
        self.all_crops = []
        self.daily_snapshots = []
        
        # NEW: Additional tracking
        self.crop_timing = []  # When crops are planted vs harvested
        self.shed_history = []  # Shed usage over time
        self.animal_performance = []  # Animal production
        # NEW: Development telemetry
        self.market_stats = []  # Per-product price min/max/avg per game
        self.flip_stats = []  # Units bought vs sold (round-trip waste)
        self.hire_stats = []  # Hires per day + estimated cost
        self.field_stats = []  # Peak plants/animals/quadrants per game
        self.money_paths = []  # Bank at milestone days per game
        self.opponent_stats = []  # Opponent activity summary per game
    
    def run(self, keep_last=1):
        """Run the complete benchmark."""
        # Clean up old files before running (keep only the newest `keep_last` runs)
        cleanup_old_benchmarks(keep_last=keep_last)
        
        total_turns = self.games * self.turns
        estimated_time = total_turns * 0.00462  # ~4.62ms per turn
        
        print("\n" + "=" * 80)
        print(f"🧪 KAGGRICULTURE BENCHMARK - {self.games} GAMES")
        print("=" * 80)
        print(f"Opponent: {self.opponent}")
        print(f"Duration: {self.days} days ({self.turns} turns per game)")
        print(f"Total games: {self.games}")
        print(f"Total turns: {total_turns:,}")
        print(f"Estimated time: ~{estimated_time:.1f} seconds ({estimated_time/60:.1f} minutes)")
        if self.label:
            print(f"Label: {self.label}")
        print("=" * 80)
        
        start_time = time.time()
        
        for i in range(self.games):
            if i % max(1, self.games // 10) == 0 and i > 0:
                print(f"Progress: {i}/{self.games} games completed...")
            
            result = self._run_single_game(i + 1)
            self.results.append(result)
        
        end_time = time.time()
        self.total_time = end_time - start_time
        
        self._print_summary()
        self._export_results()
        self._export_detailed_analysis()
        
        # Cleanup old files again after export (keeps the newest run)
        cleanup_old_benchmarks(keep_last=keep_last)
        
        return self._get_summary_data()
    
    def _run_single_game(self, game_number):
        """Run a single game with detailed analysis."""
        game_start = time.time()
        
        env = make("kaggriculture", configuration={"episodeSteps": self.turns}, debug=False)
        from tests.opponents import OPPONENT_MAP  # noqa: E402
        factory = OPPONENT_MAP.get(self.opponent)
        opp = factory() if factory else self.opponent
        env.run([agent_function, opp])
        
        game_time = time.time() - game_start
        
        final = env.steps[-1]
        our_score = final[0].reward if final[0].reward is not None else 0
        opp_score = final[1].reward if final[1].reward is not None else 0
        
        if our_score > opp_score:
            result = "WIN"
        elif our_score < opp_score:
            result = "LOSS"
        else:
            result = "TIE"
        
        # Analyze actions
        actions = self._analyze_actions(env.steps)
        crops = self._analyze_crops(env.steps)
        market = self._analyze_market(env.steps)
        sales = self._analyze_sales(env.steps)
        purchases = self._analyze_purchases(env.steps)
        daily_analysis = self._analyze_daily(env.steps)
        
# NEW: Additional analysis
        shed_analysis = self._analyze_shed(env.steps)
        crop_timing = self._analyze_crop_timing(env.steps)
        animal_analysis = self._analyze_animals(env.steps)
        market_stats = self._analyze_market_prices(env.steps)
        flip_stats = self._analyze_flip_volume(env.steps)
        hire_stats = self._analyze_hires(env.steps)
        field_stats = self._analyze_field(env.steps)
        money_path = self._analyze_money_path(env.steps)
        opponent_stats = self._analyze_opponent(env.steps)

        return {
            "game": game_number,
            "our_score": our_score,
            "opponent_score": opp_score,
            "result": result,
            "profit": our_score - 3000,
            "actions": actions,
            "crops": crops,
            "market": market,
            "sales": sales,
            "purchases": purchases,
            "daily": daily_analysis,
            "time_seconds": game_time,
            "steps_per_second": self.turns / max(game_time, 0.001),
            "ms_per_step": (game_time * 1000) / self.turns,
            # NEW fields
            "shed_analysis": shed_analysis,
            "crop_timing": crop_timing,
            "animal_analysis": animal_analysis,
            "market_stats": market_stats,
            "flip_stats": flip_stats,
            "hire_stats": hire_stats,
            "field_stats": field_stats,
            "money_path": money_path,
            "opponent_stats": opponent_stats,
        }
    
    def _analyze_actions(self, steps):
        """Analyze all actions taken during the game."""
        action_counts = Counter()
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            action = step[0].action if hasattr(step[0], 'action') else None
            if action and isinstance(action, dict):
                farmer_action = action.get("farmer", ["UNKNOWN"])[0]
                action_counts[farmer_action] += 1
        
        return dict(action_counts)
    
    def _analyze_crops(self, steps):
        """Analyze which crops were planted."""
        crop_counts = Counter()
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            action = step[0].action if hasattr(step[0], 'action') else None
            if action and isinstance(action, dict):
                farmer_action = action.get("farmer", [])
                if farmer_action and farmer_action[0] == "PLANT":
                    crop = farmer_action[1] if len(farmer_action) > 1 else "UNKNOWN"
                    crop_counts[crop] += 1
        
        return dict(crop_counts)
    
    def _analyze_market(self, steps):
        """Analyze market actions (buy/sell)."""
        market_actions = []
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            action = step[0].action if hasattr(step[0], 'action') else None
            if action and isinstance(action, dict):
                market = action.get("market", [])
                for order in market:
                    if order:
                        market_actions.append(order[0])
        
        return Counter(market_actions)
    
    def _analyze_sales(self, steps):
        """
        ✅ NEW: Detailed sales analysis.
        """
        sales = []
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            action = step[0].action if hasattr(step[0], 'action') else None
            if action and isinstance(action, dict):
                market = action.get("market", [])
                for order in market:
                    if order and order[0] == "SELL":
                        day = step[0].observation.get("day", 0) if hasattr(step[0], 'observation') else 0
                        sales.append({
                            "day": day,
                            "product": order[1],
                            "quantity": order[2],
                            "price": step[0].observation.get("market", {}).get("prices", {}).get(order[1], 0) if hasattr(step[0], 'observation') else 0
                        })
        
        return sales
    
    def _analyze_purchases(self, steps):
        """
        ✅ NEW: Detailed purchase analysis.
        """
        purchases = []
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            action = step[0].action if hasattr(step[0], 'action') else None
            if action and isinstance(action, dict):
                market = action.get("market", [])
                for order in market:
                    if order and order[0] in ["BUY_SEED", "BUY_PRODUCT", "BUY_ANIMAL", "HIRE", "BUY_LAND"]:
                        day = step[0].observation.get("day", 0) if hasattr(step[0], 'observation') else 0
                        purchases.append({
                            "day": day,
                            "type": order[0],
                            "product": order[1] if len(order) > 1 else None,
                            "quantity": order[2] if len(order) > 2 else 1
                        })
        
        return purchases
    
    def _analyze_daily(self, steps):
        """
        ✅ NEW: Daily snapshot analysis.
        """
        daily = {}
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if obs:
                day = obs.get("day", 0)
                if day not in daily:
                    farms = obs.get("farms", [{}, {}])
                    player = obs.get("player", 0)
                    me = farms[player] if player < len(farms) else {}
                    private = obs.get("private", {})
                    
                    daily[day] = {
                        "money": me.get("money", 0),
                        "shed_usage": sum(private.get("shed", {}).values()),
                        "plants": sum(1 for row in me.get("tiles", []) for t in row if isinstance(t, dict) and t.get("kind") == "PLANT"),
                        "animals": sum(1 for row in me.get("tiles", []) for t in row if isinstance(t, dict) and t.get("kind") in ["COOP", "PASTURE"] and t.get("animal")),
                    }
        
        return daily
    
    # ============================================================
    # ✅ NEW ANALYSIS FUNCTIONS
    # ============================================================
    
    def _analyze_shed(self, steps):
        """
        ✅ NEW: Analyze shed usage over time.
        Identifies if shed is overflowing.
        """
        shed_usage = []
        max_shed = 100
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if obs:
                private = obs.get("private", {})
                shed = private.get("shed", {})
                total = sum(shed.values())
                day = obs.get("day", 0)
                shed_usage.append({
                    "day": day,
                    "usage": total,
                    "percent": (total / max_shed) * 100 if max_shed > 0 else 0,
                    "items": dict(shed)
                })
        
        # Find peak usage
        if shed_usage:
            peak = max(shed_usage, key=lambda x: x["usage"])
            return {
                "peak_usage": peak["usage"],
                "peak_percent": peak["percent"],
                "peak_day": peak["day"],
                "overflow_count": sum(1 for s in shed_usage if s["usage"] >= 90),
                "avg_usage": statistics.mean([s["usage"] for s in shed_usage]) if len(shed_usage) > 1 else 0,
            }
        return {"peak_usage": 0, "peak_percent": 0, "peak_day": 0, "overflow_count": 0, "avg_usage": 0}
    
    def _analyze_crop_timing(self, steps):
        """
        ✅ NEW: Analyze when crops are planted vs harvested.
        Identifies if crops are harvested too early or too late.
        """
        plant_days = []
        harvest_days = []
        crop_growth = defaultdict(list)
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            action = step[0].action if hasattr(step[0], 'action') else None
            
            if obs and action:
                day = obs.get("day", 0)
                farmer_action = action.get("farmer", [])
                
                if farmer_action and farmer_action[0] == "PLANT":
                    crop = farmer_action[1] if len(farmer_action) > 1 else "UNKNOWN"
                    plant_days.append({"crop": crop, "day": day})
                
                if farmer_action and farmer_action[0] == "HARVEST":
                    # Check current tile for crop info
                    player = obs.get("player", 0)
                    farms = obs.get("farms", [{}, {}])
                    me = farms[player] if player < len(farms) else {}
                    fx, fy = me.get("farmer", [0, 0])
                    tiles = me.get("tiles", [])
                    if 0 <= fy < len(tiles) and 0 <= fx < len(tiles[0]):
                        tile = tiles[fy][fx]
                        if isinstance(tile, dict) and tile.get("kind") == "PLANT":
                            crop = tile.get("crop", "UNKNOWN")
                            planted = tile.get("planted_day", 0)
                            harvest_days.append({
                                "crop": crop,
                                "planted_day": planted,
                                "harvest_day": day,
                                "growth_time": day - planted
                            })
        
        # Analyze growth times
        growth_analysis = {}
        for h in harvest_days:
            crop = h["crop"]
            growth_analysis.setdefault(crop, []).append(h["growth_time"])
        
        result = {}
        for crop, times in growth_analysis.items():
            result[crop] = {
                "avg_growth": statistics.mean(times) if times else 0,
                "min_growth": min(times) if times else 0,
                "max_growth": max(times) if times else 0,
                "count": len(times),
                "planted_count": sum(1 for p in plant_days if p["crop"] == crop)
            }
        
        return result
    
    def _analyze_animals(self, steps):
        """
        ✅ NEW: Analyze animal performance.
        Tracks how many animals, their production, and care.
        """
        animal_data = {
            "GOOSE": {"count": 0, "production": 0, "fed_days": 0},
            "COW": {"count": 0, "production": 0, "fed_days": 0},
            "SHEEP": {"count": 0, "production": 0, "fed_days": 0},
        }
        
        for step in steps:
            if not step or len(step) == 0:
                continue
            
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if obs:
                private = obs.get("private", {})
                shed = private.get("shed", {})
                
                # Count animals in shed
                for animal in ["GOOSE", "COW", "SHEEP"]:
                    if animal in animal_data:
                        animal_data[animal]["count"] += shed.get(animal, 0)
                
                # Check tile for animals and production
                player = obs.get("player", 0)
                farms = obs.get("farms", [{}, {}])
                me = farms[player] if player < len(farms) else {}
                tiles = me.get("tiles", [])
                
                for row in tiles:
                    for tile in row:
                        if isinstance(tile, dict) and tile.get("kind") in ["COOP", "PASTURE"]:
                            animal = tile.get("animal")
                            if animal and animal in animal_data:
                                if tile.get("fed_today", False):
                                    animal_data[animal]["fed_days"] += 1
                                animal_data[animal]["production"] += tile.get("yield_units", 0)
        
        # Calculate averages
        result = {}
        for animal, data in animal_data.items():
            if data["count"] > 0:
                result[animal] = {
                    "total_count": data["count"],
                    "total_production": data["production"],
                    "fed_days": data["fed_days"],
                    "avg_production_per_animal": data["production"] / max(data["count"], 1),
                }
        
        return result
    
    # ============================================================
    # ✅ NEW: DEVELOPMENT TELEMETRY ANALYZERS
    # ============================================================

    def _analyze_market_prices(self, steps):
        """
        ✅ NEW: Track the real market price range per product during a game.
        min/max reveal how much the market actually pays vs the base price —
        the single most useful number for tuning sell thresholds.
        """
        hist = defaultdict(list)
        for step in steps:
            if not step or len(step) == 0:
                continue
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if obs:
                prices = obs.get("market", {}).get("prices", {})
                for product, value in prices.items():
                    hist[product].append(value)

        result = {}
        for product, values in hist.items():
            base = PRODUCT_BASE.get(product, 0)
            result[product] = {
                "min": min(values),
                "max": max(values),
                "avg": round(statistics.mean(values), 2),
                "end": values[-1],
                "above_base_share": round(100 * sum(1 for v in values if v > base) / len(values), 1) if base else 0,
            }
        return result

    def _analyze_flip_volume(self, steps):
        """
        ✅ NEW: Units bought (BUY_PRODUCT) vs sold per product.
        A high round-trip ratio on WHEAT means the agent wastes orders on a
        near-zero-margin flip instead of producing/selling at a real margin.
        """
        bought = Counter()
        sold = Counter()
        for step in steps:
            if not step or len(step) == 0:
                continue
            action = step[0].action if hasattr(step[0], 'action') else None
            if action and isinstance(action, dict):
                for order in action.get("market", []):
                    if order and len(order) >= 3:
                        if order[0] == "BUY_PRODUCT":
                            bought[order[1]] += order[2]
                        elif order[0] == "SELL":
                            sold[order[1]] += order[2]

        result = {}
        for product in set(bought) | set(sold):
            result[product] = {
                "bought": bought[product],
                "sold": sold[product],
                "round_trip_ratio": round(min(bought[product], sold[product]) / max(sold[product], 1), 2),
            }
        return result

    def _analyze_hires(self, steps):
        """
        ✅ NEW: Hire count per day + estimated Fibonacci cost.
        Cost estimate uses farmHandCostMult=1 and the fib sequence the engine
        charges (n-th hire of the day costs fib(n)).
        """
        daily = Counter()
        est_cost = 0
        prev = None
        prev_day = -1
        for step in steps:
            if not step or len(step) == 0:
                continue
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if not obs:
                continue
            me = obs["farms"][obs["player"]]
            ht = me.get("hires_today", 0)
            day = obs.get("day", 0)
            if prev is not None and day == prev_day and ht > prev:
                for n in range(prev, ht):
                    est_cost += _fib_value(n)
            daily[day] = ht
            prev, prev_day = ht, day

        total = sum(daily.values())
        return {
            "total_hires": total,
            "est_cost": est_cost,
            "days_hired": sum(1 for d in daily if daily[d] > 0),
            "avg_per_day": round(total / max(len(daily), 1), 1),
            "max_per_day": max(daily.values()) if daily else 0,
        }

    def _analyze_field(self, steps):
        """
        ✅ NEW: Peak utilization of the farm: concurrent plants, animals,
        and unlocked quadrants — shows whether tiles/land are being wasted.
        """
        max_plants = max_animals = max_quads = max_hands = 0
        for step in steps:
            if not step or len(step) == 0:
                continue
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if not obs:
                continue
            me = obs["farms"][obs["player"]]
            tiles = me.get("tiles", [])
            plants = sum(1 for row in tiles for t in row
                         if isinstance(t, dict) and t.get("kind") == "PLANT")
            animals = sum(1 for row in tiles for t in row
                          if isinstance(t, dict) and t.get("kind") in ("COOP", "PASTURE") and t.get("animal"))
            quads = len(me.get("unlocked_quadrants", []))
            hands = len(me.get("hands", []))
            max_plants = max(max_plants, plants)
            max_animals = max(max_animals, animals)
            max_quads = max(max_quads, quads)
            max_hands = max(max_hands, hands)
        return {
            "peak_plants": max_plants,
            "peak_animals": max_animals,
            "peak_quadrants": max_quads,
            "peak_hands": max_hands,
        }

    def _analyze_money_path(self, steps):
        """
        ✅ NEW: Bank balance at milestone days (start, 25/50/75%, end).
        Shows when the money actually arrives and when it is spent.
        Milestones adapt to the season length.
        """
        path = {}
        max_day = 0
        for step in steps:
            if not step or len(step) == 0:
                continue
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if obs:
                max_day = max(max_day, obs.get("day", 0))

        milestones = {0}
        for frac in (0.25, 0.5, 0.75, 1.0):
            milestones.add(round(max_day * frac))
        for step in steps:
            if not step or len(step) == 0:
                continue
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if not obs:
                continue
            day = obs.get("day", 0)
            if day in milestones:
                me = obs["farms"][obs["player"]]
                path[day] = me.get("money", 0)
        return path

    def _analyze_opponent(self, steps):
        """
        ✅ NEW: What the opponent actually did: farmer ops, SELL volume,
        hires, and their final farm state. Essential for adaptive strategy.
        """
        acts = Counter()
        sells = Counter()
        opp_money = 0
        opp_plants = 0
        steps_seen = 0
        for step in steps:
            if not step or len(step) == 0:
                continue
            obs = step[0].observation if hasattr(step[0], 'observation') else None
            if not obs:
                continue
            steps_seen += 1
            opp = 1 - obs["player"]
            opp_farm = obs["farms"][opp] if opp < len(obs["farms"]) else {}
            opp_money = opp_farm.get("money", 0)
            opp_plants = sum(1 for row in opp_farm.get("tiles", []) for t in row
                             if isinstance(t, dict) and t.get("kind") == "PLANT")
            action = step[opp].action if hasattr(step[opp], 'action') else None
            if action and isinstance(action, dict):
                fa = action.get("farmer", ["UNKNOWN"])
                acts[fa[0]] += 1
                for order in action.get("market", []):
                    if order and order[0] == "HIRE":
                        acts["HIRE"] += 1
                    elif order and order[0] == "SELL" and len(order) >= 3:
                        sells[order[1]] += order[2]

        return {
            "final_money": opp_money,
            "final_plants": opp_plants,
            "top_actions": dict(acts.most_common(6)),
            "sells": dict(sells),
            "total_sold_units": sum(sells.values()),
            "looks_passive": sum(acts.values()) == 0 or (steps_seen > 0 and acts.get("PASS", 0) >= 0.9 * steps_seen),
        }

    def _print_summary(self):
        """Print comprehensive summary with timing and new analyses."""
        print("\n" + "=" * 80)
        print(f"📊 BENCHMARK RESULTS - {self.days} DAYS ({self.turns} TURNS)")
        print("=" * 80)
        
        our_scores = [r["our_score"] for r in self.results]
        opp_scores = [r["opponent_score"] for r in self.results]
        profits = [r["profit"] for r in self.results]
        times = [r["time_seconds"] for r in self.results]
        ms_per_step = [r["ms_per_step"] for r in self.results]
        
        wins = sum(1 for r in self.results if r["result"] == "WIN")
        losses = sum(1 for r in self.results if r["result"] == "LOSS")
        ties = sum(1 for r in self.results if r["result"] == "TIE")
        
        print(f"\n⏱️  Total Time: {self.total_time:.1f} seconds")
        print(f"⏱️  Average Time per Game: {self.total_time/self.games:.1f} seconds")
        print(f"⏱️  Average ms/step: {statistics.mean(ms_per_step):.2f} ms")
        print(f"⏱️  Max ms/step: {max(ms_per_step):.2f} ms")
        
        print("\n📈 WINS / LOSSES / TIES")
        print("-" * 40)
        print(f"Wins:  {wins} ({wins/self.games*100:.1f}%)")
        print(f"Losses: {losses} ({losses/self.games*100:.1f}%)")
        print(f"Ties:   {ties} ({ties/self.games*100:.1f}%)")
        
        print("\n💰 OUR AGENT SCORES")
        print("-" * 40)
        print(f"Average Score:   ${statistics.mean(our_scores):,.0f}")
        print(f"Median Score:    ${statistics.median(our_scores):,.0f}")
        print(f"Best Score:      ${max(our_scores):,.0f}")
        print(f"Worst Score:     ${min(our_scores):,.0f}")
        print(f"Std Deviation:   ${statistics.stdev(our_scores):,.0f}")
        
        print("\n💰 PROFIT ANALYSIS")
        print("-" * 40)
        print(f"Average Profit:  ${statistics.mean(profits):,.0f}")
        print(f"Best Profit:     ${max(profits):,.0f}")
        print(f"Worst Profit:    ${min(profits):,.0f}")
        print(f"Total Profit:    ${sum(profits):,.0f}")
        
        # Score distribution
        print("\n📊 SCORE DISTRIBUTION")
        print("-" * 40)
        ranges = [
            (0, 2500, "Poor (<$2,500)"),
            (2500, 2800, "Low ($2,500-$2,800)"),
            (2800, 3100, "Medium ($2,800-$3,100)"),
            (3100, 3400, "Good ($3,100-$3,400)"),
            (3400, 3700, "Excellent ($3,400-$3,700)"),
            (3700, 4000, "Perfect ($3,700-$4,000)"),
        ]
        for low, high, label in ranges:
            count = sum(1 for s in our_scores if low <= s < high)
            if count > 0:
                print(f"  {label}: {count} ({count/self.games*100:.1f}%)")
        
        # Action analysis
        print("\n🎮 ACTION ANALYSIS (Average per game)")
        print("-" * 40)
        total_actions = Counter()
        for r in self.results:
            for action, count in r.get("actions", {}).items():
                total_actions[action] += count
        
        if total_actions:
            for action, count in total_actions.most_common(10):
                avg = count / self.games
                print(f"  {action}: {avg:.1f} per game")
        
        # Crop analysis
        print("\n🌾 CROP ANALYSIS")
        print("-" * 40)
        total_crops = Counter()
        for r in self.results:
            for crop, count in r.get("crops", {}).items():
                total_crops[crop] += count
        
        if total_crops:
            for crop, count in total_crops.most_common():
                print(f"  {crop}: {count} plantings")
        
        # NEW: Crop timing analysis
        print("\n⏰ CROP TIMING ANALYSIS")
        print("-" * 40)
        all_timing = defaultdict(lambda: {"growth_times": [], "planted": 0})
        for r in self.results:
            timing = r.get("crop_timing", {})
            for crop, data in timing.items():
                all_timing[crop]["planted"] += data.get("planted_count", 0)
                if "avg_growth" in data and data["avg_growth"] > 0:
                    all_timing[crop]["growth_times"].append(data["avg_growth"])
        
        for crop, data in all_timing.items():
            if data["planted"] > 0:
                avg_growth = statistics.mean(data["growth_times"]) if data["growth_times"] else 0
                print(f"  {crop}: Planted {data['planted']}, Avg Growth {avg_growth:.1f} days")
        
        # Sales Analysis
        print("\n💰 SALES ANALYSIS (Average per game)")
        print("-" * 40)
        total_sales = Counter()
        total_revenue = 0
        for r in self.results:
            for sale in r.get("sales", []):
                total_sales[sale["product"]] += sale["quantity"]
                total_revenue += sale["quantity"] * sale["price"]
        
        if total_sales:
            for product, count in total_sales.most_common():
                avg = count / self.games
                print(f"  {product}: {avg:.1f} units sold")
            print(f"  Total Revenue: ${total_revenue / self.games:,.0f} per game")
        
        # Purchase Analysis
        print("\n🛒 PURCHASE ANALYSIS (Average per game)")
        print("-" * 40)
        total_purchases = Counter()
        for r in self.results:
            for purchase in r.get("purchases", []):
                total_purchases[f"{purchase['type']}_{purchase['product'] if purchase['product'] else 'N/A'}"] += purchase["quantity"]
        
        if total_purchases:
            for item, count in total_purchases.most_common(5):
                avg = count / self.games
                print(f"  {item}: {avg:.1f} units")
        
        # NEW: Shed analysis
        print("\n🏪 SHED ANALYSIS (Average per game)")
        print("-" * 40)
        peak_usages = []
        overflow_counts = []
        for r in self.results:
            shed = r.get("shed_analysis", {})
            peak_usages.append(shed.get("peak_usage", 0))
            overflow_counts.append(shed.get("overflow_count", 0))
        
        if peak_usages:
            print(f"  Peak Shed Usage: {statistics.mean(peak_usages):.1f}/100 items")
            print(f"  Overflow Events (>=90%): {statistics.mean(overflow_counts):.1f} per game")
        
        # NEW: Animal analysis
        print("\n🐄 ANIMAL ANALYSIS (Average per game)")
        print("-" * 40)
        animal_stats = defaultdict(lambda: {"count": 0, "production": 0})
        for r in self.results:
            animals = r.get("animal_analysis", {})
            for animal, data in animals.items():
                animal_stats[animal]["count"] += data.get("total_count", 0)
                animal_stats[animal]["production"] += data.get("total_production", 0)
        
        if animal_stats:
            for animal, data in animal_stats.items():
                avg_count = data["count"] / self.games
                avg_prod = data["production"] / self.games
                if avg_count > 0:
                    print(f"  {animal}: {avg_count:.1f} animals, {avg_prod:.1f} products")
                else:
                    print(f"  {animal}: No animals purchased")
        else:
            print("  No animals detected in any game")
        
        # Daily snapshot
        print("\n📅 DAILY SNAPSHOT (Average at mid-game)")
        print("-" * 40)
        mid_day = self.days // 2
        mid_data = []
        for r in self.results:
            daily = r.get("daily", {})
            if mid_day in daily:
                mid_data.append(daily[mid_day])
        
        if mid_data:
            avg_money = statistics.mean([d["money"] for d in mid_data])
            avg_shed = statistics.mean([d["shed_usage"] for d in mid_data])
            avg_plants = statistics.mean([d["plants"] for d in mid_data])
            avg_animals = statistics.mean([d["animals"] for d in mid_data])
            print(f"  Day {mid_day} - Average Money: ${avg_money:,.0f}")
            print(f"  Day {mid_day} - Average Shed Usage: {avg_shed:.1f}/100")
            print(f"  Day {mid_day} - Average Plants: {avg_plants:.1f}")
            print(f"  Day {mid_day} - Average Animals: {avg_animals:.1f}")
        
        # Market analysis
        print("\n💰 MARKET ANALYSIS")
        print("-" * 40)
        total_market = Counter()
        for r in self.results:
            for action, count in r.get("market", {}).items():
                total_market[action] += count
        
        if total_market:
            for action, count in total_market.most_common():
                avg = count / self.games
                print(f"  {action}: {avg:.1f} per game")
        
        # Best games
        print("\n🏆 TOP 5 BEST GAMES")
        print("-" * 40)
        sorted_results = sorted(self.results, key=lambda x: x["profit"], reverse=True)
        for i, r in enumerate(sorted_results[:5]):
            print(f"  Game {r['game']}: ${r['our_score']:,.0f} (Profit: +${r['profit']:,.0f})")
        
        # Worst games
        print("\n📉 WORST 5 GAMES")
        print("-" * 40)
        for i, r in enumerate(sorted_results[-5:]):
            print(f"  Game {r['game']}: ${r['our_score']:,.0f} (Profit: ${r['profit']:,.0f})")
        
        # Performance trend
        print("\n📈 PERFORMANCE TREND")
        print("-" * 40)
        if self.games <= 50:
            window_size = 10
        elif self.games <= 100:
            window_size = 20
        else:
            window_size = 50
        
        for i in range(0, len(self.results), window_size):
            window = self.results[i:i+window_size]
            window_wins = sum(1 for r in window if r["result"] == "WIN")
            avg_score = statistics.mean([r["our_score"] for r in window])
            avg_profit = statistics.mean([r["profit"] for r in window])
            print(f"  Games {i+1}-{min(i+window_size, len(self.results))}: {window_wins}/{len(window)} wins, Avg Score: ${avg_score:,.0f}, Avg Profit: ${avg_profit:,.0f}")
        
        print("\n🤖 OPPONENT STATS")
        print("-" * 40)
        print(f"Average Opponent Score: ${statistics.mean(opp_scores):,.0f}")
        print(f"Best Opponent Score:    ${max(opp_scores):,.0f}")
        print(f"Worst Opponent Score:   ${min(opp_scores):,.0f}")

        # ✅ NEW: Market price telemetry
        print("\n💰 MARKET PRICE TELEMETRY (avg over games, base in parens)")
        print("-" * 40)
        agg_market = defaultdict(lambda: {"mins": [], "maxs": [], "avgs": [], "above": []})
        for r in self.results:
            for product, m in r.get("market_stats", {}).items():
                agg_market[product]["mins"].append(m["min"])
                agg_market[product]["maxs"].append(m["max"])
                agg_market[product]["avgs"].append(m["avg"])
                agg_market[product]["above"].append(m["above_base_share"])
        for product, m in agg_market.items():
            base = PRODUCT_BASE.get(product, 0)
            if m["avgs"]:
                print(f"  {product:12s} base=${base:>4}  min={statistics.mean(m['mins']):.0f}  "
                      f"max={statistics.mean(m['maxs']):.0f}  avg={statistics.mean(m['avgs']):.0f}  "
                      f"above_base={statistics.mean(m['above']):.0f}% of turns")

        # ✅ NEW: Flip volume (round-trip waste)
        print("\n🔁 FLIP VOLUME (avg units bought vs sold per game)")
        print("-" * 40)
        agg_flip = defaultdict(lambda: {"bought": 0, "sold": 0})
        for r in self.results:
            for product, f in r.get("flip_stats", {}).items():
                agg_flip[product]["bought"] += f["bought"]
                agg_flip[product]["sold"] += f["sold"]
        for product, f in agg_flip.items():
            b = f["bought"] / self.games
            s = f["sold"] / self.games
            ratio = min(b, s) / max(s, 1)
            flag = " ⚠️ heavy round-trip" if ratio > 0.5 and s > 100 else ""
            print(f"  {product:12s} bought={b:7.1f}  sold={s:7.1f}  ratio={ratio:.2f}{flag}")

        # ✅ NEW: Harvest efficiency (from crop timing data)
        print("\n🌿 HARVEST EFFICIENCY (harvested / planted)")
        print("-" * 40)
        agg_harv = defaultdict(lambda: {"planted": 0, "harvested": 0})
        for r in self.results:
            for crop, data in r.get("crop_timing", {}).items():
                agg_harv[crop]["planted"] += data.get("planted_count", 0)
                agg_harv[crop]["harvested"] += data.get("count", 0)
        for crop, h in agg_harv.items():
            if h["planted"] > 0:
                eff = h["harvested"] / h["planted"]
                flag = " ⚠️ waste!" if eff < 0.6 else ""
                print(f"  {crop:12s} planted={h['planted']:5d}  harvested={h['harvested']:5d}  eff={eff:.0%}{flag}")

        # ✅ NEW: Hire economics
        print("\n🧑‍🌾 HIRE ECONOMICS (avg per game)")
        print("-" * 40)
        tot_hires = [r.get("hire_stats", {}).get("total_hires", 0) for r in self.results]
        tot_costs = [r.get("hire_stats", {}).get("est_cost", 0) for r in self.results]
        if tot_hires:
            print(f"  Hires: {statistics.mean(tot_hires):.1f}  per day: {statistics.mean([r.get('hire_stats', {}).get('avg_per_day', 0) for r in self.results]):.1f}")
            print(f"  Est. total cost: ${statistics.mean(tot_costs):,.0f}  "
                  f"(share of avg profit: {100 * statistics.mean(tot_costs) / max(statistics.mean(profits), 1):.0f}%)")

        # ✅ NEW: Field utilization
        print("\n🏞️ FIELD UTILIZATION (avg of peaks)")
        print("-" * 40)
        fields = [r.get("field_stats", {}) for r in self.results]
        if fields:
            print(f"  Peak plants: {statistics.mean([f.get('peak_plants', 0) for f in fields]):.1f}")
            print(f"  Peak animals: {statistics.mean([f.get('peak_animals', 0) for f in fields]):.1f}")
            print(f"  Peak quadrants: {statistics.mean([f.get('peak_quadrants', 0) for f in fields]):.1f}")
            print(f"  Peak hands: {statistics.mean([f.get('peak_hands', 0) for f in fields]):.1f}")

        # ✅ NEW: Money trajectory
        print("\n💰 MONEY TRAJECTORY (avg bank at day)")
        print("-" * 40)
        seen_days = sorted({d for r in self.results for d in r.get("money_path", {})})
        for day in seen_days:
            vals = []
            for r in self.results:
                path = r.get("money_path", {})
                if day in path:
                    vals.append(path[day])
            if vals:
                print(f"  Day {day:2d}: ${statistics.mean(vals):8,.0f}")

        # ✅ NEW: Opponent behavior
        print("\n👤 OPPONENT BEHAVIOR (avg per game)")
        print("-" * 40)
        opp_data = [r.get("opponent_stats", {}) for r in self.results]
        if opp_data:
            print(f"  Opponent final money: ${statistics.mean([o.get('final_money', 0) for o in opp_data]):,.0f}")
            print(f"  Opponent final plants: {statistics.mean([o.get('final_plants', 0) for o in opp_data]):.1f}")
            print(f"  Opponent units sold: {statistics.mean([o.get('total_sold_units', 0) for o in opp_data]):.1f}")
            passive = sum(1 for o in opp_data if o.get("looks_passive"))
            print(f"  Passive-looking games: {passive}/{self.games}")

        # Timing stats
        print("\n⏱️  TIMING STATS")
        print("-" * 40)
        print(f"Average time/game: {statistics.mean(times):.2f}s")
        print(f"Min time/game:     {min(times):.2f}s")
        print(f"Max time/game:     {max(times):.2f}s")
        print(f"Average ms/step:   {statistics.mean(ms_per_step):.2f}ms")
        
        # ✅ NEW: Reliability score
        print("\n🎯 RELIABILITY SCORE")
        print("-" * 40)
        win_rate = wins / self.games * 100
        consistency = 100 - (statistics.stdev(our_scores) / max(statistics.mean(our_scores), 1) * 100)
        consistency = max(0, min(100, consistency))
        reliability = (win_rate + consistency) / 2
        print(f"  Win Rate: {win_rate:.1f}%")
        print(f"  Consistency: {consistency:.1f}%")
        print(f"  Reliability Score: {reliability:.1f}%")
        if reliability >= 90:
            print("  ✅ Excellent - Ready for competition!")
        elif reliability >= 80:
            print("  👍 Good - Needs minor improvements")
        elif reliability >= 70:
            print("  ⚠️ Fair - Needs significant improvements")
        else:
            print("  ❌ Poor - Needs major overhaul")

        print_acceptance_verdict(self._get_summary_data(), self.opponent)

        print("\n" + "=" * 80)
        print("✅ BENCHMARK COMPLETE!")
        print("=" * 80)
    
    def _export_results(self):
        """Export results to CSV and JSON files."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = f"_{self.days}d" if self.label else ""
        
        csv_file = os.path.join(EXPORT_DIR, f"benchmark_results_{self.days}d_{timestamp}.csv")
        try:
            with open(csv_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Game", "Our Score", "Opponent Score", "Profit", "Result", "Time(s)", "ms/step"])
                for r in self.results:
                    writer.writerow([
                        r["game"], r["our_score"], r["opponent_score"], 
                        r["profit"], r["result"], 
                        f"{r['time_seconds']:.2f}", f"{r['ms_per_step']:.2f}"
                    ])
            print(f"\n💾 Results exported to: {csv_file}")
        except Exception as e:
            print(f"\n⚠️ Could not export CSV: {e}")
        
        json_file = os.path.join(EXPORT_DIR, f"benchmark_summary_{self.days}d_{timestamp}.json")
        try:
            summary = self._get_summary_data()
            with open(json_file, 'w') as f:
                json.dump(summary, f, indent=2)
            print(f"💾 Summary exported to: {json_file}")
        except Exception as e:
            print(f"⚠️ Could not export JSON: {e}")
    
    def _export_detailed_analysis(self):
        """
        ✅ NEW: Export detailed analysis to separate files.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = f"{self.days}d"
        
        # Sales data
        sales_file = os.path.join(EXPORT_DIR, f"detailed_sales_{prefix}_{timestamp}.csv")
        try:
            with open(sales_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Game", "Day", "Product", "Quantity", "Price", "Revenue"])
                for r in self.results:
                    for sale in r.get("sales", []):
                        writer.writerow([
                            r["game"], sale["day"], sale["product"], 
                            sale["quantity"], sale["price"], 
                            sale["quantity"] * sale["price"]
                        ])
            print(f"💾 Detailed sales exported to: {sales_file}")
        except Exception as e:
            print(f"⚠️ Could not export sales: {e}")
        
        # Purchases data
        purchases_file = os.path.join(EXPORT_DIR, f"detailed_purchases_{prefix}_{timestamp}.csv")
        try:
            with open(purchases_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Game", "Day", "Type", "Product", "Quantity"])
                for r in self.results:
                    for purchase in r.get("purchases", []):
                        writer.writerow([
                            r["game"], purchase["day"], purchase["type"],
                            purchase["product"] if purchase["product"] else "N/A",
                            purchase["quantity"]
                        ])
            print(f"💾 Detailed purchases exported to: {purchases_file}")
        except Exception as e:
            print(f"⚠️ Could not export purchases: {e}")
        
        # Daily data
        daily_file = os.path.join(EXPORT_DIR, f"detailed_daily_{prefix}_{timestamp}.csv")
        try:
            with open(daily_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Game", "Day", "Money", "Shed_Usage", "Plants", "Animals"])
                for r in self.results:
                    for day, data in r.get("daily", {}).items():
                        writer.writerow([
                            r["game"], day, data["money"], 
                            data["shed_usage"], data["plants"], data["animals"]
                        ])
            print(f"💾 Detailed daily exported to: {daily_file}")
        except Exception as e:
            print(f"⚠️ Could not export daily: {e}")
        
        # NEW: Shed data
        shed_file = os.path.join(EXPORT_DIR, f"detailed_shed_{prefix}_{timestamp}.csv")
        try:
            with open(shed_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Game", "Peak_Usage", "Peak_Percent", "Peak_Day", "Overflow_Count", "Avg_Usage"])
                for r in self.results:
                    shed = r.get("shed_analysis", {})
                    writer.writerow([
                        r["game"],
                        shed.get("peak_usage", 0),
                        shed.get("peak_percent", 0),
                        shed.get("peak_day", 0),
                        shed.get("overflow_count", 0),
                        shed.get("avg_usage", 0),
                    ])
            print(f"💾 Detailed shed exported to: {shed_file}")
        except Exception as e:
            print(f"⚠️ Could not export shed: {e}")

        # ✅ NEW: Market price data
        market_file = os.path.join(EXPORT_DIR, f"detailed_market_{prefix}_{timestamp}.csv")
        try:
            with open(market_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Game", "Product", "Base", "Min_Price", "Max_Price", "Avg_Price", "End_Price", "Above_Base_Share(%)"])
                for r in self.results:
                    for product, m in r.get("market_stats", {}).items():
                        writer.writerow([
                            r["game"], product, PRODUCT_BASE.get(product, 0),
                            m["min"], m["max"], m["avg"], m["end"], m["above_base_share"]
                        ])
            print(f"💾 Detailed market exported to: {market_file}")
        except Exception as e:
            print(f"⚠️ Could not export market: {e}")

        # ✅ NEW: Hire data
        hires_file = os.path.join(EXPORT_DIR, f"detailed_hires_{prefix}_{timestamp}.csv")
        try:
            with open(hires_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(["Game", "Total_Hires", "Est_Cost", "Days_Hired", "Avg_Per_Day", "Max_Per_Day"])
                for r in self.results:
                    h = r.get("hire_stats", {})
                    writer.writerow([
                        r["game"], h.get("total_hires", 0), h.get("est_cost", 0),
                        h.get("days_hired", 0), h.get("avg_per_day", 0), h.get("max_per_day", 0)
                    ])
            print(f"💾 Detailed hires exported to: {hires_file}")
        except Exception as e:
            print(f"⚠️ Could not export hires: {e}")
    
    def _get_summary_data(self):
        """Get summary data as dictionary."""
        our_scores = [r["our_score"] for r in self.results]
        opp_scores = [r["opponent_score"] for r in self.results]
        profits = [r["profit"] for r in self.results]
        times = [r["time_seconds"] for r in self.results]
        ms_per_step = [r["ms_per_step"] for r in self.results]
        
        wins = sum(1 for r in self.results if r["result"] == "WIN")
        losses = sum(1 for r in self.results if r["result"] == "LOSS")
        ties = sum(1 for r in self.results if r["result"] == "TIE")
        
        total_actions = Counter()
        for r in self.results:
            for action, count in r.get("actions", {}).items():
                total_actions[action] += count
        
        total_crops = Counter()
        for r in self.results:
            for crop, count in r.get("crops", {}).items():
                total_crops[crop] += count
        
# Aggregate shed data
        shed_data = []
        for r in self.results:
            shed = r.get("shed_analysis", {})
            shed_data.append(shed)

        # ✅ NEW: Aggregate market price telemetry
        agg_market = defaultdict(lambda: {"mins": [], "maxs": [], "avgs": [], "above": []})
        for r in self.results:
            for product, m in r.get("market_stats", {}).items():
                agg_market[product]["mins"].append(m["min"])
                agg_market[product]["maxs"].append(m["max"])
                agg_market[product]["avgs"].append(m["avg"])
                agg_market[product]["above"].append(m["above_base_share"])
        market_prices = {
            product: {
                "avg_min": statistics.mean(m["mins"]),
                "avg_max": statistics.mean(m["maxs"]),
                "avg": statistics.mean(m["avgs"]),
                "avg_above_base_share": statistics.mean(m["above"]),
                "base": PRODUCT_BASE.get(product, 0),
            }
            for product, m in agg_market.items()
        }

        # ✅ NEW: Aggregate money trajectory
        money_path_agg = {}
        for r in self.results:
            for day, money in r.get("money_path", {}).items():
                money_path_agg.setdefault(day, []).append(money)

        data = {
            "total_games": self.games,
            "total_time": self.total_time,
            "days": self.days,
            "turns": self.turns,
            "wins": wins,
            "losses": losses,
            "ties": ties,
            "win_rate": wins / self.games * 100 if self.games > 0 else 0,
            "avg_score": statistics.mean(our_scores) if our_scores else 0,
            "median_score": statistics.median(our_scores) if our_scores else 0,
            "best_score": max(our_scores) if our_scores else 0,
            "worst_score": min(our_scores) if our_scores else 0,
            "std_dev": statistics.stdev(our_scores) if len(our_scores) > 1 else 0,
            "avg_profit": statistics.mean(profits) if profits else 0,
            "total_profit": sum(profits),
            "best_profit": max(profits) if profits else 0,
            "worst_profit": min(profits) if profits else 0,
            "opponent_avg": statistics.mean(opp_scores) if opp_scores else 0,
            "avg_time": statistics.mean(times) if times else 0,
            "avg_ms_per_step": statistics.mean(ms_per_step) if ms_per_step else 0,
            "top_actions": [{"action": a, "count": c} for a, c in total_actions.most_common(5)],
            "top_crops": [{"crop": c, "count": count} for c, count in total_crops.most_common()],
            "shed_analysis": {
                "avg_peak_usage": statistics.mean([s.get("peak_usage", 0) for s in shed_data]) if shed_data else 0,
                "avg_overflow_count": statistics.mean([s.get("overflow_count", 0) for s in shed_data]) if shed_data else 0,
            },
            # ✅ NEW fields
            "market_prices": market_prices,
            "money_trajectory": {str(day): statistics.mean(vals) for day, vals in money_path_agg.items()},
            "hire_economics": {
                "avg_hires": statistics.mean([r.get("hire_stats", {}).get("total_hires", 0) for r in self.results]) if self.results else 0,
                "avg_cost": statistics.mean([r.get("hire_stats", {}).get("est_cost", 0) for r in self.results]) if self.results else 0,
            },
            "field_utilization": {
                "avg_peak_plants": statistics.mean([r.get("field_stats", {}).get("peak_plants", 0) for r in self.results]) if self.results else 0,
                "avg_peak_animals": statistics.mean([r.get("field_stats", {}).get("peak_animals", 0) for r in self.results]) if self.results else 0,
                "avg_peak_quadrants": statistics.mean([r.get("field_stats", {}).get("peak_quadrants", 0) for r in self.results]) if self.results else 0,
            },
        }
        data["acceptance"] = evaluate_acceptance(data, self.opponent)
        return data


def main():
    """Main entry point. Supports CLI flags for automation:
    --games N --days D --opponent X --keep N --label S --clean
    With no flags, shows the interactive menu.
    """
    import sys

    args = sys.argv[1:]

    def _flag(name, default=None):
        if name in args:
            i = args.index(name)
            if i + 1 < len(args):
                return args[i + 1]
        return default

    if "--clean" in args:
        print("\n" + "=" * 80)
        print("🧹 CLEANUP MODE")
        print("=" * 80)
        cleanup_all_benchmarks()
        return

    if "--suite" in args:
        games = int(_flag("--games", 83))
        days = int(_flag("--days", 30))
        keep = int(_flag("--keep", 1))
        print("\n" + "=" * 80)
        print("🏁 ACCEPTANCE SUITE MODE")
        print("=" * 80)
        print("Opponents: starter (100% wins + $85k+ avg), leader (85%+ wins), wheat (85%+ wins)")
        print(f"Each leg: {games} games x {days} days")
        print("=" * 80)
        ok = run_acceptance_suite(games=games, days=days, keep_last=keep)
        sys.exit(0 if ok else 1)

    if args:
        try:
            games = int(_flag("--games", 17))
            days = int(_flag("--days", 30))
            opponent = _flag("--opponent", "starter")
            keep = int(_flag("--keep", 1))
            label = _flag("--label", "CLI")
            turns = days * 24
            print(f"\n📊 Running: {label} ({days} days, {games} games) vs {opponent}")
            runner = AdvancedBenchmarkRunner(games=games, turns=turns, opponent=opponent, label=label)
            runner.run(keep_last=keep)
            return
        except (TypeError, ValueError) as e:
            print(f"Invalid CLI flags: {e}. Falling back to menu.")

    print("\n" + "=" * 80)
    print("🔧 KAGGRICULTURE BENCHMARK TOOL")
    print("=" * 80)
    print("\nSelect benchmark type:")
    print("1. Early Game (10 days, 50 games) ~55 seconds")
    print("2. Mid Game (15 days, 33 games) ~55 seconds")
    print("3. Production (20 days, 25 games) ~55 seconds")
    print("4. Late Game (25 days, 20 games) ~55 seconds")
    print("5. Full Game (30 days, 17 games) ~57 seconds")
    print("6. Stability Test (30 days, 33 games) ~1.8 minutes")
    print("7. Deep Stability (30 days, 83 games) ~4.6 minutes")
    print("8. Cleanup only (delete all old benchmark files)")

    choice = input("\nEnter choice (1-8): ").strip()

    if choice == "8":
        cleanup_all_benchmarks()
        return

    options = {
        "1": (10, 50, "Early"),
        "2": (15, 33, "Mid"),
        "3": (20, 25, "Production"),
        "4": (25, 20, "Late"),
        "5": (30, 17, "Full"),
        "6": (30, 33, "Stability"),
        "7": (30, 83, "Deep Stability"),
    }

    if choice in options:
        days, games, label = options[choice]
        turns = days * 24
        total_turns = games * turns
        estimated_time = total_turns * 0.00462

        print(f"\n📊 Running: {label}")
        print(f"   Days: {days}, Games: {games}, Total Turns: {total_turns:,}")
        print(f"   Estimated time: ~{estimated_time:.1f} seconds ({estimated_time/60:.1f} minutes)")
        print("-" * 40)

        runner = AdvancedBenchmarkRunner(games=games, turns=turns, opponent="starter", label=label)
        runner.run()
    else:
        print(f"Invalid choice. Running default (30 days, 20 games)...")
        runner = AdvancedBenchmarkRunner(games=20, turns=720, opponent="starter", label="Default")
        runner.run()


if __name__ == "__main__":
    main()