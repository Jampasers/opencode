# Agent Catalog and Routing

This is a portable global OpenCode setup. Use a specialist only when its independent work improves correctness; ordinary scoped changes stay with the primary agent.

## Agents

| Agent | Responsibility | Mode | Editing |
|---|---|---|---|
| `requirements-analyst` | Acceptance criteria, constraints, risks, blockers | Subagent | No |
| `software-architect` | Evidence-based structural options and boundaries | Subagent | No |
| `software-engineer` | General implementation in the existing stack | Subagent | Yes |
| `debugger` | Reproduction, root cause, minimal fix | Subagent | Yes |
| `qa-engineer` | Independent test selection and verification | Subagent | Ask |
| `code-reviewer` | Independent correctness/security/regression review | Subagent | No |
| `security-auditor` | Bounded defensive security review | Subagent | No |
| `codebase-memory` | Default graph-backed verification (Tier 2) | Subagent | No |
| `codebase-memory-scout` | Fast provisional graph lookup (Tier 1) | Subagent | No |
| `codebase-memory-auditor` | Bounded-scope graph audit (Tier 3) | Subagent | No |
| `academic-researcher` | Verifiable open-access literature research | Subagent | No |
| `assignment-analyst` | Brief/module/rubric interpretation | Subagent | No |
| `academic-tutor` | Student-level programming, math/statistics, SQL | Subagent | No |
| `academic-writer` | Draft requested academic sections from supplied evidence | Subagent | Yes |
| `academic-reviewer` | Independent academic review and rubric assessment | Subagent | No |

All agents inherit the configured default `9router-local/guwehj`; this setup does not claim that particular 9Router aliases are better per task. `opencode models 9router-local` provides the locally available catalog, but listing alone does not verify model quality, cost, or fallback behavior. Select a model explicitly only after checking availability and evaluating it for the role.

## Choosing an agent

- Clarify a multi-part request before coding: `requirements-analyst`.
- Structural or cross-module decisions: `software-architect`; skip for local edits.
- Implementation: `software-engineer`, or an existing language/domain skill plus the primary agent.
- Runtime bug/regression: `debugger`; use `codebase-memory` when graph relationships materially help.
- Test strategy/execution: `qa-engineer`; independent diff review: `code-reviewer`.
- Security review: `security-auditor`; remediation is a separate authorized implementation task.
- University task: `assignment-analyst`, then `academic-researcher` only if external sources are needed, `academic-tutor` for technical exercises, `academic-writer` for requested prose, and `academic-reviewer` for final review.

## Orchestration

Agents are optional collaborators, not a mandatory pipeline. The parent owns scope, integrates outputs, and avoids concurrent edits to the same files. Subagents return a concise summary, findings, actions, affected files, verification, remaining issues, and recommendations where useful.

- **New application:** requirements (if unclear) → architecture (if boundaries matter) → implementation specialist(s) → QA → security review for sensitive surfaces → code review when risk warrants it.
- **Bug:** debugger → relevant implementation → regression test/QA → review if broad or sensitive.
- **Security:** security auditor → authorized remediation → QA → independent security recheck.
- **Database:** inspect schema/migration skill → architect only for structural decisions → implementation → migration/test verification. Never run destructive production SQL without explicit approval.
- **Academic:** assignment analyst → research when needed → tutor/writer as appropriate → reviewer.
- **Automation/infrastructure:** requirements when ambiguous → relevant automation/API/DevOps skills → QA; add security review for credentials, privileges, or external exposure.

Do not spawn agents for trivial one-file tasks. Parallelize independent read-only research; serialize edits and integration.

## Skills, permissions, and safety

Skills are reusable procedural guidance in `skills/`; agents should invoke the narrow relevant skill instead of duplicating it. Existing examples include `tdd-workflow`, `systematic-debugging`, `code-review-workflow`, `security-review`, `database-migrations`, `api-design`, `workers-best-practices`, `academic-research`, `academic-writing`, and `academic-review`.

Read-only roles deny edits and commands unless narrowly necessary. Coding roles may edit but must inspect user changes and ask before destructive or irreversible actions. No agent may reveal secrets, deploy to production, modify production databases, or alter Git history without explicit authorization. Research/review roles do not modify application code.

## Adding an agent

Add one `agents/<name>.md` with a unique scope, valid OpenCode frontmatter, least-privilege permissions, actionable workflow, explicit boundaries, and an honest final format. Reuse skills; do not add model overrides until the 9Router model is verified. Update `scripts/setup.ps1` required files and `scripts/validate-skills` when the agent is part of the supported portable set, then run the validator and review the diff.
