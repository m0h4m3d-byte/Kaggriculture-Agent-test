"""LADDER DEEP-DIVE: what does LIVE competition have that local sims don't?

User driver: real win rate never exceeded ~60% while local gates show 30/30.
Hypotheses tested over every downloaded replay + fresh local seeds:
  H1 price-path endogeneity : shared market prices react to BOTH players'
                              trades -> ladder price curves diverge from local
                              starter-only curves, mistiming our rules.
  H2 lost actions           : server-side timeouts silently void our turns
                              (empty/missing action stream gaps).
  H3 regime tail            : our score collapses only under specific price
                              regimes absent locally.
Usage: python tools/ladder_deep_dive.py [n_local_seeds=3]
"""
import glob
import json
import os
import sys

sys.path.insert(0, ".")
ROOT = "tools/out/replays_v16"
SNAP_DAYS = (0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 29)
PRODUCTS = ("MILK", "WOOL", "EGG", "WHEAT", "STRAWBERRY", "CARROT", "MELON", "FERTILIZER")


def scan_steps(steps):
    """One pass -> per-day hour-0 snapshots + action-gap stats."""
    snap = {}
    acts_missing = [0, 0]
    mkt_orders = [0, 0]
    last_active = [-1, -1]
    for idx, st in enumerate(steps):
        if not st or len(st) < 2:
            continue
        o0 = (st[0] or {}).get("observation") or {}
        day, hour = o0.get("day", -1), o0.get("hour", -1)
        for p in (0, 1):
            cell = st[p] or {}
            act = cell.get("action")
            if act is None or act == {}:
                acts_missing[p] += 1
            else:
                last_active[p] = idx
                mkt = act.get("market") if isinstance(act, dict) else None
                if mkt:
                    mkt_orders[p] += len(mkt)
        if hour == 0 and day in SNAP_DAYS:
            prices = ((o0.get("market") or {}).get("prices")) or {}
            mon = []
            for p in (0, 1):
                op = ((st[p] or {}).get("observation") or {})
                farms = op.get("farms")
                pl = op.get("player")
                me = {}
                try:
                    if isinstance(farms, list) and isinstance(pl, int) and pl < len(farms):
                        me = farms[pl] or {}
                    elif isinstance(farms, dict):
                        me = farms.get(pl, {}) or {}
                except Exception:
                    me = {}
                mon.append(me.get("money") if isinstance(me, dict) else None)
            snap[day] = {"prices": dict(prices), "money": mon}
    return snap, acts_missing, mkt_orders, last_active


def identify_us(data, ep_id):
    """Our seat = final reward matching harvest.csv 'our_money' for this id."""
    known = {"99357053": 61810.0, "99359344": 76295.0, "99363926": 23528.0,
             "99589291": 16085.0, "99659943": 25728.0}
    r = data.get("rewards") or [None, None]
    target = known.get(str(ep_id))
    if target is None:
        return 0
    return 0 if abs((r[0] or 0) - target) < abs((r[1] or 0) - target) else 1


def main():
    n_local = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 3
    out = open("tools/out/_deep_dive.txt", "w", encoding="utf-8")

    def P(*a):
        print(*a)
        print(*a, file=out)

    P("=" * 100)
    P("PART A - LADDER REPLAYS (per-game forensics)")
    P("=" * 100)
    price_spread = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "episode-*-replay.json"))):
        ep_id = os.path.basename(path).split("-")[1]
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        us = identify_us(data, ep_id)
        snap, miss, mkt, last_act = scan_steps(data.get("steps") or [])
        rew = data.get("rewards") or [0, 0]
        status = data.get("statuses") or ["?", "?"]
        P(f"\n--- episode {ep_id} | us=seat{us} rewards={rew} statuses={status}")
        P(f"    market orders ours={mkt[us]} theirs={mkt[1-us]} | "
          f"missing-action ours={miss[us]}/{len(data.get('steps') or [])} "
          f"theirs={miss[1-us]} | last-active-step ours={last_act[us]} theirs={last_act[1-us]}")
        row = [f"d{d}:${int(round(snap[d]['money'][us])):,}"
               for d in SNAP_DAYS if d in snap]
        P("    our money curve: " + " ".join(row))
        for d in SNAP_DAYS:
            if d in snap:
                pr = snap[d]["prices"]
                P(f"      d{d:>2} MILK/MELON/WHEAT: "
                  f"{pr.get('MILK')}/{pr.get('MELON')}/{pr.get('WHEAT')}")
                for prod, val in pr.items():
                    try:
                        price_spread.setdefault((prod, d), []).append(float(val))
                    except (TypeError, ValueError):
                        pass

    P("\n" + "=" * 100)
    P("PART B - LADDER CROSS-GAME PRICE SPREAD (min-max at same day)")
    P("=" * 100)
    for prod in PRODUCTS:
        cells = [f"d{d}:{min(v):.0f}-{max(v):.0f}"
                 for d in SNAP_DAYS if (v := price_spread.get((prod, d)))]
        if cells:
            P(f"{prod:>11}: " + "  ".join(cells))

    P("\n" + "=" * 100)
    P(f"PART C - LOCAL CONTROL ({n_local} seeds vs STARTER)")
    P("=" * 100)
    from kaggle_environments import make
    import src.main as mm
    loc_price = {}
    for seed in range(1, n_local + 1):
        mm.agent.reset()
        env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed},
                   debug=False)
        if hasattr(env, "info"):
            env.info["seed"] = seed
        env.run([mm.agent_function, "starter"])
        snap, miss, mkt, last_act = scan_steps(env.steps)
        rew = [env.steps[-1][0].reward, env.steps[-1][1].reward]
        P(f"\n--- local seed {seed} rewards={rew} missing-action ours={miss[0]}")
        row = []
        for d in SNAP_DAYS:
            if d in snap:
                row.append(f"d{d}:${int(round(snap[d]['money'][0])):,}")
                for prod, val in snap[d]["prices"].items():
                    try:
                        loc_price.setdefault((prod, d), []).append(float(val))
                    except (TypeError, ValueError):
                        pass
        P("    our money curve: " + " ".join(row))

    P("\n" + "=" * 100)
    P("PART D - VERDICT: ladder band vs local band (outside = ladder prices")
    P("the local regime NEVER produces -> rules tuned on local misfire live)")
    P("=" * 100)
    for prod in PRODUCTS:
        rows = []
        for d in SNAP_DAYS:
            lv = price_spread.get((prod, d)) or []
            cv = loc_price.get((prod, d)) or []
            if lv and cv:
                outside = sum(1 for v in lv if v < min(cv) or v > max(cv))
                rows.append(f"d{d}[{min(lv):.0f}-{max(lv):.0f}|"
                            f"L:{min(cv):.0f}-{max(cv):.0f}|out:{outside}/{len(lv)}]")
        if rows:
            P(f"{prod:>11}:")
            for x in rows:
                P("              " + x)
    out.close()
    print("\ndone -> tools/out/_deep_dive.txt")


if __name__ == "__main__":
    main()

