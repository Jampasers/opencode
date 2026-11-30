import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import scripts.orchestration as orchestration

from scripts.orchestration import _unsafe_scope_path, claim, create_task, get_task, transition


class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "tasks.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def task(self, task_id, allowed=("src/api/",), dependencies=None):
        return {
            "id": task_id,
            "title": task_id,
            "owner": "software-engineer",
            "priority": "HIGH",
            "dependencies": dependencies or [],
            "scope": {"allowed_paths": list(allowed), "excluded_paths": []},
            "acceptance_criteria": ["observable"],
            "verification": ["python -m unittest"],
        }

    def ready(self, task_id, **kwargs):
        create_task(self.task(task_id, **kwargs), self.db)
        return transition(task_id, "READY", path=self.db)

    def test_lifecycle_requires_evidence_for_done_and_can_reopen(self):
        self.ready("BE-001")
        claim("BE-001", "software-engineer", self.db)
        transition("BE-001", "REVIEW", path=self.db)
        transition("BE-001", "QA", path=self.db)
        with self.assertRaisesRegex(ValueError, "evidence"):
            transition("BE-001", "DONE", path=self.db)
        transition("BE-001", "DONE", ["tests passed"], self.db)
        self.assertEqual(get_task("BE-001", self.db)["status"], "DONE")
        self.assertEqual(get_task("BE-001", self.db)["artifacts"], ["tests passed"])
        self.assertEqual(transition("BE-001", "READY", path=self.db)["status"], "READY")

    def test_transition_rejects_unknown_status_before_database_access(self):
        self.ready("BE-001")
        with patch("scripts.orchestration.connect", side_effect=AssertionError("database opened")):
            with self.assertRaisesRegex(ValueError, "invalid status"):
                transition("BE-001", "NOT_A_STATUS", path=self.db)
        self.assertEqual(get_task("BE-001", self.db)["status"], "READY")

    def test_scope_validation_rejects_windows_absolute_and_traversal_paths(self):
        for path in (r"C:\Users\someone", r"..\outside", r"\\server\share"):
            with self.subTest(path=path):
                self.assertTrue(_unsafe_scope_path(path))
        self.assertFalse(_unsafe_scope_path("src/api/handlers"))

    def test_duplicate_ids_and_invalid_scope_are_rejected(self):
        create_task(self.task("BE-001"), self.db)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            create_task(self.task("BE-001"), self.db)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            create_task(self.task("BE-002", allowed=("../outside",)), self.db)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            create_task(self.task("BE-003", allowed=("..\\\\outside",)), self.db)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            create_task(self.task("BE-004", allowed=("C:\\\\Users\\\\someone",)), self.db)

    def test_dependencies_block_ready_until_done(self):
        create_task(self.task("BE-001"), self.db)
        create_task(self.task("BE-002", dependencies=["BE-001"]), self.db)
        with self.assertRaisesRegex(ValueError, "dependency"):
            transition("BE-002", "READY", path=self.db)
        transition("BE-001", "READY", path=self.db)
        claim("BE-001", "software-engineer", self.db)
        transition("BE-001", "REVIEW", path=self.db)
        transition("BE-001", "QA", path=self.db)
        transition("BE-001", "DONE", ["evidence"], self.db)
        self.assertEqual(transition("BE-002", "READY", path=self.db)["status"], "READY")


    def test_claim_detects_owner_and_overlapping_scope_conflicts(self):
        self.ready("BE-001")
        self.ready("BE-002", allowed=("src/api/handlers/",))
        claim("BE-001", "software-engineer", self.db)
        with self.assertRaisesRegex(ValueError, "owned"):
            claim("BE-002", "qa-engineer", self.db)
        with self.assertRaisesRegex(ValueError, "scope conflict"):
            claim("BE-002", "software-engineer", self.db)

    def test_invalid_task_ids_and_dependencies_are_rejected(self):
        for task_id in ("be-001", "BE-1", "BE-1234567", 123):
            with self.subTest(task_id=task_id):
                with self.assertRaisesRegex(ValueError, "id"):
                    create_task({**self.task("BE-001"), "id": task_id}, self.db)
        with self.assertRaisesRegex(ValueError, "dependencies"):
            create_task(self.task("BE-001", dependencies=["invalid"]), self.db)
        with self.assertRaisesRegex(ValueError, "dependencies"):
            create_task(self.task("BE-001", dependencies=[None]), self.db)

    def test_globs_with_overlapping_prefixes_conflict_conservatively(self):
        self.ready("BE-001", allowed=("src*/generated*.py",))
        self.ready("BE-002", allowed=("src-private/generated-final.py",))
        claim("BE-001", "software-engineer", self.db)
        with self.assertRaisesRegex(ValueError, "scope conflict"):
            claim("BE-002", "software-engineer", self.db)

    def test_filename_glob_conflicts_with_matching_path(self):
        self.ready("BE-001", allowed=("*.py",))
        self.ready("BE-002", allowed=("src/foo.py",))
        claim("BE-001", "software-engineer", self.db)
        with self.assertRaisesRegex(ValueError, "scope conflict"):
            claim("BE-002", "software-engineer", self.db)

    def test_sibling_scopes_do_not_conflict_and_globs_normalize_windows_separators(self):
        self.ready("BE-001", allowed=("src/api/",))
        self.ready("BE-002", allowed=("src/web/",))
        claim("BE-001", "software-engineer", self.db)
        self.assertEqual(claim("BE-002", "software-engineer", self.db)["status"], "IN_PROGRESS")

        self.ready("BE-003", allowed=(r"packages\api\**\*.py",))
        self.ready("BE-004", allowed=("packages/api/handlers/user.py",))
        claim("BE-003", "software-engineer", self.db)
        with self.assertRaisesRegex(ValueError, "scope conflict"):
            claim("BE-004", "software-engineer", self.db)

        self.ready("BE-005", allowed=("src/files/report*.csv",))
        self.ready("BE-006", allowed=("src/files/report-final.csv",))
        claim("BE-005", "software-engineer", self.db)
        with self.assertRaisesRegex(ValueError, "scope conflict"):
            claim("BE-006", "software-engineer", self.db)

    def test_excluded_scope_does_not_hide_overlapping_glob_file(self):
        task = self.task("BE-001", allowed=("src/**",))
        task["scope"]["excluded_paths"] = ["src/generated*.py"]
        create_task(task, self.db)
        transition("BE-001", "READY", path=self.db)
        self.ready("BE-002", allowed=("src/app.py",))
        claim("BE-001", "software-engineer", self.db)
        with self.assertRaisesRegex(ValueError, "scope conflict"):
            claim("BE-002", "software-engineer", self.db)

    def test_excluded_subtree_does_not_conflict_with_another_task(self):
        task = self.task("BE-001", allowed=("src/**",))
        task["scope"]["excluded_paths"] = ["src/generated/**"]
        create_task(task, self.db)
        transition("BE-001", "READY", path=self.db)
        self.ready("BE-002", allowed=("src/generated/api.py",))
        claim("BE-001", "software-engineer", self.db)
        self.assertEqual(claim("BE-002", "software-engineer", self.db)["status"], "IN_PROGRESS")

    def test_task_git_integration_scenarios_use_only_temporary_repo(self):
        repo = Path(self.temp.name) / "repo"
        repo.mkdir()

        def git(*args):
            output = Path(self.temp.name) / "git-output.txt"
            with output.open("w", encoding="utf-8") as stream:
                subprocess.run(["git", "-C", str(repo), *args], check=True, stdout=stream, stderr=subprocess.DEVNULL)
            return output.read_text(encoding="utf-8").strip()

        git("init")
        git("checkout", "-b", "main")
        git("config", "user.name", "Task Test")
        git("config", "user.email", "task-test@example.invalid")
        (repo / "base.txt").write_text("base\n", encoding="utf-8")
        (repo / "conflict.txt").write_text("base\n", encoding="utf-8")
        git("add", "base.txt", "conflict.txt")
        git("commit", "-m", "baseline")
        baseline = git("rev-parse", "HEAD")
        git("branch", "task/BE-001", baseline)
        self.assertEqual(git("rev-parse", "task/BE-001"), baseline)

        git("checkout", "task/BE-001")
        (repo / "editor-notes.txt").write_text("uncommitted second-editor change\n", encoding="utf-8")
        self.assertIn("editor-notes.txt", git("status", "--short"))
        git("checkout", "main")
        self.assertEqual((repo / "editor-notes.txt").read_text(encoding="utf-8"), "uncommitted second-editor change\n")
        (repo / "conflict.txt").write_text("main\n", encoding="utf-8")
        git("commit", "-am", "main change")
        git("checkout", "task/BE-001")
        (repo / "conflict.txt").write_text("task\n", encoding="utf-8")
        git("commit", "-am", "task change")
        merge = subprocess.run(["git", "-C", str(repo), "merge-tree", "--write-tree", "main", "HEAD"], capture_output=True, text=True)
        self.assertNotEqual(merge.returncode, 0)
        self.assertIn("conflict", (merge.stdout + merge.stderr).lower())

        task = {**self.task("BE-001"), "verification": ["python -m unittest tests.test_orchestration -v"]}
        create_task(task, self.db)
        transition("BE-001", "READY", path=self.db)
        with self.assertRaisesRegex(ValueError, "owned"):
            claim("BE-001", "second-editor", self.db)
        ledger_task = get_task("BE-001", self.db)
        self.assertEqual(ledger_task["verification"], ["python -m unittest tests.test_orchestration -v"])
        self.assertEqual(ledger_task["artifacts"], [])
        self.assertEqual(git("branch", "--show-current"), "task/BE-001")
        self.assertEqual(git("rev-parse", "task/BE-001"), git("rev-parse", "HEAD"))
        self.assertEqual(git("status", "--porcelain"), "?? editor-notes.txt")

    def test_blocked_transition_requires_and_records_reason(self):
        self.ready("BE-001")
        with self.assertRaisesRegex(ValueError, "reason"):
            transition("BE-001", "BLOCKED", path=self.db)
        task = transition("BE-001", "BLOCKED", path=self.db, reason="Waiting on API access")
        self.assertEqual(task["block_reason"], "Waiting on API access")

    def test_done_requires_nonblank_acceptance_evidence(self):
        for index, evidence in enumerate(("   ", ["", "  "]), start=1):
            with self.subTest(evidence=evidence):
                task_id = f"BE-{index:03}"
                self.ready(task_id, allowed=(f"src/{index}/",))
                claim(task_id, "software-engineer", self.db)
                transition(task_id, "REVIEW", path=self.db)
                transition(task_id, "QA", path=self.db)
                with self.assertRaisesRegex(ValueError, "evidence"):
                    transition(task_id, "DONE", evidence, self.db)

    def test_claim_renewal_extends_live_lease_and_conflicts_with_reclaim(self):
        self.ready("BE-001")
        claim("BE-001", "software-engineer", self.db)
        with closing(sqlite3.connect(self.db)) as db:
            before = db.execute("SELECT expires FROM locks WHERE task_id='BE-001'").fetchone()[0]
        orchestration.renew_claim("BE-001", "software-engineer", self.db, lease_seconds=1200)
        with closing(sqlite3.connect(self.db)) as db:
            after = db.execute("SELECT expires FROM locks WHERE task_id='BE-001'").fetchone()[0]
        self.assertGreater(after, before)

        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE locks SET expires=0 WHERE task_id='BE-001'")
        with self.assertRaisesRegex(ValueError, "expired"):
            orchestration.renew_claim("BE-001", "software-engineer", self.db)
        claim("BE-001", "software-engineer", self.db)
        self.assertEqual(get_task("BE-001", self.db)["status"], "IN_PROGRESS")

    def test_transition_to_review_releases_cooperative_lock(self):
        self.ready("BE-001")
        claim("BE-001", "software-engineer", self.db)
        transition("BE-001", "REVIEW", path=self.db)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertIsNone(db.execute("SELECT 1 FROM locks WHERE task_id='BE-001'").fetchone())

    def test_stale_lock_recovers_after_owner_process_exits(self):
        self.ready("BE-001")
        claim("BE-001", "software-engineer", self.db)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE locks SET pid=999999999, expires=? WHERE task_id='BE-001'", (orchestration.time.time() + 900,))
        with patch("scripts.orchestration.os.kill", side_effect=ProcessLookupError):
            claim("BE-001", "software-engineer", self.db)
        self.assertEqual(get_task("BE-001", self.db)["status"], "IN_PROGRESS")

    def test_active_task_persists_for_session_recovery(self):
        self.ready("BE-001")
        claim("BE-001", "software-engineer", self.db)
        self.assertEqual(get_task("BE-001", self.db)["owner"], "software-engineer")
        self.assertEqual(get_task("BE-001", self.db)["status"], "IN_PROGRESS")


if __name__ == "__main__":
    unittest.main()
