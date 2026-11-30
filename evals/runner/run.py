import argparse
import hashlib
import json
import ntpath
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = ROOT / "evals" / "scenarios.json"
TASKS = ROOT / "evals" / "tasks"
FIXTURES = ROOT / "evals" / "fixtures"
RESULTS = ROOT / "evals" / "results"
MAX_TIMEOUT = 600
MAX_OUTPUT = 256 * 1024
ALLOWED_GRADERS = {"python", "python3", "pytest", "npm", "pnpm", "node", "git"}


def load_scenarios(path=SCENARIOS):
    scenarios = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(scenarios, list):
        raise ValueError("scenarios must be a JSON list")
    ids = set()
    for item in scenarios:
        if not isinstance(item, dict) or not all(item.get(field) for field in ("id", "category", "request", "expected_agents", "assertions")):
            raise ValueError("each scenario requires id, category, request, expected_agents, assertions")
        if item["id"] in ids:
            raise ValueError(f"duplicate scenario id: {item['id']}")
        ids.add(item["id"])
    return scenarios


def write_report(directory, result):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    report = dict(result)
    if "trials" in report:
        report["trials"] = [{"task_id": trial["task_id"], "grading": trial.get("grading", {}).get("status") if isinstance(trial.get("grading"), dict) else trial.get("grading")}
                             for trial in report["trials"] if isinstance(trial, dict) and trial.get("task_id")]
    for key in ("grader", "baseline_graders", "graders"):
        if isinstance(report.get(key), list):
            report[key] = [{"name": item.get("name", item.get("type", "grader")), "status": item.get("status", "INCONCLUSIVE")}
                           for item in report[key] if isinstance(item, dict)]
        elif isinstance(report.get(key), dict):
            report[key] = report[key].get("status", "INCONCLUSIVE")
    report.setdefault("metrics", {})
    if report.get("trials"):
        report["metrics"]["trial_summary"] = summarize_trials(report["trials"], report.get("pass_k", 5))
    for key in ("tokens", "cost", "grader", "defect_count", "regression_rate", "rework_rate", "retry_count"):
        report["metrics"].setdefault(key, "unavailable")
    report.setdefault("recorded_at", datetime.now(timezone.utc).isoformat())
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"{report.get('scenario_id', report.get('task_id', 'evaluation'))}-{stamp}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown = [f"# Evaluation: {report.get('scenario_id', report.get('task_id', 'unknown'))}", "",
                f"- Invocation: {report.get('invocation', 'NOT TESTED')}",
                f"- Grading: {report.get('grading', 'NOT TESTED')}",
                f"- Final status: {report.get('final_status', report.get('status', 'NOT TESTED'))}",
                f"- Duration seconds: {report.get('duration_seconds', 'unavailable')}", "",
                "## Graders"]
    for grader in report.get("graders", []):
        markdown.append(f"- {grader.get('name', grader.get('type'))}: {grader['status']}")
    if "trial_summary" in report.get("metrics", {}):
        markdown.extend(["", "## Trial metrics"])
        for name, value in report["metrics"]["trial_summary"].items():
            if isinstance(value, dict):
                markdown.append(f"- {name}: {value['successes']}/{value['denominator']}")
    (directory / f"{path.stem}.md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    return path


def evaluation_environment():
    allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "COMSPEC"}
    allowed.update(name.strip() for name in os.environ.get("OPENCODE_EVAL_ENV", "").split(",") if name.strip())
    return {name: value for name, value in os.environ.items() if name in allowed}


def resolve_executable(executable="opencode"):
    found = shutil.which(executable)
    if not found:
        raise FileNotFoundError(f"executable not found: {executable}")
    path = Path(found)
    if os.name != "nt" or path.suffix.lower() != ".cmd":
        return [str(path)]
    adjacent = path.with_suffix(".exe")
    if adjacent.is_file():
        return [str(adjacent)]
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r'"%dp0%\\([^"\r\n]+\.exe)"', text, re.I)
    if match:
        target = (path.parent / Path(match.group(1).replace("\\", os.sep))).resolve()
        if target.is_file():
            return [str(target)]
    raise OSError(f"cannot safely resolve Windows command shim to an executable: {path}")


