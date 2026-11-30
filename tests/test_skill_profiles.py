import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.skill_profiles import plan_install, resolve_profile, validate_manifest


class SkillProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.skills = self.root / "skills"
        self.skills.mkdir()
        for name in ("core-one", "extended-one", "heavy-one"):
            directory = self.skills / name
            directory.mkdir()
            (directory / "SKILL.md").write_text(f"---\nname: {name}\ndescription: A sufficiently descriptive skill.\n---\n", encoding="utf-8")
        self.manifest = self.skills / "manifest.json"
        self.manifest.write_text(json.dumps({
            "schema_version": 1,
            "default_profile": "full",
            "profiles": {
                "core": {"skills": ["core-one"]},
                "extended": {"all_except": ["core", "heavy"]},
                "heavy": {"skills": ["heavy-one"]},
                "full": {"all": True},
                "custom": {"skills": []},
            },
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_full_profile_resolves_all_skill_directories(self):
        self.assertEqual(resolve_profile("full", manifest_path=self.manifest, skills_root=self.skills), ["core-one", "extended-one", "heavy-one"])

    def test_extended_profile_excludes_core_and_heavy(self):
        self.assertEqual(resolve_profile("extended", manifest_path=self.manifest, skills_root=self.skills), ["extended-one"])

    def test_custom_profile_rejects_missing_skills(self):
        with self.assertRaisesRegex(ValueError, "missing skills"):
            resolve_profile("custom", ["not-installed"], self.manifest, self.skills)

    def test_manifest_rejects_unknown_profile_skill(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["profiles"]["core"]["skills"].append("not-installed")
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing skill"):
            validate_manifest(self.manifest, self.skills)

    def test_manifest_validates_skill_metadata_and_requiredness(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["default_profile"] = "full"
        data["required_skills"] = ["core-one"]
        data["skills"] = [{
            "id": "core-one",
            "path": "core-one/SKILL.md",
            "category": "workflow",
            "profiles": ["core"],
            "dependencies": [],
            "provenance": "repository",
            "required": True,
        }]
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        result = validate_manifest(self.manifest, self.skills)
        self.assertEqual(result["manifest"]["default_profile"], "full")
        self.assertEqual(result["required_skills"], ["core-one"])
        self.assertEqual(result["optional_skills"], ["extended-one", "heavy-one"])

    def test_manifest_rejects_duplicate_skill_ids_and_profile_members(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["profiles"]["core"]["skills"] = ["core-one", "core-one"]
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_manifest(self.manifest, self.skills)
        data["profiles"]["core"]["skills"] = ["core-one"]
        data["skills"] = [{"id": "core-one"}, {"id": "core-one"}]
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_manifest(self.manifest, self.skills)

    def test_manifest_rejects_unsafe_or_mismatched_skill_paths(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["skills"] = [{"id": "core-one", "path": "../core-one/SKILL.md"}]
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "path"):
            validate_manifest(self.manifest, self.skills)
        data["skills"] = [{"id": "core-one", "path": "extended-one/SKILL.md"}]
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "path"):
            validate_manifest(self.manifest, self.skills)

    def test_manifest_rejects_unknown_or_empty_profiles_and_bad_default(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["default_profile"] = "missing"
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "default profile"):
            validate_manifest(self.manifest, self.skills)
        data["default_profile"] = "full"
        data["profiles"]["core"]["skills"] = []
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "empty"):
            validate_manifest(self.manifest, self.skills)
        data["profiles"]["core"]["skills"] = ["core-one"]
        data["profiles"]["extended"]["all_except"] = ["unknown"]
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unknown profile"):
            validate_manifest(self.manifest, self.skills)

    def test_manifest_rejects_skill_metadata_dependency_cycles(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["skills"] = [
            {"id": "core-one", "path": "core-one/SKILL.md", "dependencies": ["extended-one"]},
            {"id": "extended-one", "path": "extended-one/SKILL.md", "dependencies": ["core-one"]},
        ]
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "cycle"):
            validate_manifest(self.manifest, self.skills)

    def test_manifest_rejects_metadata_profiles_outside_membership(self):
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["skills"] = [{"id": "core-one", "path": "core-one/SKILL.md", "profiles": ["heavy"]}]
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "membership"):
            validate_manifest(self.manifest, self.skills)

    def test_dry_run_does_not_write_or_prune_unmanaged_skills(self):
        target = self.root / "target"
        unmanaged = target / "user-skill"
        unmanaged.mkdir(parents=True)
        (unmanaged / "SKILL.md").write_text("user owned", encoding="utf-8")
        plan = plan_install(self.skills, target, "core", manifest_path=self.manifest)
        self.assertEqual([item["skill"] for item in plan], ["core-one"])
        self.assertFalse((target / "core-one").exists())
        self.assertTrue((unmanaged / "SKILL.md").is_file())

    def test_install_copies_profile_but_preserves_unmanaged_directories(self):
        target = self.root / "target"
        unmanaged = target / "user-skill"
        unmanaged.mkdir(parents=True)
        (unmanaged / "SKILL.md").write_text("user owned", encoding="utf-8")
        plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        self.assertTrue((target / "core-one" / "SKILL.md").is_file())
        self.assertEqual((unmanaged / "SKILL.md").read_text(encoding="utf-8"), "user owned")
        self.assertFalse((target / "extended-one").exists())

    def test_install_skips_untracked_same_name_directory(self):
        target = self.root / "target"
        collision = target / "core-one"
        collision.mkdir(parents=True)
        original = collision / "SKILL.md"
        original.write_text("user owned", encoding="utf-8")
        actions = plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        self.assertEqual(actions, [{"action": "skip_unmanaged", "skill": "core-one", "managed": False}])
        self.assertEqual(original.read_text(encoding="utf-8"), "user owned")

    def test_install_updates_only_recorded_managed_skills(self):
        target = self.root / "target"
        managed = target / "core-one"
        managed.mkdir(parents=True)
        (managed / "SKILL.md").write_text("old", encoding="utf-8")
        (target / ".opencode-skill-profile.json").write_text(json.dumps({"schema_version": 1, "skills": ["core-one"]}), encoding="utf-8")
        actions = plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        self.assertEqual(actions, [{"action": "sync", "skill": "core-one", "managed": True}])
        self.assertIn("name: core-one", (managed / "SKILL.md").read_text(encoding="utf-8"))

    def test_marker_rejects_duplicate_and_invalid_skill_names(self):
        target = self.root / "target"
        target.mkdir()
        marker = target / ".opencode-skill-profile.json"
        for names in (["core-one", "core-one"], ["../outside"], [1]):
            marker.write_text(json.dumps({"schema_version": 1, "skills": names}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid managed-skill marker"):
                plan_install(self.skills, target, "core", manifest_path=self.manifest)

    def test_install_marker_remains_valid_for_subsequent_sync(self):
        target = self.root / "target"
        plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        marker = target / ".opencode-skill-profile.json"
        self.assertEqual(json.loads(marker.read_text(encoding="utf-8"))["skills"], ["core-one"])
        actions = plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        self.assertEqual(actions, [{"action": "sync", "skill": "core-one", "managed": True}])

    def test_profile_change_does_not_prune_previously_managed_skills(self):
        target = self.root / "target"
        plan_install(self.skills, target, "full", manifest_path=self.manifest, dry_run=False)
        plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        self.assertTrue((target / "extended-one" / "SKILL.md").is_file())
        self.assertEqual(json.loads((target / ".opencode-skill-profile.json").read_text(encoding="utf-8"))["skills"],
                         ["core-one", "extended-one", "heavy-one"])

    def test_install_excludes_generated_and_cache_artifacts(self):
        source = self.skills / "core-one"
        (source / "__pycache__").mkdir()
        (source / "__pycache__" / "generated.pyc").write_bytes(b"cache")
        (source / "node_modules").mkdir()
        (source / "node_modules" / "generated.js").write_text("cache", encoding="utf-8")
        (source / ".DS_Store").write_text("artifact", encoding="utf-8")
        target = self.root / "target"
        plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        self.assertFalse((target / "core-one" / "__pycache__").exists())
        self.assertFalse((target / "core-one" / "node_modules").exists())
        self.assertFalse((target / "core-one" / ".DS_Store").exists())

    def test_install_rejects_symlinked_skill_source(self):
        source = self.root / "linked-skills"
        source.mkdir()
        link = source / "core-one"
        link.mkdir()
        (link / "SKILL.md").write_text("---\\nname: core-one\\n---", encoding="utf-8")
        (source / "extended-one").mkdir()
        (source / "extended-one" / "SKILL.md").write_text("---\\nname: extended-one\\n---", encoding="utf-8")
        (source / "heavy-one").mkdir()
        (source / "heavy-one" / "SKILL.md").write_text("---\\nname: heavy-one\\n---", encoding="utf-8")
        manifest = source / "manifest.json"
        manifest.write_text(self.manifest.read_text(encoding="utf-8"), encoding="utf-8")
        with patch.object(Path, "is_symlink", autospec=True, side_effect=lambda path: path == link):
            with self.assertRaisesRegex(ValueError, "symlink"):
                plan_install(source, self.root / "target", "core", manifest_path=manifest)

    def test_install_rejects_symlinked_target_before_copy(self):
        target = self.root / "target"
        destination = target / "core-one"
        destination.mkdir(parents=True)
        (destination / "SKILL.md").write_text("user", encoding="utf-8")
        marker = target / ".opencode-skill-profile.json"
        marker.write_text(json.dumps({"schema_version": 1, "skills": ["core-one"]}), encoding="utf-8")
        with patch.object(Path, "is_symlink", autospec=True, side_effect=lambda path: path == destination):
            with self.assertRaisesRegex(ValueError, "symlink"):
                plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        self.assertEqual((destination / "SKILL.md").read_text(encoding="utf-8"), "user")

    def test_install_rejects_symlink_in_target_ancestor(self):
        parent = self.root / "parent"
        parent.mkdir()
        target = parent / "target"
        try:
            target.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("directory symlink creation unavailable")
        with self.assertRaisesRegex(ValueError, "symlink"):
            plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)

    def test_malformed_marker_aborts_without_overwriting_marker_or_skill(self):
        target = self.root / "target"
        target.mkdir()
        marker = target / ".opencode-skill-profile.json"
        marker.write_text("not valid JSON", encoding="utf-8")
        collision = target / "core-one"
        collision.mkdir()
        skill = collision / "SKILL.md"
        skill.write_text("user data", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "invalid managed-skill marker"):
            plan_install(self.skills, target, "core", manifest_path=self.manifest, dry_run=False)
        self.assertEqual(marker.read_text(encoding="utf-8"), "not valid JSON")
        self.assertEqual(skill.read_text(encoding="utf-8"), "user data")


if __name__ == "__main__":
    unittest.main()
