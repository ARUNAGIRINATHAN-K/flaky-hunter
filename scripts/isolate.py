#!/usr/bin/env python3
"""Bisect test-order dependency.
Usage: python3 isolate.py --test "tests/test_a.py::test_target" --suite "pytest tests/ -q"
Strategy: run target alone -> run full suite -> binary-search predecessors that trigger failure.
"""
import argparse
p = argparse.ArgumentParser()
p.add_argument("--test", required=True)
p.add_argument("--suite", required=True)
p.add_argument("--runs", type=int, default=3)
args = p.parse_args()
print(f"[isolate] Target: {args.test}")
print(f"[isolate] Step 1: Run target alone {args.runs}x (use your runner's exact syntax).")
print(f"[isolate] Step 2: Run full suite: {args.suite}")
print("[isolate] Step 3: If alone=PASS but suite=FAIL, bisect: run target + first half, then target + second half, recurse.")
print("[isolate] Tip pytest: --collect-only to list tests, then pytest <half> + <target> -q")
print("[isolate] Tip jest: --listTests, then run subsets with --runInBand")
