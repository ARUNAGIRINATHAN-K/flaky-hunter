# flaky-hunter

A cross-platform agent skill (`v0.1.0`) for hunting, reproducing, diagnosing, fixing, and verifying flaky tests. Works from a single [`SKILL.md`](SKILL.md) across Claude Code, Codex CLI, Cursor, Gemini CLI, and Antigravity IDE.

Flaky tests hide real race conditions, timezone bugs, and shared state behind "passes on my machine" and manual CI re-runs. `flaky-hunter` enforces an evidence-first workflow—requiring a confirmed reproduction, a causal root-cause chain, a ranked fix, and 50/50 verification—while banning `sleep()`, `.retry(3)`, and `.skip` workarounds.

---

## Quick Start

### 1. Install

Clone the repository and copy it into your agent's global or project skills directory:

```bash
git clone https://github.com/ARUNAGIRINATHAN-K/flaky-hunter.git
cp -r flaky-hunter ~/.claude/skills/flaky-hunter
```

| Agent | Global Path | Project Path |
|---|---|---|
| **Claude Code** | `~/.claude/skills/flaky-hunter/` | `<project>/.claude/skills/flaky-hunter/` |
| **Codex CLI** | `~/.codex/skills/flaky-hunter/` | `.codex/skills/flaky-hunter/` |
| **Cursor** | `~/.cursor/skills/flaky-hunter/` | `.cursor/skills/flaky-hunter/` |
| **Gemini CLI** | `~/.gemini/skills/flaky-hunter/` | `.gemini/skills/flaky-hunter/` |
| **Antigravity IDE** | — | `.agent/skills/flaky-hunter/` |

Make the reproduction script executable if your environment requires it:

```bash
chmod +x scripts/repro-loop.sh
```

### 2. Trigger in Your Agent

Ask your agent naturally—no special slash command is required. The skill routes by intent:

| Prompt Example | Workflow Run |
|---|---|
| `"CI failed again on test_checkout, is it flaky?"` (or paste a CI log) | **Triage only** — classifies into 1 of 7 archetypes and outputs a Triage Card |
| `"Reproduce this flake: tests/test_payment.py::test_refund"` | **Triage + Reproduce** — runs the A–F reproduction matrix until failure |
| `"Fix this flaky test: tests/test_payment.py::test_refund"` | **Full Hunt (1–5)** — Triage, Reproduce, Diagnose, Fix, Harden + Verify |
| `"Audit my suite for flaky tests"` | **Suite Audit** — ranks top 10 flaky tests by failure rate and triages each |

---

## How It Works

`flaky-hunter` follows a strict 5-stage hunt (plus Suite Audit) defined in [`SKILL.md`](SKILL.md):

1. **Triage** — Collects failure evidence and classifies the test into one primary archetype from [`references/archetypes.md`](references/archetypes.md):
   - Time / Timezone / Clock
   - Async / Race
   - Test Order / Shared State
   - Randomness / Seed / Hash Ordering
   - Network / External Service
   - Resource Leak / Port Collision
   - UI Timing / Animation
2. **Reproduce** — Runs a targeted matrix (stop at first failure):
   - **A. Repeat:** `N=50` (`N=20` if slow) via [`scripts/repro-loop.sh`](scripts/repro-loop.sh)
   - **B. Order:** Full file / shuffled suite via [`scripts/isolate.py`](scripts/isolate.py)
   - **C. Parallel:** `-n auto` / `--parallel` / `-p 4`
   - **D. Clock / TZ:** `TZ=America/New_York`, `TZ=Pacific/Kiritimati`, `TZ=UTC`
   - **E. Stress:** CPU throttle / low memory
   - **F. Isolation:** Fresh process vs. in-suite
3. **Diagnose** — Identifies the non-deterministic source (`file:line`), shared state, and a 3-line causal chain. Flags `PRODUCTION BUG` when the race lives in application code rather than the test.
4. **Fix** — Proposes up to 3 ranked options (**Correctness**, **Minimal Change**, **Pragmatic**) using [`references/fix-patterns.md`](references/fix-patterns.md), then applies the minimal diff.
5. **Harden + Verify** — Requires `50/50` (or `20/20` if slow) passes under the strategy that previously failed, plus full-file and parallel/random-order checks.

### Example Output