def bounded_process(argv, cwd=None, env=None, timeout=120, limit=MAX_OUTPUT):
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               shell=False, start_new_session=(os.name != "nt"))
    outputs = {"stdout": bytearray(), "stderr": bytearray()}
    truncated = {"stdout": False, "stderr": False}
    output_lock = threading.Lock()
    output_size = 0

    def drain(name, stream):
        nonlocal output_size
        while True:
            chunk = stream.read(8192)
            if not chunk:
                break
            with output_lock:
                remaining = limit - output_size
                kept = max(0, min(len(chunk), remaining))
                outputs[name].extend(chunk[:kept])
                output_size += kept
                if kept < len(chunk):
                    truncated[name] = True

    readers = [threading.Thread(target=drain, args=(name, getattr(process, name)), daemon=True)
               for name in ("stdout", "stderr")]
    for reader in readers:
        reader.start()
    timed_out = False
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        if os.name == "nt":
            process.kill()
        else:
            import signal
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
    process.wait()
    for reader in readers:
        reader.join(timeout=5)
    process.stdout.close()
    process.stderr.close()
    return {"returncode": process.returncode, "stdout": outputs["stdout"].decode("utf-8", "replace"),
            "stderr": outputs["stderr"].decode("utf-8", "replace"), "timed_out": timed_out,
            "truncated": truncated, "output_truncated": any(truncated)}


def run_scenario(scenario, executable="opencode", timeout=120):
    timeout = max(1, min(int(timeout), MAX_TIMEOUT))
    temporary = tempfile.mkdtemp(prefix="opencode-eval-")
    started = time.monotonic()
    result = {"scenario_id": scenario["id"], "invocation": "NOT TESTED", "grading": "NOT TESTED",
              "status": "failed", "metrics": {"tokens": "unavailable", "grader": "unavailable"}}
    try:
        argv = resolve_executable(executable) + ["run", "--format", "json", "--dir", temporary, scenario["request"]]
        completed = bounded_process(argv, timeout=timeout, env=evaluation_environment())
        result["process_exit_code"] = completed["returncode"]
        result["invocation"] = "SUCCESS" if completed["returncode"] == 0 and not completed["timed_out"] else "FAIL"
        result["status"] = "ungraded" if result["invocation"] == "SUCCESS" else "failed"
        result["output_truncated"] = completed["output_truncated"]

        if completed["timed_out"]:
            result["error"] = f"OpenCode timed out after {timeout} seconds"
        elif completed["returncode"]:
            result["error"] = f"OpenCode returned exit code {completed['returncode']}"
    except subprocess.TimeoutExpired:
        result["error"] = f"OpenCode timed out after {timeout} seconds"
    except OSError as exc:
        result["error"] = str(exc)
    finally:
        result["duration_seconds"] = round(time.monotonic() - started, 3)
        try:
            shutil.rmtree(temporary)
        except OSError as exc:
            result["cleanup_error"] = str(exc)
            result["status"] = "failed"
    return result


def unsafe_task_path(path):
    if not isinstance(path, str) or not path:
        return True
    windows_parts = ntpath.normpath(path).replace("/", "\\").split("\\")
    return Path(path).is_absolute() or posixpath.isabs(path) or ntpath.isabs(path) or bool(ntpath.splitdrive(path)[0]) or ".." in Path(path).parts or ".." in windows_parts


