"""Agent Skills Specification validator (https://agentskills.io/specification).

Zero-dependency Python 3.11+ validator checking:
- SKILL.md presence and YAML frontmatter syntax
- Allowed specification fields only (no undocumented metadata fields)
- `name` constraints (<=64 chars, lowercase a-z/0-9/hyphens, no leading/trailing/double hyphens)
- `description` constraints (non-empty, <=1024 chars; advisory warning if >500 chars)
- Optional `license`, `compatibility` (<=500 chars), `metadata` (string->string map), `allowed-tools`
- Parent directory name matching `name` (enforced in strict mode; warned on local checkout aliases)
- Relative Markdown reference integrity (no broken local file links)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]

ALLOWED_FRONTMATTER_KEYS: frozenset[str] = frozenset({
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
})

NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MD_LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _parse_simple_yaml_frontmatter(raw_yaml: str) -> dict[str, Any]:
    """Parse simple Agent Skills YAML frontmatter using PyYAML if available, else stdlib."""
    try:
        import yaml  # type: ignore[import-not-found]

        parsed = yaml.safe_load(raw_yaml)
        if not isinstance(parsed, dict):
            raise ValueError("Frontmatter must parse to a YAML mapping.")
        return parsed
    except ImportError:
        pass

    # Deterministic stdlib fallback for simple flat + single-level nested string maps
    result: dict[str, Any] = {}
    current_map_key: str | None = None
    for idx, line in enumerate(raw_yaml.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if line.startswith("  ") and current_map_key is not None:
            if ":" not in stripped:
                raise ValueError(f"Invalid nested YAML line {idx}: {line!r}")
            k, v = stripped.split(":", 1)
            result[current_map_key][k.strip()] = _unquote(v.strip())
            continue

        current_map_key = None
        if ":" not in line:
            raise ValueError(f"Invalid YAML frontmatter line {idx}: {line!r}")
        k, v = line.split(":", 1)
        key = k.strip()
        val = v.strip()
        if val == "":
            result[key] = {}
            current_map_key = key
        else:
            result[key] = _unquote(val)
    return result


def _unquote(val: str) -> str:
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val


def validate_skill_directory(
    skill_dir: Path,
    *,
    strict_dir_name: bool = False,
) -> dict[str, Any]:
    """Validate a skill directory against the Agent Skills Specification."""
    errors: list[str] = []
    warnings: list[str] = []

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return {
            "status": "failed",
            "skill_dir": str(skill_dir),
            "errors": ["Missing required SKILL.md file."],
            "warnings": [],
        }

    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return {
            "status": "failed",
            "skill_dir": str(skill_dir),
            "errors": ["SKILL.md must begin with YAML frontmatter delimited by '---'."],
            "warnings": [],
        }

    parts = re.split(r"^---\r?$", text, maxsplit=2, flags=re.MULTILINE)
    if len(parts) < 3:
        return {
            "status": "failed",
            "skill_dir": str(skill_dir),
            "errors": ["SKILL.md frontmatter is missing a closing '---' delimiter."],
            "warnings": [],
        }

    raw_yaml = parts[1].strip("\r\n")
    body = parts[2]

    try:
        fm = _parse_simple_yaml_frontmatter(raw_yaml)
    except ValueError as exc:
        return {
            "status": "failed",
            "skill_dir": str(skill_dir),
            "errors": [f"Failed to parse YAML frontmatter: {exc}"],
            "warnings": [],
        }

    # 1. Unknown / undocumented frontmatter keys
    unknown_keys = sorted(set(fm.keys()) - ALLOWED_FRONTMATTER_KEYS)
    if unknown_keys:
        errors.append(
            f"Undocumented frontmatter field(s) not in Agent Skills Specification: {unknown_keys}"
        )

    # 2. Required `name`
    name = fm.get("name")
    if not isinstance(name, str) or not name:
        errors.append("Required frontmatter field 'name' must be a non-empty string.")
    else:
        if len(name) > 64:
            errors.append(f"'name' exceeds maximum length of 64 characters ({len(name)}).")
        if not NAME_PATTERN.match(name):
            errors.append(
                f"'name' ({name!r}) must contain only lowercase a-z, 0-9, and single hyphens "
                "(no leading/trailing/consecutive hyphens)."
            )
        parent_name = skill_dir.resolve().name
        if parent_name != name:
            msg = (
                f"Parent directory name ({parent_name!r}) does not match frontmatter "
                f"'name' ({name!r})."
            )
            if strict_dir_name:
                errors.append(msg)
            else:
                warnings.append(
                    msg + " (Acceptable only for non-canonical local checkout folder names; "
                    "CI enforces --strict-dir-name.)"
                )

    # 3. Required `description`
    description = fm.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append("Required frontmatter field 'description' must be a non-empty string.")
    else:
        if len(description) > 1024:
            errors.append(
                f"'description' exceeds specification max of 1024 characters ({len(description)})."
            )
        elif len(description) > 500:
            warnings.append(
                f"'description' is {len(description)} chars (recommended <=500 chars for host listing)."
            )

    # 4. Optional `compatibility`
    if "compatibility" in fm:
        compat = fm["compatibility"]
        if not isinstance(compat, str) or len(compat) > 500:
            errors.append("'compatibility' must be a string of at most 500 characters.")

    # 5. Optional `license`
    if "license" in fm and (not isinstance(fm["license"], str) or not fm["license"].strip()):
        errors.append("'license' must be a non-empty string when provided.")

    # 6. Optional `metadata`
    if "metadata" in fm:
        meta = fm["metadata"]
        if not isinstance(meta, dict):
            errors.append("'metadata' must be a key-value mapping of strings.")
        else:
            for mk, mv in meta.items():
                if not isinstance(mk, str) or not isinstance(mv, str):
                    errors.append(
                        f"'metadata' entries must map string -> string; invalid entry {mk!r}: {mv!r}."
                    )

    # 7. Optional `allowed-tools`
    if "allowed-tools" in fm:
        at = fm["allowed-tools"]
        if not isinstance(at, (str, list)):
            errors.append("'allowed-tools' must be a string or list of strings.")

    # 8. Local reference links in body
    for target in MD_LINK_PATTERN.findall(body):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        clean_target = target.split("#", 1)[0]
        if clean_target and not (skill_dir / clean_target).exists():
            errors.append(f"Broken relative reference in SKILL.md: {clean_target!r}")

    return {
        "status": "passed" if not errors else "failed",
        "skill_dir": str(skill_dir),
        "name": name,
        "description_length": len(description) if isinstance(description, str) else 0,
        "strict_dir_name": strict_dir_name,
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Optivance Agent Skill structure.")
    parser.add_argument(
        "skill_dir",
        nargs="?",
        default=str(REPO_ROOT),
        help="Path to skill directory containing SKILL.md (default: repository root).",
    )
    parser.add_argument(
        "--strict-dir-name",
        action="store_true",
        help="Fail if parent directory name does not exactly match frontmatter 'name'.",
    )
    args = parser.parse_args(argv)
    report = validate_skill_directory(Path(args.skill_dir), strict_dir_name=args.strict_dir_name)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
