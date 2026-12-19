# OpenCode — portable Windows environment

This repository is the **single source of truth** for a portable OpenCode
environment on Windows. Clone it on a fresh machine, run one setup command, and
you get the same agents, skills, plugins, MCP servers, provider configuration,
permissions and keybinds as the reference setup.

## Quick start (fresh Windows machine)

```powershell
git clone https://github.com/Jampasers/opencode.git
cd opencode
.\scripts\setup.ps1

setx ROUTER_API_KEY "YOUR_ROUTER_API_KEY"
# open a NEW PowerShell window — setx only affects new processes

opencode
```

Setup can be re-run safely: it skips existing config-file conflicts by default,
refreshes only skills recorded as managed, and never prunes unselected skills.
Use `-ResolveConflicts` only after reviewing the local files that setup will
replace. To check without changing anything:

```powershell
.\scripts\setup.ps1 -DryRun
.\scripts\setup.ps1 -SkillProfile core -DryRun
.\scripts\setup.ps1 -SkillProfile custom -Skills api-design,python-testing -DryRun
```

## Cross-harness support

The OpenCode environment remains the canonical source, but the same skills and specialist role catalog can also be projected into Codex CLI, Claude Code, Gemini CLI (legacy), and Antigravity CLI.

Run the target selector (double-click friendly):

    .\setup-harnesses.cmd

Or run the PowerShell script directly:

    .\scripts\setup-harnesses.ps1

Choose one or more targets in the interactive menu (OpenCode, Codex, Claude Code, Gemini CLI, Antigravity). OpenCode selection runs the native `scripts/setup.ps1` bootstrap. For repeatable setup, specify targets directly:

    .\scripts\setup-harnesses.ps1 -Harnesses opencode,codex -SkillProfile core
    .\scripts\setup-harnesses.ps1 -Harnesses all -DryRun

Preview the changes without writing files:

    .\scripts\setup-harnesses.ps1 -DryRun

Use a smaller skill profile for selected harnesses:

    .\scripts\setup-harnesses.ps1 -Harnesses codex,claude,gemini -SkillProfile core
    .\scripts\setup-harnesses.ps1 -Harnesses gemini -DryRun

Or install project-scoped adapters for a specific repository:

    .\scripts\setup-harnesses.ps1 -Scope project -ProjectPath C:\work\my-app

Mappings and portability limits are documented in docs/harnesses.md. The cross-harness selector prepares native instructions, skills, and role adapters; it does not install or authenticate third-party CLI binaries. It never copies API keys, model/provider credentials, or OpenCode-only permission semantics into another harness.

## Prerequisites

- Windows 10/11 with PowerShell 5.1 (preinstalled).
- **Git only** — needed to clone this repository.
- **Node.js is optional**: setup installs a user-local Node.js LTS
  (`22.23.4`) to `%LOCALAPPDATA%\Programs\nodejs` when Node is missing or does
  not satisfy the required engines (`^22.22.2 || ^24.15.0 || >=26`, required by
  `@opencode-ai/plugin`). An existing Node installation is **never replaced**.
- Internet access for npm installs and the first OpenCode launch.

No admin rights are required. Everything installs per-user.

## What setup does

1. Detects Windows, Git, Node.js and npm (bootstraps Node user-local when
   missing/incompatible, with SHA-256 verification of the official archive).
2. Installs pinned tooling globally via npm:
   `opencode-ai@1.19.5`, `codebase-memory-mcp@0.12.1`,
   `@playwright/cli@0.1.22`, `playwright@1.64.1` (+ browser binaries),
   and `pnpm@12.18.0` (npm's generated Windows shim for pnpm is broken —
   setup points it at `bin\pnpm.mjs`, idempotently, on every run).
   `--allow-scripts` is passed for packages whose postinstall is required
   (`opencode-ai`, `codebase-memory-mcp`, `pnpm`, `playwright`), because newer
   npm blocks lifecycle scripts by default — a blocked `opencode-ai`
   postinstall ships a CLI that refuses to start.
3. Copies this repository's configuration into `%USERPROFILE%\.config\opencode`
   (`opencode.jsonc`, `tui.json`, `AGENTS.md`, `agents/`, `plugins/`,
   `package.json`, `package-lock.json`) and skills selected by the profile into
   `%USERPROFILE%\.agents\skills`. The default `full` profile preserves the
   historical all-skills install. `-SkillProfile core|extended|heavy|custom`
   selects smaller groups; custom selection uses `-Skills skill-a,skill-b`.
   Installs record repo-managed names in `.opencode-skill-profile.json`;
   untracked name collisions and all unselected/user skills are preserved.
    Cache/generated files are excluded; symlink/reparse-point paths are skipped.
4. Runs `npm ci --omit=dev` in the config directory so the local plugin tooling
   matches `package-lock.json` (`@opencode-ai/plugin@1.19.5`).
5. Sets `EDITOR=notepad` (user scope).
6. Validates: required files, JSON/JSONC parse, agents present, plugin present,
   and no machine-specific absolute paths.
