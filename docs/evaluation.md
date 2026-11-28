# Evaluation

## Deterministic harness validation

Run without model/API calls:

```powershell
python evals/runner/run.py validate
python evals/runner/run.py list
python evals/runner/run.py report
```

These validate scenario metadata, list routing cases, and display local structured results. Contract validation and unit tests are in CI; a green result measures declared harness contracts, not LLM behavior.

## Explicit live invocation

```powershell
python evals/runner/run.py run --scenario ROUTE-001
```

This runs the installed OpenCode CLI with the selected scenario request in a newly created temporary directory and a bounded timeout (default 120 seconds, maximum 600). It may incur provider cost. The child process receives a minimal environment; credential variables are not inherited by default. Set `OPENCODE_EVAL_ENV` to a comma-separated list of explicitly required variable names (for example `ROUTER_API_KEY`) only when intentionally authorizing a live provider call. It is never run by installation or CI. The temporary directory is removed after completion; only status metadata is persisted under `evals/results/`. The runner uses a fresh temporary working directory but does not copy repository task fixtures or create a baseline worktree. It is therefore an invocation smoke tool, not deterministic task/regression evaluation or a security sandbox. It does not isolate global OpenCode config, plugins, credentials, or external tool effects.

An exit code of zero is recorded as `ungraded`, not passed. The runner does not claim deterministic task success because responses are not independently graded. Tokens, grader result, regression rate and retry count are recorded as unavailable. Duration and process status are collected when available. Do not compare model quality from these ungraded runs.

## Implemented vs planned

- Implemented: scenario validation/listing, opt-in CLI invocation, timeout, temporary working directory, structured status report, unavailable metrics.
- Tested: fixture validation, duplicate ID rejection, report defaults, subprocess failure; no live provider call.
- Not tested: successful live model invocation, result interpretation, baseline/regression comparison, repeated trials, LLM-as-judge, pass@k or token measurement.
- Planned: deterministic task fixtures/graders and pinned-baseline regression comparisons after task environments and trustworthy output graders exist.
