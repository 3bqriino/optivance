"""Automated license, dependency allowlist, and basic secret-scanning guard.

NOTE: Automated scanning is an enforcement and early-warning layer, NOT a
substitute for human legal review prior to public release.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]

# Explicit allowlist of approved optional third-party dependencies (name normalized lowercase).
ALLOWED_OPTIONAL_DEPENDENCIES: frozenset[str] = frozenset({
    "jsonschema",
    "pytest",
    "beautifulsoup4",
    "playwright",
    "google-auth",
    "google-api-python-client",
})

# Directories excluded from license-header keyword scanning:
# - research/ contains Phase 1/2 audit reports that explicitly discuss external licenses.
# - .git, __pycache__, .venv, etc. are VCS/build artifacts.
EXCLUDED_DIRS: frozenset[str] = frozenset({
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    "optivance-website",
    "research",
})

# Files excluded from prohibited-license text scan because they legitimately document
# the project's clean-room policy or test the license guard itself.
EXCLUDED_LICENSE_SCAN_FILES: frozenset[str] = frozenset({
    "CONTRIBUTING.md",
    "THIRD_PARTY_NOTICES",
    "scripts/core/license_guard.py",
    "tests/structure/test_license_and_structure.py",
})

PROHIBITED_LICENSE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("CC BY-SA copyleft reference", re.compile(r"\bCC\s*BY-SA\b", re.IGNORECASE)),
    ("GPL/AGPL/LGPL license header", re.compile(r"\b(?:A|L)?GPL(?:v[23]|-[23]\.0|\s+version\s+[23])\b", re.IGNORECASE)),
    ("Apache-2.0 license header", re.compile(r"Apache License,\s*Version\s*2\.0", re.IGNORECASE)),
    ("Proprietary Super Design License", re.compile(r"Super Design License", re.IGNORECASE)),
    ("Copied reference copyright (Semrush)", re.compile(r"Copyright\s+\d{4}\s+Semrush", re.IGNORECASE)),
    ("Copied reference copyright (Corey Haines)", re.compile(r"Copyright\s*\(c\)\s*\d{4}\s+Corey Haines", re.IGNORECASE)),
    ("Copied reference copyright (agricidaniel)", re.compile(r"Copyright\s*\(c\)\s*\d{4}\s+agricidaniel", re.IGNORECASE)),
    ("Copied reference copyright (Bhanu Namikaze)", re.compile(r"Copyright\s*\(c\)\s*\d{4}\s+Bhanu Namikaze", re.IGNORECASE)),
)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    ("GitHub Classic PAT", re.compile(r"\bghp_[A-Za-z0-9]{36}\b")),
    ("Google API Key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
)

TEXT_EXTENSIONS: frozenset[str] = frozenset({
    ".py", ".json", ".md", ".toml", ".yml", ".yaml", ".txt", ".cfg", ".ini", ".sh", "",
})


def _extract_package_name(spec: str) -> str:
    match = re.match(r"^\s*([A-Za-z0-9_.-]+)", spec)
    return match.group(1).lower().replace("_", "-") if match else spec.strip().lower()


def check_dependencies(repo_root: Path = REPO_ROOT) -> list[str]:
    """Verify zero mandatory runtime dependencies and allowlisted optional extras."""
    issues: list[str] = []
    pyproject_path = repo_root / "pyproject.toml"
    if not pyproject_path.is_file():
        return ["Missing pyproject.toml at repository root."]

    with pyproject_path.open("rb") as fh:
        data = tomllib.load(fh)

    project = data.get("project", {})
    mandatory = project.get("dependencies", [])
    if mandatory:
        issues.append(
            f"Mandatory runtime dependencies MUST be empty (Tier 1 stdlib-only); found: {mandatory}"
        )

    optional = project.get("optional-dependencies", {})
    for group, specs in optional.items():
        for spec in specs:
            pkg = _extract_package_name(spec)
            if pkg not in ALLOWED_OPTIONAL_DEPENDENCIES:
                issues.append(
                    f"Unapproved optional dependency '{pkg}' in group [{group}] "
                    f"(not in ALLOWED_OPTIONAL_DEPENDENCIES)."
                )
    return issues


def check_license_file(repo_root: Path = REPO_ROOT) -> list[str]:
    """Verify root LICENSE exists and is MIT."""
    license_path = repo_root / "LICENSE"
    if not license_path.is_file():
        return ["Missing root LICENSE file."]
    text = license_path.read_text(encoding="utf-8", errors="replace")
    if "MIT License" not in text or "Permission is hereby granted, free of charge" not in text:
        return ["Root LICENSE file does not contain standard MIT License text."]
    return []


def scan_repository_files(repo_root: Path = REPO_ROOT) -> dict[str, list[str]]:
    """Scan active repository files for prohibited licenses and accidental secrets."""
    license_issues: list[str] = []
    secret_issues: list[str] = []

    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_root)
        rel_posix = rel.as_posix()

        if any(part in EXCLUDED_DIRS for part in rel.parts):
            continue
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue

        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        # Prohibited license header / copied-source scan
        if rel_posix not in EXCLUDED_LICENSE_SCAN_FILES:
            for label, pattern in PROHIBITED_LICENSE_PATTERNS:
                if pattern.search(content):
                    license_issues.append(f"{rel_posix}: matched prohibited pattern '{label}'")

        # Basic secret scan (exclude test fixtures that deliberately contain fake tokens if marked)
        if not rel_posix.startswith("tests/security/"):
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(content):
                    secret_issues.append(f"{rel_posix}: matched potential secret '{label}'")

    return {
        "license_issues": license_issues,
        "secret_issues": secret_issues,
    }


def run_license_guard(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Execute all license, dependency, and secret checks and return structured report."""
    license_file_issues = check_license_file(repo_root)
    dep_issues = check_dependencies(repo_root)
    scan_results = scan_repository_files(repo_root)

    all_issues = (
        license_file_issues
        + dep_issues
        + scan_results["license_issues"]
        + scan_results["secret_issues"]
    )
    return {
        "status": "passed" if not all_issues else "failed",
        "license_file_issues": license_file_issues,
        "dependency_issues": dep_issues,
        "license_scan_issues": scan_results["license_issues"],
        "secret_scan_issues": scan_results["secret_issues"],
        "disclaimer": (
            "Automated scanning is an enforcement guardrail, not a substitute "
            "for human legal review."
        ),
    }


def main() -> int:
    import json

    report = run_license_guard(REPO_ROOT)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
