#!/usr/bin/env python3
"""
Which build of the project is on disk, and does every file match it?

    make verify-build        (or: python3 scripts/verify-build.py)

Every zip carries BUILD.txt (when and what it is) and SHA256SUMS (a fingerprint
of every shipped file). This compares your folder against that fingerprint:

  matches  - the file is exactly as shipped
  differs  - not the shipped version: either a stale file from an older zip that
             didn't get replaced, or something you edited on purpose
  missing  - a shipped file isn't there (a partial extraction)

Your own files (.env, node_modules, anything not in the zip) are never judged.
Standard library only. Exit code 0 only if every shipped file matches.
"""
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    build = os.path.join(ROOT, "BUILD.txt")
    sums = os.path.join(ROOT, "SHA256SUMS")
    if not (os.path.exists(build) and os.path.exists(sums)):
        print("No BUILD.txt / SHA256SUMS here: this folder wasn't made from a build that\n"
              "includes them (an older zip). Extract the newest sojip.zip over it, then retry.")
        return 2
    print(open(build, encoding="utf-8").read().rstrip(), "\n")

    differs, missing, ok = [], [], 0
    with open(sums, encoding="utf-8") as f:
        for line in f:
            digest, _, rel = line.rstrip("\n").partition("  ")
            if not rel:
                continue
            path = os.path.join(ROOT, rel)
            if not os.path.isfile(path):
                missing.append(rel)
            elif sha256(path) != digest:
                differs.append(rel)
            else:
                ok += 1

    total = ok + len(differs) + len(missing)
    print(f"{ok} of {total} shipped files match this build exactly.")
    for title, items in (("DIFFER from this build", differs), ("MISSING", missing)):
        if items:
            print(f"\n{len(items)} {title}:")
            for rel in items[:20]:
                print(f"  - {rel}")
            if len(items) > 20:
                print(f"  ... and {len(items) - 20} more")
    if differs:
        print("\nA file that differs is either stale (from an older zip that wasn't extracted over\n"
              "it) or something you changed on purpose. Re-extracting the zip restores it.")
    return 0 if not (differs or missing) else 1


if __name__ == "__main__":
    sys.exit(main())
