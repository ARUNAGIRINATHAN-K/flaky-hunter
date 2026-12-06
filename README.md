<div align="center">
<img src="docs/set/flake_hunter.png" width="500px">
</div>

# Flaky Hunter

Agent skill that hunts, reproduces, diagnoses, and fixes flaky tests. Evidence first, with no sleep() or retry workarounds.

[![GitHub stars](https://img.shields.io/github/stars/ARUNAGIRINATHAN-K/flaky-hunter?style=flat)](https://github.com/ARUNAGIRINATHAN-K/flaky-hunter/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A cross-platform agent skill (`v0.1.0`) for hunting, reproducing, diagnosing, fixing, and verifying flaky tests. Works from a single [`SKILL.md`](SKILL.md) across Claude Code, Codex CLI, Cursor, Gemini CLI, and Antigravity IDE.

Flaky tests hide real race conditions, timezone bugs, and shared state behind "passes on my machine" and manual CI re-runs. `flaky-hunter` enforces an evidence-first workflow—requiring a confirmed reproduction, a causal root-cause chain, a ranked fix, and `50/50` verification—while banning `sleep()`, `.retry(3)`, and `.skip` workarounds.

**Jump to:** [Quick Start](#quick-start) · [How It Works](#how-it-works) · [Real-World Investigations](#real-world-investigations) · [Demo](#demo) · [Proof](#proof) · [Helper Scripts](#helper-scripts) · [GitHub Action](#github-action) · [Versioning & Releases](#versioning--releases) · [Contributing](#contributing)

---

> **Proof in progress:** PR opened in `pytest-dev/pytest` — [#15542](https://github.com/pytest-dev/pytest/pull/15542) — docstring fix for #11603, awaiting review. See [Proof](#proof).

---

## Quick Start

### 1. Clone, Inspect, and Install

Clone the repository, review `install.sh`, preview with `--dry-run`, and install into detected agent directories:

```bash
git clone https://github.com/ARUNAGIRINATHAN-K/flaky-hunter.git
cd flaky-hunter
less install.sh
chmod +x install.sh scripts/repro-loop.sh
./install.sh --dry-run
./install.sh
```

`install.sh` detects existing agent config folders (`~/.claude`, `~/.codex`, `~/.cursor`, `~/.gemini`, or project-local directories with `--project`) and refuses to overwrite existing installations unless you confirm interactively or pass `--force`. Use `./install.sh --help` for all options.

| Agent | Global Path | Project Path |
|---|---|---|
| **Claude Code** | `~/.claude/skills/flaky-hunter/` | `<project>/.claude/skills/flaky-hunter/` |
| **Codex CLI** | `~/.codex/skills/flaky-hunter/` | `.codex/skills/flaky-hunter/` |
| **Cursor** | `~/.cursor/skills/flaky-hunter/` | `.cursor/skills/flaky-hunter/` |
| **Gemini CLI** | `~/.gemini/skills/flaky-hunter/` | `.gemini/skills/flaky-hunter/` |
| **Antigravity IDE** | — | `.agent/skills/flaky-hunter/` (use `--project`) |

### 2. Trigger in Your Agent

Ask your agent naturally—no special slash command is required. The skill routes by intent:

| Prompt Example | Workflow Run |
|---|---|
| `"CI failed again on test_checkout, is it flaky?"` (or paste a CI log) | **Triage only** — classifies into 1 of 7 archetypes and outputs a Triage Card |
| `"Reproduce this flake: <test_id>"` | **Triage + Reproduce** — runs the A–F reproduction matrix until failure |
| `"Fix this flaky test: <test_id>"` | **Full Hunt (1–5)** — Triage, Reproduce, Diagnose, Fix, Harden + Verify |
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

### Illustrative Example (Synthetic Output)

> **Note:** The output below is an **illustrative example** showing the expected report format, not a capture from a live repository run. See [`examples/before-after/`](examples/before-after/README.md) for annotated illustrative patterns.

```text
TRIAGE: <your_test_id>
Archetype: Async / Race | Confidence: High
Failure signature: AssertionError: expected status 'refunded', got 'pending'
Hypothesis: Webhook handler updates DB asynchronously after test asserts.
Repro plan: Strategy A (Repeat N=50)

REPRO: <your_test_id>
Strategy that failed: A (Repeat)
Failure rate: 9 / 50 (18%)
Minimal trigger: Standalone repeat run
Failure log: AssertionError: expected status 'refunded', got 'pending'

DIAGNOSIS: <your_test_id>
Causal chain: Because webhook processing is not awaited -> DB write finishes after assert -> Test reads 'pending' and fails.
Non-deterministic source: <file>:<line>
Shared state: payment_events DB row
Why it passed before: Local machine processed webhook faster than CI runner.

FIXED: <your_test_id>
Archetype: Async / Race
Root cause: Test asserted DB state before async webhook drained.
Fix: <file>:<line> - await webhook_queue.drain() before assert
Proof: Repeat 50/50, Order 1/1, Parallel 1/1
Risk: Low — bounded wait_for timeout (5s) still fails fast on real regressions.
```

---

## Proof

<details>

<summary><b>Proof:<b>Fixed doc contract in pytest-dev/pytest</summary>

## Proof

No merged PRs yet — proof is shown honestly, including investigations that ended in STOP.

### Open PR

- **pytest-dev/pytest [#15542](https://github.com/pytest-dev/pytest/pull/15542)** — Fix #11603 follow-up: Correct `make_numbered_dir` multiprocess-safety docstring
    - Status: **Opened, awaiting review** — not merged yet
    - Scope: Docstring-only, no behavior change. Corrects legacy `py.path.local.make_numbered_dir` to state it is NOT guaranteed multiprocess-safe, per #11603 / #11611.
    - Evidence: 20/20 Windows runs passed + XPASS, Linux (WSL Ubuntu) run passed — failure not reproduced in this checkout, which does not invalidate the historical Fedora CI failures.

### Real-World Investigations

`flaky-hunter` is used to investigate historical flaky-test reports using structured triage, multi-environment reproduction, and root-cause analysis — including verifying when an issue is already handled upstream so no duplicate PR is opened.

- **[pytest Issue #11603 Case Study](investigations/pytest-11603/README.md)** — Investigating `testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe`:
    - `50` recorded executions
    - `4` concurrent workers in the dedicated parallel experiment
    - `2` tested operating environments (Windows 11 and Ubuntu WSL2)
    - `0` failures observed (experimental observations; does not claim the historical Fedora CI race is fixed)
    - Outcome: Led to PR [#15542](https://github.com/pytest-dev/pytest/pull/15542) above.

- **pytest Issue #11886 — STOPPED at Phase 1**
    - No repro script, no assertion, no exact pytest 8.x version in issue. Closed as stale upstream.
    - Triage: Order / Config, low confidence for a pytest-core bug. Likely Snowpark / test-order logging config.
    - Decision: Do NOT open PR.

- **pytest Issue #13693 — IN PROGRESS**
    - Live logging from background threads is racy, `capfd` / `capsys` lose messages.
    - Repro confirmed: **20/20 fails** with `--log-cli-level=INFO`, `loss_count` 38–165. Controls pass (5/5 no log-cli, 5/5 no thread). Barrier test fails deterministically.
    - Fix design approved: Option B — write live logs directly to the original terminal stream without suspending capture.
    - Status: Diff in review, PR not yet opened.

</details>

---

## Demo

*No recorded demo GIF or video is included in this release.* To record a terminal demo locally:

```bash
# Example using asciinema (optional external tool)
asciinema rec docs/demo.cast
./scripts/repro-loop.sh "<your_flaky_test_cmd>" 10
exit
```

---

## Helper Scripts

All scripts use only Bash or the Python 3 standard library—no third-party dependencies are required.

### `scripts/repro-loop.sh`

Runs a test command `N` times (default `50`) and logs output to `/tmp/flaky-hunter-repro.log` (or a custom path):

```bash
./scripts/repro-loop.sh "<test command>" [N] [logfile]
```

Outputs per-run `PASS`/`FAIL` status and a final summary (`RESULT: PASS x/N  FAIL y/N`) indicating whether the flake reproduced.

### `scripts/classify.py`

Classifies raw CI logs, JUnit XML, or GitHub Actions JSON into one of the 7 archetypes, reporting confidence (`High`/`Med`/`Low` from keyword score margin on the supplied log) and extracted evidence:

```bash
python3 scripts/classify.py ci-failure.log
python3 scripts/classify.py junit.xml --format junit --json
cat gha-jobs.json | python3 scripts/classify.py --format gha-json
```

### `scripts/isolate.py`

Helps isolate test-order dependencies:

- **Default (plan mode):** Prints a 3-step bisection guide and runner tips (`pytest --collect-only`, `jest --listTests`) without running commands.
- **Execution mode (`--execute`):** Runs bounded `pytest` isolation and binary-search bisection (`shell=False`, validated `pytest` command only, configurable `--runs` and `--timeout`):

```bash
python3 scripts/isolate.py --test "tests/test_a.py::test_target" --suite "pytest tests/ -q"
python3 scripts/isolate.py --test "tests/test_a.py::test_target" --suite "pytest tests/ -q" --execute --json
```

---

## GitHub Action

[`action.yml`](action.yml) provides a composite GitHub Action that classifies a failure log, JUnit XML, or GitHub Actions JSON file using `scripts/classify.py` and writes a triage summary to `$GITHUB_STEP_SUMMARY` and `flaky-triage.md`.

```yaml
- uses: ./ # or ARUNAGIRINATHAN-K/flaky-hunter@v0.1.0 once tagged
  with:
    log-file: pytest-junit.xml
    format: junit
```

- **PR comments are opt-in:** Disabled by default (`comment-pr: 'false'`). Enabling `comment-pr: 'true'` requires `github-token: ${{ secrets.GITHUB_TOKEN }}` and `permissions: { pull-requests: write }`.
- **Limitations:** Classifies a single supplied log using keyword heuristics; it does not fetch historical workflow runs or compute historical flake rates.

---

## Versioning & Releases

The skill version is tracked in [`SKILL.md`](SKILL.md) (`version: 0.1.0`). See [Releases](https://github.com/ARUNAGIRINATHAN-K/flaky-hunter/releases) for published tags.

---

## Compatibility & Requirements

- **Test runners auto-detected by `SKILL.md`:** `pytest` (`pytest.ini`, `pyproject.toml`), `jest` / `vitest` (`package.json`), `go test` (`go.mod`), `cargo test` (`Cargo.toml`), `rspec` (`Gemfile`), `junit` / `xunit` (`pom.xml`, `build.gradle`).
- **Script runtime:** `bash` (`install.sh`, `scripts/repro-loop.sh`) and `python3` (`scripts/classify.py`, `scripts/isolate.py`).
- **Scope:** Designed strictly for intermittent / non-deterministic test failures—not general test authoring.

---

## Repository Structure

```text
flaky-hunter/
├── SKILL.md                              # Agent skill entry point and 6-section workflow
├── README.md                             # Project overview and usage
├── LICENSE                               # MIT License
├── CONTRIBUTING.md                       # Contribution guidelines
├── CODE_OF_CONDUCT.md                    # Community conduct expectations
├── install.sh                            # Cross-agent installer (--dry-run, --project, --home)
├── action.yml                            # Composite GitHub Action for log triage
├── .github/
│   ├── ISSUE_TEMPLATE/report-a-flake.md  # Issue template for reporting flakes
│   └── workflows/ci.yml                  # CI workflow for unit tests and script smoke tests
├── docs/
│   └── set/flake_hunter.png              # Project banner image
├── scripts/
│   ├── repro-loop.sh                     # Repeat-run reproduction harness
│   ├── isolate.py                        # Test-order bisection plan + pytest --execute mode
│   └── classify.py                       # Text / JUnit XML / GHA JSON archetype classifier
├── tests/
│   ├── test_classify.py                  # Unit tests for classify.py
│   └── test_isolate.py                   # Unit tests for isolate.py
├── references/
│   ├── archetypes.md                     # Checklists for all 7 flaky archetypes
│   └── fix-patterns.md                   # 25 Before -> After canonical fix patterns
├── investigations/
│   └── pytest-11603/
│       ├── README.md                     # Case study report for pytest #11603
│       ├── results.md                    # Experiment table and observed xdist output
│       └── pytest_parallel_copies.py     # Experimental 4-copy pytest collection plugin
└── examples/
    └── before-after/
        ├── README.md                     # Index of illustrative examples
        ├── 01-async-race.md              # Illustrative Python/pytest async race example
        ├── 02-time-month-end.md          # Illustrative JS/Vitest month-end clock example
        └── 03-shared-state.md            # Illustrative Go parallel shared-state example
```

---

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Issues can be filed using [`.github/ISSUE_TEMPLATE/report-a-flake.md`](.github/ISSUE_TEMPLATE/report-a-flake.md).

## License

[MIT](LICENSE) — Copyright (c) 2026 ARUNAGIRINATHAN_K
