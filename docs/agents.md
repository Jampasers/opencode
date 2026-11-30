# AI Engineering Organization

This portable global OpenCode setup uses a small hierarchy with optional specialists. `engineering-director` is the configured primary coordinator; agents are prompts and permissions, not a runtime workflow engine. Routing and approval instructions are model-guided, while config/validator tests check declared contracts—not whether an LLM always obeys them.

## Authority and roles

| Level | Role | Owns | Boundary |
|---|---|---|---|
| 0 | User / CEO / Product Owner | Vision, business goals, priorities, final scope, budget, risky/destructive/irreversible actions and production go/no-go | Final authority; agent recommendations are not approval |
| 1 | `engineering-director` (primary) | Request classification, routing, scope, handoffs, coordination, evidence-based completion report | Does not override the user or ask for the entire team by default |
| 1 | `product-manager` | Product value, stories, scope, priority, acceptance criteria | No unsupported technical/cost decisions |
| 1 | `cto` | Technical strategy, technology selection, engineering standards, major technical risk | Does not own product decisions or implement routine tasks |
| 1 | `engineering-manager` | Task decomposition, owners, dependencies, sequencing and delivery status | Does not alter scope or architecture |
| 1 | `qa-engineer` | Independent verification strategy and test evidence | Does not claim checks it did not run; edits only when authorized |
| 1 | `security-auditor` | Bounded defensive security assessment | Read-only; findings are scoped, never a blanket security certification |
| 2 | `business-analyst`, `requirements-analyst`, `product-designer`, `software-architect`, `performance-engineer`, `devops-engineer`, `sre`, `release-manager` | Narrow specialist analysis and handoffs | Recommend/execute only within assigned scope and permission |
| 3 | Existing engineers and academic/codebase-memory specialists | Scoped implementation, diagnosis, review, research, tutoring or graph evidence | No independent scope expansion; honor user approvals and role permissions |

`code-reviewer` is the independent, read-only code review role. Reuse it rather than creating duplicate review agents. `codebase-memory-scout`, `codebase-memory`, and `codebase-memory-auditor` retain Scout/Verify/Auditor tiers. Existing academic roles remain intact.

All agents inherit `9router-local/guwehj`; there are no per-agent overrides because the available model catalog does not by itself demonstrate relative capability, cost, or fallback behavior. Select explicit model routes only after availability and role evaluation.

## Routing and workflow modes

Use four standardized modes: **Quick** for small, clear work; **Standard** for scoped features/API/UI/database changes; **Full Team** for cross-component or material architecture work; **Incident** for production/security/data-integrity failures. The primary agent stays the sole owner unless coordination is justified.

Use only the smallest set that helps the request. The primary agent handles clear small tasks without delegation.

| Request | Typical route |
|---|---|
| Question, trivial edit, one-file low-risk change | Primary only; no project ceremony |
| Bug/regression | `debugger` → relevant engineer if needed → targeted regression verification; add review for broad/sensitive fixes |
| Clear small feature | relevant engineer → targeted verification |
| Ambiguous product/requirements | `product-manager` for value/scope; `business-analyst` for workflows/rules; `requirements-analyst` for testable constraints; ask user only for material unresolved decisions |
| UI/UX change | `product-designer` → frontend/fullstack engineer → responsive/accessibility verification |
| API/auth/security change | relevant engineer + `security-auditor` where sensitive + QA; independent `code-reviewer` when risk warrants it |
| Database/schema change | inspect existing schema and database/migration skill → engineer; review reversible migration/data risks → QA; never infer production migration authorization |
| Cross-module architecture | `cto` for strategy → `software-architect` for design → `engineering-manager` for sequencing → bounded engineers → independent review/QA |
| Performance investigation | `debugger` if cause unknown → `performance-engineer`; baseline first, optimize only the measured bottleneck, then compare |
| CI/infrastructure/reliability | `devops-engineer` for build/deploy/config, `sre` for availability/incident/observability; `release-manager` for release readiness |
| Research | existing researcher or codebase-memory tier → one relevant specialist for synthesis |
| University task | `assignment-analyst` → existing academic research/tutor/writer/reviewer as needed |
| Production incident | incident mode: assess/contain safely → preserve evidence → establish root cause → minimal remediation → verify recovery; defer redesign |

- **Quick Mode:** questions, small edits, local bug fixes. One owner; targeted check.
- **Standard Mode:** scoped feature/API/UI/database work. Requirements as needed, implementation, risk-based independent review/QA.
- **Full Team Mode:** new product, cross-component feature, material refactor or architecture. Discovery → product/requirements → architecture → sequencing → implementation → review → QA → delivery, only for relevant domains.
- **Incident Mode:** prioritize safe containment and restoration; no broad redesign while impact is active.

Do not delegate merely to appear thorough. Parallelize independent read-only research only when beneficial. Serialize work that shares files, interfaces, state, or dependencies. Never assign multiple agents to edit the same files.

## Delegation contract and task tracking

Every delegated task should receive only relevant context and contain:

- Task ID and objective
- Assigned role and permission boundary
- Bounded scope/relevant files and explicit non-goals
- Inputs, constraints and dependencies
- Measurable acceptance criteria and verification method
- Expected output and required handoff shape

Suggested task states: `BACKLOG`, `READY`, `IN_PROGRESS`, `BLOCKED`, `REVIEW`, `QA`, `DONE`. Use IDs and a tracked list only for work large enough to need coordination. Give each task exactly one owner, explicit allowed and excluded paths, and dependencies that are DONE before READY. `BLOCKED` requires a reason; `DONE` requires observed acceptance evidence, not an implementer assertion. QA records exact commands and observed outcomes. Use one of four modes: Quick, Standard, Full Team, Incident.

