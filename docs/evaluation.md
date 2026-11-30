# Evaluation

## Deterministic harness validation

CI runs equivalent contract/profile validators, Python unit suites, plugin
process tests, and evaluation/task fixture checks on `ubuntu-latest` and
`windows-latest`. The Windows job additionally parses the PowerShell 5.1
scripts and runs the setup/sync smoke fixture. Local Windows smoke and parser checks passed in this worktree; the native
Windows full Python discovery run has not completed reliably here because the
Git integration test sometimes hangs at `git init`. That test passes
individually on Windows and in the full Linux suite; the hosted Windows CI
result remains unobserved. No live model/provider call was made. Local checks:

```powershell
python scripts/validate-skills
python scripts/skill_profiles.py validate
python -m unittest discover -s tests -p "test_*.py" -v
node --test tests/test_plugin_process.mjs
python evals/runner/run.py validate
```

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

## Deterministic task evaluation

The separate task runner accepts pinned-baseline task fixtures with bounded,
stdlib subprocess execution and deterministic file graders:

```powershell
python evals/runner/run.py validate-task --task evals/tasks/EVAL-001.json
python evals/runner/run.py run-task --task evals/tasks/EVAL-001.json
```

`evals/tasks/EVAL-001.json` is a fixture-level contract test, not a claim that a
real agent change was run. The unit suite uses a controlled executor to check
baseline grading and regression detection. No live task or model evaluation has
been run. Temporary task workspaces are created by the runner and cleaned only
by its own run path; arbitrary user worktrees are not selected or removed.
Command graders are disabled unless `validate-task` or `run-task` is invoked
with `--allow-command-graders`. Enabling them runs the listed executable with
the current OS user's permissions; this is not a sandbox. Prefer file graders,
and only use command graders with trusted task fixtures and an environment you
control.

## Deterministic fixture categories and trial metrics

Each `evals/fixtures/<category>/` is self-contained: `task.json`, a hashed
`baseline/`, a declarative `test.json`, and a `grader.json`. Categories are
`simple-bug`, `api-feature`, `database-migration`, `refactor`, `security`,
`frontend`, and `orchestration`. The SHA-256 is calculated over sorted
repository-relative file names and bytes with length prefixes; snapshots over
1 MiB, symlinks, and absolute/traversal paths are rejected.
 File graders return `PASS` or `FAIL`;
missing required environment, invalid fixture/workspace, grader errors, and
timeouts return `INCONCLUSIVE`. Scope violations fail grading. Command graders
remain trusted opt-in only and are invoked with `shell=False`; inline shell
switches are rejected.

```powershell
python evals/runner/run.py validate-fixture --fixture evals/fixtures/simple-bug
python evals/runner/run.py run-fixture --fixture evals/fixtures/simple-bug --allow-live
```

Validation never invokes the model. `run-fixture` requires explicit
`--allow-live`; this command can contact the configured provider and incur cost.
Successful CLI exit alone is not a quality pass.
 Trial reports
include pass@1 (tasks with exactly one conclusive trial), pass@k (at least one
PASS among exactly k conclusive trials), and all-trials-success (all trials for a
task were conclusive and passed). Each rate includes successes and denominator;
inconclusive trials are counted separately and exclude their task from each rate.
Tokens, cost,
retries, defects, and latency remain unavailable unless verifiable. Reports
persist status metadata only: raw provider responses and process output are not
stored or counted as metrics.

Workspaces are created by `TemporaryDirectory` and only that owned directory is
cleaned. This is not an OS sandbox. POSIX process-group termination exists;
Windows descendant-process cleanup has not been verified in this runtime.
Bounded process output caps stdout and stderr together at 256 KiB. No provider,
model, or external service is contacted by fixture validation.

## Implemented vs unverified

- Implemented: scenario validation/listing, opt-in OpenCode CLI smoke invocation,
  timeout, temporary invocation directory, structured reports, deterministic
  task fixture validation, pinned-baseline file grading, and regression status.
- Tested: fixture validation, report defaults, process failures/timeouts,
  environment filtering, task baseline grading, regression detection, plugin
  process timeout/output bounds, lifecycle hooks, and orchestration ledger rules.
- Not run: live provider/model invocation, real code-task grading, repeated
  trials, LLM-as-judge, pass@k, token/cost measurement, or model comparison.
- Unsupported: the smoke invocation is not a sandbox; it does not isolate global
  OpenCode config/plugins or external tool effects. Unknown metrics remain
  unavailable and successful process exit is never treated as a quality pass.