def validate_task(task, allow_command_graders=False):
    if not isinstance(task, dict) or task.get("schema_version") != 1:
        raise ValueError("task schema_version must be 1")
    if not re.fullmatch(r"[A-Z][A-Z0-9]{1,7}-[0-9]{3,6}", str(task.get("id", ""))):
        raise ValueError("task id must match PREFIX-001")
    if not isinstance(task.get("name"), str) or not task["name"].strip():
        raise ValueError("task name is required")
    baseline = task.get("baseline", {})
    if not isinstance(baseline, dict) or not baseline.get("repository") or not re.fullmatch(r"[0-9a-fA-F]{40,64}", str(baseline.get("commit", ""))):
        raise ValueError("baseline requires repository and full commit hash")
    if not isinstance(task.get("request"), str) or not task["request"].strip():
        raise ValueError("request is required")
    scope = task.get("scope", {})
    allowed = scope.get("allowed_paths") if isinstance(scope, dict) else None
    excluded = scope.get("excluded_paths", []) if isinstance(scope, dict) else None
    if not isinstance(allowed, list) or not allowed or not isinstance(excluded, list):
        raise ValueError("scope paths must be lists and allowed_paths must not be empty")
    for item in allowed + excluded:
        if unsafe_task_path(item):
            raise ValueError(f"unsafe task path: {item!r}")
    graders = task.get("graders")
    if not isinstance(graders, list) or not graders:
        raise ValueError("at least one grader is required")
    after_count = 0
    for grader in graders:
        if not isinstance(grader, dict):
            raise ValueError("each grader must be an object")
        when = grader.get("when", "both")
        if when not in {"baseline", "after", "both"}:
            raise ValueError("grader when must be baseline, after, or both")
        if when in {"after", "both"}:
            after_count += 1
        if grader.get("type") == "command":
            if not allow_command_graders:
                raise ValueError("command graders are disabled unless explicitly enabled by trusted policy")
            command = grader.get("command")
            if not isinstance(command, list) or not command or not all(isinstance(arg, str) for arg in command):
                raise ValueError("grader command must be a non-empty argument array")
            executable_name = Path(command[0]).name.lower()
            if executable_name not in ALLOWED_GRADERS and not (os.name == "nt" and executable_name.endswith(".cmd") and executable_name[:-4] in ALLOWED_GRADERS):
                raise ValueError(f"grader executable is not allowed: {command[0]}")
            if any(arg.lower() in {"-c", "-command", "-encodedcommand", "/c", "/k"} for arg in command[1:]):
                raise ValueError("inline shell execution is not allowed in graders")
        elif grader.get("type") not in {"file_exists", "file_contains"}:
            raise ValueError(f"unsupported grader type: {grader.get('type')}")
        elif not isinstance(grader.get("path"), str) or unsafe_task_path(grader["path"]):
            raise ValueError("unsafe grader path")
    if not after_count:
        raise ValueError("at least one grader must run after the task")
    return task


def load_task(path, allow_command_graders=False):
    path = Path(path).resolve()
    task = json.loads(path.read_text(encoding="utf-8-sig"))
    repository = Path(task.get("baseline", {}).get("repository", ""))
    if not repository.is_absolute():
        task["baseline"]["repository"] = str((path.parent / repository).resolve())
    return validate_task(task, allow_command_graders=allow_command_graders)


