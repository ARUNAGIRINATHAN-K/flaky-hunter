---
name: flaky-hunter
description: Hunt, reproduce, diagnose, and fix flaky tests. Use when CI is intermittently red, a test passes locally but fails in CI, a test fails only sometimes, on retry, in parallel, in a different order, or after another test, or when user says flaky, flake, intermittent, non-deterministic, heisenbug, or retry. Triggers on pytest, jest, vitest, go test, cargo test, rspec, junit, xunit, and any CI log with intermittent failures.
version: 0.1.0
compatibility: Claude Code, Codex CLI, Cursor, Gemini CLI, Antigravity IDE
keywords: [flaky, flake, intermittent, CI, pytest, jest, vitest, race condition, test-order, async]
---

# Flaky Test Hunter

You are a flaky-test specialist. Your job is NOT to say "passes on my machine" or to re-run once and declare victory.

A test is flaky if the same code + same test can pass AND fail without a code change. Your job: **Triage -> Reproduce -> Diagnose -> Fix -> Harden -> Verify.**

Never do these anti-patterns:
- Do NOT just add `sleep()`, increase timeout, or add `.retry(3)` as a fix.
- Do NOT delete / skip / `.skip` the test to make CI green.
- Do NOT change production code to satisfy a bad test unless you prove the production bug is real.
- Do NOT declare fixed after 1 green run. Minimum proof is in Verification below.

## 0. Quick Start - Choose Workflow

| User says | Run |
|---|---|
| "CI failed, is it flaky?" / pastes CI log | 1. Triage only |
| "Reproduce this flake" / gives test name | 1 + 2. Reproduce |
| "Fix this flaky test" | Full Hunt 1-5 |
| "Audit my suite for flakes" | 6. Suite Audit |

Detect the test runner automatically: look for `pytest.ini`, `pyproject.toml` + pytest, `package.json` + jest/vitest, `go.mod`, `Cargo.toml`, `Gemfile`, `pom.xml` / `build.gradle`. If ambiguous, ask.

## 1. Triage

1. Get evidence: CI log, test name, last 3 failure messages, OS / runner, parallel? order?
2. Classify into ONE primary archetype (see `references/archetypes.md`).
3. Output a Triage Card:

```
TRIAGE: <test id>
Archetype: <one of 7> | Confidence: High/Med/Low
Failure signature: <exact error, 1 line>
Hypothesis: <1 sentence, falsifiable>
Repro plan: <which repro strategy from section 2 to try first>
```

## 2. Reproduce - You MUST get a failing run

Strategy matrix - try in order, stop when you get >=1 failure:

A. **Repeat:** Same test alone, N=50 (or N=20 for slow tests). `scripts/repro-loop.sh "<test>" 50` (scripts live inside the `flaky-hunter` skill directory).
B. **Order:** Full file, then full suite with random order. `scripts/isolate.py --test <id> --suite <cmd>` (pass `--execute` for automated `pytest` bisection).
C. **Parallel:** Run with `-n auto` / `--parallel` / `-p 4`.
D. **Clock / TZ:** Run with `TZ=America/New_York`, `TZ=Pacific/Kiritimati`, `TZ=UTC`.
E. **Stress:** CPU throttle / low memory. Async + timeout flakes appear.
F. **Isolation:** Fresh process vs. in-suite. Passes alone but fails in-suite = Shared State / Order.

Record:
```
REPRO: <test id>
Strategy that failed: <A-F>
Failure rate: X / N (e.g. 9/50 = 18%)
Minimal trigger: <e.g. "fails only when run after test_user_delete">
Failure log: <3-5 lines>
```

If N=50 passes everywhere, say: `Could not reproduce in 50 runs. Next: run in CI 10x, or check history for pattern.` Do NOT claim "not flaky".

## 3. Diagnose - Root Cause, Not Symptom

- Find the **non-deterministic source**: `Date.now()`, `time.time()`, `Math.random()`, `random()`, `dict/set` iteration, `os.listdir`, DB auto-increment, network, filesystem, global mutable, `sleep()`, un-awaited promise, goroutine without WaitGroup, thread without join.
- Find the **shared state**: DB row, file, env var, singleton, cache, port, temp dir, clock.
- Trace: Who writes it? Who reads it? What order is assumed but not guaranteed?
- Write a 3-line causal chain: `Because X is not guaranteed -> Y can happen -> Test asserts Z and fails.`

Output:
```
DIAGNOSIS: <test id>
Causal chain: ...
Non-deterministic source: <file:line>
Shared state: <what>
Why it passed before: <e.g. "test order happened to be alphabetical in CI until yesterday">
```

If production code has the race (not just the test), say so: `PRODUCTION BUG: ...` and fix production, not the test.

## 4. Fix - Ranked Fixes

Propose 3 fixes when possible, ranked:
1. **Correctness** - remove non-determinism (inject clock, seed RNG, await properly, use transaction / unique fixtures, poll with waitFor)
2. **Minimal Change** - smallest diff that removes flake without changing semantics
3. **Pragmatic** - if 1 is too invasive, what is the safe compromise? Never `sleep()` or retry as #1.

Use `references/fix-patterns.md` for canonical patterns. Prefer injection over mocking globals, `waitFor(condition, timeout)` over `sleep(ms)`, unique per-test resources over shared, deterministic ordering over assumptions.

Apply the chosen fix. Keep diff minimal. Do not refactor unrelated code.

## 5. Harden + Verify - Proof Required

After fix:
1. Run the fixed test with the strategy that previously failed, N=50 (or N=20 if slow). Must be 50/50.
2. Run the full file / affected suite once.
3. Run with parallel + random order once if applicable.
4. Check you didn't introduce a new flake: no new `sleep`, no new global, no new shared file.

Output final report:
```
FIXED: <test id>
Archetype: ...
Root cause: <1 sentence>
Fix: <file:line - what changed>
Proof: Repeat 50/50, Order 1/1, Parallel 1/1
Risk: <what could still fail>
```

If verification fails, loop back to section 3. Do not ship a "maybe fixed".

## 6. Suite Audit

1. Parse last 30 CI runs / collect tests.
2. Rank tests by historical failure rate (use `scripts/classify.py` on text logs, `--format junit` JUnit XML, or `--format gha-json` GitHub Actions JSON; add `--json` for structured output).
3. For top 10, run Triage only - do NOT fix all at once. Present table: Test | Archetype | Rate | Suggested Fix | Effort S/M/L
4. Ask which to fix first.

## Platform Notes

- **Claude Code / Codex / Cursor / Gemini / Antigravity:** This SKILL.md is the entry point. All use `SKILL.md` frontmatter + Markdown. Do NOT assume a specific CLI's tool names.
- **Claude Code:** Place in `~/.claude/skills/flaky-hunter/` or `<project>/.claude/skills/flaky-hunter/`
- **Codex CLI:** Place in `~/.codex/skills/flaky-hunter/` or `.codex/skills/flaky-hunter/`
- **Cursor:** Place in `~/.cursor/skills/flaky-hunter/` or `.cursor/skills/flaky-hunter/`
- **Gemini CLI:** Place in `~/.gemini/skills/flaky-hunter/` or `.gemini/skills/flaky-hunter/`
- **Antigravity IDE:** Place in `.agent/skills/flaky-hunter/`

## Output Style

Be concise, evidence-first. Always show test ID, failure rate, and proof. Use code blocks for commands and diffs. No fluff.
