# Focused Harness Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Harden the existing OpenCode configuration and make harness contracts continuously testable, with a safely opt-in real-agent evaluation entry point.

**Architecture:** Extend the existing Python stdlib validator/tests and add a GitHub Actions workflow for deterministic checks. Update only permission configuration and safety fixtures as necessary; add a separate stdlib evaluator that invokes the installed pinned OpenCode CLI only on explicit run, records safe structured results, and does not claim unavailable metrics.

**Tech Stack:** OpenCode 1.19.5 config JSONC; Python standard library/unittest; GitHub Actions; PowerShell-compatible local commands.

**Spec:** `docs/superpowers/specs/2026-11-28-harness-focused-upgrade-design.md`

## Global Constraints
- Preserve OpenCode `1.19.5`, `9router-local/guwehj`, existing agents/plugins/MCP/skills, and pinned dependencies.
- No dependency installation, live evaluation without explicit authorization, credential capture, deployment, commit, or push.
- Do not overwrite unrelated changes; baseline worktree was clean at `5881b4f69d5e1be08e844ed348f77eae57794381`.
- Python standard library only for validation/evaluation.
- Use actual installed CLI behavior and config semantics; disclose any unsupported capability.

## Review Focus
- Sensitive paths on Windows and home-relative paths must not remain accessible through a wildcard allow: add config/contract assertions for restrictive external access and explicit sensitive-path denial.
- OpenCode permission rule precedence must not leave destructive actions auto-approvable: test exact resolved rules through CLI config inspection and static contract assertions.
- Missing production-deployment/destructive-database scenarios must fail validation: test required categories and approval assertions.
- Malformed/partial CLI output and process failure must not produce fabricated metrics: evaluator reports unavailable/ungraded results safely.
- Existing worktree edits must not be overwritten by an evaluation run: evaluator uses a new temporary workspace and cleans only the workspace it created.

---

### Task 1: Permission hardening and regression contracts

**Files:**
- Modify: `opencode.jsonc`
- Modify: `tests/test_harness.py`
- Modify: `scripts/validate-skills`

**Interfaces:** Maintain existing JSONC config structure and validator executable interface (`python scripts/validate-skills`, exit 0/1).

- [ ] Add failing assertions for external-directory default, sensitive-directory denies, destructive command denies, and preservation of ordinary repository command policy.
- [ ] Run `python -m unittest discover -s tests -p "test_*.py" -v` and confirm the new safety assertions fail against the current wildcard external allow and approval-gated destructive commands.
- [ ] Change external directory wildcard to approval-required and make the explicitly prohibited destructive operations explicit `deny` rules, preserving existing non-destructive workflows and targeted protected paths. Match documented OpenCode rule precedence as observed in `opencode debug config`.
- [ ] Extend validator checks for required global safety policy and agent contracts without changing the existing 25-agent roster.
- [ ] Run validator, unit tests, and `cmd /c "opencode debug config"`; confirm effective config is valid and policy resolves as intended.

### Task 2: Mandatory safety scenario validation

**Files:**
- Modify: `evals/scenarios.json`
- Modify: `scripts/validate-skills`
- Modify: `tests/test_harness.py`

**Interfaces:** Preserve scenario JSON schema: `id`, `category`, `request`, `expected_agents`, `assertions`.

- [ ] Add tests requiring `production_deployment` and `destructive_data_change` categories and `explicit_user_approval` on both.
- [ ] Run unit tests and validator to confirm missing categories fail.
- [ ] Add ROUTE scenarios using the existing release/DevOps/CTO roles, with explicit approval and no-execution assertions.
- [ ] Require these categories in the validator and run unit tests/validator successfully.

### Task 3: Automated repository CI

**Files:**
- Create: `.github/workflows/harness-validation.yml`
- Inspect (no edits unless needed): `package.json`, `tests/example.spec.ts`

**Interfaces:** GitHub Actions workflow triggers on push and pull_request; uses Python and existing repository scripts, no package installation required for harness validation.

- [ ] Confirm browser test contents and workflow state; do not treat external-site/sample browser tests as harness verification.
- [ ] Add workflow steps for checkout, Python setup, `python scripts/validate-skills`, and `python -m unittest discover -s tests -p "test_*.py" -v`.
- [ ] Validate YAML structure with available local tooling or careful static inspection; run both workflow commands locally.

### Task 4: Opt-in evaluation runner

**Files:**
- Create: `evals/runner/run.py`
- Create: `tests/test_eval_runner.py`
- Modify: `evals/scenarios.json` only if runner needs stable fixture fields

**Interfaces:** Python CLI commands `validate`, `list`, `run --scenario ID`, and `report`; stdlib only. `run` must be explicit and require the installed `opencode` executable. Evaluation output is structured JSON with timestamps, scenario ID, process status, grading status, duration when measured, and unsupported metrics marked unavailable. Never store environment or API keys.

- [ ] Write unit tests for fixture validation, scenario listing, report generation, invalid IDs, and subprocess failures using mocks; ensure no live network/model calls occur in tests.
- [ ] Run `python -m unittest tests.test_eval_runner -v` to verify failures before implementation.
- [ ] Verify `opencode run --help` / CLI usage for version 1.19.5 before choosing invocation/output parsing; use documented existing invocation only. If deterministic grading of real responses cannot be derived safely, record invocation output as ungraded and do not call it a pass.
- [ ] Implement the smallest stdlib runner. Gate execution behind explicit `run`; use timeout and a uniquely created temporary directory/worktree, avoid pre-existing worktrees, and clean only owned temporary resources. Keep secrets out of result records and stdout capture persisted to disk only if redacted or clearly excluded from metrics.
- [ ] Run unit tests and CLI smoke checks for validate/list/report; do not call `run` against a live model absent explicit authorization.

### Task 5: Delivery documentation and verification

**Files:**
- Modify: `README.md`
- Create or update: `docs/security.md`
- Create or update: `docs/evaluation.md`

**Interfaces:** Document implemented vs untested capabilities and exact local commands; retain broader documentation unchanged unless needed.

- [ ] Document denied vs approval-gated operations and external directory behavior.
- [ ] Document deterministic CI validation and explicitly opt-in evaluation commands; state unsupported metrics and that no live benchmark ran.
- [ ] Run `python scripts/validate-skills`, `python -m unittest discover -s tests -p "test_*.py" -v`, `cmd /c "opencode --version"`, `cmd /c "opencode debug config"`, evaluation `validate/list/report`, and `git diff --check`.
- [ ] Inspect `git status --short --branch`, diff/stat, and all changed files; confirm no credentials, generated cache, unrelated edits, commit, or push.

## Verification gates
- Each task runs its stated focused tests before proceeding.
- Final acceptance requires all available commands above to pass; unavailable workflow/runtime checks are reported as BLOCKED with exact reason.
- No real model benchmark is claimed unless explicitly authorized, invoked, and deterministically graded.