```text
TRIAGE: tests/test_payment.py::test_refund
Archetype: Async / Race | Confidence: High
Failure signature: AssertionError: expected status 'refunded', got 'pending'
Hypothesis: Webhook handler updates DB asynchronously after test asserts.
Repro plan: Strategy A (Repeat N=50)

REPRO: tests/test_payment.py::test_refund
Strategy that failed: A (Repeat)
Failure rate: 9 / 50 (18%)
Minimal trigger: Standalone repeat run
Failure log: AssertionError: expected status 'refunded', got 'pending'

DIAGNOSIS: tests/test_payment.py::test_refund
Causal chain: Because webhook processing is not awaited -> DB write finishes after assert -> Test reads 'pending' and fails.
Non-deterministic source: tests/test_payment.py:42
Shared state: payment_events DB row
Why it passed before: Local machine processed webhook faster than CI runner.

FIXED: tests/test_payment.py::test_refund
Archetype: Async / Race
Root cause: Test asserted DB state before async webhook drained.
Fix: tests/test_payment.py:42 - await webhook_queue.drain() before assert
Proof: Repeat 50/50, Order 1/1, Parallel 1/1
Risk: Low — bounded wait_for timeout (5s) still fails fast on real regressions.
```

---

## Helper Scripts

All scripts use only Bash or the Python 3 standard library—no third-party dependencies are required. You can also run them directly outside an agent session:

### `scripts/repro-loop.sh`

Runs a test command `N` times (default `50`) and logs output to `/tmp/flaky-hunter-repro.log` (or a custom path):

```bash
./scripts/repro-loop.sh "<test command>" [N] [logfile]
```

Example:

```bash
./scripts/repro-loop.sh "pytest tests/test_payment.py::test_refund -q" 50
```

Outputs per-run `PASS`/`FAIL` status and a final summary (`RESULT: PASS x/N  FAIL y/N`) indicating whether the flake reproduced.

### `scripts/classify.py`

Scores a CI log against the 7 archetypes using regex keyword matching and points to the matching checklist in [`references/archetypes.md`](references/archetypes.md):

```bash
python3 scripts/classify.py ci-failure.log
# or via stdin:
cat ci-failure.log | python3 scripts/classify.py
```

### `scripts/isolate.py`

Prints a 3-step binary-search bisection plan for test-order dependencies, with runner tips for `pytest --collect-only` and `jest --listTests`:

```bash
python3 scripts/isolate.py --test "tests/test_a.py::test_target" --suite "pytest tests/ -q" --runs 3
```

---

## Compatibility & Requirements

- **Test runners auto-detected by `SKILL.md`:** `pytest` (`pytest.ini`, `pyproject.toml`), `jest` / `vitest` (`package.json`), `go test` (`go.mod`), `cargo test` (`Cargo.toml`), `rspec` (`Gemfile`), `junit` / `xunit` (`pom.xml`, `build.gradle`).
- **Script runtime:** `bash` (for `scripts/repro-loop.sh`) and `python3` (for `scripts/classify.py` and `scripts/isolate.py`).
- **Scope:** Designed strictly for intermittent / non-deterministic test failures—not general test authoring.

---

## Repository Structure

```text
flaky-hunter/
├── SKILL.md                      # Agent skill entry point and 6-section workflow
├── README.md                     # Project overview and usage
├── LICENSE                       # MIT License
├── scripts/
│   ├── repro-loop.sh             # Repeat-run reproduction harness
│   ├── isolate.py                # Test-order bisection guide
│   └── classify.py               # Regex-based CI log archetype classifier
├── references/
│   ├── archetypes.md             # Checklists for all 7 flaky archetypes
│   └── fix-patterns.md           # 25 Before -> After canonical fix patterns
└── examples/
    └── before-after/
        └── README.md             # Real-world before/after examples (Python, JS, Go)
```

---

## Contributing

To add a documented flake fix, add a markdown file under `examples/before-after/` (for example, `01-async-race.md`) following the **Before / After / Proof** format in [`examples/before-after/README.md`](examples/before-after/README.md) and referencing the corresponding pattern number in [`references/fix-patterns.md`](references/fix-patterns.md).

## License

[MIT](LICENSE) — Copyright (c) 2026 ARUNAGIRINATHAN_K
