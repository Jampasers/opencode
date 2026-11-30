import argparse
import json
from contextlib import closing
import os
import re
import sqlite3
import sys
import time
import ntpath
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / ".ai" / "tasks.sqlite3"
ACTIVE = {"IN_PROGRESS", "REVIEW", "QA"}
TRANSITIONS = {
    "BACKLOG": {"READY", "CANCELLED"},
    "READY": {"BLOCKED", "CANCELLED"},
    "IN_PROGRESS": {"BLOCKED", "REVIEW", "CANCELLED"},
    "BLOCKED": {"READY", "CANCELLED"},
    "REVIEW": {"QA", "BLOCKED", "CANCELLED"},
    "QA": {"DONE", "BLOCKED", "CANCELLED"},
    "DONE": {"READY"},
    "CANCELLED": {"BACKLOG"},
}


def now():
    return datetime.now(timezone.utc).isoformat()


def connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            data TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS locks (
            task_id TEXT PRIMARY KEY REFERENCES tasks(id) ON DELETE CASCADE,
            owner TEXT NOT NULL,
            pid INTEGER NOT NULL,
            expires REAL NOT NULL
        );
    """)
    return db


def _unsafe_scope_path(path):
    if not isinstance(path, str) or not path:
        return True
    posix = Path(path)
    windows = ntpath
    return posix.is_absolute() or windows.isabs(path) or bool(windows.splitdrive(path)[0]) or ".." in posix.parts or ".." in windows.normpath(path).replace("/", "\\").split("\\")


def validate_task(task, db=None):
    if not isinstance(task, dict):
        raise ValueError("task must be an object")
    if not re.fullmatch(r"[A-Z][A-Z0-9]{1,7}-[0-9]{3,6}", str(task.get("id", ""))):
        raise ValueError("id must match PREFIX-001")
    for key in ("title", "owner"):
        if not isinstance(task.get(key), str) or not task[key].strip():
            raise ValueError(f"{key} is required")
    if task.get("status", "BACKLOG") != "BACKLOG":
        raise ValueError("new tasks must start in BACKLOG")
    if task.get("priority", "MEDIUM") not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        raise ValueError("invalid priority")
    scope = task.get("scope", {})
    if not isinstance(scope, dict) or not isinstance(scope.get("allowed_paths", []), list) or not isinstance(scope.get("excluded_paths", []), list):
        raise ValueError("scope paths must be lists")
    if not scope.get("allowed_paths"):
        raise ValueError("scope.allowed_paths must not be empty")
    for path in scope.get("allowed_paths", []) + scope.get("excluded_paths", []):
        if _unsafe_scope_path(path):
            raise ValueError(f"unsafe scope path: {path!r}")
    for key in ("dependencies", "acceptance_criteria", "verification", "artifacts"):
        if not isinstance(task.get(key, []), list):
            raise ValueError(f"{key} must be a list")
    dependencies = task.get("dependencies", [])
    if any(not isinstance(dep, str) or not re.fullmatch(r"[A-Z][A-Z0-9]{1,7}-[0-9]{3,6}", dep) for dep in dependencies):
        raise ValueError("dependencies must contain valid task ids")
    if db is not None:
        existing = {row[0]: json.loads(row[1]) for row in db.execute("SELECT id, data FROM tasks")}
        if task["id"] in existing:
            raise ValueError(f"duplicate task id: {task['id']}")
        deps = task.get("dependencies", [])
        if len(deps) != len(set(deps)):
            raise ValueError("duplicate dependencies")
        if task["id"] in deps or any(dep not in existing for dep in deps):
            raise ValueError("dependencies must refer to existing tasks")
        pending = list(deps)
        seen = set()
        while pending:
            current = pending.pop()
            if current == task["id"]:
                raise ValueError("dependency cycle")
            if current not in seen:
                seen.add(current)
                pending.extend(existing[current].get("dependencies", []))


def create_task(task, path=DEFAULT_DB):
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        validate_task(task, db)
        timestamp = now()
        record = {"schema_version": 1, "status": "BACKLOG", "priority": "MEDIUM", "dependencies": [],
                  "scope": {"allowed_paths": [], "excluded_paths": []}, "acceptance_criteria": [],
                  "verification": [], "artifacts": [], "revision_count": 0, "max_revisions": 3, **task,
                  "created_at": timestamp, "updated_at": timestamp}
        db.execute("INSERT INTO tasks VALUES (?, ?, ?, ?)", (record["id"], json.dumps(record), timestamp, timestamp))
        return record


def get_task(task_id, path=DEFAULT_DB):
    with closing(connect(path)) as db, db:
        row = db.execute("SELECT data FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"unknown task: {task_id}")
        return json.loads(row[0])


def list_tasks(path=DEFAULT_DB):
    with closing(connect(path)) as db, db:
        return [json.loads(row[0]) for row in db.execute("SELECT data FROM tasks ORDER BY created_at, id")]


def scope_prefix(pattern):
    normalized = pattern.replace("\\", "/")
    prefix = re.split(r"[*?\[]", normalized, maxsplit=1)[0]
    return prefix if prefix.endswith("/") else prefix.rsplit("/", 1)[0] + "/" if "/" in prefix else prefix


def _is_within(path, prefix):
    prefix = prefix.rstrip("/")
    return not prefix or path == prefix or path.startswith(prefix + "/")


def _scope_covers(cover, scope):
    cover, scope = cover.replace("\\", "/"), scope.replace("\\", "/")
    if cover == scope:
        return True
    if cover.endswith("/**"):
        return _is_within(scope_prefix(scope), cover[:-3])
    return False


def _glob_overlap(left, right):
    left, right = left.replace("\\", "/"), right.replace("\\", "/")
    left_glob = any(char in left for char in "*?[")
    right_glob = any(char in right for char in "*?[")
    if not left_glob and not right_glob:
        return left == right or _is_within(left, right) or _is_within(right, left)
    left_prefix = re.split(r"[*?\[]", left, maxsplit=1)[0]
    right_prefix = re.split(r"[*?\[]", right, maxsplit=1)[0]
    return not left_prefix or not right_prefix or left_prefix.startswith(right_prefix) or right_prefix.startswith(left_prefix)


def scopes_conflict(left, right):
    allowed_left = left["scope"]["allowed_paths"]
    allowed_right = right["scope"]["allowed_paths"]
    excluded_left = left["scope"].get("excluded_paths", [])
    excluded_right = right["scope"].get("excluded_paths", [])
    for a in allowed_left:
        for b in allowed_right:
            a, b = a.replace("\\", "/"), b.replace("\\", "/")
            if not _glob_overlap(a, b):
                continue
            if any(_scope_covers(item, b) for item in excluded_left) or any(_scope_covers(item, a) for item in excluded_right):
                continue
            return True
    return False


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def recover_locks(db):
    rows = db.execute("SELECT task_id, pid, expires FROM locks").fetchall()
    stale = [row["task_id"] for row in rows if row["expires"] <= time.time() or not _pid_alive(row["pid"])]
    db.executemany("DELETE FROM locks WHERE task_id=?", ((task_id,) for task_id in stale))
    return stale


def claim(task_id, owner, path=DEFAULT_DB, lease_seconds=900):
    if lease_seconds < 30 or lease_seconds > 86400:
        raise ValueError("lease_seconds must be between 30 and 86400")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        recover_locks(db)
        row = db.execute("SELECT data FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"unknown task: {task_id}")
        task = json.loads(row[0])
        if task["status"] not in {"READY", "BLOCKED", "IN_PROGRESS", "REVIEW", "QA"}:
            raise ValueError(f"task cannot be claimed from {task['status']}")
        if db.execute("SELECT 1 FROM locks WHERE task_id=?", (task_id,)).fetchone():
            raise ValueError("task already has an active lock")
        if owner != task["owner"]:
            raise ValueError(f"task owned by {task['owner']}")
        for dep in task["dependencies"]:
            dependency = db.execute("SELECT data FROM tasks WHERE id=?", (dep,)).fetchone()
            if dependency is None or json.loads(dependency[0])["status"] != "DONE":
                raise ValueError(f"dependency not done: {dep}")
        for active in db.execute("SELECT data FROM tasks WHERE id != ?", (task_id,)):
            other = json.loads(active[0])
            if other["status"] in ACTIVE and scopes_conflict(task, other):
                raise ValueError(f"scope conflict with {other['id']}")
        if task["status"] in {"REVIEW", "QA"}:
            if task["revision_count"] >= task["max_revisions"]:
                raise ValueError("revision limit reached")
            task["revision_count"] += 1
        task["status"] = "IN_PROGRESS"
        task["updated_at"] = now()
        db.execute("UPDATE tasks SET data=?, updated_at=? WHERE id=?", (json.dumps(task), task["updated_at"], task_id))
        db.execute("INSERT OR REPLACE INTO locks VALUES (?, ?, ?, ?)", (task_id, owner, os.getpid(), time.time() + lease_seconds))
        return task


def renew_claim(task_id, owner, path=DEFAULT_DB, lease_seconds=900):
    if lease_seconds < 30 or lease_seconds > 86400:
        raise ValueError("lease_seconds must be between 30 and 86400")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT owner, pid, expires FROM locks WHERE task_id=?", (task_id,)).fetchone()
        if row is None or row["expires"] <= time.time():
            raise ValueError("claim is missing or expired")
        if row["owner"] != owner or row["pid"] != os.getpid():
            raise ValueError("claim owner mismatch")
        expires = time.time() + lease_seconds
        db.execute("UPDATE locks SET expires=? WHERE task_id=?", (expires, task_id))
        return expires


def transition(task_id, status, evidence=None, path=DEFAULT_DB, reason=None):
    if not isinstance(status, str) or status not in TRANSITIONS:
        raise ValueError(f"invalid status: {status}")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT data FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"unknown task: {task_id}")
        task = json.loads(row[0])
        old = task["status"]
        if status not in TRANSITIONS.get(old, set()):
            raise ValueError(f"invalid transition: {old} -> {status}")
        if status == "READY":
            for dep in task["dependencies"]:
                dependency = db.execute("SELECT data FROM tasks WHERE id=?", (dep,)).fetchone()
                if dependency is None or json.loads(dependency[0])["status"] != "DONE":
                    raise ValueError(f"dependency not done: {dep}")
        if status == "DONE" and not (isinstance(evidence, str) and evidence.strip() or isinstance(evidence, list) and any(isinstance(item, str) and item.strip() for item in evidence)):
            raise ValueError("DONE requires acceptance evidence")
        if status == "BLOCKED" and (not isinstance(reason, str) or not reason.strip()):
            raise ValueError("BLOCKED requires a reason")
        if status == "IN_PROGRESS":
            raise ValueError("use claim() to acquire scope locks")
        if evidence:
            task["artifacts"].extend(evidence if isinstance(evidence, list) else [evidence])
        if status == "BLOCKED":
            task["block_reason"] = reason.strip()
        elif old == "BLOCKED":
            task.pop("block_reason", None)
        task["status"] = status
        task["updated_at"] = now()
        db.execute("UPDATE tasks SET data=?, updated_at=? WHERE id=?", (json.dumps(task), task["updated_at"], task_id))
        if old == "IN_PROGRESS":
            db.execute("DELETE FROM locks WHERE task_id=?", (task_id,))
        return task



def main(argv=None):
    parser = argparse.ArgumentParser(description="Persistent local task ledger")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("task_file", type=Path)
    sub.add_parser("list")
    show = sub.add_parser("show")
    show.add_argument("task_id")
    claim_cmd = sub.add_parser("claim")
    claim_cmd.add_argument("task_id")
    claim_cmd.add_argument("owner")
    renew = sub.add_parser("renew")
    renew.add_argument("task_id")
    renew.add_argument("owner")
    renew.add_argument("--lease-seconds", type=int, default=900)
    move = sub.add_parser("transition")
    move.add_argument("task_id")
    move.add_argument("status", choices=sorted(set().union(*TRANSITIONS.values())))
    move.add_argument("--evidence", action="append", default=[])
    move.add_argument("--reason")
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            result = create_task(json.loads(args.task_file.read_text(encoding="utf-8")), args.db)
        elif args.command == "list":
            result = list_tasks(args.db)
        elif args.command == "show":
            result = get_task(args.task_id, args.db)
        elif args.command == "claim":
            result = claim(args.task_id, args.owner, args.db)
        elif args.command == "renew":
            result = {"task_id": args.task_id, "expires": renew_claim(args.task_id, args.owner, args.db, args.lease_seconds)}
        else:
            result = transition(args.task_id, args.status, args.evidence, args.db, args.reason)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Task ledger error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
