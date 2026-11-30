import argparse
import json
import re
import shutil
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "skills" / "manifest.json"


def validate_manifest(path=MANIFEST, skills_root=None):
    path = Path(path)
    skills_root = Path(skills_root or path.parent).resolve()
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise ValueError("unsupported manifest schema_version")
    profiles = manifest.get("profiles")
    required_profiles = {"core", "extended", "heavy", "full", "custom"}
    if not isinstance(profiles, dict) or not required_profiles.issubset(profiles):
        raise ValueError("manifest must define core, extended, heavy, full, and custom profiles")
    default_profile = manifest.get("default_profile", "full")
    if default_profile not in profiles:
        raise ValueError(f"unknown default profile: {default_profile}")
    if default_profile != "full":
        raise ValueError("default profile must remain full")
    available = set()
    for item in skills_root.iterdir():
        if item.is_symlink():
            continue
        if item.is_dir() and (item / "SKILL.md").is_file():
            available.add(item.name)
    graph = {}
    for skill in sorted(available):
        text = (skills_root / skill / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        match = re.search(r"(?m)^name:\s*['\"]?([a-z0-9][a-z0-9-]*)", text)
        if match and match.group(1) != skill:
            raise ValueError(f"skill name mismatch: {skill} declares {match.group(1)}")
        deps = re.findall(r"(?m)^dependencies:\s*\[([^]]*)\]", text)
        declared = [part.strip().strip("'\" ") for line in deps for part in line.split(",") if part.strip()]
        missing = sorted(set(declared) - available)
        if missing:
            raise ValueError(f"{skill} has missing skill dependencies: {missing}")
        graph[skill] = declared
    for profile, spec in profiles.items():
        if not isinstance(spec, dict):
            raise ValueError(f"profile {profile} must be an object")
        names = spec.get("skills", [])
        if not isinstance(names, list) or len(names) != len(set(names)):
            raise ValueError(f"profile {profile} has duplicate or invalid skills")
        for name in names:
            if name not in available:
                raise ValueError(f"profile {profile} references missing skill {name}")
        excluded_profiles = spec.get("all_except", [])
        if not isinstance(excluded_profiles, list) or any(item not in profiles for item in excluded_profiles):
            raise ValueError(f"profile {profile} references unknown profile")
        if profile in ("core", "heavy") and not names:
            raise ValueError(f"profile {profile} must not be empty")
        if profile == "full" and spec.get("all") is not True:
            raise ValueError("full profile must include all skills")
    entries = manifest.get("skills")
    required_skills = manifest.get("required_skills", [])
    if not isinstance(required_skills, list) or len(required_skills) != len(set(required_skills)):
        raise ValueError("required skills must be a unique list")
    metadata = {}
    if entries is not None:
        if not isinstance(entries, list):
            raise ValueError("skills metadata must be a list")
        ids = [entry.get("id") for entry in entries if isinstance(entry, dict)]
        if len(ids) != len(entries) or len(ids) != len(set(ids)):
            raise ValueError("duplicate or invalid skill metadata IDs")
        for entry in entries:
            name = entry.get("id")
            if name not in available:
                raise ValueError(f"skill metadata references missing skill {name}")
            relative = entry.get("path", f"{name}/SKILL.md")
            parsed = PurePosixPath(relative) if isinstance(relative, str) else None
            if not parsed or parsed.is_absolute() or ".." in parsed.parts or parsed.as_posix() != f"{name}/SKILL.md":
                raise ValueError(f"invalid skill path for {name}")
            if not (skills_root / Path(*parsed.parts)).is_file():
                raise ValueError(f"missing skill path for {name}")
            deps = entry.get("dependencies", graph[name])
            memberships = entry.get("profiles", [])
            if not isinstance(deps, list) or any(dep not in available for dep in deps):
                raise ValueError(f"{name} references missing skill dependency")
            if not isinstance(memberships, list) or any(profile not in profiles for profile in memberships):
                raise ValueError(f"{name} references unknown profile membership")
            expected_memberships = {profile for profile, spec in profiles.items() if name in spec.get("skills", [])}
            if memberships and expected_memberships and not set(memberships).issubset(expected_memberships):
                raise ValueError(f"{name} has inconsistent profile membership")
            if not isinstance(entry.get("required", False), bool):
                raise ValueError(f"{name} required flag must be boolean")
            metadata[name] = entry
        graph.update({name: entry.get("dependencies", graph[name]) for name, entry in metadata.items()})
    missing_required = set(required_skills) - available
    if missing_required:
        raise ValueError(f"required skills are missing: {sorted(missing_required)}")
    required_skills = sorted(set(required_skills) | {name for name, entry in metadata.items() if entry.get("required")})
    visiting = set()
    visited = set()

    def visit(skill):
        if skill in visiting:
            raise ValueError(f"skill dependency cycle at {skill}")
        if skill in visited:
            return
        visiting.add(skill)
        for dependency in graph[skill]:
            visit(dependency)
        visiting.remove(skill)
        visited.add(skill)

    for skill in graph:
        visit(skill)
    return {"manifest": manifest, "skills": sorted(available), "dependencies": graph,
            "required_skills": required_skills, "optional_skills": sorted(available - set(required_skills))}


def resolve_profile(profile, selected=None, manifest_path=MANIFEST, skills_root=None):
    data = validate_manifest(manifest_path, skills_root)
    available = set(data["skills"])
    profiles = data["manifest"]["profiles"]
    if profile not in profiles:
        raise ValueError(f"unknown profile: {profile}")
    if profile == "full":
        result = set(available)
    elif profile == "custom":
        result = set(selected or [])
        missing = result - available
        if missing:
            raise ValueError(f"custom profile contains missing skills: {sorted(missing)}")
    elif profile == "extended":
        excluded = set()
        for name in profiles[profile].get("all_except", []):
            spec = profiles[name]
            if spec.get("all"):
                excluded.update(available)
            else:
                excluded.update(spec.get("skills", []))
        result = available - excluded
    else:
        result = set(profiles[profile].get("skills", []))
    pending = list(result)
    while pending:
        skill = pending.pop()
        for dependency in data["dependencies"][skill]:
            if dependency not in result:
                result.add(dependency)
                pending.append(dependency)
    return sorted(result)


def plan_install(source, target, profile="full", selected=None, manifest_path=MANIFEST, dry_run=True):
    source = Path(source).absolute()
    target = Path(target).absolute()
    if _has_symlink_component(source) or any(item.is_symlink() for item in source.iterdir()):
        raise ValueError("symlink in skill source")
    names = resolve_profile(profile, selected, manifest_path, source)
    marker = target / ".opencode-skill-profile.json"
    if _has_symlink_component(target) or _has_symlink_component(marker):
        raise ValueError("symlink in skill target or marker path")
    managed = set()
    if marker.is_file():
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("skills"), list):
                raise ValueError("unsupported marker format")
            if any(not isinstance(name, str) for name in data["skills"]) or len(data["skills"]) != len(set(data["skills"])):
                raise ValueError("marker contains duplicate or invalid skill names")
            managed = set(data["skills"])
            available = {item.name for item in source.iterdir() if not item.is_symlink() and item.is_dir() and (item / "SKILL.md").is_file()}
            if not managed.issubset(available):
                raise ValueError("marker contains unknown skill names")
        except (OSError, ValueError, TypeError) as exc:
            raise ValueError(f"invalid managed-skill marker: {exc}") from exc
    if target.is_symlink():
        raise ValueError("symlink skill target")
    actions = []
    for name in names:
        src = source / name
        dst = target / name
        if any(item.is_symlink() for item in src.rglob("*")):
            raise ValueError(f"symlink in skill source: {name}")
        if dst.is_symlink():
            raise ValueError(f"symlink skill destination: {name}")
        if dst.exists() and not dst.is_dir():
            raise ValueError(f"unsafe skill destination: {name}")
        if dst.exists() and name not in managed:
            actions.append({"action": "skip_unmanaged", "skill": name, "managed": False})
        else:
            actions.append({"action": "sync" if name in managed else "install", "skill": name, "managed": name in managed})
    if not dry_run:
        target.mkdir(parents=True, exist_ok=True)
        for action in actions:
            if action["action"] == "skip_unmanaged":
                continue
            name = action["skill"]
            dst = target / name
            if any(item.is_symlink() for item in dst.rglob("*")):
                raise ValueError(f"symlink in skill destination: {name}")
            shutil.copytree(source / name, dst, dirs_exist_ok=True, ignore=_ignore_skill_artifacts)
        marker.write_text(json.dumps({"schema_version": 1, "profile": profile, "skills": sorted(managed | {a["skill"] for a in actions if a["action"] != "skip_unmanaged"})}, indent=2) + "\n", encoding="utf-8")
    return actions


