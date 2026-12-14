# Optivance — Release Candidate Report (`v1.0.0-rc.1`)

- **Release Candidate Version:** `v1.0.0-rc.1` (PEP 440: `1.0.0rc1`)
- **Version Alignment:**
  - `pyproject.toml`: `version = "1.0.0rc1"`, `Development Status :: 4 - Beta`
  - `SKILL.md`: `metadata.version: "1.0.0-rc.1"`, `metadata.status: release-candidate`
  - `CHANGELOG.md`: `## [1.0.0-rc.1]`
  - `docs/release/RELEASE_NOTES_v1.0.0-rc.1.md`: `v1.0.0-rc.1`
  - `docs/release/release_checklist.json`: `"release_candidate": "v1.0.0-rc.1"`
- **Deliverable Archive:** `optivance-v1.0-release-candidate.zip`
- **Publication Status:** **NOT PUBLISHED** (local release candidate only; no public tag or GitHub Release created).
- **Readiness Gate Summary:**
  - Strict Test Suite: `149/149` passed (`-W error`)
  - Zero-Dep Venv Suite: `142` passed, `7` optional skipped, `0` failed
  - Benchmarks (`F01`–`F16`): `16/16` passed, `9/9` targets met
  - License, Secret & Strict Skill Validators: `passed`
