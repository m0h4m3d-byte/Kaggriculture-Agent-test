#!/usr/bin/env python
"""Architecture map: one-shot read-only measurements of the working tree.
Writes tools/out/_arch_map.txt. No file is modified (Rule 9 respected)."""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
OUT = os.path.join("tools", "out", "_arch_map.txt")

lines = []


def w(s=""):
    lines.append(str(s))


def git(args):
    try:
        return subprocess.run(["git"] + args, capture_output=True, text=True,
                              timeout=30).stdout.strip()
    except Exception as e:
        return f"<git error: {e}>"


# --- git state ---
w("=== GIT ===")
w("HEAD: " + git(["rev-parse", "--short", "HEAD"]))
w("AHEAD_OF_ORIGIN: " + git(["rev-list", "--count", "origin/main..HEAD"]))
st = git(["status", "--short"])
w("STATUS_DIRTY:" if st else "STATUS:CLEAN")
if st:
    w(st)

# --- sizes ---
w()
w("=== SIZES (src/*.py, main.py, tests/*.py) ===")
for d in ("src", "tests"):
    for f in sorted(os.listdir(d)):
        if f.endswith(".py"):
            p = os.path.join(d, f)
            try:
                n = sum(1 for _ in open(p, encoding="utf-8", errors="replace"))
                w(f"{p}={n}")
            except Exception as e:
                w(f"{p}=<err {e}>")
for f in ("main.py",):
    w(f"{f}=" + str(sum(1 for _ in open(f, encoding="utf-8", errors="replace"))))

# --- dependency graph ---
w()
w("=== DEP GRAPH (imports in src + main.py) ===")
files = {"main.py"}
for f in sorted(os.listdir("src")):
    if f.endswith(".py"):
        files.add(os.path.join("src", f))
for p in sorted(files):
    try:
        txt = open(p, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    deps = sorted(set(re.findall(r"^\s*(?:from|import)\s+([\w\.]+)",
                                 txt, re.M)))
    internal = [d for d in deps if d in
                {"economy", "planner", "strategy", "decision_engine",
                 "constants", "navigation", "gamestate", "actions", "task"}
                or d.startswith("src.")]
    ext = [d for d in deps if d not in internal]
    w(f"{p} -> internal={internal or '-'} | external={ext or '-'}")

# --- flag inventory ---
w()
w("=== FLAGS UNIQUE (KAGG_* read in src/main.py) ===")
flags = {}
for p in sorted(files):
    try:
        txt = open(p, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    for m in re.findall(r"KAGG_[A-Z0-9_]+", txt):
        flags.setdefault(m, set()).add(p)
for k in sorted(flags):
    w(f"{k}: {', '.join(sorted(flags[k]))}")
w(f"TOTAL_FLAGS={len(flags)}")

# --- day-gate duplication ---
w()
w("=== DAY-GATE WRITES (d= var in src) ===")
for p in sorted(f for f in files if f.startswith("src")):
    try:
        txt = open(p, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    hits = [ln.strip() for ln in txt.splitlines()
            if re.search(r"\bd\s*=\s*|DAY|day\s*>=|day\s*<=", ln)
            and not ln.strip().startswith("#")]
    if hits:
        w(f"-- {p} ({len(hits)} hits)")
        for h in hits[:12]:
            w("   " + h[:110])

# --- env reads outside import-time flag blocks ---
w()
w("=== os.environ.get CALLS (src) ===")
for p in sorted(f for f in files if f.startswith("src")):
    try:
        txt = open(p, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    n = len(re.findall(r"os\.environ", txt))
    w(f"{p}: {n}")

# --- entrypoint parity ---
w()
w("=== ENTRYPOINT PARITY ===")
import hashlib
for p in ("main.py", os.path.join("src", "main.py")):
    h = hashlib.md5(open(p, "rb").read()).hexdigest()[:12]
    w(f"{p}: md5={h}")

# --- test suite ---
w()
w("=== TEST SUITE ===")
r = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q",
                    "--no-header"], capture_output=True, text=True,
                   timeout=300)
tail = (r.stdout or "").strip().splitlines()[-3:]
for t in tail:
    w(t)
w(f"PYTEST_RC={r.returncode}")

# --- untracked + leftover probe files ---
w()
w("=== UNTRACKED ===")
w(git(["ls-files", "--others", "--exclude-standard"]))

with open(OUT, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
print("WROTE", OUT)