7. Prunes a corrupt OpenCode plugin cache
   (`%USERPROFILE%\.cache\opencode\packages\@vheins`): a damaged
   `opencode-9router` package silently removes the provider from `/models`, so
   setup deletes it and lets OpenCode re-download on the next start.
8. Checks `ROUTER_API_KEY` and prints next steps.
9. Checks the GitHub CLI and installs it via winget when missing. Signing in
   (`gh auth login`) is per-machine and deliberately left to you — setup never
   checks or touches authentication.

The repository root mirrors OpenCode's native global config directory
(`~/.config/opencode`), so setup is a 1:1 sync and OpenCode works from **any**
folder, not just inside the clone.

## API key (never stored in Git)

The 9Router provider reads its key from the environment:

```jsonc
"apiKey": "{env:ROUTER_API_KEY}"
```

```powershell
setx ROUTER_API_KEY "YOUR_ROUTER_API_KEY"
```

Open a **new** terminal afterwards. No secret is ever written to a tracked
file.

## 9Router provider

`opencode.jsonc` defines provider `9router-local`:

| Setting | Value |
| ------- | ----- |
| npm | `@ai-sdk/openai-compatible` |
| name | `DankaStur 9Router` |
| baseURL | `https://ai.dankastur.com/v1` |
| apiKey | `{env:ROUTER_API_KEY}` |
| model | `9router-local/guwehj` |

## Roblox catalog + avatar try-on MCP

The repository includes a local stdio MCP server at tools/roblox-avatar-mcp.js. It searches the real Roblox Marketplace, can read a base avatar, and renders try-on previews as MCP image content for visual QA. Debug PNGs are stored under renders/ and are gitignored.

Setup:

1. Run npm ci.
2. For authenticated rendering, set ROBLOX_COOKIE in the environment from an alt/dummy Roblox account (for example, `setx ROBLOX_COOKIE "..."` on Windows, then open a new terminal). Catalog search works without it. `.env.example` documents the variable but is not loaded as a secret by the repository.
3. Start OpenCode with this repository configuration; roblox-avatar is registered automatically in opencode.jsonc.
4. Use the roblox-avatar-stylist skill for outfit recommendations. It requires real catalog verification, budget enforcement, try-on rendering, visual clipping/color QA, and iteration before finalizing.

The optional base-avatar helper prefers the current v4 avatar endpoint and falls back to the requested legacy v1 route when necessary.

## MCP servers

| Server | Type | Configuration |
| ------ | ---- | ------------- |
| `playwright` | local | `cmd /c npx -y @playwright/mcp@0.0.83 --headless` |
| `framelens` | local | `cmd /c npx -y framelens@2.3.0` |
| `codebase-memory-mcp` | local | `cmd /c codebase-memory-mcp` (npm-installed CLI, pinned `0.12.1` by setup — fully portable, no absolute paths) |
| `firecrawl` | remote | `https://mcp.firecrawl.dev/v2/mcp` |
| `roblox-avatar` | local | `node tools/roblox-avatar-mcp.js` + `ROBLOX_COOKIE` environment substitution |
| `youtube-studio` | optional local STDIO + remote HTTP bridge | `scripts/setup-youtube-mcp.ps1` (see `docs/youtube-studio-mcp.md`) |

YouTube Studio MCP is optional and is not started by the base setup. Run `scripts/setup-youtube-mcp.ps1` to install the upstream package and register its local STDIO server in OpenCode. For Claude Web, run the separate authenticated Streamable HTTP bridge and Cloudflare Tunnel described in [docs/youtube-studio-mcp.md](docs/youtube-studio-mcp.md). OAuth files and the remote Bearer token stay outside the repository. The upstream package is third-party and Alpha; review its requested write permissions before authorizing it.

### Animation reference workflow

Use the `animation-reference` skill when the user supplies a video or animation website as a reference. The workflow combines Frame Lens measurements with Playwright inspection, produces implementation-ready motion specs, and supports render-vs-reference QA. Frame Lens 2.3.0 runs locally via npm and its local analysis does not require an API key.

## Plugins (pinned for reproducibility)

- `@vheins/opencode-9router@0.9.1`
- `@upstash/context7-opencode@0.2.1`
- `@plannotator/opencode@0.28.30`
- `superpowers` — git, pinned to commit `2ce8aa15d05bd57213e6f746f953aafb7ded7a8b`

npm plugins are downloaded by OpenCode on first launch (network required).
The local plugin `plugins/cbm-augment.ts` is copied to the config directory by
setup and resolves the `codebase-memory-mcp` CLI from `PATH`.

## Repository layout