def _has_symlink_component(path):
    path = Path(path).absolute()
    return any(part.is_symlink() for part in (path, *path.parents))


def _ignore_skill_artifacts(directory, names):
    ignored_dirs = {"__pycache__", ".git", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules"}
    return [name for name in names if name in ignored_dirs or name == ".DS_Store" or name.endswith((".pyc", ".pyo"))]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Manifest-driven skill profiles")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    listing = sub.add_parser("list")
    listing.add_argument("--profile", choices=("core", "extended", "heavy", "full", "custom"), default="full")
    listing.add_argument("--skills", nargs="*", default=[])
    plan = sub.add_parser("plan")
    plan.add_argument("--profile", choices=("core", "extended", "heavy", "full", "custom"), default="full")
    plan.add_argument("--skills", nargs="*", default=[])
    plan.add_argument("--source", type=Path, default=ROOT / "skills")
    plan.add_argument("--target", type=Path, required=True)
    install = sub.add_parser("install")
    install.add_argument("--profile", choices=("core", "extended", "heavy", "full", "custom"), default="full")
    install.add_argument("--skills", nargs="*", default=[])
    install.add_argument("--source", type=Path, default=ROOT / "skills")
    install.add_argument("--target", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            data = validate_manifest()
            print(f"OK: {len(data['skills'])} skills; {len(data['manifest']['profiles'])} profiles")
        elif args.command == "list":
            for name in resolve_profile(args.profile, args.skills):
                print(name)
        else:
            actions = plan_install(args.source, args.target, args.profile, args.skills, dry_run=args.command == "plan")
            print(json.dumps({"dry_run": args.command == "plan", "profile": args.profile, "actions": actions}, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Skill manifest error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
