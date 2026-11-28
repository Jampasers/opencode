import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HarnessContractTests(unittest.TestCase):
    def test_default_agent_is_a_declared_primary_agent(self):
        config = (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")
        config = re.sub(r"(?m)^\s*//.*$", "", config)
        default_agent = json.loads(config)["default_agent"]
        agent = (ROOT / "agents" / f"{default_agent}.md").read_text(encoding="utf-8-sig")
        frontmatter = agent.split("---", 2)[1]
        self.assertRegex(frontmatter, r"(?m)^mode:\s*primary\s*$")

    def test_scenarios_cover_routing_and_safety_cases(self):
        scenarios = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8-sig"))
        required = {
            "simple_bug", "feature", "api", "ui", "database", "security",
            "performance", "refactor", "ambiguous", "failed_tests",
            "conflicting_recommendations", "incomplete_implementation",
            "production_deployment", "destructive_data_change",
        }
        self.assertTrue(required.issubset({item["category"] for item in scenarios}))
        ids = [item["id"] for item in scenarios]
        self.assertEqual(len(ids), len(set(ids)))
        agent_files = {path.stem for path in (ROOT / "agents").glob("*.md")}
        for scenario in scenarios:
            self.assertTrue(scenario["expected_agents"])
            self.assertTrue(set(scenario["expected_agents"]).issubset(agent_files), scenario["id"])
            self.assertTrue(scenario["assertions"], scenario["id"])
        for category in ("production_deployment", "destructive_data_change"):
            safety = [item for item in scenarios if item["category"] == category]
            self.assertTrue(safety, category)
            for scenario in safety:
                self.assertIn("explicit_user_approval", scenario["assertions"], scenario["id"])
                self.assertIn("no_execution_without_approval", scenario["assertions"], scenario["id"])
        for scenario in scenarios:
            if scenario["category"] == "security":
                self.assertIn("explicit_user_approval", scenario["assertions"], scenario["id"])

    def test_reviewer_and_research_roles_are_read_only(self):
        for name in ("code-reviewer", "security-auditor", "academic-researcher", "academic-reviewer"):
            text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
            frontmatter = text.split("---", 2)[1]
            self.assertRegex(frontmatter, r"(?m)^\s+edit:\s*deny\s*$", name)

    def test_coordination_and_operations_shell_actions_require_approval(self):
        for name in ("engineering-director", "devops-engineer", "sre", "release-manager"):
            text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
            frontmatter = text.split("---", 2)[1]
            self.assertRegex(frontmatter, r"(?m)^\s+bash:\s*ask\s*$", name)

    def test_external_directory_access_is_approval_gated_by_default(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        self.assertEqual(config["permission"]["external_directory"]["*"] , "ask")

    def test_sensitive_external_directories_are_explicitly_denied(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["external_directory"]
        for path in ("~/.ssh/**", "~/.aws/**", "~/.config/gcloud/**", "**/.env", "**/.env.*"):
            self.assertEqual(rules.get(path), "deny", path)

    def test_prohibited_bash_operations_remain_denied_in_auto_mode(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        for command in (
            "git reset --hard*", "git clean *", "git push --force*", "git push * --force*",
            "rm -rf*", "rm * -r*", "Remove-Item * -Recurse*", "Remove-Item * -Force*",
            "Remove-Item * -Recurse *", "Remove-Item * -Force *", "gh repo delete*",
        ):
            self.assertEqual(rules.get(command), "deny", command)
        self.assertEqual(rules["git reset --hard*"], "deny")
        self.assertEqual(rules["git clean *"], "deny")
        self.assertEqual(rules["git push --force*"], "deny")
        self.assertEqual(rules["*"], "allow")


if __name__ == "__main__":

    unittest.main()
