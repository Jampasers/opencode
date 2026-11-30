import runpy
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = runpy.run_path(str(ROOT / "scripts" / "validate-skills"), run_name="validator_module")


class AgentReferenceTests(unittest.TestCase):
    def test_routing_section_accepts_agent_ids_and_paths(self):
        text = """### Agent Selection
| UI | `@product-designer` then `@software-engineer` |
| API | `agents/software-engineer.md` |
| Review | agent: code-reviewer |
"""
        self.assertEqual(
            VALIDATOR["unresolved_routing_agents"](text, {"product-designer", "software-engineer", "code-reviewer"}),
            [],
        )

    def test_routing_section_reports_unknown_agents_with_line_numbers(self):
        text = """### Agent Selection
| UI | `@frontend-nuxt` |

## Sequential Delegation
1. `@database` creates the schema
"""
        self.assertEqual(
            VALIDATOR["unresolved_routing_agents"](text, {"product-designer", "software-engineer"}),
            [("frontend-nuxt", 2), ("database", 5)],
        )

    def test_non_routing_alias_examples_are_ignored(self):
        text = """### Agent Selection
Use `@software-engineer` for implementation.

## CSS examples
Use `@media` and the `@angular/cli` package.
"""
        self.assertEqual(
            VALIDATOR["unresolved_routing_agents"](text, {"software-engineer"}),
            [],
        )

    def test_explicit_skill_references_are_checked_against_inventory(self):
        text = "Use `code-review-workflow` or `missing-skill` skills when applicable."
        self.assertEqual(
            VALIDATOR["unresolved_skill_references"](text, {"code-review-workflow"}),
            [("missing-skill", 1)],
        )

    def test_route_selectively_and_chain_sequence_validate_references(self):
        text = """Route selectively:
- Bug → `debugger`; code changes → `software-engineer`.

### Chain Sequence
1. `software-architect` → agree API
2. `qa-engineer` → verify
"""
        self.assertEqual(
            VALIDATOR["unresolved_routing_agents"](
                text,
                {"debugger", "software-engineer", "software-architect", "qa-engineer"},
            ),
            [],
        )

    def test_repository_routing_contract_uses_declared_agents(self):
        text = (ROOT / "skills" / "agent-delegation-contract" / "SKILL.md").read_text(encoding="utf-8")
        agent_names = {path.stem for path in (ROOT / "agents").glob("*.md")}
        self.assertEqual(VALIDATOR["unresolved_routing_agents"](text, agent_names), [])


if __name__ == "__main__":
    unittest.main()
