"""
analyze_wh_splits.py - post-hoc corrected attribution over existing traces.

Splits measured yield deficits into causally distinct buckets (fixes two
classification biases found in the first pass):
  A) PREREADY_WATER_STARVATION: unwatered bonus-window days that fall BEFORE
     the crop's ready age (melon ages 6..9 etc.). Pure WATER-priority loss:
     the planner emits WATER there and loses the hand to contention.
  B) READY_STANDING_DEFICIT: window days at/after ready age where the tile
     stood unharvested AND unwatered. Policy never waters a ready tile
     (collect_jobs: `if ready: HARVEST elif not watered: WATER`), so this
     loss requires BOTH a delayed harvest AND no watering - joint
     HARVEST-timing x watering-policy bucket, NOT water-ordering alone.
  C) WEED_DEATH: disappearance with last yield_units==0 (env refuses
     HARVEST at yu<=0, so a 0-unit vanish is a death). Loss = seed cost.
Reads research/output/wh_seed{S}_trace.json summaries only.
Writes research/output/wh_split_accounting.json and prints a table.
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
SEEDS = (6, 12, 15, 17)
FY = {"WHEAT": 2, "CARROT": 2, "TOMATO": 8, "STRAWBERRY": 10, "MELON": 10}
WS = {"WHEAT": 2, "CARROT": 2, "TOMATO": 4, "STRAWBERRY": 5, "MELON": 6}
MYD = {"WHEAT": 4, "CARROT": 3, "TOMATO": 8, "STRAWBERRY": 10, "MELON": 12}
SEED_COST = {"WHEAT": 10, "CARROT": 20, "TOMATO": 50,
             "STRAWBERRY": 100, "MELON": 80}


def split_tile(t):
    """Return dict with corrected buckets for one tile entry."""
    crop = t["tile"].split(":")[1].split("@")[0]
    age_h = t.get("harvest_age")
    uwd = t.get("unwatered_window_days") or []
    if t.get("fate") == "weed_death" or (
            t.get("fate") == "harvested" and t.get("harvested_units", 0) == 0
            and age_h is not None):
        # Thirst-death attribution is only clean for NON-ongoing crops:
        # ongoing crops have a natural max_lifespan expiry that also ends
        # at yield_units==0. Non-ongoing crops have no lifespan mechanic,
        # so a 0-unit vanish there can ONLY be a thirst death.
        ongoing = crop in ("TOMATO", "STRAWBERRY")
        return {"bucket": "weed_death" if not ongoing else "lifecycle_eol",
                "crop": crop,
                "value": 0 if ongoing else SEED_COST.get(crop, 0),
                "units": 0, "price": t.get("price_at_ref")}
    if age_h is None:
        return {"bucket": "alive_eog", "crop": crop, "value": 0,
                "units": 0, "price": t.get("price_at_ref")}
    planted_age_of_uwd = uwd  # stored as absolute days; convert to ages below
    # unwatered_window_days were recorded as absolute day numbers; ages need
    # planted day, which is embedded in the tile label 'x,y:CROP@dN'
    planted = int(t["tile"].split("@d")[1])
    ages = [d - planted for d in planted_age_of_uwd]
    price = t.get("price_at_ref") or 0
    pre = [a for a in ages if WS[crop] <= a < FY[crop]]
    ready_standing = [a for a in ages if FY[crop] <= a <= MYD[crop]
                      and a < age_h]
    cap_headroom = max(0, _MAXY[crop] - t.get("harvested_units", 0))
    pre_v = min(len(pre), cap_headroom)
    rs_v = min(len(ready_standing), max(0, cap_headroom - pre_v))
    return {
        "bucket": "split", "crop": crop,
        "preready_units": pre_v, "preready_value": pre_v * price,
        "ready_standing_units": rs_v, "ready_standing_value": rs_v * price,
        "value": pre_v * price + rs_v * price,
        "units": pre_v + rs_v, "price": price,
    }


_MAXY = {"WHEAT": 6, "CARROT": 4, "TOMATO": 4, "STRAWBERRY": 4, "MELON": 6}


def main():
    rows = []
    for s in SEEDS:
        with open(os.path.join(OUT, f"wh_seed{s}_trace.json")) as f:
            j = json.load(f)
        acc = {"seed": s, "reward": j["reward"],
               "weed_deaths": 0, "death_value": 0,
               "preready_units": 0, "preready_value": 0.0,
               "ready_standing_units": 0, "ready_standing_value": 0.0,
               "deficit_tiles": 0}
        for t in j["tiles"]:
            r = split_tile(t)
            if r["bucket"] == "weed_death":
                acc["weed_deaths"] += 1
                acc["death_value"] += r["value"]
            elif r["bucket"] == "split":
                if r["units"] > 0:
                    acc["deficit_tiles"] += 1
                acc["preready_units"] += r["preready_units"]
                acc["preready_value"] += r["preready_value"]
                acc["ready_standing_units"] += r["ready_standing_units"]
                acc["ready_standing_value"] += r["ready_standing_value"]
        acc["water_only_value"] = acc["preready_value"]
        acc["joint_value"] = acc["ready_standing_value"]
        rows.append(acc)
        print(json.dumps(acc))
    with open(os.path.join(OUT, "wh_split_accounting.json"), "w") as f:
        json.dump(rows, f, indent=1)


if __name__ == "__main__":
    main()
