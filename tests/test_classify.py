import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import classify  # noqa: E402


class TestClassify(unittest.TestCase):
    def test_plain_text_async_race(self):
        res = classify.classify_input("TimeoutError: webhook await timed out before promise resolved")
        self.assertEqual(res["format"], "text")
        self.assertEqual(res["top_archetype"], "Async / Race")
        self.assertGreaterEqual(res["top_score"], 3)
        self.assertEqual(res["confidence"], "High")

    def test_junit_xml_time_archetype(self):
        xml_data = """<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="suite" tests="1" failures="1">
  <testcase classname="tests.test_billing" name="test_due_date">
    <failure message="Date off by 1 in UTC timezone around midnight">AssertionError: date mismatch</failure>
  </testcase>
</testsuite>"""
        res = classify.classify_input(xml_data)
        self.assertEqual(res["format"], "junit")
        self.assertEqual(res["top_archetype"], "Time / Timezone / Clock")
        self.assertTrue(any("tests.test_billing::test_due_date" in e for e in res["evidence"]))

    def test_gha_json_network_archetype(self):
        gha_data = json.dumps({
            "jobs": [
                {
                    "name": "test-unit",
                    "conclusion": "failure",
                    "steps": [
                        {
                            "name": "Run pytest",
                            "conclusion": "failure",
                            "message": "ECONNRESET 503 DNS socket rate limit 429"
                        }
                    ]
                }
            ]
        })
        res = classify.classify_input(gha_data)
        self.assertEqual(res["format"], "gha-json")
        self.assertEqual(res["top_archetype"], "Network / External")
        self.assertEqual(res["confidence"], "High")
        self.assertTrue(any("GHA failure" in e for e in res["evidence"]))

    def test_unclassified_text(self):
        res = classify.classify_input("completely unrelated failure message xyz")
        self.assertEqual(res["top_archetype"], "Unclassified")
        self.assertEqual(res["top_score"], 0)
        self.assertEqual(res["confidence"], "Low")

    def test_empty_input_raises(self):
        with self.assertRaises(ValueError):
            classify.classify_input("   \n  ")

    def test_malformed_junit_raises(self):
        with self.assertRaises(ET.ParseError):
            classify.classify_input("<testsuite><broken></testsuite>", fmt="junit")

    def test_malformed_json_raises(self):
        with self.assertRaises(json.JSONDecodeError):
            classify.classify_input("{not valid json", fmt="gha-json")

    def test_word_boundaries_prevent_substring_false_positives(self):
        res = classify.classify_input("stacktrace update border candidate asleep")
        self.assertEqual(res["top_archetype"], "Unclassified")
        self.assertEqual(res["top_score"], 0)

    def test_namespaced_junit_xml(self):
        xml_data = """<?xml version="1.0" encoding="UTF-8"?>
<testsuite xmlns="https://example.com/junit" name="suite" tests="1" failures="1">
  <testcase classname="pkg.TestAuth" name="test_token">
    <failure message="Timeout waiting for promise">await timed out</failure>
  </testcase>
</testsuite>"""
        res = classify.classify_input(xml_data, fmt="junit")
        self.assertEqual(res["top_archetype"], "Async / Race")
        self.assertTrue(any("pkg.TestAuth::test_token" in e for e in res["evidence"]))

    def test_gha_json_ignores_passing_steps(self):
        gha_data = json.dumps({
            "jobs": [
                {
                    "name": "ci",
                    "conclusion": "failure",
                    "steps": [
                        {"name": "Checkout and update date", "conclusion": "success", "message": "timezone utc"},
                        {"name": "Run tests", "conclusion": "failure", "message": "ECONNRESET 503"},
                    ],
                }
            ]
        })
        res = classify.classify_input(gha_data, fmt="gha-json")
        self.assertEqual(res["top_archetype"], "Network / External")

    def test_auto_detect_bracketed_timestamp_falls_back_to_text(self):
        log = "[2026-12-06 10:00:01] FAILED tests/test_pay.py::test_refund - AssertionError: got pending"
        res = classify.classify_input(log)
        self.assertEqual(res["format"], "text")

    def test_auto_detect_leading_angle_bracket_falls_back_to_text(self):
        log = "<frozen importlib._bootstrap>: test timed out waiting for webhook"
        res = classify.classify_input(log)
        self.assertEqual(res["format"], "text")
        self.assertEqual(res["top_archetype"], "Async / Race")

    def test_valid_json_array_detected_as_gha_json(self):
        gha_array = json.dumps([
            {"name": "Run tests", "conclusion": "failure", "message": "ECONNRESET 503"}
        ])
        res = classify.classify_input(gha_array)
        self.assertEqual(res["format"], "gha-json")
        self.assertEqual(res["top_archetype"], "Network / External")

    def test_explicit_gha_json_on_bracketed_log_raises(self):
        log = "[2026-12-06 10:00:01] FAILED tests/test_pay.py::test_refund - AssertionError: got pending"
        with self.assertRaises(json.JSONDecodeError):
            classify.classify_input(log, fmt="gha-json")

    def test_cli_auto_fallback_warns_on_stderr_only(self):
        log = "[2026-12-06 10:00:01] FAILED tests/test_pay.py::test_refund - AssertionError: got pending"
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False, encoding="utf-8") as tmp:
            tmp.write(log)
            tmp_path = Path(tmp.name)
        try:
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                rc = classify.main([str(tmp_path)])
            self.assertEqual(rc, 0)
            self.assertIn("Input format: text", stdout_buf.getvalue())
            self.assertNotIn("Warning:", stdout_buf.getvalue())
            self.assertIn("Warning:", stderr_buf.getvalue())
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_cli_json_auto_fallback_keeps_stdout_valid_json(self):
        log = "[2026-12-06 10:00:01] FAILED tests/test_pay.py::test_refund - AssertionError: got pending"
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False, encoding="utf-8") as tmp:
            tmp.write(log)
            tmp_path = Path(tmp.name)
        try:
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
                rc = classify.main([str(tmp_path), "--json"])
            self.assertEqual(rc, 0)
            parsed = json.loads(stdout_buf.getvalue())
            self.assertEqual(parsed["format"], "text")
            self.assertNotIn("warning", parsed)
            self.assertIn("Warning:", stderr_buf.getvalue())
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_junit_failure_type_attribute_extracted(self):
        xml_data = '<testsuite><testcase classname="t" name="test_x"><failure type="TimeoutError"/></testcase></testsuite>'
        res = classify.classify_input(xml_data)
        self.assertEqual(res["format"], "junit")
        self.assertEqual(res["top_archetype"], "Async / Race")

    def test_utf8_bom_prefixed_junit_detected(self):
        xml_data = '\ufeff<testsuite><testcase classname="t" name="test_x"><failure message="ECONNRESET"/></testcase></testsuite>'
        res = classify.classify_input(xml_data)
        self.assertEqual(res["format"], "junit")
        self.assertEqual(res["top_archetype"], "Network / External")

    def test_cli_missing_file_returns_one(self):
        stderr_buf = io.StringIO()
        with redirect_stderr(stderr_buf):
            rc = classify.main(["/nonexistent/path/does_not_exist.log"])
        self.assertEqual(rc, 1)
        self.assertIn("Error:", stderr_buf.getvalue())


if __name__ == "__main__":
    unittest.main()

