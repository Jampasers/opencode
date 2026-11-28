# AI Engineering Organization Implementation Plan

> **For agentic workers:** Execute natively in this session. Preserve user changes; do not commit.

**Goal:** Make this portable OpenCode setup coordinate relevant specialists through clear ownership, approvals, scoped delegation, and evidence-based quality gates.

**Architecture:** Keep root-layout agent files, existing specialists and reusable skills. Configure a primary Engineering Director; add only missing leadership/product/operations roles; centralize routing, authority and evaluation guidance in `docs/agents.md`; extend existing validation and setup checks.

**Tech Stack:** OpenCode markdown agent frontmatter; JSONC; Python stdlib validator; PowerShell 5.1 setup.

**Spec:** `docs/superpowers/specs/2026-11-28-agent-ecosystem-design.md`

## Global Constraints
- Preserve current provider, plugins, MCP servers, global permissions and existing agent behavior.
- No new dependencies, secret values, production actions, destructive operations, or commits.
- User retains final authority over product direction, costs, risky/destructive/irreversible actions and production deployment.
- Keep read-only roles read-only; use inherited `9router-local/guwehj` without unverified model overrides.
- Do not claim measured benchmark outcomes without running repeatable baseline/comparison tests.

## Review Focus
- Primary role/default config mismatch — parse JSONC and use `opencode debug config` if available.
- Required agent omitted by portable setup — verify each new role in setup's required list and dry run.
- Reviewer/researcher gets editing ability or implementation role lacks necessary permissions — test expected edit rules.
- Missing, duplicate or stale route/skill links — run validator and routing fixture cases.
- Unsafe deployment/data-loss actions treated as authorized — assert routing docs and role prompts require explicit approval.

---

### Task 1: Add missing hierarchy and domain roles

**Files:** Create `agents/engineering-director.md`, `agents/cto.md`, `agents/engineering-manager.md`, `agents/product-manager.md`, `agents/business-analyst.md`, `agents/product-designer.md`, `agents/performance-engineer.md`, `agents/devops-engineer.md`, `agents/sre.md`, `agents/release-manager.md`; modify `opencode.jsonc`.

- [x] Define primary coordinator with quick/standard/full/incident routing, bounded task contracts, stop/escalation conditions and no unsupported claims of tool-enforced behavior.
- [x] Define narrow role authority, inputs/outputs, boundaries, delegation, approval limits and completion evidence for each added subagent.
- [x] Set `default_agent` to the primary role without altering model/provider/MCP/plugins/global permissions.

### Task 2: Specify organization flow and evaluation

**Files:** Modify `docs/agents.md`, `README.md`.

- [x] Map Level 0–3 decision authority; use existing QA/security reviewers as leads rather than duplicate agents.
- [x] Document adaptive routing, task statuses/IDs, required delegation contract, structured handoffs, conflict resolution and stop/revision limits.
- [x] Add risk-proportional quality gates and explicit approval conditions; distinguish skipped from passed gates.
- [x] Document token efficiency, available model constraints, agent onboarding/maintenance, and a practical unbenchmarked evaluation matrix.

### Task 3: Validate and package roles

**Files:** Modify `scripts/validate-skills`, `scripts/setup.ps1`; add compact validator checks as appropriate.

- [x] Enforce known agent references, routing case coverage, unique role metadata, primary default existence, and edit-permission expectations for every role.
- [x] Include all roles in setup's required-agent list and ensure its validation checks the configured default role exists.
- [x] Preserve existing academic-specific and skill-reference checks; do not hardcode additional model IDs.

### Task 4: Run verification and inspect changes

**Files:** All changed files.

- [x] `PYTHONDONTWRITEBYTECODE=1 python -m unittest tests.test_harness -v` — 4 passed.
- [x] `python scripts/validate-skills` — passed; 3 academic skills and 25 agents valid.
- [x] `cmd /c "opencode debug config"` — passed with `default_agent: engineering-director`; provider, MCPs, plugins and global permissions retained.
- [x] `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1 -DryRun` — passed; reports 25 agents and configured primary; no changes applied.
- [x] `git diff --check` — passed (Git reports expected LF-to-CRLF working-tree notices).
- [ ] `cmd /c "npx playwright test"` — blocked: `@playwright/test` is not installed locally; not installed to avoid unrelated environment changes.
- [x] No npm lint/typecheck scripts are declared; no live agent benchmark or token/runtime measurement was performed. Final config diff confirms only `default_agent` changed; no commits made.
