# Flaky Test Investigation: pytest Issue #11603

**Target:** `testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe`  
**Repository:** [pytest-dev/pytest](https://github.com/pytest-dev/pytest)  
**Original Issue:** [pytest-dev/pytest#11603](https://github.com/pytest-dev/pytest/issues/11603)  
**Related Upstream PR:** [pytest-dev/pytest#11611](https://github.com/pytest-dev/pytest/pull/11611)

---

## 1. Executive Summary

This case study documents a real-world Flaky Hunter investigation of [pytest-dev/pytest#11603](https://github.com/pytest-dev/pytest/issues/11603), a historical intermittent failure in `testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe`.

Across **50 recorded executions** spanning Windows 11 and Ubuntu WSL2 (including isolated runs, single-item `pytest-xdist` runs, and a dedicated 4-worker parallel copy experiment using an external collection plugin), **0 failures** were observed (`50/50` passed).

Passing 50 local runs does **not** prove the historical race is absent or fixed. Instead, this investigation separates the **historical upstream root-cause analysis** from **local experimental observations** and demonstrates how to exercise concurrent `pytest-xdist` workers without modifying `pytest` source code.

---

## 2. Original Issue and Historical Context

In [pytest-dev/pytest#11603](https://github.com/pytest-dev/pytest/issues/11603), Fedora package builds intermittently failed (`EEXIST` and `ENOENT`) when running `test_make_numbered_dir_multiprocess_safe` across multiple architectures, with failures reported in roughly 1–2 out of 10 builds. The failures were difficult to reproduce outside the Fedora build environment.

In [pytest-dev/pytest#11611](https://github.com/pytest-dev/pytest/pull/11611), upstream maintainers marked the test `xfail(reason="#11603", raises=(EEXIST, ENOENT), strict=False)` rather than rewriting the legacy compatibility implementation.

---

## 3. Target Test and Affected Implementation

- **Target test:** `testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe`
- **Legacy implementation under test:** `py.path.local.make_numbered_dir` (shimmed via `src/py.py` to `src/_pytest/_py/path.py:1275` in the inspected checkout).
- **Separate core implementation:** `pytest`'s own temporary-directory handling uses `make_numbered_dir_with_cleanup` in `src/_pytest/pathlib.py` (called from `src/_pytest/tmpdir.py`), not the legacy `py.path.local` implementation.

Because core `pytest` does not rely on `py.path.local.make_numbered_dir` for its own temporary directories, upstream chose to mark the legacy test `xfail` rather than risk changes to legacy compatibility code.

---

## 4. Root-Cause Investigation

It is important to distinguish **historical upstream findings** from **observations made during this investigation**:

### Historical Upstream Findings (from Issue #11603 & PR #11611)

Upstream PR #11611 documents two distinct race scenarios:

1. **Numbered-directory allocation/pruning race (`EEXIST`):** A process scans the parent directory to determine the current maximum numbered entry and attempts to create the next number. Another process can create that directory first. During retry, concurrent directory creation and pruning can cause `os.listdir` to miss both that directory and newer entries, causing the first process to retry a directory name that already exists and raise `EEXIST`.
2. **Directory cleanup racing with worker writes (`ENOENT`):** A test worker receives an allocated numbered directory and then writes a file inside it. Under concurrent cleanup/pruning, that directory can be removed between allocation and the worker's write, raising `ENOENT`.

Upstream also updated the legacy `make_numbered_dir` docstring (`src/_pytest/_py/path.py:1275`) to warn that it is not safe when called concurrently.

### Observations Made During This Investigation

- All 50 local executions across Windows 11 and Ubuntu WSL2 passed when `--runxfail` was used to bypass the `xfail` marker.
- No `EEXIST` or `ENOENT` failure was reproduced in the tested environments.
- No `pytest` source files were modified.

---

## 5. Reproduction Methodology

Following Flaky Hunter's escalation strategy:

1. **Isolated repeat runs:** Run the single target test repeatedly (`20` times on Windows, `20` times on Ubuntu WSL2) with `--runxfail` to bypass the `xfail` marker and `-p no:cacheprovider` to avoid cache side effects.
2. **Single-item `pytest-xdist` runs:** Execute `6` `pytest-xdist` runs targeting the single test item to check whether xdist worker startup alone surfaces a failure.
3. **Four-worker concurrent copy execution:** Because a single collected test item is scheduled onto only one xdist worker, an experimental external collection plugin ([`pytest_parallel_copies.py`](pytest_parallel_copies.py)) was used to clone the collected test item into 4 distinct items (`1` original + `3` clones) so `pytest -n 4` could schedule all 4 copies concurrently across 4 workers.

> **Plugin note:** [`pytest_parallel_copies.py`](pytest_parallel_copies.py) is an experimental `pytest` collection plugin created solely for this investigation. It is not part of `pytest`'s implementation and does not modify `pytest` source code.

---

## 6. Test Environment

| Component | Configuration |
|---|---|
| Operating systems | Windows 11 and Ubuntu WSL2 |
| Python versions | Python `3.13.14` (Windows), Python `3.12.3` (Ubuntu WSL2) |
| `pytest` version | `10.0.0.dev108+gf0b067d19` |
| `pytest-xdist` version | `3.8.0` |

---

## 7. Experiment Matrix

| Experiment | Environment | Runner Mode | Purpose |
|---|---|---|---|
| Windows isolated | Windows 11, Python 3.13.14 | `pytest --runxfail` | Baseline repeat execution |
| Ubuntu isolated | Ubuntu WSL2, Python 3.12.3 | `pytest --runxfail` | Cross-OS repeat execution |
| Ubuntu xdist single-item runs | Ubuntu WSL2, Python 3.12.3 | `pytest -n ... --runxfail` | Single-item xdist baseline |
| Ubuntu xdist four concurrent copies | Ubuntu WSL2, Python 3.12.3 | `pytest -n 4 -p pytest_parallel_copies --runxfail` | Force 4 xdist workers to run concurrently |

---

## 8. Experimental Results

| Experiment | Executions | Passed | Failed |
|---|---:|---:|---:|
| Windows isolated | 20 | 20 | 0 |
| Ubuntu isolated | 20 | 20 | 0 |
| Ubuntu xdist single-item runs | 6 | 6 | 0 |
| Ubuntu xdist four concurrent copies | 4 | 4 | 0 |
| **Total** | **50** | **50** | **0** |

See [`results.md`](results.md) for the recorded terminal output and detailed interpretation.

---

## 9. Four-Worker Parallel Execution Evidence

Using [`pytest_parallel_copies.py`](pytest_parallel_copies.py) with `-n 4`, `pytest-xdist` scheduled all 4 items across 4 workers (`gw0`–`gw3`) and all 4 passed in `4.04s`:

```text
4 workers [4 items]
scheduling tests via LoadScheduling

[gw0] PASSED
[gw3] PASSED
[gw2] PASSED
[gw1] PASSED

4 passed in 4.04s
```

---

## 10. Investigation Conclusion

- The historical Fedora CI failure (`EEXIST` / `ENOENT`) was **not reproduced** in `50` recorded executions across Windows 11 and Ubuntu WSL2.
- The upstream diagnosis in [PR #11611](https://github.com/pytest-dev/pytest/pull/11611) already accounts for both races, isolates the legacy test via `xfail`, and documents the concurrency limitation in `src/_pytest/_py/path.py:1275`.
- Because the issue is already handled upstream and no new defect was reproduced, **no upstream PR or code change is warranted**.

---

## 11. Limitations and Threats to Validity

- **Sample size:** `50` passing runs do not prove a low-probability race cannot occur.
- **Environment mismatch:** The original Fedora multi-architecture build environment was not replicated; Ubuntu runs executed under WSL2.
- **Single-item xdist baseline:** The `6` earlier xdist runs each collected only `1` test item, so they did not exercise concurrent execution of the target test across multiple workers (only the `4`-copy plugin run did).
- **Synthetic concurrency:** Cloning the test item via `pytest_parallel_copies.py` exercises 4 concurrent workers running the test body, which differs from full-suite background load in CI.

---

## 12. Reproduction Instructions

1. Copy [`pytest_parallel_copies.py`](pytest_parallel_copies.py) to `/tmp` (or point `-o pythonpath=...` directly to the directory containing `pytest_parallel_copies.py` in your `flaky-hunter` checkout):

   ```bash
   cp /path/to/flaky-hunter/investigations/pytest-11603/pytest_parallel_copies.py /tmp/
   ```

2. From your `pytest` checkout, run:

   ```bash
   python -m pytest \
     testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe \
     --runxfail -v -n 4 \
     -p no:cacheprovider \
     -p pytest_parallel_copies \
     -o pythonpath=/tmp
   ```

   If running directly from a different checkout without copying to `/tmp`, replace `/tmp` in `-o pythonpath=/tmp` with `/path/to/flaky-hunter/investigations/pytest-11603`.

- `--runxfail` bypasses the test's `xfail` marker so failures are not masked.
- `-n 4` starts four `pytest-xdist` workers.
- `-p pytest_parallel_copies` loads the external collection plugin, which creates four test items (`1` original + `3` clones).
- `-o pythonpath=...` adds the plugin directory to `pytest`'s import path so all four workers can execute separate copies concurrently.

---

## 13. References

- Upstream Issue: [pytest-dev/pytest#11603](https://github.com/pytest-dev/pytest/issues/11603)
- Upstream PR: [pytest-dev/pytest#11611](https://github.com/pytest-dev/pytest/pull/11611)
- Collection Plugin: [`pytest_parallel_copies.py`](pytest_parallel_copies.py)
- Results Log & Interpretation: [`results.md`](results.md)
