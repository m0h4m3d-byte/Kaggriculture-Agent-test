"""JOURNALED decisive probe — settles WHERE runtime pricing really flows.

Both arms use a counting/journaling wrapper installed on the live module
global `market_price` (the exact symbol used by interpreter call-sites):
  arm A: wraps the STOCK implementation
  arm B: esp.activate() first, wrapper wraps the SERVER implementation

Printed per arm: final money, call count, unique items priced, max EGG,
journal checksum, and FIRST index where arm journals diverge.

    python tools/probe_journal.py 5
"""
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 5


def run_arm(activate_patch):
    import kaggle_environments.envs.kaggriculture.kaggriculture as K
    import src.main as mm

    mm.agent.reset()
    if activate_patch:
        import engine_server_patch as esp
        esp.activate()

    journal = []
    inner = K.market_price

    def wrapped(item, inventory, params=None):
        r = inner(item, inventory, params)
        try:
            journal.append((str(item), int(inventory), int(r)))
        except Exception:
            pass
        return r

    K.market_price = wrapped
    try:
        from kaggle_environments import make
        env = make("kaggriculture",
                   configuration={"episodeSteps": 720, "seed": SEED}, debug=False)
        if hasattr(env, "info"):
            env.info["seed"] = SEED
        for _ in env.run([mm.agent_function, "starter"]):
            pass
        money = int(env.steps[-1][0].reward or 0)
    finally:
        K.market_price = inner
        if activate_patch:
            import engine_server_patch as esp2
            esp2.deactivate()

    blob = repr(journal).encode()
    digest = hashlib.sha1(blob).hexdigest()[:10]
    eggs = [r for (it, _inv, r) in journal if it == "EGG"]
    items = sorted({it for (it, _i, _r) in journal})
    return {"money": money, "calls": len(journal), "items": items,
            "max_egg": max(eggs) if eggs else None,
            "sha1": digest, "journal": journal}


if __name__ == "__main__":
    a = run_arm(False)
    b = run_arm(True)
    for tag, r in (("STOCK ", a), ("SERVER", b)):
        print(f"{tag}: money={r['money']:>8,} calls={r['calls']} "
              f"max_EGG={r['max_egg']} sha1={r['sha1']}")
        print("   items priced:", ",".join(r["items"]))
    j_a, j_b = a["journal"], b["journal"]
    n = min(len(j_a), len(j_b))
    div = next((i for i in range(n) if j_a[i] != j_b[i]), None)
    print("len_equal:", len(j_a) == len(j_b), "| first_divergence_idx:", div)
    if div is not None:
        lo = max(0, div - 2)
        print("  A[", lo, ":", div + 3, "]=", j_a[lo:div + 3])
        print("  B[", lo, ":", div + 3, "]=", j_b[lo:div + 3])
    print("VERDICT:", "IDENTICAL TRAJECTORY" if (a["sha1"] == b["sha1"]) else "TRAJECTORIES DIFFER")