# Agent Ecosystem Design

## Intent
Make this portable global OpenCode setup practical for engineering and university tasks without a role-per-agent sprawl. Keep the six existing agents, add focused roles that cover missing high-frequency work, reuse the existing skill library, and document routing and handoffs. Preserve provider, MCP, plugins, permissions, and setup behavior except for recognizing new agent files.

## Goals
- Add requirements analysis, software architecture, general implementation, debugging, review, QA, security review, assignment analysis, and student-level technical tutoring.
- Give read-only roles least privilege and reserve editing for implementation roles.
- Keep all agent model selection inherited from configured `9router-local/guwehj`; no unverified per-agent overrides.
- Validate agent metadata, skills, routing references, and setup packaging.

## Non-goals
- Create a separate agent for every technology or role in the request.
- Add dependencies, alter provider/MCP/plugin configuration, modify user/global config, or add duplicate procedural skills.
- Automatically deploy, alter production data, or perform destructive actions.

## Approaches
1. Large role-by-role roster — broad discoverability but duplicates existing skills and raises maintenance/routing overhead.
2. Lean specialists plus reusable skills — selected; adds only distinct engineering and coursework responsibilities and documents when to route to an existing skill.
3. One general agent with no specialists — least maintenance but weakens independent review and academic/source boundaries.

## Decisions
- Preserve existing six agents and their responsibilities.
- Add nine subagents: requirements-analyst, software-architect, software-engineer, debugger, code-reviewer, qa-engineer, security-auditor, assignment-analyst, academic-tutor. Use existing academic researcher/writer/reviewer and codebase-memory tiers.
- Avoid model overrides. The current config verifies `9router-local/guwehj`; the CLI catalog lists further IDs, but does not establish their task-quality or fallback semantics.
- Extend the existing validator and setup's required-agent check; add catalog/workflow/routing documentation.

## Constraints
- Windows portable setup, OpenCode root config layout, current provider alias and environment-based API key.
- Existing permissions and user modifications must remain untouched outside this repository.
- Validate with the existing Python validator, npm/Playwright checks where applicable, JSONC parsing, and git diff review.
