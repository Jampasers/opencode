# Agent Ecosystem Audit and Improvement Plan

> **For agentic workers:** Execute natively in this session. Preserve user changes; do not commit.

**Goal:** Improve the portable OpenCode agent setup with a compact specialist roster, clear orchestration, maintainable model routing, and executable validation.

**Architecture:** Keep root-layout agents and shared skills. Add focused subagents, one catalog/workflow/routing guide, and extend existing Python validation and setup checks. Preserve the configured 9Router default without unverified per-agent model overrides.

**Tech Stack:** OpenCode markdown agent frontmatter; JSONC; Python stdlib validator; PowerShell 5.1 setup.

**Spec:** `docs/superpowers/specs/2026-11-28-agent-ecosystem-design.md`

## Global Constraints
- Preserve current provider, plugins, MCP servers, permissions, and existing agent behavior.
- No new dependencies, secret values, production actions, or commits.
- Respect read-only permissions for analyst/reviewer roles; changes to production require approval.
- Every cited/assigned model must exist in the configured 9Router catalog; inherit verified default where capability mapping is unverified.

## Review Focus
- Setup silently omits new agents — verify required-agent packaging recognizes each new file.
- Validator misses malformed/duplicate agent metadata — add coverage for all agent files.
- Agent references to missing skills — check referenced skills.
- Model overrides could break routing — verify there are no unverified overrides.
- Existing academic/codebase behavior could regress — run prior validator and inspect existing definitions unchanged.

---

### Task 1: Add specialists and ecosystem documentation

**Files:** Create nine agent markdown files; create `docs/agents.md`; update `README.md`.

- [x] Preserve the six current definitions and skills.
- [x] Add scoped requirements, architecture, implementation, debugging, review, QA, security, assignment analysis, and academic tutoring agents with explicit permissions and reports.
- [x] Document existing and new agents, role selection, conditional workflow handoffs, skills, permission boundaries, and verified model routing.
- [x] Ensure README links to the catalog and its repository layout lists agents accurately.

### Task 2: Validate and package all agents

**Files:** Modify `scripts/validate-skills`, `scripts/setup.ps1`.

- [x] Validate all agent files have unique filename/role, description, supported mode, and edit permission expectations.
- [x] Validate referenced local skill names exist and model IDs use provider/model syntax. No agent overrides are assigned; current configured default is retained.
- [x] Preserve existing academic-specific checks.
- [x] Add all nine files to setup required-agent checks.

### Task 3: Verify repository state

**Files:** No further changes expected.

- [x] Run `python scripts/validate-skills` — passed (3 academic skills, 15 agents).
- [x] Validate `opencode.jsonc` and resolve OpenCode config with `opencode debug config` — passed; setup dry run parsed JSONC and found 15 agents.
- [x] Run setup `-DryRun` — passed; no environment changes were applied.
- [ ] Playwright test — blocked: local `@playwright/test` module is absent; not installed to avoid unrelated dependency installation.
- [x] `git diff --check` passed; pre-existing untracked `preview-cv.png` was left untouched. Review final diff manually.
