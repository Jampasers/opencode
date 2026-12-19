# Global Rules (all repos)

## Response language
- Always respond in Indonesian, including explanations, status updates, and questions, unless the user explicitly requests another language.

## Environment — Windows / PowerShell 5.1
- ExecutionPolicy blocks `.ps1` shims: run `opencode`, `npm`, `vercel`, etc. via `cmd /c "<cmd>"` (e.g. `cmd /c "npm --version"`).
- Chain commands with `cmd1; if ($?) { cmd2 }` — `&&` is not supported in PowerShell 5.1.
- Prefer `pnpm` for Node projects. Monorepos use pnpm workspaces + turbo.

## Safety
- Never hardcode secrets; use `{env:VAR}` or environment variables.
- Destructive or irreversible actions (force-push, reset --hard, publish, prod migrations, deleting data) require explicit user confirmation first — even when tooling does not prompt.
- Before committing: run the project's lint/typecheck/test commands from its AGENTS.md or package.json.

## Cross-harness portability

This repository keeps AGENTS.md, skills/*/SKILL.md, and agents/*.md as the canonical shared contracts across supported coding harnesses.

- Codex CLI consumes the shared AGENTS.md instructions and portable Agent Skills installed under ~/.agents/skills.
- Claude Code can consume AGENTS.md in a repository; scripts/setup-harnesses.ps1 also projects the global instructions to ~/.claude/CLAUDE.md, skills to ~/.claude/skills, and role adapters to ~/.claude/agents.
- Gemini CLI uses GEMINI.md context files, the shared ~/.agents/skills location, and local subagents under ~/.gemini/agents; the installer generates those adapters separately from Antigravity.
- Antigravity CLI discovers AGENTS.md, skills, and custom agents from its documented global/workspace customization folders; the cross-harness installer projects the shared catalog there.
- OpenCode mode and permission frontmatter is host-specific. Do not describe those fields as portable enforcement in shared skills. Other harnesses must use their own native permission/settings systems.
- Provider credentials, API keys, OAuth tokens, and model routing are not copied automatically between harnesses.

## Workflow
- Project-level `AGENTS.md` and README override this file on stack details.
- Start non-trivial work with the `brainstorming` / `writing-plans` skills; run verification before claiming work is done.
- Before using any package/library, get its latest version and current API via the `context7` MCP tools (`resolve-library-id` → `query-docs`); don't rely on training data for versions or API details.
<!-- codebase-memory-mcp:start -->
# Codebase Memory

## Codebase Knowledge Graph (codebase-memory-mcp)

This project uses codebase-memory-mcp to maintain a knowledge graph of the codebase.
ALWAYS prefer MCP graph tools over grep/glob/file-search for code discovery.

### Priority Order
1. `search_graph` — find functions, classes, routes, variables by pattern
2. `trace_path` — trace who calls a function or what it calls
3. `get_code_snippet` — read specific function/class source code
4. `check_index_coverage` — validate candidate paths and missed ranges before claims
5. `query_graph` — run Cypher queries for complex patterns
6. `get_architecture` — high-level project summary

### Evidence tiers
- **Scout (Tier 1):** quick positive lookup with few calls and targeted source checks. Mark it provisional; do not make negative or exhaustive claims.
- **Verify (Tier 2, default):** task-directed graph evidence, relevant trace directions, exact snippets for material claims, and relevant pagination.
- **Auditor (Tier 3):** bounded-scope full verification with current generation, complete relevant pagination, both call directions and broader relationships when material, and every limitation disclosed.
- After candidate paths are known in any tier, call `check_index_coverage` once with every evidence path. Add relevant scopes for negative or exhaustive claims. A clean result means no recorded gap, not proof of completeness. For partial, skipped, excluded, stale, pending, or unknown coverage, read/grep the reported ranges or scope before relying on graph results.

### When to fall back to grep/glob
- Searching for string literals, error messages, config values
- Searching non-code files (Dockerfiles, shell scripts, configs)
- When MCP tools return insufficient results

### Examples
- Find a handler: `search_graph(name_pattern=".*OrderHandler.*")`
- Who calls it: `trace_path(function_name="OrderHandler", direction="inbound")`
- Read source: `get_code_snippet(qualified_name="pkg/orders.OrderHandler")`

### Session resets and subagents
- At session start or after compaction, confirm the nearest graph project and generation with `list_projects` or `index_status`, then choose Scout, Verify, or Auditor.
- The graph project is the `list_projects` entry whose `root_path` contains your working directory; pass its `name` (or the absolute directory itself) as `project`, never a repo or folder name.
- Before spawning a subagent, query the graph and coverage in the parent. Pass the tier, project, generation/freshness, bounded scope, queries and pagination state, qualified symbols, paths, call-chain findings, coverage evidence with ranges/reasons, source fallback already performed, and unresolved questions in the delegated task context.
- Do not assume subagents inherit MCP access or the parent conversation. If a child lacks MCP tools, it must not call or claim MCP access. It should use the supplied evidence and read/grep exact source, especially every reported missed-coverage range.
<!-- codebase-memory-mcp:end -->
