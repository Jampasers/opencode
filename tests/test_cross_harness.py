import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CrossHarnessContractTests(unittest.TestCase):
    def test_double_click_launcher_exists_and_targets_cross_harness_selector(self):
        launcher = (ROOT / "setup-harnesses.cmd").read_text(encoding="utf-8").lower()
        self.assertIn("scripts\\setup-harnesses.ps1", launcher)
        self.assertIn("%*", launcher)
        self.assertIn("powershell.exe", launcher)

    def test_cross_harness_setup_script_exists_and_covers_supported_hosts(self):
        path = ROOT / "scripts" / "setup-harnesses.ps1"
        self.assertTrue(path.is_file())
        text = re.sub(r"\\+", r"\\", path.read_text(encoding="utf-8").lower())
        for token in (
            "codex", ".codex",
            "claude", ".claude", "claude.md",
            "gemini", "gemini.md", ".gemini",
            "antigravity", "-scope", "-dryrun", "-resolveconflicts",
        ):
            self.assertIn(token.lower(), text, token)
        for token in (
            ".agents\\skills",
            ".claude\\skills",
            ".claude\\agents",
            "$configroot",
            "join-path $configroot 'skills'",
            "join-path $configroot 'agents'",
            "join-path $geminiroot 'gemini.md'",
            "join-path $geminiroot 'agents'",
            "join-path $projectroot '.gemini\\agents'",
        ):
            self.assertIn(token.lower(), text, token)

    def test_gemini_cli_uses_its_native_context_agent_and_skill_locations(self):
        text = (ROOT / "scripts" / "setup-harnesses.ps1").read_text(encoding="utf-8").lower()
        self.assertIn("'gemini' { 'gemini' }", text)
        self.assertIn("convert-agentforgeminicli", text)
        self.assertIn("kind: local", text)
        self.assertIn("gemini cli: gemini.md + shared skills + local custom agents", text)
        self.assertIn("if ('codex' -notin $selectedharnesses)", text)

    def test_interactive_selector_includes_opencode_and_other_harnesses(self):
        text = (ROOT / "scripts" / "setup-harnesses.ps1").read_text(encoding="utf-8").lower()
        for token in (
            "'opencode'", "resolve-harnessselection", "select setup targets",
            "numbermap", "'codex'", "'claude'", "'gemini'", "'antigravity'",
            "install-opencode", r"scripts\setup.ps1", "use 1-5",
        ):
            self.assertIn(token, text, token)

    def test_shared_skill_and_instruction_contract_is_documented(self):
        docs = (ROOT / "docs" / "harnesses.md").read_text(encoding="utf-8").lower()
        for token in (
            "agents.md", "skil", "codex cli", "claude code", "gemini cli",
            "gemini.md", "~/.gemini/agents", "antigravity cli",
            "permission", "mcp", "provider",
        ):
            self.assertIn(token, docs, token)

    def test_cross_harness_does_not_replace_opencode_native_config(self):
        text = (ROOT / "scripts" / "setup-harnesses.ps1").read_text(encoding="utf-8")
        self.assertIn("Jampasers/opencode", text)
        self.assertIn("No secrets or provider credentials were written.", text)
        self.assertIn("Write-SafeText", text)
        self.assertIn("Copy-SkillSet", text)

    def test_root_agents_remains_the_canonical_instruction_source(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("Cross-harness portability", agents)
        self.assertIn("OpenCode", agents)
        self.assertIn("Codex", agents)
        self.assertIn("Claude Code", agents)
        self.assertIn("Gemini CLI", agents)
        self.assertIn("Antigravity", agents)


if __name__ == "__main__":
    unittest.main()
