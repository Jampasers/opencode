# Cross-Harness Support

This repository is the source of truth for a portable DANKASTUR engineering environment. OpenCode remains the primary native configuration. The setup selector projects shared instructions, skills, and specialist roles into Codex CLI, Claude Code, Gemini CLI, and Antigravity.

Gemini CLI is retained as a separate **legacy** target because its official site now directs users to Antigravity. The adapter here is for users who still run the Gemini CLI; it does not configure Antigravity on their behalf.

## What is shared

- `AGENTS.md` is the canonical instruction set.
- `skills/<name>/SKILL.md` is the canonical reusable workflow format.
- `agents/<name>.md` is the canonical specialist-role catalog.
- Model/provider credentials are not copied between harnesses.

## Harness mapping

| Harness | User instructions | User skills | User custom agents |
| --- | --- | --- | --- |
| OpenCode | `~/.config/opencode/AGENTS.md` | `~/.agents/skills/` | `~/.config/opencode/agents/` |
| Codex CLI | `~/.codex/AGENTS.md` | `~/.agents/skills/` | No Codex-specific agent config is generated; use Codex's native agent configuration |
| Claude Code | `~/.claude/CLAUDE.md` | `~/.claude/skills/` | `~/.claude/agents/` |
| Gemini CLI (legacy) | `~/.gemini/GEMINI.md` | `~/.agents/skills/` (supported shared alias) | `~/.gemini/agents/` |
| Antigravity CLI | `~/.gemini/AGENTS.md` | `~/.gemini/config/skills/` | `~/.gemini/config/agents/` |

Gemini CLI also accepts `.agents/skills/` as a user/workspace skills location. The installer uses that shared path so Gemini CLI and Codex can reuse one copy without duplicating the skill library.

## Install

Run the selector. Double-click `setup-harnesses.cmd` or launch the PowerShell script directly. With no arguments it presents a multi-select menu for OpenCode, Codex, Claude Code, Gemini CLI, and Antigravity:

```powershell
.\setup-harnesses.cmd
.\scripts\setup-harnesses.ps1
```

Choose specific targets from the command line for repeatable/non-interactive use:

```powershell
.\scripts\setup-harnesses.ps1 -Harnesses codex,claude,gemini -SkillProfile core
.\scripts\setup-harnesses.ps1 -Harnesses gemini -DryRun
.\scripts\setup-harnesses.ps1 -Harnesses all -DryRun
```

Selecting `opencode` invokes the native `scripts/setup.ps1` bootstrap, including its pinned tooling/plugin checks. It is a user/global setup; project scope is not supported for OpenCode by this selector.

Preview without writing files:

```powershell
.\scripts\setup-harnesses.ps1 -DryRun
```

Use a smaller skill profile with any selected targets:

```powershell
.\scripts\setup-harnesses.ps1 -Harnesses codex,claude,gemini -SkillProfile core
```

Install project-scoped skills and role adapters instead:

```powershell
.\scripts\setup-harnesses.ps1 -Harnesses gemini,claude -Scope project -ProjectPath .
```

The Gemini CLI project adapter writes `GEMINI.md`, skills to `.agents/skills/`, and local agents to `.gemini/agents/`. User scope writes `~/.gemini/GEMINI.md`, reuses `~/.agents/skills/`, and writes agents to `~/.gemini/agents/`.

The selector prepares configuration only. Codex, Claude Code, Gemini CLI, and Antigravity must be installed and authenticated separately; the script detects their command names but does not download their CLI binaries.

## Permission boundary

OpenCode's `mode` and `permission` frontmatter is OpenCode-specific. The adapter generator converts the useful role identity and prompt into Claude/Gemini/Antigravity custom agents, but it does **not** claim that OpenCode's shell/edit policy is enforced by those other hosts.

Use each harness's native permission/settings system for approval gates. The shared instructions still require explicit approval for destructive, irreversible, credential, financial, and production actions.

## MCP and provider configuration

The current OpenCode MCP/provider setup is intentionally not copied blindly. MCP configuration syntax and permission semantics are host-specific, and the 9Router provider is an OpenCode configuration rather than a universal model setting.

For Codex, Claude Code, Gemini CLI, and Antigravity, the cross-harness installer prepares instructions, skills, and supported role adapters only. The optional OpenCode target delegates to the repository's native setup script. This avoids silently copying credentials, model routing, or permission settings from OpenCode into another CLI.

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
