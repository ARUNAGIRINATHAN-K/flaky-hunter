# 7 Flaky Archetypes - Checklists

## 1. Time / Timezone / Clock
Signals: fails at midnight, month-end, DST, in CI TZ != local, "expired", date off by 1.
Check: `Date.now()`, `time.time()`, `datetime.now()`, `new Date()`, hardcoded dates, TZ env.
Fix: Inject clock (freezegun / time-machine / MockDate / jest fake timers), use UTC everywhere.

## 2. Async / Race
Signals: `TimeoutError`, `sleep()` in test, passes when slowed down, webhook / queue / promise.
Check: un-awaited promise, missing `await`, goroutine without WaitGroup, thread without join.
Fix: `await` properly, `waitFor(condition)` polling, await queue drain, use events not sleeps.

## 3. Test Order / Shared State
Signals: passes alone, fails in suite, fails after X test, "already exists / duplicate".
Check: shared DB, shared file, global dict, singleton, env var mutation, module-level list.
Fix: Unique fixtures per test (uuid suffix), transaction rollback, setup/teardown that cleans.

## 4. Randomness / Seed / Hash Ordering
Signals: fails ~1 in N, different each run, dict/set iteration, random data.
Check: `random()`, `Math.random()`, `uuid`, `shuffle`, `set`/`dict` iteration, `os.listdir` unsorted.
Fix: Seed RNG (`random.seed(42)`), sort before assert, use deterministic data.

## 5. Network / External Service
Signals: `ECONNRESET`, 502/503, DNS, rate limit 429, flaky only in CI.
Check: real HTTP in test, no mock, external API.
Fix: Mock HTTP (responses / nock / httpx MockTransport), contract test separately.

## 6. Resource Leak / Port Collision
Signals: "address already in use", "too many open files", OOM after many tests, fails in parallel only.
Check: server not closed, file not closed, port hardcoded, temp dir not cleaned.
Fix: Dynamic port (`port=0`), `try/finally` close, `tmp_path` fixture, per-test temp dir.

## 7. UI Timing / Animation
Signals: Playwright/Cypress "element not found", stale element, animation, passes with `--headed`.
Check: `sleep()` before assert, no auto-wait, animation / transition, lazy load.
Fix: Auto-waiting locators, `expect(locator).toBeVisible()`, wait for network idle, disable animations.
