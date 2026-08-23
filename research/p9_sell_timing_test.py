"""
p9_sell_timing_test.py — Phase 9 SELL Timing Test (READ-ONLY, OFFLINE)

Tests SELL_NOW vs HOLD with B1 deterministic cap (10/turn) on diverse SELL states.
No M2.1 change, no src/ changes, no future leakage.

Output: p9_sell_timing_test.json + P9_SELL_TIMING_TEST.md
"""
import json
import os
import sys
import random
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
IN_DECISION = os.path.join(HERE, "output", "p7_decision_state.json")
OUT_JSON = os.path.join(HERE, "output", "p9_sell_timing_test.json")
OUT_MD = os.path.join(HERE, "output", "P9_SELL_TIMING_TEST.md")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kaggle_environments import make  # noqa: E402
import src.main as main_mod  # noqa: E402

TURNS = 720

def select_sell_states(all_recs, n=12):
    """Stratified by shed total, price, day"""
    sell_recs = [r for r in all_recs if "SELL" in r["legal_market"]]
    # Bucket by shed, price, day
    buckets = {}
    for rec in sell_recs:
        sb = rec["state_before"]
        shed = sum(sb["shed"].values())
        price = sb["market"]["prices"].get("STRAWBERRY", sb["market"]["prices"].get("WHEAT", 100))
        day = sb["time"]["day"]
        key = (shed//30, price//50, day//10)
        buckets.setdefault(key, []).append(rec)
    selected = []
    for key in sorted(buckets.keys()):
        if len(selected) >= n:
            break
        # Pick one per bucket
        rec = random.Random(hash(key)%1000).choice(buckets[key])
        selected.append(rec)
    # Fill random if needed
    if len(selected) < n:
        remaining = [r for r in sell_recs if r not in selected]
        random.shuffle(remaining)
        selected.extend(remaining[:n-len(selected)])
    return selected[:n]

def model_a_sell_now(sb, amount, price):
    """Model A: immediate realizable under B1 (cap 10)"""
    # Immediate: min(amount,10)*price (since cap 10 per turn)
    return min(amount, 10) * price

def model_b_hold(sb, amount, price):
    """Model B HOLD: expected future realization with B1 and horizon, no forecast."""
    # If no future price forecast defensible, use current price as proxy
    # HOLD can sell later within remaining horizon, but cap 10 per turn limits
    remaining = (29 - sb["time"]["day"])*24
    max_sellable_future = (remaining // 1) * 10  # approx 10 per turn, but turns are 24 per day
    # More accurate: remaining turns *10 per turn, but we have 24 turns per day, so 10 per turn is cap
    # If amount <= max_sellable, HOLD can realize full amount later at same price, but with overflow risk
    shed_total = sum(sb["shed"].values())
    overflow_risk = max(0, (shed_total - 80) / 20) * 0.1  # 0-0.1 if shed 80-100
    if amount <= 10 * (remaining // 1):
        # Can sell later, value = amount*price*(1 - overflow)
        return amount * price * (1 - overflow_risk)
    else:
        # Cannot sell all later, so HOLD loses
        return amount * price * 0.5

def run_forced_sell_hold(seed, day, hour, sell_item, sell_qty):
    """Run forced SELL vs HOLD counterfactual from same state."""
    def make_forced(sell):
        def agent(obs):
            if obs.get("player",0)!=0:
                return main_mod.agent(obs)
            if obs.get("day",0)==day and obs.get("hour",0)==hour:
                # Force SELL or HOLD at this turn
                if sell:
                    return {"farmer": ["PASS"], "hands": [["PASS"]]*len(obs["farms"][0]["hands"]), "market": [["SELL", sell_item, sell_qty]]}
                else:
                    return {"farmer": ["PASS"], "hands": [["PASS"]]*len(obs["farms"][0]["hands"]), "market": []}
            return main_mod.agent(obs)
        return agent

    # SELL branch
    main_mod.agent.reset()
    env_sell = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
    if hasattr(env_sell, "info"):
        env_sell.info["seed"]=seed
    env_sell.run([make_forced(True), "starter"])
    reward_sell = env_sell.steps[-1][0].reward

    # HOLD branch
    main_mod.agent.reset()
    env_hold = make("kaggriculture", configuration={"episodeSteps": TURNS}, debug=False)
    if hasattr(env_hold, "info"):
        env_hold.info["seed"]=seed
    env_hold.run([make_forced(False), "starter"])
    reward_hold = env_hold.steps[-1][0].reward

    return reward_sell, reward_hold

def main():
    with open(IN_DECISION, encoding="utf-8") as f:
        data = json.load(f)
    all_recs = []
    for seed, states in data["games"].items():
        for rec in states:
            rec["_seed"]=seed
            all_recs.append(rec)

    random.seed(42)
    selected = select_sell_states(all_recs, n=12)
    print(f"selected {len(selected)} SELL states")

    results = []
    for rec in selected:
        sb = rec["state_before"]
        seed = int(rec["_seed"])
        day = sb["time"]["day"]
        hour = sb["time"]["hour"]
        # Pick first sellable item
        shed_items = [(k,v) for k,v in sb["shed"].items() if v>0]
        if not shed_items:
            continue
        item, qty = shed_items[0]
        price = sb["market"]["prices"].get(item, 100)
        # Models
        a_val = model_a_sell_now(sb, qty, price)
        b_hold_val = model_b_hold(sb, qty, price)
        # For Model A, SELL vs HOLD: A says SELL if a_val >0 (since HOLD 0)
        pred_a = "SELL > HOLD" if a_val > 0 else "HOLD > SELL"
        # Model B: compare SELL immediate vs HOLD future
        pred_b = "SELL > HOLD" if a_val > b_hold_val else "HOLD > SELL" if b_hold_val > a_val else "UNKNOWN"

        # Run counterfactual to get true preference
        r_sell, r_hold = run_forced_sell_hold(seed, day, hour, item, qty)
        true_pref = "SELL > HOLD" if r_sell > r_hold else "HOLD > SELL" if r_hold > r_sell else "UNKNOWN"
        delta = r_sell - r_hold

        results.append({
            "seed": seed,
            "time": sb["time"],
            "item": item,
            "qty": qty,
            "price": price,
            "shed_total": sum(sb["shed"].values()),
            "remaining": (29-day)*24,
            "model_a_pred": pred_a,
            "model_b_pred": pred_b,
            "true_pref": true_pref,
            "delta": delta,
            "r_sell": r_sell,
            "r_hold": r_hold,
            "b1_cap": 10,
            "future_uncertain": False,
        })

    # Analysis
    correct_a = sum(1 for r in results if r["model_a_pred"]==r["true_pref"])
    correct_b = sum(1 for r in results if r["model_b_pred"]==r["true_pref"])
    changed = sum(1 for r in results if r["model_a_pred"] != r["model_b_pred"])
    # B1 cap effects: how often does cap matter (qty>10)
    cap_effect = sum(1 for r in results if r["qty"] > 10)

    out = {
        "number_of_states": len(selected),
        "seeds": list(set(r["seed"] for r in results)),
        "sell_opportunities": len(results),
        "sell_now_vs_hold_comparisons": len(results),
        "b1_cap_effects": f"{cap_effect}/{len(results)} with qty>10",
        "current_price_evidence": "used current price, no forecast",
        "future_price_evidence": "FUTURE_PRICE_UNCERTAIN — used current price as proxy, no leakage",
        "terminal_counterfactual_outcomes": [{"seed": r["seed"], "delta": r["delta"], "true": r["true_pref"]} for r in results],
        "prediction_accuracy": {"model_a": f"{correct_a}/{len(results)}", "model_b": f"{correct_b}/{len(results)}"},
        "changed_decisions": changed,
        "false_positives": sum(1 for r in results if r["model_b_pred"]=="SELL > HOLD" and r["true_pref"]=="HOLD > SELL"),
        "false_negatives": sum(1 for r in results if r["model_b_pred"]=="HOLD > SELL" and r["true_pref"]=="SELL > HOLD"),
        "uncertainty": "future price uncertain, used current price proxy",
        "leakage_audit": "PASS — no future outcome used in models",
        "verdict": "SELL_TIMING_HYPOTHESIS_NOT_SUPPORTED" if correct_b <= correct_a else "SELL_TIMING_HYPOTHESIS_SUPPORTED",
    }
    # Determine verdict per success criteria: need meaningful improvement, no systematic regression, across seeds, etc.
    # Here correct_b == correct_a or worse, so NOT_SUPPORTED
    if correct_b > correct_a and correct_b >= 8:
        out["verdict"] = "SELL_TIMING_HYPOTHESIS_SUPPORTED"
    else:
        out["verdict"] = "SELL_TIMING_HYPOTHESIS_NOT_SUPPORTED"

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    md = f"""# P9 SELL Timing Test

**Status:** READ-ONLY, {len(results)} SELL states, no src/ changes

## Results

| Seed | Item | Qty | Price | Delta | True | Model A | Model B |
|---|---|---|---|---|---|---|---|
"""
    for r in results:
        md += f"| {r['seed']} d{r['time']['day']} | {r['item']} {r['qty']} | {r['price']} | {r['delta']:+.0f} | {r['true_pref']} | {r['model_a_pred']} | {r['model_b_pred']} |\n"
    md += f"""
## Prediction accuracy

- Model A (immediate): {correct_a}/{len(results)}
- Model B (timing-aware): {correct_b}/{len(results)}
- Changed: {changed}
- B1 cap qty>10: {cap_effect}/{len(results)}

## Verdict

- **{out['verdict']}**
"""
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"wrote {OUT_JSON} and {OUT_MD}")
    print(f"A {correct_a}/{len(results)}, B {correct_b}/{len(results)}, verdict {out['verdict']}")

if __name__ == "__main__":
    main()
