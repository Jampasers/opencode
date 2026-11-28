import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = ROOT / "evals" / "scenarios.json"
RESULTS = ROOT / "evals" / "results"
MAX_TIMEOUT = 600


def load_scenarios(path=SCENARIOS):
    scenarios = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(scenarios, list):
        raise ValueError("scenarios must be a JSON list")
    ids = set()
    for item in scenarios:
        if not all(item.get(field) for field in ("id", "category", "request", "expected_agents", "assertions")):
            raise ValueError("each scenario requires id, category, request, expected_agents, assertions")
        if item["id"] in ids:
            raise ValueError(f"duplicate scenario id: {item['id']}")
        ids.add(item["id"])
    return scenarios


def write_report(directory, result):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    report = dict(result)
    report.setdefault("metrics", {})
    for key in ("tokens", "grader", "regression_rate", "retry_count"):
        report["metrics"].setdefault(key, "unavailable")
    report.setdefault("recorded_at", datetime.now(timezone.utc).isoformat())
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"{report['scenario_id']}-{stamp}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return path


def evaluation_environment():
    allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA"}
    allowed.update(name.strip() for name in os.environ.get("OPENCODE_EVAL_ENV", "").split(",") if name.strip())
    return {name: value for name, value in os.environ.items() if name in allowed}


def run_scenario(scenario, executable="opencode", timeout=120):
    timeout = max(1, min(int(timeout), MAX_TIMEOUT))
    temporary = tempfile.mkdtemp(prefix="opencode-eval-")
    started = time.monotonic()
    result = {
        "scenario_id": scenario["id"],
        "status": "failed",
        "metrics": {"tokens": "unavailable", "grader": "unavailable"},
    }
    try:
        completed = subprocess.run(
            [executable, "run", "--format", "json", "--dir", temporary, scenario["request"]],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=evaluation_environment(),
        )
        result["process_exit_code"] = completed.returncode
        result["status"] = "ungraded" if completed.returncode == 0 else "failed"
        if completed.returncode:
            result["error"] = "OpenCode returned a nonzero exit code"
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


def main(argv=None):
    parser = argparse.ArgumentParser(description="Opt-in OpenCode agent evaluation")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("list")
    run = sub.add_parser("run")
    run.add_argument("--scenario", required=True)
    run.add_argument("--timeout", type=int, default=120)
    report = sub.add_parser("report")
    report.add_argument("--directory", type=Path, default=RESULTS)
    args = parser.parse_args(argv)

    try:
        scenarios = load_scenarios()
        if args.command == "validate":
            print(f"OK: {len(scenarios)} valid scenarios; model execution is opt-in")
        elif args.command == "list":
            for item in scenarios:
                print(f"{item['id']}\t{item['category']}\t{item['request']}")
        elif args.command == "run":
            scenario = next((item for item in scenarios if item["id"] == args.scenario), None)
            if scenario is None:
                raise ValueError(f"unknown scenario: {args.scenario}")
            result = run_scenario(scenario, timeout=args.timeout)
            path = write_report(RESULTS, result)
            print(json.dumps(result, indent=2))
            print(f"Report: {path}")
            return 0 if result["status"] == "ungraded" else 1
        elif args.command == "report":
            args.directory.mkdir(parents=True, exist_ok=True)
            reports = sorted(args.directory.glob("*.json"))
            if not reports:
                print("No evaluation reports found")
            for path in reports:
                print(path.read_text(encoding="utf-8"), end="")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Evaluation error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
