# Examples

## Example 1 - Async Race (Python / pytest)
Before: `test_refund` asserts DB row immediately after triggering webhook, webhook is async.
After: Await webhook drain / poll for row with `wait_for`.
See `references/fix-patterns.md` #6.

## Example 2 - Time (JS / Vitest)
Before: Test creates invoice on `new Date()` and asserts due date = +30 days. Fails on Jan 31 / month-end.
After: Inject clock, pin to 2026-01-15, add edge test for 2026-01-31.
See fix-pattern #2, #13.

## Example 3 - Shared State (Go)
Before: Two tests use same user email, parallel run fails with duplicate key.
After: Per-test `user-{uuid}@example.com`, per-worker DB.
See fix-pattern #4, #20.

Add your own PRs here as `01-async-race.md` etc. with Before / After / Proof.
