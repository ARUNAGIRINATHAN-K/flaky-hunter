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

    def test_collect_pytest_tests_preserves_flags(self):
        with patch.object(isolate, "run_cmd", return_value=(0, "tests/test_a.py::test_one\n")) as mock_run:
            tests = isolate.collect_pytest_tests(["pytest", "-k", "test_one", "tests/"], timeout=10)
        self.assertEqual(tests, ["tests/test_a.py::test_one"])
        mock_run.assert_called_once_with(["pytest", "--collect-only", "-q", "-k", "test_one", "tests/"], 10)


if __name__ == "__main__":
    unittest.main()

