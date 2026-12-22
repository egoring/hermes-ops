#!/usr/bin/env python3
"""Fleet log sweep (read-only): WARNING/ERROR/Traceback lines since a date, per file, grouped by a
normalized message (numbers/ids stripped) with first~last time.

  python3 log_audit.py 2026-12-16 [--top 6]

Untimestamped lines (traceback bodies) inherit the previous line's timestamp, so old tracebacks are
not counted as new. Files untouched since the date are skipped.
"""
import argparse
import collections
import datetime as dt
import glob
import os
import re

ap = argparse.ArgumentParser()
ap.add_argument("since", help="YYYY-MM-DD (local)")
ap.add_argument("--top", type=int, default=6)
a = ap.parse_args()

H = os.path.expanduser("~/.hermes")
since_ts = dt.datetime.fromisoformat(a.since).timestamp()
files = (glob.glob(f"{H}/logs/*.log") + glob.glob(f"{H}/profiles/*/logs/*.log")
         + glob.glob(os.path.expanduser("~/Library/Logs/hermes-hub-*.log")))
TS = re.compile(r"^\[?(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d)")
LVL = re.compile(r"\b(CRITICAL|ERROR|WARNING|Traceback)\b")


def norm(s: str) -> str:
    s = re.sub(r"^\[?\d{4}-\d\d-\d\d[ T][\d:,.]+\]?\s*", "", s)
    s = re.sub(r"\b\d{6,}\b", "<n>", s)
    s = re.sub(r"\b(t_|local-|proc_)[0-9a-f]{6,}\w*", r"\1<id>", s)
    s = re.sub(r"\b\d{8}_\d{6}_[0-9a-f]+\b", "<sess>", s)
    s = re.sub(r"\b[0-9a-f]{12,}\b", "<hex>", s)
    s = re.sub(r"\d+(\.\d+)?", "#", s)
    return s.strip()[:150]


for f in sorted(set(files)):
    if os.path.getmtime(f) < since_ts:
        continue
    lv, msgs, first, last, cur = collections.Counter(), collections.Counter(), {}, {}, None
    for line in open(f, errors="ignore"):
        m = TS.match(line)
        if m:
            cur = f"{m.group(1)} {m.group(2)}"
        if not cur or cur[:10] < a.since:
            continue
        lm = LVL.search(line[:80])  # level sits near the start; deeper hits are message text
        if not lm:
            continue
        k = (lm.group(1), norm(line))
        lv[lm.group(1)] += 1
        msgs[k] += 1
        first.setdefault(k, cur)
        last[k] = cur
    if not lv:
        continue
    print(f"\n## {f.replace(H, '~/.hermes')}  {dict(lv)}")
    for (lvl, s), n in msgs.most_common(a.top):
        print(f"  {n:5d} {lvl[:4]} [{first[(lvl, s)]} ~ {last[(lvl, s)]}] {s}")