```
opencode.jsonc        main OpenCode config (provider, plugins, MCP, permissions)
tools/roblox-avatar-mcp.js  Roblox Marketplace search + avatar try-on MCP
youtube_remote_mcp.py    authenticated YouTube MCP Streamable HTTP bridge for Claude Web
tui.json              TUI keybinds, mouse off
AGENTS.md             global agent instructions
agents/               primary Engineering Director plus product, engineering, academic, and codebase-memory specialists (see docs/agents.md)
plugins/              cbm-augment.ts (local plugin)
skills/               shared skill library (installed to ~/.agents/skills)
scripts/setup.ps1     OpenCode bootstrap script
scripts/setup-youtube-mcp.ps1 optional YouTube Studio MCP installer
scripts/start-youtube-remote.ps1 start the Claude Web remote bridge
scripts/setup-harnesses.ps1  cross-harness adapter installer (Codex/Claude/Gemini/Antigravity)
setup-harnesses.cmd  double-click-friendly cross-harness launcher
scripts/sync.ps1      pull live edits back into the repo (live -> repo)
setup.ps1 / setup.cmd backward-compatible entry points (setup.cmd is double-click friendly)
package.json          @opencode-ai/plugin 1.19.5 for the local plugin
package-lock.json     deterministic dependency lock
docs/harnesses.md      cross-harness mappings and boundaries
docs/youtube-studio-mcp.md YouTube Studio MCP setup for OpenCode and Claude Web
skills/youtube-studio/  YouTube analytics and channel-management workflow
docs/superpowers/     design notes for this setup
```

## Agent catalog

The specialist roster, selection guidance, orchestration handoffs, model routing, skills, and permission boundaries are documented in [docs/agents.md](docs/agents.md).

## Updating

```powershell
git pull
.\scripts\setup.ps1
```

Restart OpenCode if it was running. Config is loaded at startup only.

## Syncing live edits back into the repo

`setup.ps1` goes repo -> live. Edits you make directly in the live directories
(new skills under `~/.agents/skills`, agent tweaks, `opencode.jsonc` changes)
are pulled back with:

```powershell
.\scripts\sync.ps1 -DryRun                  # report additions/conflicts, no writes
.\scripts\sync.ps1                          # copy additions; skip conflicting files
.\scripts\sync.ps1 -ResolveConflicts        # replace only after reviewing the dry run
git add -A
git commit -m "sync: ..."
git push
```

One-way (live -> repo); it never deletes repo-only files. Conflicts are skipped
unless `-ResolveConflicts` is supplied. Excluded cache/generated/secret files
and reparse-point paths are never copied.

## Troubleshooting

- **ExecutionPolicy blocks the script** — use
  `.\setup.cmd -DryRun`, or
  `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1`.
- **`opencode` not found after setup** — open a NEW terminal (the user PATH was
  updated). If it is still missing, check that your npm global bin directory is
  on `PATH`.
- **Node too old** — setup explains the requirement and installs a user-local
  Node.js; the existing installation is untouched.
- **First launch looks slow** — OpenCode downloads npm plugins and the
  codebase-memory native runtime on first use; keep the network on.
- **Playwright browser missing** — run `playwright install` (setup does this
  already; already-present browsers are skipped).
- **`pnpm` installed but "not recognized"** — npm generates a broken Windows
  shim for pnpm. Re-run `.\scripts\setup.ps1`; it repairs the shim (points it at
  `node_modules\pnpm\bin\pnpm.mjs`). Re-run it after any `npm i -g pnpm`.
- **`opencode` suddenly says "not compatible with the version of Windows"** —
  a previous npm update blocked the package's postinstall script (newer npm
  blocks lifecycle scripts by default). Repair with
  `npm install -g opencode-ai@1.19.5 --allow-scripts=opencode-ai` (close any
  running OpenCode first — the binary file is locked while in use), or just
  re-run setup.
- **Antivirus flags codebase-memory-mcp** — known upstream false positive
  (61/62 engines clean, per its README).

## Uninstall / reset

```powershell
# config + skills (this deletes local state — inspect before running)
Remove-Item "$env:USERPROFILE\.config\opencode" -Recurse -Force
Remove-Item "$env:USERPROFILE\.agents\skills" -Recurse -Force

# global tooling
npm uninstall -g opencode-ai codebase-memory-mcp @playwright/cli playwright pnpm
```

Graph indexes kept by codebase-memory-mcp live in
`%USERPROFILE%\.cache\codebase-memory-mcp` (delete manually if not needed).
The user-local Node.js, if installed by setup, lives in
`%LOCALAPPDATA%\Programs\nodejs` (remove the directory and the matching user
`PATH` entry).

## Repository development

```powershell
python scripts/validate-skills
python scripts/skill_profiles.py validate
python scripts/skill_profiles.py list --profile core
python -m unittest discover -s tests -p "test_*.py" -v
node --test tests/test_plugin_process.mjs
python evals/runner/run.py validate
python evals/runner/run.py list
python evals/runner/run.py run --scenario ROUTE-001  # explicit live model invocation; may incur cost
python evals/runner/run.py run-task --task evals/tasks/EVAL-001.json
python evals/runner/run.py report
python scripts/orchestration.py list
```

The live evaluator is not part of setup or CI. Its invocation results are
reported as ungraded: response correctness, token usage, regression rate and
other unavailable metrics are not inferred. A successful OpenCode process is
not a passing benchmark.

## Secrets policy

API keys are intentionally **not** stored in Git. The only key this environment
needs is `ROUTER_API_KEY`, supplied by the user through the environment.
