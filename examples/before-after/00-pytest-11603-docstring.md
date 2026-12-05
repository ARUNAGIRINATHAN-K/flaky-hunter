# 00 — pytest #11603 — When NOT to Open a PR

> **Source:** Investigation of [pytest-dev/pytest#11603](https://github.com/pytest-dev/pytest/issues/11603) and [pytest-dev/pytest#11611](https://github.com/pytest-dev/pytest/pull/11611) on a `pytest` checkout (`src/_pytest/_py/path.py:1275`). No `pytest` source files were modified and no duplicate PR was opened.

## Summary

`flaky-hunter` is also about knowing **when not to open a PR**. Before proposing a fix—or even a docstring follow-up—verify the current upstream code and `git log`. Here, both the `xfail` marker and the docstring warning were already in place upstream.

---

## Triage

```text
TRIAGE: testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe
Archetype: Async / Race (allocation/pruning + lifetime) | Confidence: High (from upstream analysis)
Failure signature: EEXIST or ENOENT in multiprocessing numbered-directory allocation (Fedora CI, ~1-2/10 builds)
Hypothesis: Legacy py.path.local.make_numbered_dir has an allocation/pruning race and the test helper has a directory-lifetime race.
Repro plan: Strategy A (Repeat N=20 with --runxfail on Windows + Linux)
```

---

## Reproduce

- **Windows (`--runxfail`, 20 runs):** `20/20` passed (`XPASS` under normal `xfail` marker).
- **Linux:** Passed (`XPASS`) — NOT reproduced.

```text
REPRO: testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe
Strategy that failed: None (NOT reproduced on Windows 20/20 or Linux)
Failure rate: 0 / 20 (0%)
Minimal trigger: Historical Fedora multi-architecture builds (~1-2/10 builds per issue #11603)
Failure log: Not reproduced locally; upstream PR #11611 records EEXIST / ENOENT
```

---

## Diagnose

Upstream [PR #11611](https://github.com/pytest-dev/pytest/pull/11611) documents two distinct races in the legacy `py.path.local` implementation (`src/_pytest/_py/path.py:1275`, shimmed via `src/py.py`):

1. **Allocation/pruning race (`EEXIST`):** Concurrent directory creation and pruning can cause `os.listdir` to omit both the newly created directory and newer entries, causing a retry to attempt an existing name.
2. **Lifetime race (`ENOENT`):** A test worker receives a numbered directory and writes `repro-N/foo`, while concurrent cleanup removes the directory between allocation and write.

**Current upstream state:**
- Core `pytest` uses a separate `pathlib` implementation (`make_numbered_dir_with_cleanup` in `src/_pytest/pathlib.py:481`, called from `src/_pytest/tmpdir.py:265`).
- The legacy test is already marked `xfail(reason="#11603", raises=(EEXIST, ENOENT), strict=False)` at `testing/_py/test_local.py:867`.
- The docstring at `src/_pytest/_py/path.py:1275` is **already fixed upstream** to state that it is `"not safe when called concurrently"`.

---

## Fix / Decision

```text
FIX: None needed — verified already fixed upstream, do NOT open a duplicate PR.
```

**Lesson:** Always read the current docstring and `git log` before assuming a follow-up PR is needed.
