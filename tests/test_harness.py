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
        for path in (
            "~/.ssh/**", "**/.ssh/**", "~/.aws/**", "**/.aws/**",
            "~/.config/gcloud/**", "**/.config/gcloud/**", "~/.azure/**", "**/.azure/**",
            "~/.kube/**", "**/.kube/**", "~/.config/gh/**", "**/.config/gh/**",
            "~/.docker/config.json", "**/.docker/config.json", "~/.npmrc", "**/.npmrc",
            "~/.netrc", "**/.netrc", "~/.git-credentials", "**/.git-credentials",
            "**/.pypirc", "**/.env*", "**/*.pem", "**/*.p12", "**/*.pfx",
        ):
            self.assertEqual(rules.get(path), "deny", path)
        self.assertEqual(rules["*"], "ask")

    def test_permission_rule_keys_are_case_insensitively_unique(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        bash_rules = config["permission"]["bash"]
        normalized = [key.casefold() for key in bash_rules]
        self.assertEqual(len(normalized), len(set(normalized)))

    def test_command_permission_matrix_is_conservative_and_ordered(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        expected = {
            "git push -f": "git push -f*",
            "git push --force": "git push --force*",
            "git push origin main --force": "git push * --force*",
            "git reset --hard": "git reset --hard*",
            "git reset --hard HEAD~1": "git reset --hard*",
            "git clean -fd": "git clean*",
            "git clean -nfdx": "git clean*",
            "rm -r folder": "rm -r*",
            "rm -rf folder": "rm -r*",
            "Remove-Item -Recurse -Force folder": "Remove-Item -Recurse*",
            "Remove-Item folder -Force -Recurse": "Remove-Item * -Force*",
            "del /s folder": "del /s*",
            "rmdir /s folder": "rmdir /s*",
        }
        for command, pattern in expected.items():
            self.assertEqual(rules[pattern], "deny", (command, pattern))
        self.assertEqual(rules["git push *"], "ask")
        self.assertEqual(rules["git reset *"], "ask")
        self.assertEqual(rules["npm publish*"], "ask")
        self.assertEqual(rules["*"], "allow")

    def test_shell_wrappers_and_aliases_are_not_claimed_as_protected(self):
        self.assertTrue((ROOT / "docs" / "security.md").is_file())
        documentation = (ROOT / "docs" / "security.md").read_text(encoding="utf-8").lower()
        for limitation in ("cmd /c", "aliases", "command chaining", "scripts", "no sandbox"):
            self.assertIn(limitation, documentation)

    def test_agent_specific_bash_deny_is_not_overridden_by_global_policy(self):
        for name in ("engineering-manager", "cto", "security-auditor", "code-reviewer"):
            text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
            frontmatter = text.split("---", 2)[1]
            self.assertRegex(frontmatter, r"(?m)^\s+bash:\s*deny\s*$", name)

    def test_security_matrix_classifies_unsupported_command_syntax(self):
        matrix = json.loads((ROOT / "tests" / "security_command_matrix.json").read_text(encoding="utf-8"))
        commands = matrix.get("commands", []) if isinstance(matrix, dict) else matrix
        self.assertTrue(any(item["classification"] == "unsupported_or_unverified" for item in commands))
        self.assertTrue(any(item["command"].startswith("cmd /c") for item in commands))
        self.assertTrue(any("&&" in item["command"] or ";" in item["command"] for item in commands))

    def test_safe_command_policy_is_preserved(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        matrix = json.loads((ROOT / "tests" / "security_command_matrix.json").read_text(encoding="utf-8-sig"))
        self.assertIsInstance(matrix, dict, "security matrix must define commands and agents")
        commands = matrix.get("commands", [])
        self.assertEqual(rules["*"], "allow")
        safe_commands = [item for item in commands if item.get("classification") == "direct_contract" and item.get("expected_permission") == "allow"]
        self.assertTrue(safe_commands)
        for item in safe_commands:
            self.assertEqual(item["classification"], "direct_contract", item["command"])
            self.assertEqual(item["policy_rule"], "*", item["command"])
            self.assertEqual(rules[item["policy_rule"]], "allow", item["command"])

    def test_dangerous_git_rules_are_deny(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        matrix = json.loads((ROOT / "tests" / "security_command_matrix.json").read_text(encoding="utf-8-sig"))
        positions = {pattern: index for index, pattern in enumerate(rules)}
        expected_rules = (
            "git push -f*", "git push * -f*", "git push --force*", "git push * --force*",
            "git reset --hard*", "git reset * --hard*", "git clean*", "git rebase*",
            "git filter-branch*", "git filter-repo*", "git commit --amend*", "git commit * --amend*",
            "git branch -D*", "git reflog expire*", "git reflog delete*",
            "git gc --prune*", "git gc * --prune*",
        )
        for pattern in expected_rules:
            self.assertEqual(rules.get(pattern), "deny", pattern)
            self.assertGreater(positions[pattern], positions["*"])
        self.assertGreater(positions["git push -f*"], positions["git push *"])
        self.assertGreater(positions["git push * -f*"], positions["git push *"])
        self.assertGreater(positions["git push --force*"], positions["git push *"])
        self.assertGreater(positions["git push * --force*"], positions["git push *"])
        self.assertGreater(positions["git reset --hard*"], positions["git reset *"])
        self.assertGreater(positions["git reset * --hard*"], positions["git reset *"])
        self.assertEqual(rules["git push *"], "ask")
        self.assertEqual(rules["git reset *"], "ask")
        for item in matrix["commands"]:
            if item["classification"] == "direct_contract" and item["command"].startswith(("git push", "git reset", "git clean")) and item["expected_permission"] == "deny":
                self.assertEqual(item["classification"], "direct_contract", item["command"])
                self.assertEqual(rules[item["policy_rule"]], "deny", item["command"])
                self.assertGreater(positions[item["policy_rule"]], positions["*"])

    def test_destructive_local_rules_are_ask_or_explicitly_denied(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        matrix = json.loads((ROOT / "tests" / "security_command_matrix.json").read_text(encoding="utf-8-sig"))
        expected = {
            "rm *": "ask", "rm -r*": "deny", "rm * -r*": "deny", "rm --recursive*": "deny",
            "rm * --recursive*": "deny", "rm -f*": "deny", "rm * -f*": "deny",
            "Remove-Item *": "ask", "Remove-Item -Recurse*": "deny", "Remove-Item * -Recurse*": "deny",
            "Remove-Item -Force*": "deny", "Remove-Item * -Force*": "deny",
            "del *": "ask", "del /s*": "deny", "del * /s*": "deny",
            "vercel deploy --prod*": "ask", "supabase db reset*": "ask",
            "prisma migrate reset*": "ask", "terraform destroy*": "ask", "kubectl delete*": "ask",
            "erase *": "ask", "erase /s*": "deny", "erase * /s*": "deny",
            "rmdir *": "ask", "rmdir /s*": "deny", "rmdir * /s*": "deny",
            "rd *": "ask", "rd /s*": "deny", "rd * /s*": "deny",
            "vercel deploy --prod*": "ask", "supabase db reset*": "ask",
            "terraform destroy*": "ask", "kubectl delete*": "ask",
            "npm publish*": "ask", "pnpm publish*": "ask",
        }
        for pattern, permission in expected.items():
            self.assertEqual(rules.get(pattern), permission, pattern)
        for item in matrix["commands"]:
            if item["classification"] == "direct_contract" and item["expected_permission"] in ("ask", "deny"):
                self.assertEqual(item["classification"], "direct_contract", item["command"])
                self.assertEqual(rules.get(item["policy_rule"]), item["expected_permission"], item["command"])

    def test_vercel_production_flag_requires_approval(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        matrix = json.loads((ROOT / "tests" / "security_command_matrix.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(rules.get("vercel --prod*"), "ask")
        command = next(item for item in matrix["commands"] if item["command"] == "vercel --prod")
        self.assertEqual(command["classification"], "direct_contract")
        self.assertEqual(command["expected_permission"], "ask")
        self.assertEqual(command["policy_rule"], "vercel --prod*")
        for wrapper_command in ("cmd /c vercel --prod", "powershell -Command vercel --prod"):
            wrapper = next(item for item in matrix["commands"] if item["command"] == wrapper_command)
            self.assertEqual(wrapper["classification"], "unsupported_or_unverified")
            self.assertNotIn("expected_permission", wrapper)
            self.assertNotIn("policy_rule", wrapper)

    def test_force_delete_branch_forms_are_denied(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        matrix = json.loads((ROOT / "tests" / "security_command_matrix.json").read_text(encoding="utf-8-sig"))
        positions = {pattern: index for index, pattern in enumerate(rules)}
        self.assertEqual(rules.get("git branch *"), "ask")
        for pattern in (
            "git branch -D*", "git branch --delete --force*", "git branch --force --delete*",
            "git branch * --delete* --force*", "git branch * --force* --delete*",
            "git branch --delete * --force*", "git branch --force * --delete*",
            "git branch -d --force*", "git branch --force -d*", "git branch -D*",
            "git branch -d * -f*", "git branch -f * -d*", "git branch * -d * --force*",
            "git branch * --force* -d*", "git branch * -d --force*", "git branch * --force -d*",
            "git branch -df*", "git branch -fd*", "git branch * -df*", "git branch * -fd*",
        ):
            self.assertEqual(rules.get(pattern), "deny", pattern)
            self.assertGreater(positions[pattern], positions["git branch *"])
        for item in matrix["commands"]:
            if item["classification"] == "direct_contract" and item["command"].startswith("git branch") and item["expected_permission"] == "deny":
                self.assertEqual(rules[item["policy_rule"]], "deny", item["command"])
                self.assertGreater(positions[item["policy_rule"]], positions["git branch *"])

    def test_destructive_local_rules_follow_ask_rules(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        positions = {pattern: index for index, pattern in enumerate(rules)}
        for ask, denies in {
            "rm *": ("rm -r*", "rm * -r*", "rm --recursive*", "rm * --recursive*", "rm -f*", "rm * -f*"),
            "Remove-Item *": ("Remove-Item -Recurse*", "Remove-Item * -Recurse*", "Remove-Item *Recurse*", "Remove-Item -Force*", "Remove-Item * -Force*", "Remove-Item *Force*"),
            "del *": ("del /s*", "del * /s*"),
            "erase *": ("erase /s*", "erase * /s*"),
            "rmdir *": ("rmdir /s*", "rmdir * /s*"),
            "rd *": ("rd /s*", "rd * /s*"),
        }.items():
            self.assertEqual(rules.get(ask), "ask", ask)
            for deny in denies:
                self.assertEqual(rules.get(deny), "deny", deny)
                self.assertGreater(positions[deny], positions[ask], (ask, deny))

    def test_agent_bash_boundary_matches_matrix(self):
        matrix = json.loads((ROOT / "tests" / "security_command_matrix.json").read_text(encoding="utf-8-sig"))
        expected_agents = matrix["agents"]
        agent_files = {path.stem for path in (ROOT / "agents").glob("*.md")}
        self.assertEqual(set(expected_agents), agent_files)
        for name, expected in expected_agents.items():
            frontmatter = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8-sig").split("---", 2)[1]
            bash = re.search(r"(?m)^\s+bash:\s*(allow|ask|deny)\s*$", frontmatter)
            wildcard_deny = re.search(r'(?m)^\s+"\*":\s*deny\s*$', frontmatter)
            effective = bash.group(1) if bash else ("deny" if wildcard_deny else "allow")
            self.assertEqual(effective, expected, name)

    def test_shell_indirection_is_unverified(self):
        matrix = json.loads((ROOT / "tests" / "security_command_matrix.json").read_text(encoding="utf-8-sig"))
        commands = matrix["commands"]
        unverified = {item["command"] for item in commands if item["classification"] == "unsupported_or_unverified"}
        for command in (
            "cmd /c git push --force origin branch",
            "powershell -Command Remove-Item folder -Recurse -Force",
            "git push --force origin branch; echo done",
            "git push --force origin branch && echo done",
            "echo data > target",
            "./scripts/cleanup.ps1",
        ):
            self.assertIn(command, unverified)
        for item in commands:
            if item["classification"] == "unsupported_or_unverified":
                self.assertNotIn("expected_permission", item, item["command"])
                self.assertNotIn("policy_rule", item, item["command"])
        documentation = (ROOT / "docs" / "security.md").read_text(encoding="utf-8").lower()
        for limitation in ("static contract only", "cmd /c", "powershell", "command chaining", "redirection", "scripts"):
            self.assertIn(limitation, documentation)

    def test_prohibited_bash_operations_remain_denied_in_auto_mode(self):
        config = json.loads(re.sub(r"(?m)^\s*//.*$", "", (ROOT / "opencode.jsonc").read_text(encoding="utf-8-sig")))
        rules = config["permission"]["bash"]
        for command in (
            "git push -f*", "git push * -f*", "git push --force*", "git push * --force*",
            "git reset --hard*", "git reset * --hard*", "git rebase*", "git filter-branch*",
            "git filter-repo*", "git commit --amend*", "git commit * --amend*", "git branch -D*",
            "git reflog expire*", "git reflog delete*", "git gc --prune*", "git gc * --prune*", "git clean*",
            "rm -r*", "rm * -r*", "rm --recursive*", "rm * --recursive*", "rm -f*", "rm * -f*",
            "Remove-Item -Recurse*", "Remove-Item * -Recurse*",
            "Remove-Item -Force*", "Remove-Item * -Force*",
            "del /s*", "del * /s*", "erase /s*", "erase * /s*",
            "rmdir /s*", "rmdir * /s*", "rd /s*", "rd * /s*", "gh repo delete*",
        ):
            self.assertEqual(rules.get(command), "deny", command)
        self.assertEqual(rules["git push *"], "ask")
        self.assertEqual(rules["git reset *"], "ask")
        self.assertEqual(rules["rm *"], "ask")
        self.assertEqual(rules["Remove-Item *"], "ask")
        self.assertEqual(rules["*"], "allow")


if __name__ == "__main__":

    unittest.main()
