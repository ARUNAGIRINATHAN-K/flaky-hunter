---
name: Report a flake
about: Share a flaky test pattern, classification gap, or script bug
title: "[Flake]: "
labels: bug
---

## Test & Runner
- Test runner (`pytest`, `jest`, `vitest`, `go test`, `cargo test`, etc.):
- OS / CI environment:
- Test ID or pattern:

## Failure Evidence
Paste a minimal failure log (remove any tokens, internal URLs, or secrets):

```text

```

## Reproduction Notes
- Failure rate (e.g., `4/50` or "only in parallel"):
- `scripts/classify.py` output (if run):

## Expected vs. Actual Behavior
What did `flaky-hunter` output or miss?

