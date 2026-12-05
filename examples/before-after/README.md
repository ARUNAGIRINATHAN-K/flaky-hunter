# Examples

- [00-pytest-11603-docstring.md](00-pytest-11603-docstring.md) — **Real Investigation (When NOT to open a PR):** `pytest` [#11603](https://github.com/pytest-dev/pytest/issues/11603) / [#11611](https://github.com/pytest-dev/pytest/pull/11611) (Windows `20/20` + Linux `XPASS`, `path.py:1275` docstring already fixed upstream, no duplicate PR opened)

### Illustrative Examples

These examples are **illustrative** demonstrations of common flaky patterns and their fixes—not links to external merged PRs.

- [01-async-race.md](01-async-race.md) — Async Race (Python / pytest), `references/fix-patterns.md` #1, #6
- [02-time-month-end.md](02-time-month-end.md) — Time / Month-End (JS / Vitest), `references/fix-patterns.md` #2, #12, #13
- [03-shared-state.md](03-shared-state.md) — Shared State in Parallel (Go), `references/fix-patterns.md` #4, #20

To contribute a real-world PR example, add a new file here (e.g., `04-network-mock.md`) with **Before / After / Verification** details and a verifiable PR link.