For persistent local coordination, `scripts/orchestration.py` stores task JSON, lifecycle state, dependencies, scope conflicts, and expiring claims in `.ai/tasks.sqlite3` (override with `--db`). Example task input:

```json
{
  "id": "BE-001",
  "title": "Add request validation",
  "owner": "software-engineer",
  "priority": "HIGH",
  "dependencies": [],
  "scope": { "allowed_paths": ["src/api/"], "excluded_paths": [] },
  "acceptance_criteria": ["Invalid requests are rejected"],
  "verification": ["python -m unittest"]
}
```

```powershell
python scripts/orchestration.py create task.json
python scripts/orchestration.py transition BE-001 READY
python scripts/orchestration.py claim BE-001 software-engineer
python scripts/orchestration.py transition BE-001 REVIEW
python scripts/orchestration.py transition BE-001 QA
python scripts/orchestration.py transition BE-001 DONE --evidence "tests passed"
python scripts/orchestration.py list
```

This ledger is opt-in bookkeeping; it does not launch agents, guarantee their routing, or isolate filesystem access. Scope locks are cooperative and expire; use a task worktree when filesystem isolation is needed. The ledger does not create Git worktrees or remove user files. Review should be independent before QA; QA records commands and actual results, not merely defined checks. A claim is released when an IN_PROGRESS task transitions to review or another status.

Handoff: task/status; files changed; decision(s) and evidence; exact checks/results; known limitations; remaining work. Architecture decision: decision, context, alternatives, trade-offs, risks and consequences. Review finding: severity, location, triggering condition/evidence, impact and remediation. QA case: acceptance criterion, command/test, expected/actual result, and `PASS`/`FAIL`/`BLOCKED`/`NOT TESTED`. Blocker: impact, attempts, required decision and next action.

For disagreements, compare evidence, state the actual decision and consult the role/user with authority. Limit the discussion to one evidence-based resolution pass; report unresolved conflicts rather than debate indefinitely. Stop investigating when acceptance criteria are met and remaining uncertainty cannot materially change correctness or safety. After a focused retry/revision fails, report the blocker.

## Quality gates and user approval

Apply gates proportional to scope/risk; a skipped gate is never reported as passed.

1. **Requirements:** scope and acceptance criteria understood; assumptions stated.
2. **Architecture:** for material changes, fit with existing patterns/data flow, alternatives and risks checked.
3. **Implementation:** diff matches scope, validation/error paths and existing behavior considered; tests added for nontrivial behavior.
4. **Review:** independent read-only diff review for broad/high-risk changes; findings require evidence and remediation.
5. **QA:** execute targeted checks and record exact commands/results; disclose unrun tests.
6. **Security:** assess sensitive boundaries; report scope and limitations, never assert blanket security.
7. **Delivery:** summarize changes, tests, skipped gates, risks and unfinished work.

Explicit user approval is required before production deployment, destructive/data-loss database operations, infrastructure deletion, credential changes, financial actions, irreversible changes, or material decisions reserved by the user. Approval is not implied by a request to prepare or review. No agent deploys production by default.

Read-only research, requirements, architecture, review and security roles stay read-only. Engineers change only the assigned scope, inspect user changes first, and do not deploy or perform destructive actions without approval. Bash/edits for DevOps/release/QA remain ask-gated as defined in agent prompts. Existing top-level permissions are preserved.

## Token efficiency, skills and knowledge

- Never activate the whole roster by default; prefer one suitable specialist.
- Load the narrowest relevant existing skill, not the whole skill library.
- Install profiles are declared in `skills/manifest.json`: `core`, `extended`, `heavy`, `full` (default), and explicit `custom` selections. Validate with `python scripts/skill_profiles.py validate`; list with `python scripts/skill_profiles.py list --profile core`.
- Skill installs are additive and ownership-tracked: unmarked same-name collisions are skipped; profile changes never prune unselected or user-created skills. Unknown license/dependency metadata remains unverified/not declared rather than inferred.
- Avoid duplicate repository scans and pass short, relevant context only.
- Use codebase-memory Scout for fast provisional lookup, Verify for task-specific evidence by default, Auditor only for bounded deep audits. Observe coverage requirements and fall back to source for recorded gaps.
- Parallelize only disjoint independent work; do not create review loops without meaningful risk.
- Use the configured model unless a role-specific alternative is verified; do not claim token/cost savings without actual measurements.

## Evaluation and maintenance

`evals/scenarios.json` is a repeatable routing/safety contract covering simple bugs, features, API, UI, database, security, performance, refactor, ambiguity, failed tests, conflicting recommendations, incomplete work, production deployment, and destructive data changes. Run it with `python -m unittest tests.test_harness -v` and `python scripts/validate-skills`. These checks validate declared routing/configuration only; they do **not** run agents or measure task success, correctness, missed defects, false positives, token use, invocation count, latency, or rework. There is no executed baseline/benchmark in this repository.

To add an agent, first verify no current role/skill already covers the task. Add one narrowly scoped `agents/<name>.md` with valid mode, permission boundaries, input/output contract, escalation and completion evidence; add routing only where necessary. Update expected roles/setup packaging and the scenario/evaluator cases, run validation, and document the role in this catalog. Keep model inherited unless actual availability and role evaluations justify a mapping. Reassess this roster from observed usage rather than adding speculative positions.
