import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from evals.runner import run as runner
from evals.runner.run import (evaluation_environment, load_scenarios, load_task, resolve_executable,
                              run_scenario, run_task, unsafe_task_path, validate_task, write_report)


class EvaluationRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "--quiet", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.email", "test@example.invalid"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.name", "Test"], check=True)
        (self.repo / "baseline.txt").write_text("baseline\\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "baseline.txt"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "--quiet", "-m", "baseline"], check=True)
        self.commit = subprocess.run(["git", "-C", str(self.repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()

    def tearDown(self):
        self.temp.cleanup()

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
            self.assertTrue(path.with_suffix(".md").is_file())

    def test_report_drops_trial_responses_and_secret_values(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_report(Path(temp), {"task_id": "FIXTURE-demo", "trials": [
                {"task_id": "FIXTURE-demo", "grading": {"status": "PASS", "response": "private answer"}, "response": "private answer", "api_key": "secret"}
            ]})
            content = path.read_text(encoding="utf-8")
            self.assertNotIn("private answer", content)
            self.assertNotIn("secret", content)
            report = json.loads(content)
            self.assertEqual(report["trials"], [{"task_id": "FIXTURE-demo", "grading": "PASS"}])

    def test_environment_excludes_unapproved_secrets(self):
        with patch.dict("os.environ", {"PATH": "bin", "ROUTER_API_KEY": "secret"}, clear=True):
            env = evaluation_environment()
        self.assertEqual(env, {"PATH": "bin"})

    @patch("evals.runner.run.resolve_executable", return_value=["opencode"])
    @patch("evals.runner.run.bounded_process", side_effect=subprocess.TimeoutExpired("opencode", 1))
    def test_timeout_is_reported(self, invoke, resolve):
        result = run_scenario({"id": "ROUTE-001", "request": "test"}, timeout=1)
        self.assertEqual(result["status"], "failed")
        self.assertIn("timed out", result["error"])

    @patch("evals.runner.run.resolve_executable", side_effect=OSError("missing executable"))
    def test_run_records_invocation_failure_without_response(self, invoke):
        result = run_scenario({"id": "ROUTE-001", "request": "test"}, executable="missing-opencode", timeout=1)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["metrics"]["tokens"], "unavailable")
        invoke.assert_called_once()

    def task_fixture(self):
        return {
            "schema_version": 1, "id": "EVAL-001", "name": "Add deterministic marker",
            "baseline": {"repository": str(self.repo), "commit": self.commit},
            "request": "Create marker.txt containing DETERMINISTIC-EVAL.",
            "scope": {"allowed_paths": ["marker.txt"], "excluded_paths": []},
            "graders": [
                {"type": "file_contains", "name": "baseline", "path": "baseline.txt", "text": "baseline", "when": "both"},
                {"type": "file_contains", "name": "marker", "path": "marker.txt", "text": "DETERMINISTIC-EVAL", "when": "after"},
            ],
        }

    def test_task_validation_rejects_windows_absolute_and_traversal_paths(self):
        for path in (r"C:\Users\someone", r"..\outside", r"\\server\share"):
            with self.subTest(path=path):
                self.assertTrue(unsafe_task_path(path))
        self.assertFalse(unsafe_task_path("src/api/handlers"))
        task = self.task_fixture()
        task["scope"]["allowed_paths"] = [r"C:\Users\someone"]
        with self.assertRaisesRegex(ValueError, "unsafe task path"):
            validate_task(task)

    def test_task_validation_rejects_malformed_scope_and_grader_paths(self):
        task = self.task_fixture()
        task["scope"]["excluded_paths"] = "outside"
        with self.assertRaisesRegex(ValueError, "scope paths"):
            validate_task(task)
        task = self.task_fixture()
        task["graders"][0]["path"] = r"..\\outside.txt"
        with self.assertRaisesRegex(ValueError, "unsafe grader path"):
            validate_task(task)

    def test_command_graders_are_disabled_without_explicit_opt_in(self):
        task = self.task_fixture()
        task["graders"][1] = {"type": "command", "name": "check", "command": ["git", "status"], "when": "after"}
        with self.assertRaisesRegex(ValueError, "explicitly enabled"):
            validate_task(task)

    def test_task_loader_requires_and_accepts_explicit_command_grader_opt_in(self):
        task = self.task_fixture()
        task["graders"][1] = {"type": "command", "name": "check", "command": ["git", "status"], "when": "after"}
        path = Path(self.temp.name) / "task.json"
        path.write_text(json.dumps(task), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "explicitly enabled"):
            load_task(path)
        self.assertEqual(load_task(path, allow_command_graders=True)["id"], "EVAL-001")

    def test_task_validation_requires_pinned_baseline_and_safe_graders(self):
        task = self.task_fixture()
        self.assertEqual(validate_task(task)["id"], "EVAL-001")
        task["baseline"]["commit"] = "HEAD"
        with self.assertRaisesRegex(ValueError, "full commit"):
            validate_task(task)
        task = self.task_fixture()
        task["graders"][0] = {"type": "command", "name": "safe", "command": ["git", "status"], "when": "both"}
        with self.assertRaisesRegex(ValueError, "explicitly enabled"):
            validate_task(task)
        unsafe_task = dict(task)
        unsafe_task["graders"] = [{"type": "command", "name": "unsafe", "command": ["python", "-c", "pass"], "when": "both"}]
        with self.assertRaisesRegex(ValueError, "inline shell"):
            validate_task(unsafe_task, allow_command_graders=True)

    def test_task_runner_treats_scope_directories_as_path_segments(self):
        task = self.task_fixture()
        task["scope"]["allowed_paths"] = ["src/"]

        def fixture_executor(_task, workspace):
            (workspace / "src").mkdir()
            (workspace / "src" / "marker.txt").write_text("DETERMINISTIC-EVAL\\n", encoding="utf-8")
            (workspace / "src-private").mkdir()
            (workspace / "src-private" / "leak.txt").write_text("outside", encoding="utf-8")
            return 0

        with tempfile.TemporaryDirectory() as temp:
            with patch("evals.runner.run.RESULTS", Path(temp)):
                result = run_task(task, executor=fixture_executor)
        self.assertEqual(result["out_of_scope_paths"], ["src-private/leak.txt"])
        self.assertEqual(result["grading"], "FAIL")

    def test_task_runner_executes_deterministic_grader_against_pinned_snapshot(self):
        task = self.task_fixture()
        def fixture_executor(_task, workspace):
            (workspace / "marker.txt").write_text("DETERMINISTIC-EVAL\\n", encoding="utf-8")
            return 0
        with tempfile.TemporaryDirectory() as temp:
            with patch("evals.runner.run.RESULTS", Path(temp)):
                result = run_task(task, executor=fixture_executor)
        self.assertEqual(result["invocation"], "SUCCESS")
        self.assertEqual(result["grading"], "PASS")
        self.assertEqual(result["final_status"], "VERIFIED")
        self.assertEqual(result["regressions"], [])
        self.assertEqual({item["status"] for item in result["baseline_graders"]}, {"PASS"})

    def test_task_runner_does_not_pass_when_invocation_fails(self):
        task = self.task_fixture()

        def failed_executor(_task, workspace):
            (workspace / "marker.txt").write_text("DETERMINISTIC-EVAL", encoding="utf-8")
            return 1

        result = run_task(task, executor=failed_executor)
        self.assertEqual(result["grading"], "PASS")
        self.assertEqual(result["final_status"], "INCONCLUSIVE")

    def test_task_runner_detects_after_change_failure_against_baseline(self):
        task = self.task_fixture()
        def fixture_executor(_task, _workspace):
            return 0
        result = run_task(task, executor=fixture_executor)
        self.assertEqual(result["grading"], "FAIL")
        self.assertEqual(result["final_status"], "FAIL")

    def make_fixture(self, directory):
        fixture = Path(directory)
        fixture.mkdir(parents=True, exist_ok=True)
        baseline = fixture / "baseline"
        baseline.mkdir()
        (baseline / "README.txt").write_text("starter\n", encoding="utf-8")
        digest = runner.baseline_hash(baseline)
        (fixture / "task.json").write_text(json.dumps({
            "schema_version": 1,
            "id": "FIXTURE-demo",
            "category": "simple-bug",
            "prompt": "Make the deterministic change.",
            "expected_behavior": "The marker exists.",
            "baseline": {"path": "baseline", "sha256": digest},
            "scope": {"allowed_paths": ["marker.txt"], "excluded_paths": []},
            "grader": "grader.json",
            "test": "test.json",
            "commands": [],
            "non_goals": ["No provider invocation."],
        }), encoding="utf-8")
        (fixture / "grader.json").write_text(json.dumps({
            "type": "file_assertions", "test": "test.json"
        }), encoding="utf-8")
        (fixture / "test.json").write_text(json.dumps({
            "assertions": [{"path": "marker.txt", "contains": "DONE"}]
        }), encoding="utf-8")
        return fixture

    def test_fixture_baseline_hash_and_metadata_are_validated(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(temp)
            self.assertEqual(runner.validate_fixture(fixture)["id"], "FIXTURE-demo")
            (fixture / "baseline" / "README.txt").write_text("tampered\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "baseline hash"):
                runner.validate_fixture(fixture)

    def test_fixture_rejects_symlink_root(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(Path(temp) / "fixture")
            with patch.object(Path, "is_symlink", autospec=True,
                              side_effect=lambda path: path.name == "fixture"):
                with self.assertRaisesRegex(ValueError, "symlink"):
                    runner.validate_fixture(fixture)

    def test_fixture_rejects_non_object_grader_without_traceback(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(temp)
            (fixture / "grader.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "grader type"):
                runner.validate_fixture(fixture)

    def test_fixture_rejects_oversized_baseline_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(temp)
            (fixture / "baseline" / "large.bin").write_bytes(b"x" * (1024 * 1024 + 1))
            with self.assertRaisesRegex(ValueError, "snapshot exceeds"):
                runner.validate_fixture(fixture)

    def test_fixture_rejects_absolute_traversal_and_symlink_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(temp)
            task_path = fixture / "task.json"
            task = json.loads(task_path.read_text(encoding="utf-8"))
            for bad_path in ("../outside", r"C:\\outside", "/outside"):
                task["test"] = bad_path
                task_path.write_text(json.dumps(task), encoding="utf-8")
                with self.subTest(path=bad_path), self.assertRaises(ValueError):
                    runner.validate_fixture(fixture)
            task["test"] = "test.json"
            task_path.write_text(json.dumps(task), encoding="utf-8")
            test_file = fixture / "test.json"
            test = json.loads(test_file.read_text(encoding="utf-8"))
            for bad_path in ("../outside", r"C:\\outside", "/outside"):
                test["assertions"][0]["path"] = bad_path
                test_file.write_text(json.dumps(test), encoding="utf-8")
                with self.subTest(path=bad_path), self.assertRaisesRegex(ValueError, "assertion path"):
                    runner.validate_fixture(fixture)
            test["assertions"][0]["path"] = "marker.txt"
            test_file.write_text(json.dumps(test), encoding="utf-8")
            task["grader"] = "grader.json"
            task_path.write_text(json.dumps(task), encoding="utf-8")
            (fixture / "baseline" / "linked.txt").write_text("link", encoding="utf-8")
            with patch.object(Path, "is_symlink", autospec=True,
                              side_effect=lambda path: path.name == "linked.txt"):
                with self.assertRaisesRegex(ValueError, "symlink"):
                    runner.validate_fixture(fixture)

    def test_fixture_execution_requires_explicit_live_opt_in_without_invoking_executor(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(Path(temp) / "fixture")
            result = runner.run_fixture(fixture)
            self.assertEqual(result["invocation"], "NOT TESTED")
            self.assertEqual(result["grading"], "INCONCLUSIVE")

    def test_fixture_grader_reports_pass_fail_and_inconclusive(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(Path(temp) / "fixture")
            workspace = Path(temp) / "workspace"
            shutil.copytree(fixture / "baseline", workspace)
            self.assertEqual(runner.grade_fixture(fixture, workspace)["status"], "FAIL")
            (workspace / "marker.txt").write_text("DONE", encoding="utf-8")

            self.assertEqual(runner.grade_fixture(fixture, workspace)["status"], "PASS")
            grader = json.loads((fixture / "grader.json").read_text(encoding="utf-8"))
            grader["requires_env"] = ["EVAL_FIXTURE_REQUIRED"]
            (fixture / "grader.json").write_text(json.dumps(grader), encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True):
                self.assertEqual(runner.grade_fixture(fixture, workspace)["status"], "INCONCLUSIVE")

    def test_run_fixture_uses_owned_temporary_directory_and_redacts_output(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(Path(temp) / "fixture")
            created = []

            def executor(_task, workspace):
                created.append(workspace)
                (workspace / "marker.txt").write_text("DONE", encoding="utf-8")
                return 0

            result = runner.run_fixture(fixture, executor=executor)
            self.assertEqual(result["final_status"], "PASS")
            self.assertFalse(created[0].exists())
            self.assertNotIn("DONE", json.dumps(result))

    def test_fixture_command_grader_errors_and_timeouts_are_inconclusive(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(Path(temp) / "fixture")
            grader = {"type": "command", "command": ["python", "test.py"]}
            (fixture / "grader.json").write_text(json.dumps(grader), encoding="utf-8")
            workspace = Path(temp) / "workspace"
            shutil.copytree(fixture / "baseline", workspace)
            (workspace / "marker.txt").write_text("DONE", encoding="utf-8")
            with patch("evals.runner.run.bounded_process", side_effect=OSError("missing grader")):
                self.assertEqual(runner.grade_fixture(fixture, workspace, allow_command_graders=True)["status"], "INCONCLUSIVE")
            with patch("evals.runner.run.bounded_process", return_value={"returncode": -1, "timed_out": True, "output_truncated": False}):
                self.assertEqual(runner.grade_fixture(fixture, workspace, allow_command_graders=True)["status"], "INCONCLUSIVE")

    def test_fixture_executor_error_is_inconclusive_and_cleans_workspace(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(Path(temp) / "fixture")
            workspaces = []

            def executor(_task, workspace):
                workspaces.append(workspace)
                raise RuntimeError("execution failed")

            result = runner.run_fixture(fixture, executor=executor)
            self.assertEqual(result["final_status"], "INCONCLUSIVE")
            self.assertFalse(workspaces[0].exists())

    def test_fixture_grader_fails_when_workspace_changes_outside_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            fixture = self.make_fixture(Path(temp) / "fixture")
            workspace = Path(temp) / "workspace"
            shutil.copytree(fixture / "baseline", workspace)
            (workspace / "other.txt").write_text("out of scope", encoding="utf-8")
            self.assertEqual(runner.grade_fixture(fixture, workspace)["status"], "FAIL")

    def test_bounded_process_caps_combined_output(self):
        class FakeProcess:
            def __init__(self, *_args, **_kwargs):
                import io
                self.stdout = io.BytesIO(b"12345678")
                self.stderr = io.BytesIO(b"abcdefgh")
                self.returncode = 0

            def wait(self, timeout=None):
                return 0

        with patch("evals.runner.run.subprocess.Popen", FakeProcess):
            result = runner.bounded_process(["fake"], limit=8)
        self.assertLessEqual(len(result["stdout"].encode()) + len(result["stderr"].encode()), 8)
        self.assertTrue(result["output_truncated"])

    def test_all_required_fixture_categories_validate(self):
        fixtures = sorted(runner.FIXTURES.glob("*/task.json"))
        self.assertEqual(len(fixtures), 7)
        self.assertEqual({runner.validate_fixture(path.parent)["category"] for path in fixtures}, {
            "simple-bug", "api-feature", "database-migration", "refactor", "security", "frontend", "orchestration"
        })

    def test_trial_metrics_show_graded_and_eligible_denominators(self):
        summary = runner.summarize_trials([
            {"task_id": "A", "grading": "PASS"},
            {"task_id": "A", "grading": "FAIL"},
            {"task_id": "B", "grading": "INCONCLUSIVE"},
        ], k=2)
        self.assertEqual(summary["pass@1"]["denominator"], 0)
        self.assertEqual(summary["pass@k"]["denominator"], 1)
        self.assertEqual(summary["all_trials_success"]["denominator"], 1)
        self.assertEqual(summary["inconclusive_trials"], 1)

    def test_windows_cmd_resolution_uses_sibling_exe_without_shell(self):
        with tempfile.TemporaryDirectory() as temp:
            shim = Path(temp) / "opencode.cmd"
            executable = Path(temp) / "opencode.exe"
            shim.write_text('@echo off\\n"%dp0%\\node_modules\\opencode-ai\\bin\\opencode.exe" %*\\n', encoding="utf-8")
            nested = Path(temp) / "node_modules" / "opencode-ai" / "bin"
            nested.mkdir(parents=True)
            target = nested / "opencode.exe"
            target.write_text("", encoding="utf-8")
            with patch("evals.runner.run.os", SimpleNamespace(name="nt", sep=os.sep)), patch("evals.runner.run.shutil.which", return_value=str(shim)):
                self.assertEqual(resolve_executable("opencode"), [str(target.resolve())])


if __name__ == "__main__":
    unittest.main()
