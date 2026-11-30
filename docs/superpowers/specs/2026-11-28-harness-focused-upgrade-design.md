# AI Engineering Harness Focused Upgrade Design

## Intent
Improve the existing OpenCode harness where evidence shows high-risk gaps, without replacing the pinned runtime, 25-agent roster, provider, plugins, or skill library. The CEO/Product Owner retains final authority; changes remain uncommitted and local.

## Goals
- Require approval for external directory access by default and explicitly deny destructive commands that must not run even in auto mode.
- Validate agent routing, role presence, permission contracts, skill references, and critical safety evaluation categories in local tests and CI.
- Add an opt-in local real-agent evaluation entry point based on verified OpenCode 1.19.5 CLI behavior; never run it in normal CI or installation.
- Preserve full skill installation, current model default, and pinned dependencies.

## Non-goals
- No OpenCode major upgrade, dependency installation, live model benchmark, production operation, publish, commit, or push.
- No comprehensive rewrite of all agent prompts, skill profile manager, persistent task ledger, worktree automation, or CBM plugin changes.
- No claim that deterministic metadata tests measure actual LLM quality.

## Approaches
1. Focused hardening (selected): use existing Python validator/tests and GitHub Actions, add a small stdlib evaluation runner, and adjust the current OpenCode config. This delivers independently testable high-priority controls with minimal stack changes.
2. Extended: also revise setup/sync, task orchestration and plugin lifecycle. This addresses broader risks but expands blast radius and requires separately validated interfaces.
3. Full rewrite: rework all agents, skills and runtime architecture. Rejected because current pinned components work and broad replacement would weaken reviewability and increase regression risk.

## Design decisions
- Keep OpenCode 1.19.5 and validate actual configuration through `opencode debug config`; use the installed CLI as the compatibility baseline.
- External directory glob defaults to `ask`; sensitive locations and destructive actions are denied explicitly using matching rules tested against configuration semantics. Existing normal repository work remains available.
- Extend `scripts/validate-skills` and `tests/test_harness.py` as the contract source; make critical safety scenario removal fail validation.
- CI runs Python validation and unit tests. Browser sample tests are not treated as a harness-validation substitute.
- Evaluation runner is Python stdlib, separate from installation/CI. `validate`, `list`, `run`, and `report` are supported only as verified by implementation; a live run requires an explicit invocation, bounded runtime, and isolated temporary workspace. Results exclude credentials; unsupported measurements are marked unavailable.
- Keep model default `9router-local/guwehj`; no model-quality claims absent repeated measured evaluation.

## Acceptance criteria
- Runtime resolves config without errors on installed OpenCode 1.19.5.
- External access is no longer wildcard-allowed; explicit secret paths and destructive commands are denied; ordinary repository commands remain usable.
- Validator and unit tests fail when mandatory role/permission/routing contracts or required safety scenarios are removed.
- CI executes configuration/agent/permission/routing/skill/scenario validators and Python unit tests on pushes and pull requests.
- Evaluation runner validates/lists fixtures and reports deterministic status; live execution is opt-in and never claimed successful without invocation and grading evidence.
- Required local commands run where available, `git diff --check` passes, and no changes are committed or pushed.

## Builder decisions
Retain current YAML/frontmatter conventions and Python standard library only; avoid modifying generated plugin code and installer/sync scripts in this focused delivery. Any unavailable runtime behavior is reported as a limitation rather than inferred.