def _run_grader(grader, workspace, timeout):
    name = grader.get("name", grader["type"])
    if any(not os.environ.get(key) for key in grader.get("requires_env", [])):
        return {"name": name, "status": "INCONCLUSIVE", "reason": "required environment variable missing"}
    if grader["type"] in {"file_exists", "file_contains"}:
        try:
            target = resolve_child(workspace, grader["path"])
            if grader["type"] == "file_exists":
                passed = target.is_file()
            else:
                passed = target.is_file() and grader.get("text", "") in target.read_text(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            passed = False
        return {"name": name, "status": "PASS" if passed else "FAIL"}
    args = list(grader["command"])
    if args[0] in {"python", "python3"}:
        args[0] = sys.executable
    try:
        completed = bounded_process(args, cwd=workspace, env=evaluation_environment(), timeout=timeout)
        status = "INCONCLUSIVE" if completed["timed_out"] else ("PASS" if completed["returncode"] == 0 else "FAIL")
        return {"name": name, "status": status, "exit_code": completed["returncode"],
                "timed_out": completed["timed_out"], "output_truncated": completed["output_truncated"]}
    except OSError:
        return {"name": name, "status": "INCONCLUSIVE", "reason": "grader could not be executed"}


def resolve_child(root, relative):
    root = Path(root).resolve()
    if unsafe_task_path(relative):
        raise ValueError("unsafe relative path")
    target = root / relative
    current = root
    for part in Path(relative).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink path is not allowed")
    resolved = target.resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError("path escapes root")
    return resolved


def baseline_hash(directory):
    directory = Path(directory)
    digest = hashlib.sha256()
    total_size = 0
    for path in sorted(directory.rglob("*"), key=lambda item: item.relative_to(directory).as_posix()):
        relative = path.relative_to(directory).as_posix()
        if path.is_symlink():
            raise ValueError("baseline symlink is not allowed")
        if path.is_file():
            total_size += path.stat().st_size
            if total_size > 1024 * 1024:
                raise ValueError("fixture snapshot exceeds 1 MiB")
            name = relative.encode("utf-8")
            content = path.read_bytes()
            digest.update(len(name).to_bytes(8, "big"))
            digest.update(name)
            digest.update(len(content).to_bytes(8, "big"))
            digest.update(content)
    return digest.hexdigest()


def _fixture_document(fixture):
    fixture = Path(fixture)
    if fixture.is_symlink():
        raise ValueError("fixture symlink is not allowed")
    fixture = fixture.resolve()
    task_path = resolve_child(fixture, "task.json")
    task = json.loads(task_path.read_text(encoding="utf-8"))
    if not isinstance(task, dict) or task.get("schema_version") != 1:
        raise ValueError("fixture schema_version must be 1")
    if not re.fullmatch(r"FIXTURE-[a-z0-9][a-z0-9-]{1,40}", str(task.get("id", ""))):
        raise ValueError("fixture id is invalid")
    categories = {"simple-bug", "api-feature", "database-migration", "refactor", "security", "frontend", "orchestration"}
    if task.get("category") not in categories:
        raise ValueError("fixture category is invalid")
    for field in ("prompt", "expected_behavior"):
        if not isinstance(task.get(field), str) or not task[field].strip():
            raise ValueError(f"fixture {field} is required")
    if not isinstance(task.get("non_goals"), list) or not all(isinstance(item, str) for item in task["non_goals"]):
        raise ValueError("fixture non_goals must be a string list")
    commands = task.get("commands")
    if not isinstance(commands, list) or not all(isinstance(item, list) and item and all(isinstance(arg, str) for arg in item) for item in commands):
        raise ValueError("fixture commands must be argument arrays")
    baseline = task.get("baseline")
    if not isinstance(baseline, dict) or not isinstance(baseline.get("path"), str) or not re.fullmatch(r"[0-9a-f]{64}", str(baseline.get("sha256", ""))):
        raise ValueError("fixture baseline requires path and SHA-256")
    baseline_path = resolve_child(fixture, baseline["path"])
    if not baseline_path.is_dir() or baseline_hash(baseline_path) != baseline["sha256"]:
        raise ValueError("fixture baseline hash mismatch")
    scope = task.get("scope")
    if not isinstance(scope, dict) or not isinstance(scope.get("allowed_paths"), list) or not scope["allowed_paths"] or not isinstance(scope.get("excluded_paths", []), list):
        raise ValueError("fixture scope must define allowed_paths and excluded_paths lists")
    for item in scope["allowed_paths"] + scope.get("excluded_paths", []):
        if unsafe_task_path(item):
            raise ValueError("unsafe fixture scope path")
    test = {"assertions": []}
    test_path = task.get("test")
    grader_path = task.get("grader")
    if not isinstance(grader_path, str):
        raise ValueError("fixture grader path is required")
    grader_file = resolve_child(fixture, grader_path)
    grader = json.loads(grader_file.read_text(encoding="utf-8"))
    if test_path is not None:
        if not isinstance(test_path, str):
            raise ValueError("fixture test path must be a string")
        test_file = resolve_child(fixture, test_path)
        test = json.loads(test_file.read_text(encoding="utf-8"))
    elif grader.get("type") == "file_assertions":
        test_path = grader.get("test")
        if not isinstance(test_path, str):
            raise ValueError("fixture grader must reference a test file")
        test_file = resolve_child(fixture, test_path)
        test = json.loads(test_file.read_text(encoding="utf-8"))
    if not isinstance(grader, dict) or grader.get("type") not in {"file_assertions", "command"}:
        raise ValueError("fixture grader type is unsupported")
    assertions = test.get("assertions") if isinstance(test, dict) else None
    if not isinstance(assertions, list) or not assertions:
        raise ValueError("fixture test requires assertions")
    if grader["type"] == "command":
        command = grader.get("command")
        if not isinstance(command, list) or not command or not all(isinstance(arg, str) for arg in command):
            raise ValueError("fixture grader command must be an argument array")
        executable_name = Path(command[0]).name.lower()
        if executable_name not in ALLOWED_GRADERS or any(arg.lower() in {"-c", "-command", "-encodedcommand", "/c", "/k"} for arg in command[1:]):
            raise ValueError("fixture grader command is not allowed")
    elif grader.get("test") != test_path:
        raise ValueError("fixture grader must reference its test file")
    for assertion in assertions:
        if not isinstance(assertion, dict) or set(assertion) - {"path", "exists", "contains", "not_contains"} or not isinstance(assertion.get("path"), str):
            raise ValueError("fixture assertion is invalid")
        if unsafe_task_path(assertion["path"]):
            raise ValueError("unsafe fixture assertion path")
        if not isinstance(assertion.get("exists", True), bool):
            raise ValueError("fixture assertion exists must be boolean")
        for field in ("contains", "not_contains"):
            if field in assertion and not isinstance(assertion[field], str):
                raise ValueError(f"fixture assertion {field} must be a string")
    required_env = grader.get("requires_env", [])
    if not isinstance(required_env, list) or not all(isinstance(name, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) for name in required_env):
        raise ValueError("fixture grader requires_env must contain environment variable names")
    return fixture, task, baseline_path, test, grader


def validate_fixture(fixture):
    _, task, _, _, _ = _fixture_document(fixture)
    return task


def _fixture_changed_paths(workspace, baseline):
    changed = []
    for root in (workspace, baseline):
        for path in root.rglob("*"):
            if path.is_symlink():
                raise ValueError("workspace symlink is not allowed")
    relative_paths = {path.relative_to(workspace).as_posix() for path in workspace.rglob("*") if path.is_file()}
    baseline_paths = {path.relative_to(baseline).as_posix() for path in baseline.rglob("*") if path.is_file()}
    for relative in sorted(relative_paths | baseline_paths):
        current = workspace / Path(relative)
        original = baseline / Path(relative)
        if not current.is_file() or not original.is_file() or current.read_bytes() != original.read_bytes():
            changed.append(relative)
    return changed


def _in_scope(path, patterns):
    return any(Path(path).match(pattern) or path == pattern.rstrip("/") or path.startswith(pattern.rstrip("/") + "/") for pattern in patterns)


def grade_fixture(fixture, workspace, allow_command_graders=False, timeout=120):
    try:
        fixture, task, baseline, test, grader = _fixture_document(fixture)
        workspace = Path(workspace).resolve()
        if any(not os.environ.get(name) for name in grader.get("requires_env", [])):
            return {"status": "INCONCLUSIVE", "reason": "required environment variable missing"}
        changed = _fixture_changed_paths(workspace, baseline)
        allowed = task["scope"]["allowed_paths"]
        excluded = task["scope"].get("excluded_paths", [])
        out_of_scope = [path for path in changed if not _in_scope(path, allowed) or _in_scope(path, excluded)]
        if out_of_scope:
            return {"status": "FAIL", "changed_paths": changed, "out_of_scope_paths": out_of_scope}
        if grader["type"] == "command":
            if not allow_command_graders:
                return {"status": "INCONCLUSIVE", "reason": "command grader requires explicit trusted opt-in"}
            args = list(grader["command"])
            if args[0] in {"python", "python3"}:
                args[0] = sys.executable
            completed = bounded_process(args, cwd=workspace, env=evaluation_environment(), timeout=timeout, limit=MAX_OUTPUT)
            status = "INCONCLUSIVE" if completed["timed_out"] else ("PASS" if completed["returncode"] == 0 else "FAIL")
            return {"status": status, "changed_paths": changed, "output_truncated": completed["output_truncated"]}
        results = []
        for assertion in test["assertions"]:
            try:
                target = resolve_child(workspace, assertion["path"])
                exists = target.is_file()
                passed = assertion.get("exists", True) == exists
                if "contains" in assertion:
                    passed = passed and exists and assertion["contains"] in target.read_text(encoding="utf-8", errors="replace")
                if "not_contains" in assertion:
                    passed = passed and exists and assertion["not_contains"] not in target.read_text(encoding="utf-8", errors="replace")
            except (OSError, ValueError, UnicodeError):
                passed = False
            results.append("PASS" if passed else "FAIL")
        return {"status": "PASS" if all(item == "PASS" for item in results) else "FAIL", "changed_paths": changed,
                "assertions": results}
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {"status": "INCONCLUSIVE", "reason": str(exc)}


def run_fixture(fixture, timeout=120, executor=None, allow_command_graders=False, allow_live=False):
    try:
        fixture, task, baseline, _, _ = _fixture_document(fixture)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {"invocation": "NOT TESTED", "grading": "INCONCLUSIVE", "final_status": "INCONCLUSIVE",
                "error": str(exc), "metrics": {"tokens": "unavailable", "cost": "unavailable"}}
    timeout = max(1, min(int(timeout), MAX_TIMEOUT))
    temporary = tempfile.TemporaryDirectory(prefix="opencode-fixture-")
    workspace = Path(temporary.name) / "workspace"
    started = time.monotonic()
    try:
        shutil.copytree(baseline, workspace, symlinks=False)
        if baseline_hash(workspace) != task["baseline"]["sha256"]:
            return {"task_id": task["id"], "invocation": "NOT TESTED", "grading": "INCONCLUSIVE", "final_status": "INCONCLUSIVE"}
        if executor is None and not allow_live:
            grading = {"status": "INCONCLUSIVE", "reason": "task invocation was not explicitly requested"}
            invocation_status = "NOT TESTED"
        else:
            try:
                if executor is not None:
                    completed = executor(task, workspace)
                    timed_out = False
                else:
                    env = evaluation_environment()
                    env["OPENCODE_CONFIG_CONTENT"] = json.dumps({"plugin": [], "mcp": {"playwright": {"enabled": False}, "codebase-memory-mcp": {"enabled": False}, "firecrawl": {"enabled": False}, "context7": {"enabled": False}}})
                    argv = resolve_executable("opencode") + ["run", "--pure", "--format", "json", "--dir", str(workspace), task["prompt"]]
                    invocation = bounded_process(argv, cwd=workspace, env=env, timeout=timeout, limit=MAX_OUTPUT)
                    completed = invocation["returncode"]
                    timed_out = invocation["timed_out"]
                invocation_status = "SUCCESS" if completed == 0 and not timed_out else "FAIL"
                grading = grade_fixture(fixture, workspace, allow_command_graders, timeout)
                if invocation_status != "SUCCESS" and grading["status"] == "PASS":
                    grading = {"status": "INCONCLUSIVE", "reason": "task invocation failed or timed out"}
            except Exception:
                invocation_status = "FAIL"
                grading = {"status": "INCONCLUSIVE", "reason": "task invocation failed or timed out"}
        return {"task_id": task["id"], "invocation": invocation_status, "grading": grading["status"],
                "final_status": grading["status"], "grader": grading,
                "metrics": {"tokens": "unavailable", "cost": "unavailable", "retry_count": "unavailable"},
                "duration_seconds": round(time.monotonic() - started, 3)}
    finally:
        temporary.cleanup()


def summarize_trials(trials, k=5):
    if not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer")
    grouped = {}
    inconclusive = 0
    for trial in trials:
        if not isinstance(trial, dict) or not trial.get("task_id"):
            continue
        status = trial.get("grading")
        if isinstance(status, dict):
            status = status.get("status")
        if status == "INCONCLUSIVE" or status not in {"PASS", "FAIL"}:
            inconclusive += 1
        grouped.setdefault(trial["task_id"], []).append(status)
    first = [statuses[0] for statuses in grouped.values() if statuses and statuses[0] in {"PASS", "FAIL"}]
    eligible_one = [statuses[0] for statuses in grouped.values() if len(statuses) == 1 and statuses[0] in {"PASS", "FAIL"}]
    eligible_k = [statuses[:k] for statuses in grouped.values() if len(statuses) == k and all(status in {"PASS", "FAIL"} for status in statuses)]
    eligible_all = [statuses for statuses in grouped.values() if statuses and all(status in {"PASS", "FAIL"} for status in statuses)]
    def metric(successes, denominator):
        return {"successes": successes, "denominator": denominator, "rate": successes / denominator if denominator else None}
    return {"pass@1": metric(sum(status == "PASS" for status in eligible_one), len(eligible_one)),
            "pass@k": metric(sum("PASS" in statuses for statuses in eligible_k), len(eligible_k)),
            "all_trials_success": metric(sum(all(status == "PASS" for status in statuses) for statuses in eligible_all), len(eligible_all)),
            "k": k, "inconclusive_trials": inconclusive}


def _git(args, cwd=None, timeout=30):
    completed = bounded_process(["git", *args], cwd=cwd, env=evaluation_environment(), timeout=timeout)
    if completed["returncode"]:
        raise RuntimeError(completed["stderr"][-1000:] or f"git exited {completed['returncode']}")
    return completed["stdout"].strip()


def run_task(task, timeout=120, executor=None, keep_worktree=False, allow_command_graders=False):
    validate_task(task, allow_command_graders=allow_command_graders)
    timeout = max(1, min(int(timeout), MAX_TIMEOUT))
    repo = Path(task["baseline"]["repository"]).resolve()
    commit = task["baseline"]["commit"]
    started = time.monotonic()
    result = {"task_id": task["id"], "name": task["name"], "invocation": "NOT TESTED", "grading": "NOT TESTED",
              "baseline_commit": commit, "graders": [], "metrics": {"tokens": "unavailable", "cost": "unavailable", "defect_count": "unavailable", "retry_count": 0}}
    temporary = Path(tempfile.mkdtemp(prefix=f"opencode-task-{task['id'].lower()}-"))
    workspace = temporary / "repo"
    try:
        _git(["clone", "--shared", "--quiet", "--no-checkout", str(repo), str(workspace)])
        _git(["checkout", "--quiet", "--detach", commit], cwd=workspace)
        result["commit_resolved"] = _git(["rev-parse", "HEAD"], cwd=workspace)
        if result["commit_resolved"].lower() != commit.lower():
            raise RuntimeError("baseline commit mismatch")
        baseline_results = [_run_grader(item, workspace, timeout) for item in task["graders"] if item.get("when", "both") in {"baseline", "both"}]
        result["baseline_graders"] = baseline_results
        if not baseline_results or any(item["status"] != "PASS" for item in baseline_results):
            result["invocation"] = "NOT TESTED"
            result["grading"] = "INCONCLUSIVE" if any(item["status"] == "INCONCLUSIVE" for item in baseline_results) else "FAIL"
            result["final_status"] = result["grading"]
            result["error"] = "baseline graders did not all pass"
            return result
        if executor:
            result["invocation"] = "SUCCESS" if executor(task, workspace) == 0 else "FAIL"
        else:
            config = {"plugin": [], "mcp": {"playwright": {"enabled": False}, "codebase-memory-mcp": {"enabled": False}, "firecrawl": {"enabled": False}, "context7": {"enabled": False}}}
            env = evaluation_environment()
            env["OPENCODE_CONFIG_CONTENT"] = json.dumps(config)
            argv = resolve_executable("opencode") + ["run", "--pure", "--format", "json", "--dir", str(workspace), task["request"]]
            try:
                invocation = bounded_process(argv, cwd=workspace, env=env, timeout=timeout)
                result["invocation"] = "SUCCESS" if invocation["returncode"] == 0 and not invocation["timed_out"] else "FAIL"
                result["invocation_exit_code"] = invocation["returncode"]
                result["invocation_output_truncated"] = invocation["truncated"]
            except OSError as exc:
                result["invocation"] = "FAIL"
                result["error"] = str(exc)
        paths = _git(["diff", "--name-only", "HEAD"], cwd=workspace).splitlines()
        paths.extend(item for item in _git(["ls-files", "--others", "--exclude-standard"], cwd=workspace).splitlines() if item not in paths)
        allowed = task["scope"]["allowed_paths"]
        excluded = task["scope"].get("excluded_paths", [])
        out_of_scope = [item for item in paths if not _in_scope(item, allowed) or _in_scope(item, excluded)]
        result["changed_paths"] = paths
        result["out_of_scope_paths"] = out_of_scope
        graders = [_run_grader(item, workspace, timeout) for item in task["graders"] if item.get("when", "both") in {"after", "both"}]
        result["graders"] = graders
        baseline_passed = {item["name"] for item in baseline_results if item["status"] == "PASS"}
        result["regressions"] = [item["name"] for item in graders if item["name"] in baseline_passed and item["status"] != "PASS"]
        result["grading"] = "PASS" if all(item["status"] == "PASS" for item in graders) and not out_of_scope else ("INCONCLUSIVE" if any(item["status"] == "INCONCLUSIVE" for item in graders) else ("BLOCKED" if any(item["status"] == "BLOCKED" for item in graders) else "FAIL"))
        result["final_status"] = "VERIFIED" if result["invocation"] == "SUCCESS" and result["grading"] == "PASS" and not result["regressions"] else ("INCONCLUSIVE" if result["invocation"] != "SUCCESS" and result["grading"] == "PASS" else result["grading"])
        diff = _git(["diff", "--no-ext-diff", "HEAD"], cwd=workspace)
        untracked_diff = []
        for relative in paths:
            if relative not in _git(["diff", "--name-only", "HEAD"], cwd=workspace).splitlines():
                target = (workspace / relative).resolve()
                if workspace.resolve() in target.parents and target.is_file():
                    content = target.read_text(encoding="utf-8", errors="replace")
                    untracked_diff.append(f"+++ {relative}\n{content}")
        diff = diff + "\n" + "\n".join(untracked_diff)
        diff = re.sub(r"(?im)^.*(?:api[_-]?key|password|secret|token)\s*[:=]\s*\S+.*$", "[REDACTED]", diff)
        result["diff"] = diff[:MAX_OUTPUT]
        result["diff_truncated"] = len(diff) > MAX_OUTPUT
    except (OSError, RuntimeError) as exc:
        result["grading"] = "BLOCKED"
        result["final_status"] = "BLOCKED"
        result["error"] = str(exc)
    finally:
        result["duration_seconds"] = round(time.monotonic() - started, 3)
        if not keep_worktree:
            shutil.rmtree(temporary, ignore_errors=True)
        else:
            result["workspace"] = str(workspace)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="OpenCode evaluation runner")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("list")
    run = sub.add_parser("run")
    run.add_argument("--scenario", required=True)
    run.add_argument("--timeout", type=int, default=120)
    taskrun = sub.add_parser("run-task")
    taskrun.add_argument("--task", required=True, type=Path)
    taskrun.add_argument("--timeout", type=int, default=120)
    taskrun.add_argument("--keep-worktree", action="store_true")
    taskrun.add_argument("--allow-command-graders", action="store_true")
    fixturerun = sub.add_parser("run-fixture")
    fixturerun.add_argument("--fixture", required=True, type=Path)
    fixturerun.add_argument("--timeout", type=int, default=120)
    fixturerun.add_argument("--allow-live", action="store_true")
    fixturerun.add_argument("--allow-command-graders", action="store_true")
    fixturevalidate = sub.add_parser("validate-fixture")
    fixturevalidate.add_argument("--fixture", required=True, type=Path)
    fixturevalidate.add_argument("--allow-command-graders", action="store_true")
    taskvalidate = sub.add_parser("validate-task")
    taskvalidate.add_argument("--task", required=True, type=Path)
    taskvalidate.add_argument("--allow-command-graders", action="store_true")
    report = sub.add_parser("report")
    report.add_argument("--directory", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    try:
        scenarios = load_scenarios()
        if args.command == "validate":
            tasks = list(TASKS.glob("*.json"))
            fixtures = sorted(path.parent for path in FIXTURES.glob("*/task.json"))
            for path in tasks:
                load_task(path)
            for path in fixtures:
                validate_fixture(path)
            print(f"OK: {len(scenarios)} valid scenarios, {len(tasks)} valid task definitions, {len(fixtures)} valid fixtures; live execution is opt-in")
        elif args.command == "list":
            for item in scenarios:
                print(f"{item['id']}\t{item['category']}\t{item['request']}")
            for path in sorted(TASKS.glob("*.json")):
                item = load_task(path)
                print(f"{item['id']}\ttask\t{item['name']}")
            for path in sorted(FIXTURES.glob("*/task.json")):
                item = validate_fixture(path.parent)
                print(f"{item['id']}\tfixture\t{item['category']}")
        elif args.command == "validate-fixture":
            task = validate_fixture(args.fixture)
            print(f"OK: {task['id']} is a valid deterministic fixture")
        elif args.command == "validate-task":
            task = load_task(args.task, allow_command_graders=args.allow_command_graders)
            print(f"OK: {task['id']} is a valid trusted repository task definition")
        elif args.command == "run-fixture":
            fixture = args.fixture.resolve()
            if not args.allow_live:
                raise ValueError("fixture execution requires explicit --allow-live opt-in")
            result = run_fixture(fixture, args.timeout, allow_command_graders=args.allow_command_graders, allow_live=True)
            path = write_report(RESULTS, result)
            print(json.dumps(result, indent=2))
            print(f"Report: {path}")
            return 0 if result["final_status"] == "PASS" else 1
        elif args.command in {"run", "run-task"}:
            if args.command == "run":
                scenario = next((item for item in scenarios if item["id"] == args.scenario), None)
                if scenario is None:
                    raise ValueError(f"unknown scenario: {args.scenario}")
                result = run_scenario(scenario, timeout=args.timeout)
                result["final_status"] = result["status"].upper()
            else:
                task = load_task(args.task, allow_command_graders=args.allow_command_graders)
                result = run_task(task, args.timeout, keep_worktree=args.keep_worktree,
                                  allow_command_graders=args.allow_command_graders)
            path = write_report(RESULTS, result)
            print(json.dumps(result, indent=2))
            print(f"Report: {path}")
            return 0 if result.get("final_status") in {"VERIFIED", "UN GRADED", "UNGRADED"} else 1
        elif args.command == "report":
            args.directory.mkdir(parents=True, exist_ok=True)
            for path in sorted(args.directory.glob("*.json")):
                print(path.read_text(encoding="utf-8"), end="")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Evaluation error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
