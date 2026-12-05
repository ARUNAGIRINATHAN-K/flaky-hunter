#!/usr/bin/env python3
"""Classify CI log -> flaky archetype. Usage: python3 classify.py < log.txt  OR  python3 classify.py log.txt"""
import sys, re
text = open(sys.argv[1]).read() if len(sys.argv) > 1 else sys.stdin.read()
t = text.lower()
rules = [
    ("Time / Timezone", ["timezone","dst","midnight","date","expired","utc"]),
    ("Async / Race", ["timeout","timed out","await","promise","race","sleep","event loop","webhook","not yet"]),
    ("Test Order / Shared State", ["already exists","duplicate","unique constraint","leftover","dirty","order","depends","state"]),
    ("Randomness / Seed", ["random","seed","shuffle","uuid","hash","ordering","non-deterministic"]),
    ("Network / External", ["connection","econnreset","502","503","dns","socket","network","rate limit","429"]),
    ("Resource Leak / Port", ["address already in use","port","too many open files","no space","leak","out of memory"]),
    ("UI Timing", ["element not found","stale","detached","playwright","cypress","locator","visible","animation"]),
]
scores = [(name, sum(1 for pat in pats if re.search(pat, t))) for name, pats in rules]
scores.sort(key=lambda x: -x[1])
print(f"Top archetype: {scores[0][0]} (score {scores[0][1]})")
for n,s in scores: print(f"  {n}: {s}")
print("See references/archetypes.md for checklist for top archetype.")
