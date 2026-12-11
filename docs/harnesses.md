# Cross-Harness Support

This repository is the source of truth for a portable DANKASTUR engineering environment. OpenCode remains the primary native configuration. The setup selector can install OpenCode itself or project the shared instructions, skills, and role catalog into Codex CLI, Claude Code, and Antigravity CLI.

## What is shared

- `AGENTS.md` is the canonical instruction set.
- `skills/<name>/SKILL.md` is the canonical reusable workflow format.
- `agents/<name>.md` is the canonical specialist-role catalog.
- Model/provider credentials are not copied between harnesses.

## Harness mapping

| Harness | User instructions | User skills | User custom agents |
| --- | --- | --- | --- |
| OpenCode | `~/.config/opencode/AGENTS.md` | `~/.agents/skills/` | `~/.config/opencode/agents/` |
| Codex CLI | `~/.codex/AGENTS.md` | `~/.agents/skills/` | No host-specific adapter is generated; use Codex's native agent mechanisms |
| Claude Code | `~/.claude/CLAUDE.md` | `~/.claude/skills/` | `~/.claude/agents/` |
| Antigravity CLI | `~/.gemini/AGENTS.md` | `~/.gemini/config/skills/` | `~/.gemini/config/agents/` |

Antigravity also discovers project customizations from `.agents/`, while Claude Code discovers project subagents from `.claude/agents/`. The installer supports these locations with `-Scope project`.

## Install

Run the selector. With no arguments it presents a multi-select menu for OpenCode, Codex, Claude Code, and Antigravity:

```powershell
.\scripts\setup-harnesses.ps1
```

Choose specific targets from the command line for repeatable/non-interactive use:

```powershell
.\scripts\setup-harnesses.ps1 -Harnesses opencode,codex -SkillProfile core
.\scripts\setup-harnesses.ps1 -Harnesses claude,antigravity -SkillProfile core
.\scripts\setup-harnesses.ps1 -Harnesses all -DryRun
```

Selecting `opencode` invokes the native `scripts/setup.ps1` bootstrap, including its pinned tooling/plugin checks. It is a user/global setup; project scope is not supported for OpenCode by this selector.

Preview without writing files:

```powershell
.\scripts\setup-harnesses.ps1 -DryRun
```

Use a smaller skill profile with any selected targets:

```powershell
.\scripts\setup-harnesses.ps1 -Harnesses codex,claude -SkillProfile core
```

Install project-scoped skills and role adapters instead:

```powershell
.\scripts\setup-harnesses.ps1 -Scope project -ProjectPath .
```

## Permission boundary

OpenCode's `mode` and `permission` frontmatter is OpenCode-specific. The adapter generator converts the useful role identity and prompt into Claude/Antigravity custom agents, but it does **not** claim that OpenCode's shell/edit policy is enforced by those other hosts.

Use each harness's native permission/settings system for approval gates. The shared instructions still require explicit approval for destructive, irreversible, credential, financial, and production actions.

## MCP and provider configuration

The current OpenCode MCP/provider setup is intentionally not copied blindly. MCP configuration syntax and permission semantics are host-specific, and the 9Router provider is an OpenCode configuration rather than a universal model setting.

For Codex, Claude Code, and Antigravity, the cross-harness installer prepares instructions, skills, and role adapters only. The optional OpenCode target delegates to the repository's native setup script. This avoids silently copying credentials, model routing, or permission settings from OpenCode into another CLI.

## YouTube Studio MCP

YouTube Studio is an optional, separately installed integration:

- OpenCode uses the upstream package as a local STDIO MCP server. Run `scripts/setup-youtube-mcp.ps1` to install it and add the global OpenCode entry.
- Claude Web cannot reach a local STDIO process. It requires the repository's authenticated Streamable HTTP bridge plus a public HTTPS tunnel. Follow [docs/youtube-studio-mcp.md](youtube-studio-mcp.md).
- The generic harness selector does not copy the YouTube MCP credentials or remote endpoint into other harnesses.
- Google OAuth client credentials, Google access tokens, and the remote Bearer token remain under the user's profile in `%USERPROFILE%\\.youtube-mcp`; they are never checked into Git.

Claude's remote custom connector calls the configured endpoint from Anthropic's cloud, so the endpoint must be publicly reachable. The bridge binds to loopback and requires a fixed Bearer token; Cloudflare Tunnel is the documented ingress for local testing.

## Safe re-runs

Existing user files and unmanaged skill directories are preserved by default. Use `-ResolveConflicts` only after reviewing the files that will be replaced.

The installer never writes API keys, OAuth tokens, or provider secrets.
