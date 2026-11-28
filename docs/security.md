# Security policy

## Implemented

- External directories require approval by default. SSH, AWS, GCP and `.env` files are denied explicitly.
- `git reset --hard`, `git clean`, force-push, recursive/forced `Remove-Item`, `rm -rf`, and repository deletion are explicitly denied. OpenCode auto mode does not approve explicitly denied operations.
- Package publishing remains approval-gated; `ask` can be auto-approved in OpenCode auto mode, so do not use auto mode for publishing.
- The regular Bash default remains allowed to avoid breaking ordinary repository development. Agents still have their per-agent permission contracts.

## Verification

Validated against installed OpenCode `1.19.5` using `opencode debug config`, plus unit and contract validation. OpenCode permission rules are evaluated in insertion order with the last matching rule winning. Explicit `deny` remains enforced in auto mode; `ask` may be approved automatically. Configuration validation confirms parsing/resolution, not every command alias or equivalent destructive spelling. Treat alternate shells and indirect destructive command wrappers as a residual risk.

## Not covered in this focused upgrade

Agent-wide prompt/handoff review, credential discovery beyond SSH/AWS/GCP and `.env` paths, Windows-specific equivalent aliases, task isolation, plugin hardening, and installation/sync safety. These need focused follow-up audits before relying on this configuration as a complete sandbox.
