# Security policy

## Threat model and policy

This policy reduces accidental high-impact actions issued through OpenCode's permission-aware Bash tool. It is not a boundary against malicious code, alternate executables, nested interpreters, or tools that bypass that permission check.

The Bash default remains `allow` to preserve ordinary development commands. Narrow rules follow broad rules because the last matching rule wins; explicit `deny` rules for force-push and destructive Git-history operations must remain later than any broad `ask` rule. The deny set includes `git push` with `-f`/`--force`, `git reset --hard`, `git clean`, `git rebase`, `git filter-branch`, `git filter-repo`, `git commit --amend`, `git branch -D`, reflog expire/delete, and `git gc` prune forms. Generic pushes/resets and covered local deletion commands ask for approval; covered recursive/forced deletion variants are denied.
 Production deploy, database reset/migration reset, infrastructure destroy/delete, repository deletion, and package publishing require an `ask` rule where the command form is covered. External-directory access defaults to `ask`, with explicit denies for credential/config locations and key/environment-file patterns present in `opencode.jsonc`.

Explicit `deny` is not auto-approved. `ask` may be auto-approved when OpenCode auto mode is enabled; do not use auto mode for operations that require human approval. The command matrix is a static contract, not a complete inventory of shell behavior.

## Agent matrix and inheritance

`tests/security_command_matrix.json` records the expected Bash boundary for all 25 files under `agents/`. An explicit per-agent Bash permission controls that agent's Bash tool. Agents without an explicit Bash override inherit the global `allow`; agents using a wildcard permission map with `"*": deny` are denied Bash. The primary `engineering-director` explicitly uses `bash: ask`. Per-agent `deny` remains restrictive; `ask` is subject to auto mode. The validator fails if the agent file set or effective contract drifts from the matrix.

## Evidence and verification

- **Runtime evidence:** `cmd /c "opencode --version"` reported `1.19.5`. `cmd /c "opencode debug config"` parsed and resolved this configuration. It shows effective configuration values only; it is not an authorization decision.
- **Static contract:** `tests/test_harness.py`, `scripts/validate-skills`, and `tests/security_command_matrix.json` compare expected rules, rule order, agent Bash contracts, safe default commands, unverified syntax, and explicit agent/skill references. Reference checks recognize declared routing/handoff sections and agent skill declarations; they are not a general-purpose natural-language reference scanner. These checks do not invoke destructive commands and are not behavior tests.
- **Matcher boundary:** The installed v1.19.5 CLI's debug interface exposes only `debug config` (plus unrelated diagnostics), and the installed package contains the standalone executable rather than an exposed permission-matcher API. Calling `opencode run` with a command would risk a permission prompt/action and could call the configured model. Therefore command authorization cannot be safely invoked directly here: **static contract only**.

## Shell limitations and residual risks

Bash matchers are wildcard text patterns, not a shell parser. `cmd /c`, `powershell -Command`, nested shells, aliases/functions, command chaining (`;`, `&&`, pipes), redirection/overwrite, and script wrappers are explicitly `unsupported_or_unverified` in the matrix; they have no claimed allow/ask/deny result. Custom shell configuration and executable wrappers may change behavior. Do not interpret a matching direct command contract as protection of equivalent indirect syntax.

OpenCode permission matching is not operating-system isolation: it does not isolate process, filesystem, network, plugins, MCP servers, or effects outside permission-aware tool calls. `external_directory` prompts/denies apply only to accesses mediated through the corresponding OpenCode permission-aware tool and do not constrain Bash, plugins, or MCP filesystem access. Use OS-level controls for actual isolation. No sandbox is implemented.

## Manual approvals

When auto mode is off, review each `ask` prompt and confirm the exact target/environment before proceeding. Confirm production deployment targets, database scope/backups/recovery, infrastructure account/workspace, namespace/resource, repository/branch, and package/registry before approving. If auto mode is on, `ask` is not a reliable human approval gate; stop and disable auto mode before such work. Never bypass an explicit deny; use a separate, reviewed workflow if the policy itself must change.
