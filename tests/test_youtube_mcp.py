import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class YouTubeMcpIntegrationTests(unittest.TestCase):
    def test_remote_bridge_is_valid_python(self):
        source = (ROOT / "youtube_remote_mcp.py").read_text(encoding="utf-8")
        ast.parse(source)

    def test_remote_bridge_requires_constant_time_bearer_auth(self):
        source = (ROOT / "youtube_remote_mcp.py").read_text(encoding="utf-8")
        self.assertIn("hmac.compare_digest", source)
        self.assertIn("YOUTUBE_MCP_ACCESS_TOKEN", source)
        self.assertIn("override=True", source)
        self.assertIn("mcp.streamable_http_app()", source)
        self.assertIn("stateless_http = True", source)

    def test_remote_bridge_disables_static_host_allowlist_explicitly(self):
        source = (ROOT / "youtube_remote_mcp.py").read_text(encoding="utf-8")
        self.assertIn("TransportSecuritySettings", source)
        self.assertIn("enable_dns_rebinding_protection=False", source)

    def test_setup_pins_upstream_and_keeps_oauth_outside_repo(self):
        source = (ROOT / "scripts" / "setup-youtube-mcp.ps1").read_text(encoding="utf-8")
        self.assertIn("youtube-studio-mcp==$PackageVersion", source)
        self.assertIn(".youtube-mcp", source)
        self.assertIn("client_secret.json", source)
        self.assertIn("remote.env", source)

    def test_remote_launcher_binds_to_loopback(self):
        source = (ROOT / "scripts" / "start-youtube-remote.ps1").read_text(encoding="utf-8")
        self.assertIn("--host 127.0.0.1", source)
        self.assertNotIn("--host 0.0.0.0", source)
        self.assertIn("youtube-studio-mcp==0.3.1", source)

    def test_analyst_skill_exists_and_has_write_safety_guidance(self):
        skill = ROOT / "skills" / "youtube-studio" / "SKILL.md"
        source = skill.read_text(encoding="utf-8")
        self.assertIn("Read-only analysis is the default.", source)
        self.assertIn("request confirmation", source)


if __name__ == "__main__":
    unittest.main()
