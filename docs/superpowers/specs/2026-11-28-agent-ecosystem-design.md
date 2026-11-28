# AI Engineering Organization Design

## Intent
Turn the portable global OpenCode configuration into an evidence-driven AI engineering organization without a role-per-task swarm. Preserve useful agents, skills, model routing, plugins, MCPs, and safety controls while providing clear ownership, delegation, approvals, and task verification.

## Goals
- Select a primary Engineering Director to classify requests, route only relevant specialists, and retain integration/verification responsibility.
- Cover distinct product, requirements, architecture, implementation, quality, security, reliability, and release responsibilities while reusing the installed skills.
- Define task contracts, workflow modes, task status/evidence rules, stop conditions, and user approval boundaries.
- Preserve the configured `9router-local/guwehj` model as the inherited default; do not guess model IDs or quality/cost capabilities.
- Make setup and validation catch broken role references, permission drift, and untested routing/evaluation examples.

## Non-goals
- Replace the useful existing specialist roster or add technology-specific agents already covered by skills.
- Add dependencies, modify credentials or external/global state, change provider/MCP/plugin settings, or automatically deploy.
- Claim measured quality/token improvements without executed repeatable evaluations and a baseline.

## Approaches
1. Large role-by-role roster plus separate commands/hooks — maximizes named roles but duplicates skills and adds maintenance/context overhead.
2. Lean hierarchy with a primary coordinator, missing domain specialists, shared routing and evaluation docs — selected; preserves existing specialists and uses concise role prompts.
3. Keep existing subagents and rely on implicit default orchestration — no migration risk but leaves routing, approvals, and coordination implicit.

## Decisions
- Preserve current academic, codebase-memory tiers, architecture, implementation, debugging, QA, review, requirements, and security agents.
- Add one primary `engineering-director` coordinator; add only gaps from the requested organization: `product-manager`, `business-analyst`, `product-designer`, `performance-engineer`, `devops-engineer`, `sre`, and `release-manager`. Reuse skills for API/database/mobile specialists rather than duplicate them.
- Configure `engineering-director` as `default_agent`, with inherited model and the same authority limits as the user instructions. It routes/delegates but cannot bypass explicit approval.
- Keep the 9Router model inherited; no unverified per-agent model overrides.
- Document authority and handoff contracts in the catalog, and add compact, repeatable scenario-based routing/evaluation checks without claiming performance benchmarks.
- Expand existing validator and setup’s required-agent checks; preserve config provider, MCP, plugin, and global permission behavior.

## Constraints
- Windows portable setup, OpenCode root config layout, current provider alias and environment-based API key.
- No destructive or production action without explicit user approval; reviewer/researcher roles remain read-only.
- Use current OpenCode config schema and existing repo test tooling; do not install dependencies to verify.
- Report factual audit findings and distinguish executed validation from unmeasured outcomes.

## OpenCode configuration
Set `default_agent` to `engineering-director` and define that prompt in `agents/engineering-director.md` with `mode: primary`; subagents remain optional. Config schema confirms `default_agent` is a string and agent mode supports `primary`, `subagent`, and `all`.

## Verification
Run `python scripts/validate-skills`, available `npm`/Playwright tests without installing missing dependencies, setup `-DryRun`, `opencode debug config` when CLI is available, JSONC/config parsing, routing fixture checks, and `git diff --check`. Do not interpret clean checks as a measured benchmark.