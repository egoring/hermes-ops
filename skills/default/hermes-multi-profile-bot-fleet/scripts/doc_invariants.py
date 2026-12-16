#!/usr/bin/env python3
"""Fact-preservation gate for prose rewrites: git HEAD version vs working copy.

Usage: python3 doc_invariants.py <repo> <file> [<file> ...]   (paths relative to repo)
Must be equal (exit 1 otherwise):
  - fenced code blocks, inline code spans (multiset)
  - numbers outside code (multiset: ints/decimals, so dates/versions/counts are covered)
  - link targets ](...), heading line count, table row count
Prints what disappeared / appeared per category so the rewriter can put facts back.
"""
import collections
import re
import subprocess
import sys


def facts(t: str) -> dict:
    fences = re.findall(r"```.*?```", t, flags=re.S)
    body = re.sub(r"```.*?```", "", t, flags=re.S)
    return {
        "fences": collections.Counter(fences),
        "code": collections.Counter(re.findall(r"`[^`\n]+`", body)),
        "numbers": collections.Counter(re.findall(r"\d+(?:\.\d+)?", re.sub(r"`[^`\n]+`", "", body))),
        "links": collections.Counter(re.findall(r"\]\(([^)]+)\)", body)),
        "headings": sum(1 for l in body.splitlines() if l.startswith("#")),
        "table_rows": sum(1 for l in body.splitlines() if l.lstrip().startswith("|")),
    }


def main() -> int:
    repo, files = sys.argv[1], sys.argv[2:]
    bad = 0
    for f in files:
        old = subprocess.run(["git", "-C", repo, "show", f"HEAD:{f}"], capture_output=True, text=True).stdout
        new = open(f"{repo}/{f}", encoding="utf-8").read()
        a, b = facts(old), facts(new)
        probs = []
        for k in ("fences", "code", "numbers", "links"):
            if a[k] != b[k]:
                probs.append(f"{k}: gone {dict(a[k] - b[k])} / new {dict(b[k] - a[k])}")
        for k in ("headings", "table_rows"):
            if a[k] != b[k]:
                probs.append(f"{k}: {a[k]} -> {b[k]}")
        print(f"{'OK ' if not probs else 'BAD'} {f}  ({len(old)} -> {len(new)} chars)")
        for p in probs:
            print("    ", p[:600])
        bad += bool(probs)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
