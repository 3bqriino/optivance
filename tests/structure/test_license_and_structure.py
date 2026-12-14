"""Repository structure, license guard, dependency policy, and Agent Skills validation tests."""

from __future__ import annotations

import shutil
import tempfile
import tomllib
import unittest
from pathlib import Path

from scripts.core.license_guard import REPO_ROOT, check_dependencies, run_license_guard
from scripts.core.validate_skill import validate_skill_directory


class TestRepositoryStructure(unittest.TestCase):
    def test_required_root_files_exist(self) -> None:
        required_files = [
            "README.md",
            "LICENSE",
            "CONTRIBUTING.md",
            "CODE_OF_CONDUCT.md",
            "SECURITY.md",
            "CHANGELOG.md",
            "SOURCES.md",
            "THIRD_PARTY_NOTICES",
            "pyproject.toml",
            "SKILL.md",
        ]
        for rel in required_files:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing required root file: {rel}")

    def test_required_directories_exist(self) -> None:
        required_dirs = [
            "schemas",
            "scripts/core",
            "tests/schemas",
            "tests/contracts",
            "tests/security",
            "tests/structure",
            ".github/workflows",
            "research/phase-1",
            "research/phase-2",
            "docs",
        ]
        for rel in required_dirs:
            self.assertTrue((REPO_ROOT / rel).is_dir(), f"Missing required directory: {rel}")

    def test_required_docs_exist(self) -> None:
        for rel in (
            "docs/architecture.md",
            "docs/security.md",
            "docs/installation.md",
            "docs/development.md",
        ):
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing required doc: {rel}")

    def test_phase_7_8_structure_and_no_unscoped_directories(self) -> None:
        required_phase_7_8_dirs = [
            "integrations",
            "scripts/monitoring",
            "adapters",
            "evals",
        ]
        for rel in required_phase_7_8_dirs:
            self.assertTrue(
                (REPO_ROOT / rel).is_dir(),
                f"Phase 7+8 directory '{rel}' must exist",
            )
        prohibited_dirs = [
            "scripts/keyword",
            "scripts/serp",
            "scripts/geo",
            "scripts/pr",
            "agents",
        ]
        for rel in prohibited_dirs:
            self.assertFalse(
                (REPO_ROOT / rel).exists(),
                f"Legacy/unscoped directory '{rel}' must not be populated",
            )

    def test_pyproject_requires_python_311_and_zero_mandatory_deps(self) -> None:
        with (REPO_ROOT / "pyproject.toml").open("rb") as fh:
            data = tomllib.load(fh)
        project = data["project"]
        self.assertEqual(project["name"], "optivance")
        self.assertEqual(project["requires-python"], ">=3.11")
        self.assertEqual(project["dependencies"], [])


class TestLicenseGuard(unittest.TestCase):
    def test_license_guard_passes_on_repository(self) -> None:
        report = run_license_guard(REPO_ROOT)
        self.assertEqual(report["status"], "passed", f"License guard failed: {report}")

    def test_license_guard_detects_copyleft_and_unapproved_dependency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "LICENSE").write_text(
                "MIT License\nPermission is hereby granted, free of charge\n",
                encoding="utf-8",
            )
            (root / "pyproject.toml").write_text(
                '[project]\nname = "optivance"\ndependencies = []\n'
                '[project.optional-dependencies]\nextra = ["unapproved-pkg>=1.0"]\n',
                encoding="utf-8",
            )
            (root / "bad_module.py").write_text(
                "# Adapted from external source under CC BY-SA 4.0\n",
                encoding="utf-8",
            )
            report = run_license_guard(root)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(report["dependency_issues"])
            self.assertTrue(report["license_scan_issues"])

    def test_dependency_check_rejects_mandatory_dependencies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text(
                '[project]\nname = "optivance"\ndependencies = ["requests>=2.0"]\n',
                encoding="utf-8",
            )
            issues = check_dependencies(root)
            self.assertTrue(any("MUST be empty" in i for i in issues))


class TestAgentSkillsValidation(unittest.TestCase):
    def test_bootstrap_skill_placeholder_passes_spec_in_canonical_optivance_dir(self) -> None:
        # Stage SKILL.md into a directory named exactly 'optivance' to verify
        # strict parent-directory matching per https://agentskills.io/specification.
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = Path(tmp) / "optivance"
            skill_dir.mkdir()
            shutil.copy2(REPO_ROOT / "SKILL.md", skill_dir / "SKILL.md")
            if (REPO_ROOT / "references").is_dir():
                shutil.copytree(REPO_ROOT / "references", skill_dir / "references")
            report = validate_skill_directory(skill_dir, strict_dir_name=True)
            self.assertEqual(report["status"], "passed", f"Skill validation failed: {report}")
            self.assertEqual(report["name"], "optivance")
            self.assertLessEqual(report["description_length"], 500)

    def test_skill_validator_rejects_undocumented_fields_and_invalid_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = Path(tmp) / "Bad_Name"
            skill_dir.mkdir()
            (skill_dir / "SKILL.md").write_text(
                "---\n"
                "name: Bad_Name\n"
                "description: Test\n"
                "undocumented_field: oops\n"
                "---\n# Test\n",
                encoding="utf-8",
            )
            report = validate_skill_directory(skill_dir, strict_dir_name=True)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(any("Undocumented frontmatter" in e for e in report["errors"]))
            self.assertTrue(any("lowercase" in e for e in report["errors"]))


if __name__ == "__main__":
    unittest.main()
