import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import isolate  # noqa: E402


class TestIsolate(unittest.TestCase):
    def test_validate_pytest_command_accepts_pytest(self):
        self.assertEqual(isolate.validate_pytest_command("pytest tests/ -q"), ["pytest", "tests/", "-q"])
        self.assertEqual(
            isolate.validate_pytest_command("python3 -m pytest tests/"),
            ["python3", "-m", "pytest", "tests/"],
        )

    def test_validate_pytest_command_rejects_arbitrary_shell(self):
        with self.assertRaises(ValueError):
            isolate.validate_pytest_command("bash -c 'echo pwned'")
        with self.assertRaises(ValueError):
            isolate.validate_pytest_command("npm test")

    def test_bisect_predecessors_finds_culprit(self):
        predecessors = ["t1", "t2", "t_bad", "t4"]
        target = "t_target"

        def fake_run(cmd, timeout):
            # Fails whenever t_bad and t_target are both in cmd
            if "t_bad" in cmd and "t_target" in cmd:
                return 1, "FAILED"
            return 0, "PASSED"

        with patch.object(isolate, "run_cmd", side_effect=fake_run):
            minimal, steps = isolate.bisect_predecessors(["pytest"], predecessors, target, timeout=10, max_steps=10)
        self.assertEqual(minimal, ["t_bad"])
        self.assertGreaterEqual(steps, 1)

    def test_dry_run_mode_returns_zero(self):
        rc = isolate.main(["--test", "tests/test_a.py::test_x", "--suite", "pytest tests/ -q"])
        self.assertEqual(rc, 0)

    def test_invalid_runs_returns_two(self):
        rc = isolate.main(["--test", "t", "--suite", "pytest", "--runs", "0"])
        self.assertEqual(rc, 2)

    def test_invalid_timeout_and_max_steps_return_two(self):
        self.assertEqual(isolate.main(["--test", "t", "--suite", "pytest", "--timeout", "0"]), 2)
        self.assertEqual(isolate.main(["--test", "t", "--suite", "pytest", "--max-steps", "0"]), 2)

    def test_collect_pytest_tests_preserves_flags(self):
        with patch.object(isolate, "run_cmd", return_value=(0, "tests/test_a.py::test_one\n")) as mock_run:
            tests = isolate.collect_pytest_tests(["pytest", "-k", "test_one", "tests/"], timeout=10)
        self.assertEqual(tests, ["tests/test_a.py::test_one"])
        mock_run.assert_called_once_with(["pytest", "--collect-only", "-q", "-k", "test_one", "tests/"], 10)

    def test_execute_isolation_fails_alone_breaks_early(self):
        with patch.object(isolate, "run_cmd", return_value=(1, "FAILED")) as mock_run:
            res = isolate.execute_isolation("tests/test_a.py::t1", "pytest -p no:cacheprovider tests/", runs=5, timeout=10, max_steps=10)
        self.assertEqual(res["status"], "FAILS_ALONE")
        self.assertEqual(res["runs"], 1)
        mock_run.assert_called_once_with(["pytest", "-p", "no:cacheprovider", "-q", "tests/test_a.py::t1"], 10)

    def test_execute_isolation_no_predecessors(self):
        with patch.object(isolate, "run_cmd", return_value=(0, "PASSED")), \
             patch.object(isolate, "collect_pytest_tests", return_value=["tests/test_a.py::t1", "tests/test_a.py::t2"]):
            res = isolate.execute_isolation("tests/test_a.py::t1", "pytest tests/", runs=1, timeout=10, max_steps=10)
        self.assertEqual(res["status"], "NO_PREDECESSORS")

    def test_execute_isolation_not_reproduced_in_suite(self):
        with patch.object(isolate, "run_cmd", return_value=(0, "PASSED")), \
             patch.object(isolate, "collect_pytest_tests", return_value=["tests/test_a.py::t0", "tests/test_a.py::t1"]):
            res = isolate.execute_isolation("tests/test_a.py::t1", "pytest tests/", runs=1, timeout=10, max_steps=10)
        self.assertEqual(res["status"], "NOT_REPRODUCED_IN_SUITE")

    def test_execute_isolation_isolated_preserves_suite_flags(self):
        def fake_run(cmd, timeout):
            if "t_bad" in cmd and "t_target" in cmd:
                return 1, "FAILED"
            return 0, "PASSED"

        with patch.object(isolate, "run_cmd", side_effect=fake_run), \
             patch.object(isolate, "collect_pytest_tests", return_value=["t_ok", "t_bad", "t_target"]):
            res = isolate.execute_isolation("t_target", "pytest -p no:cacheprovider tests/", runs=1, timeout=10, max_steps=10)
        self.assertEqual(res["status"], "ISOLATED")
        self.assertTrue(res["bisect_complete"])
        self.assertEqual(res["minimal_trigger"], ["t_bad"])


if __name__ == "__main__":
    unittest.main()

