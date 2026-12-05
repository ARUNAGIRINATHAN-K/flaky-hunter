# Experimental Results: pytest Issue #11603

**Target:** `testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe`  
**Investigation Report:** [`README.md`](README.md)  
**Collection Plugin:** [`pytest_parallel_copies.py`](pytest_parallel_copies.py)

---

## Experiment Table

| Experiment | Executions | Passed | Failed |
|---|---:|---:|---:|
| Windows isolated | 20 | 20 | 0 |
| Ubuntu isolated | 20 | 20 | 0 |
| Ubuntu xdist single-item runs | 6 | 6 | 0 |
| Ubuntu xdist four concurrent copies | 4 | 4 | 0 |
| **Total** | **50** | **50** | **0** |

---

## Environment Details

- **Operating systems:** Windows 11, Ubuntu WSL2
- **Python:** `3.13.14` (Windows), `3.12.3` (Ubuntu)
- **pytest:** `10.0.0.dev108+gf0b067d19`
- **pytest-xdist:** `3.8.0`

---

## Observed Terminal Output (Four-Worker Parallel Experiment)

Command:

```bash
python -m pytest \
  testing/_py/test_local.py::TestLocalPath::test_make_numbered_dir_multiprocess_safe \
  --runxfail -v -n 4 \
  -p no:cacheprovider \
  -p pytest_parallel_copies \
  -o pythonpath=/tmp
```

Observed output:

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

## Interpretation

- **Isolated runs (Windows 20/20, Ubuntu 20/20):** All `40` isolated `--runxfail` runs passed without triggering `EEXIST` or `ENOENT`.
- **Single-item xdist runs (6/6):** The `6` earlier `pytest-xdist` invocations each collected only **one** test item, so they did not execute four concurrent copies of the test.
- **Four-copy xdist run (4/4):** Using [`pytest_parallel_copies.py`](pytest_parallel_copies.py) expanded collection to `4` items so `LoadScheduling` distributed one copy to each of `gw0`, `gw1`, `gw2`, and `gw3`; all `4` passed in `4.04s`.
- **Overall takeaway:** `0` failures were observed across `50` recorded executions. This does not refute the historical Fedora CI failures or claim the race is fixed—it confirms the race was not reproduced under these local conditions.

