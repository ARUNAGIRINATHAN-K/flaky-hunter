# 25 Canonical Fix Patterns

**Never:** `sleep()` as fix, `.retry(3)`, deleting/skipping test, increasing timeout blindly.
**Always:** Remove non-determinism at source.

1. `sleep(1000)` -> `waitFor(() => condition, {timeout})`
2. `Date.now()` in code -> inject `clock` param / `freezegun` / `time-machine`
3. `Math.random()` in test data -> seeded RNG or fixed fixture
4. Shared DB row `user@example.com` -> unique `user-{uuid}@example.com` per test
5. Global dict mutated -> per-test fixture, deep copy, or teardown clear
6. Un-awaited promise -> `await` + `Promise.all`, drain queue before assert
7. Hardcoded port 8000 -> `port=0` / ephemeral port helper
8. Shared temp file `/tmp/out.txt` -> `tmp_path / test-id` per test
9. `os.listdir` order -> `sorted(os.listdir(...))`
10. `set` iteration in assertion -> `sorted()` or `assertEqual(set, set)`
11. Real HTTP -> mock transport, record/replay only for contract test
12. Timezone-dependent date -> always UTC, set `TZ=UTC` in CI + test
13. Month-end date math -> fake clock pinned to 15th + edge-case test for 31st
14. Goroutine leak -> `sync.WaitGroup` + `t.Cleanup`
15. Thread without join -> `join(timeout)` + assert thread done
16. Cache shared across tests -> clear cache in setup, or per-test cache instance
17. Env var mutated -> `monkeypatch.setenv` + auto-restore, or `t.Setenv`
18. File watcher race -> poll for file existence with timeout, not sleep
19. DB transaction not rolled back -> fixture with rollback
20. Parallel tests sharing DB -> per-worker DB (`test_db_{worker}`) or serialise that file
21. UI `sleep` before click -> `expect(locator).toBeEnabled()` + auto-wait click
22. Animation flake -> disable animations / `prefers-reduced-motion` in test config
23. Network idle race -> `waitForResponse` / `waitForRequest` specific URL
24. Random test order -> run with `--random-order` in CI, fix order deps, don't force order
25. Timeout too tight (500ms) -> make timeout proportional to CI (e.g. 5s) AND fix underlying slowness

## Before / After - Template
Before: `time.sleep(1); assert db.get(...) is not None`
After: `await wait_for(lambda: db.get(...) is not None, timeout=5); assert ...`
Why: Sleep assumes 1s is enough; polling proves condition.
