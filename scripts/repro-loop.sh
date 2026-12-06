#!/usr/bin/env bash
# Usage: ./repro-loop.sh "<test command>" [N] [logfile]
# Example: ./repro-loop.sh "pytest tests/test_payment.py::test_refund -q" 50
# Exit codes: 0 = all runs passed, 1 = at least one failure reproduced, 2 = invalid usage
set -u
CMD="${1:-}"
N="${2:-50}"
LOG="${3:-/tmp/flaky-hunter-repro.log}"
if [ -z "$CMD" ]; then echo "Usage: $0 \"<test command>\" [N] [logfile]" >&2; exit 2; fi
if ! [[ "$N" =~ ^[1-9][0-9]*$ ]]; then echo "Error: N must be a positive integer (got '$N')." >&2; exit 2; fi
mkdir -p "$(dirname "$LOG")"
PASS=0; FAIL=0
: > "$LOG"
echo "Flaky Hunter: running $N times: $CMD"
for i in $(seq 1 "$N"); do
  echo "--- Run $i/$N ---" >> "$LOG"
  if eval "$CMD" >> "$LOG" 2>&1; then PASS=$((PASS+1)); echo "Run $i: PASS"; else FAIL=$((FAIL+1)); echo "Run $i: FAIL (see $LOG)"; fi
done
echo "RESULT: PASS $PASS/$N  FAIL $FAIL/$N  LOG: $LOG"
if [ "$FAIL" -gt 0 ]; then
  echo "REPRODUCED: flake confirmed."
  exit 1
else
  echo "NOT REPRODUCED in $N runs. Try order/parallel/clock strategies in SKILL.md."
  exit 0
fi
