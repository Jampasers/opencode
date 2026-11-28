import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evals.runner.run import evaluation_environment, load_scenarios, run_scenario, write_report


class EvaluationRunnerTests(unittest.TestCase):
    def test_load_scenarios_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "scenarios.json"
            path.write_text(json.dumps([
                {"id": "A", "category": "feature", "request": "one", "expected_agents": ["software-engineer"], "assertions": ["test"]},
                {"id": "A", "category": "feature", "request": "two", "expected_agents": ["software-engineer"], "assertions": ["test"]},
            ]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_scenarios(path)

    def test_report_marks_unavailable_metrics(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_report(Path(temp), {"scenario_id": "ROUTE-001", "status": "ungraded"})
            report = json.loads(path.read_text(encoding="utf-8"))
            second = write_report(Path(temp), {"scenario_id": "ROUTE-001", "status": "ungraded"})
            self.assertNotEqual(path, second)
            self.assertEqual(report["metrics"]["tokens"], "unavailable")
            self.assertEqual(report["metrics"]["grader"], "unavailable")

    def test_environment_excludes_unapproved_secrets(self):
        with patch.dict("os.environ", {"PATH": "bin", "ROUTER_API_KEY": "secret"}, clear=True):
            env = evaluation_environment()
        self.assertEqual(env, {"PATH": "bin"})

    @patch("evals.runner.run.subprocess.run", side_effect=__import__("subprocess").TimeoutExpired("opencode", 1))
    def test_timeout_is_reported(self, invoke):
        result = run_scenario({"id": "ROUTE-001", "request": "test"}, timeout=1)
        self.assertEqual(result["status"], "failed")
        self.assertIn("timed out", result["error"])

    @patch("evals.runner.run.subprocess.run", side_effect=OSError("missing executable"))
    def test_run_records_invocation_failure_without_response(self, invoke):
        result = run_scenario({"id": "ROUTE-001", "request": "test"}, executable="opencode", timeout=1)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["metrics"]["tokens"], "unavailable")
        invoke.assert_called_once()


if __name__ == "__main__":
    unittest.main()
