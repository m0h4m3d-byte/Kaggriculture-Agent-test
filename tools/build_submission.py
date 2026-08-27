#!/usr/bin/env python3
"""Build the Kaggle submission tarball from the unified production sources.

Layout mirrors the proven v15_fixed artifact exactly: main.py at the archive
root plus the seven live src/ modules (no src/__init__.py - the shipped agent
ran as a PEP-420 namespace package on Kaggle, and we keep byte-level layout
parity with an artifact the platform already accepted).
(2026-08-25 audit: dead orphan modules src/actions.py + src/task.py were
dropped from MEMBERS and deleted from the tree - zero importers repo-wide.)

Safety pins:
  * REFUSES to build unless main.py is byte-identical to src/main.py
    (the exact drift that silently killed V2A in v15_fixed).
  * Emits <out>_SHA256SUMS.txt next to the tarball: line 1 hashes the
    tarball itself; the rest hash each member source - verify after every
    upload.

Usage:
    python tools/build_submission.py                     # default output
    python tools/build_submission.py --out submissions/vX.tar.gz
"""
import argparse
import hashlib
import os
import tarfile

MEMBERS = [
    "main.py",
    "src/constants.py",
    "src/decision_engine.py",
    "src/economy.py",
    "src/gamestate.py",
    "src/main.py",
    "src/navigation.py",
    "src/planner.py",
    "src/strategy.py",
]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="submissions/v16_unified.tar.gz")
    args = ap.parse_args()

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(root)

    if sha256_file("main.py") != sha256_file("src/main.py"):
        raise SystemExit("REFUSING TO BUILD: main.py != src/main.py - "
                         "entrypoint drift detected (see "
                         "tests/test_entrypoint_parity.py)")
    for m in MEMBERS:
        if not os.path.isfile(m):
            raise SystemExit(f"REFUSING TO BUILD: missing member {m}")

    with tarfile.open(args.out, "w:gz") as tf:
        for m in MEMBERS:
            tf.add(m, arcname=m)

    lines = [sha256_file(args.out) + "  " + args.out.replace(os.sep, "/")]
    lines += [sha256_file(m) + "  " + m for m in MEMBERS]
    sums_path = args.out[: -len(".tar.gz")] + "_SHA256SUMS.txt"
    with open(sums_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    print(f"BUILT {args.out} ({os.path.getsize(args.out):,} bytes) "
          f"+ {sums_path}", flush=True)
    print("TARBALL_SHA256=" + lines[0].split("  ")[0], flush=True)


if __name__ == "__main__":
    main()
