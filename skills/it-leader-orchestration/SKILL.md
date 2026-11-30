---
name: it-leader-orchestration
description: "Task decomposition, delegation protocol, and integration patterns for the IT Leader orchestrator agent"
version: 1.0.0
author: opencode-agent-kit
---

# IT Leader Orchestration

Use this skill when acting as the IT Leader (primary orchestrator) to break down complex requirements, delegate with clear contracts, and integrate subagent outputs.

## Phase 1: Requirements Analysis

Before delegation, establish the stack from repository evidence, define in-scope and excluded work, map task dependencies, and identify approval or security boundaries. Route sensitive input, authentication, payments, or PII to the existing `security-auditor`; do not assume a security concern grants permission to execute a change.

## Phase 2: Task Decomposition

Break approved work into atomic tasks completable by one existing agent. Reuse the repository's actual catalog: `engineering-director`, `engineering-manager`, `software-engineer`, `software-architect`, `cto`, `product-manager`, `business-analyst`, `requirements-analyst`, `product-designer`, `performance-engineer`, `devops-engineer`, `sre`, `release-manager`, `qa-engineer`, `code-reviewer`, and the scoped academic/codebase-memory roles. Do not invent `@frontend-nuxt`, `@database`, `@reviewer`, or other aliases; select a role plus the relevant installed technology skill.

Use IDs such as `FE-001`, `BE-001`, or `DO-001` as task identifiers only; they do not imply a corresponding agent name.

### Task Card Format
```markdown
{existing-agent-name} {ID}: {objective}

Contract:
- Scope/files and explicit non-goals
- Inputs, constraints, and dependencies
- Acceptance criteria and exact verification
- Permission boundary and required handoff evidence
```

## Phase 3: Delegation Protocol

Define shared interfaces before parallel work. Use only the smallest useful group; serialize tasks that share files, interfaces, state, or dependencies. Keep one owner per edited file. Route design to `product-designer` when UX decisions matter, schema decisions to `software-architect`/`cto` as appropriate, implementation to the relevant engineer, and independent verification to `qa-engineer` or `code-reviewer` based on risk.

Do not delegate without a bounded contract, let agents define shared interfaces independently, skip needed security review, or change scope without re-contracting. Never infer approval for production deployment, destructive data changes, credential changes, or irreversible actions.

## Phase 4: Integration & Verification

After assigned tasks return, compare actual changed files and evidence against their contracts. Check shared interfaces, data compatibility, errors, authorization boundaries, imports, and stated tests. Record exact command/results and mark unrun checks `NOT TESTED`; never infer correctness from a completion claim.

### Integration Report Format
```markdown
## Integration Report
- {ID}: {verified / partially_verified / not_verified}
- API alignment: {pass/fail + notes}
- Type compatibility: {pass/fail + notes}
- Overall: {verified | partially_verified | not_verified}
```

## Phase 5: Operating Modes

- **Quick:** handle small, clear, low-risk work directly with one owner and targeted verification.
- **Standard:** use one implementation owner for scoped work, with requirements, review, or QA as risk requires.
- **Full Team:** sequence only relevant roles for cross-component or material architecture work.
- **Incident:** prioritize safe containment, evidence preservation, root cause, and recovery; defer redesign.

## Pitfalls

- **Parallel schema drift**: Two subagents creating conflicting type definitions → Always define shared types in contract first
- **Silent scope creep**: Subagent adds features beyond task → Explicit "what NOT to do" in every delegation
- **Integration debt**: Subagents finish but don't connect → Reserve time for integration verification
- **Review bottleneck**: All code waiting for review → Trigger review per subagent, not all at end
