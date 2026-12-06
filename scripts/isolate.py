#!/usr/bin/env python3
"""Bisect test-order dependencies.

Default mode prints a 3-step bisection plan without executing commands.
Pass --execute to run bounded pytest isolation and binary-search bisection.

Usage:
  python3 scripts/isolate.py --test "tests/test_a.py::test_target" --suite "pytest tests/ -q"
  python3 scripts/isolate.py --test "tests/test_a.py::test_target" --suite "pytest tests/ -q" --execute
"""
import argparse
import json
import os
import shlex
import subprocess
import sys
from typing import Dict, List, Optional, Tuple


def validate_pytest_command(suite_cmd: str) -> List[str]:
    """Parse suite_cmd safely and verify it invokes pytest."""
    tokens = shlex.split(suite_cmd, posix=(os.name != "nt"))
    if not tokens:
        raise ValueError("Suite command is empty.")
    if tokens[0] == "pytest":
        return tokens
    if len(tokens) >= 3 and tokens[0] in ("python", "python3") and tokens[1] == "-m" and tokens[2] == "pytest":
        return tokens
    raise ValueError(
        "Execution mode only supports pytest commands (e.g. 'pytest tests/ -q' or 'python3 -m pytest tests/')."
    )


def run_cmd(cmd: List[str], timeout: int) -> Tuple[int, str]:
    """Run a command safely without shell=True and return (returncode, output)."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        return proc.returncode, (proc.stdout + "\n" + proc.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, f"Command timed out after {timeout}s: {' '.join(cmd)}"


def collect_pytest_tests(base_cmd: List[str], timeout: int) -> List[str]:
    """Collect node IDs using pytest --collect-only -q while preserving suite flags."""
    exe = base_cmd[:3] if base_cmd[0] in ("python", "python3") else base_cmd[:1]
    collect_cmd = exe + ["--collect-only", "-q"] + base_cmd[len(exe):]
    rc, out = run_cmd(collect_cmd, timeout)
    if rc != 0:
        raise RuntimeError(f"Failed to collect tests (exit {rc}): {out}")
    tests: List[str] = []
    for line in out.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("=", "<", "no tests", "error", "warning")):
            continue
        if "::" in stripped:
            tests.append(stripped)
    return tests


def bisect_predecessors(
    exe: List[str],
    predecessors: List[str],
    target: str,
    timeout: int,
    max_steps: int,
) -> Tuple[List[str], int]:
    """Binary-search predecessors that cause target to fail when run before it."""
    candidates = list(predecessors)
    steps = 0
    while len(candidates) > 1 and steps < max_steps:
        steps += 1
        mid = len(candidates) // 2
        first_half = candidates[:mid]
        second_half = candidates[mid:]

        rc1, _ = run_cmd(exe + ["-q"] + first_half + [target], timeout)
        if rc1 != 0:
            candidates = first_half
            continue

        rc2, _ = run_cmd(exe + ["-q"] + second_half + [target], timeout)
        if rc2 != 0:
            candidates = second_half
            continue

        # Neither half alone triggered the failure; multiple predecessors may be required.
        break
    return candidates, steps


def _extract_suite_options(base_cmd: List[str], exe_len: int) -> List[str]:
    """Extract option flags (and their values) from base_cmd while skipping positional paths."""
    options: List[str] = []
    tokens = base_cmd[exe_len:]
    i = 0
    value_flags = {"-k", "-m", "-p", "-o", "-c", "--rootdir", "--confcutdir", "--tb", "-W", "--maxfail", "-n"}
    while i < len(tokens):
        tok = tokens[i]
        if tok.startswith("-"):
            options.append(tok)
            if tok in value_flags and i + 1 < len(tokens) and not tokens[i + 1].startswith("-"):
                i += 1
                options.append(tokens[i])
        i += 1
    return options


def execute_isolation(target: str, suite_cmd: str, runs: int, timeout: int, max_steps: int) -> Dict[str, object]:
    base_cmd = validate_pytest_command(suite_cmd)
    exe = base_cmd[:3] if base_cmd[0] in ("python", "python3") else base_cmd[:1]
    run_prefix = exe + _extract_suite_options(base_cmd, len(exe))

    # Step 1: Run target alone
    alone_failures = 0
    runs_executed = 0
    for _ in range(runs):
        runs_executed += 1
        rc, _ = run_cmd(run_prefix + ["-q", target], timeout)
        if rc != 0:
            alone_failures += 1
            break

    if alone_failures > 0:
        return {
            "status": "FAILS_ALONE",
            "target": target,
            "alone_failures": alone_failures,
            "runs": runs_executed,
            "minimal_trigger": [],
            "message": f"Target failed {alone_failures}/{runs_executed} times alone; not purely order-dependent.",
        }

    # Step 2: Collect tests and run predecessors + target
    collected = collect_pytest_tests(base_cmd, timeout)
    if target not in collected:
        raise RuntimeError(f"Target '{target}' not found in collected pytest tests.")
    idx = collected.index(target)
    predecessors = collected[:idx]

    if not predecessors:
        return {
            "status": "NO_PREDECESSORS",
            "target": target,
            "alone_failures": 0,
            "runs": runs_executed,
            "minimal_trigger": [],
            "message": "Target is the first collected test; no predecessors to bisect.",
        }

    rc_suite, _ = run_cmd(run_prefix + ["-q"] + predecessors + [target], timeout)
    if rc_suite == 0:
        return {
            "status": "NOT_REPRODUCED_IN_SUITE",
            "target": target,
            "alone_failures": 0,
            "runs": runs_executed,
            "minimal_trigger": [],
            "message": "Target passed both alone and after all predecessors.",
        }

    # Step 3: Bisect
    minimal, steps = bisect_predecessors(run_prefix, predecessors, target, timeout, max_steps)
    return {
        "status": "ISOLATED",
        "target": target,
        "alone_failures": 0,
        "runs": runs_executed,
        "bisect_steps": steps,
        "bisect_complete": len(minimal) == 1,
        "minimal_trigger": minimal,
        "message": f"Target passes alone but fails after: {', '.join(minimal)}",
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Bisect test-order dependency.")
    parser.add_argument("--test", required=True, help="Target test ID (e.g. tests/test_a.py::test_target)")
    parser.add_argument("--suite", required=True, help="Suite command (e.g. 'pytest tests/ -q')")
    parser.add_argument("--runs", type=int, default=3, help="Number of standalone runs (default: 3, max: 20)")
    parser.add_argument("--timeout", type=int, default=60, help="Per-command timeout in seconds (default: 60)")
    parser.add_argument("--max-steps", type=int, default=20, help="Maximum bisection steps (default: 20)")
    parser.add_argument("--execute", action="store_true", help="Actually execute pytest isolation/bisection")
    parser.add_argument("--json", action="store_true", help="Output structured JSON (with --execute)")
    args = parser.parse_args(argv)

    if args.runs < 1 or args.runs > 20:
        print("Error: --runs must be between 1 and 20.", file=sys.stderr)
        return 2
    if args.timeout < 1:
        print("Error: --timeout must be at least 1 second.", file=sys.stderr)
        return 2
    if args.max_steps < 1:
        print("Error: --max-steps must be at least 1.", file=sys.stderr)
        return 2

    if not args.execute:
        print(f"[isolate] Target: {args.test}")
        print(f"[isolate] Step 1: Run target alone {args.runs}x (use your runner's exact syntax).")
        print(f"[isolate] Step 2: Run full suite: {args.suite}")
        print("[isolate] Step 3: If alone=PASS but suite=FAIL, bisect: run target + first half, then target + second half, recurse.")
        print("[isolate] Tip pytest: --collect-only to list tests, then pytest <half> + <target> -q")
        print("[isolate] Tip jest: --listTests, then run subsets with --runInBand")
        print("[isolate] Tip: pass --execute for automated pytest bisection.")
        return 0

    try:
        result = execute_isolation(args.test, args.suite, args.runs, args.timeout, args.max_steps)
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"[isolate] Status: {result['status']}")
        print(f"[isolate] {result['message']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
