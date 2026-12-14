# Optivance — Phase 3 Test Report

**Date:** 2026-12-13  
**Platform:** Windows, Python 3.13.7  
**Optional Extra Present in Base Env:** `jsonschema` (Draft 2020-12 validator)

---

## 1. Executed Commands & Actual Results

### 1.1 Python Syntax Compilation
- **Command:** `python -m compileall -q scripts tests`
- **Exit Code:** `0` (PASS)

### 1.2 Full Test Suite (Mandatory Draft 2020-12 + Warnings as Errors)
- **Command:** `$env:OPTIVANCE_REQUIRE_JSONSCHEMA="1"; python -W error -m unittest discover -s tests -p "test_*.py"`
- **Result:** `Ran 86 tests in 4.840s — OK`
- **Failures / Errors / Skips / Warnings:** `0 / 0 / 0 / 0`
- **Exit Code:** `0` (PASS)

### 1.3 Dedicated Security Regression Suite (Warnings as Errors)
- **Command:** `python -W error -m unittest discover -s tests/security -p "test_*.py"`
- **Result:** `Ran 57 tests in 4.113s — OK`
- **Failures / Errors / Skips / Warnings:** `0 / 0 / 0 / 0`
- **Exit Code:** `0` (PASS)

### 1.4 Isolated Zero-Dependency Tier 1 Environment (`--without-pip`)
- **Environment:** Temporary `python -m venv --without-pip` with zero third-party packages installed.
- **Commands & Results:**
  - `python -W error -m unittest discover -s tests -p "test_*.py"` → `Ran 86 tests in 4.385s — OK (skipped=7)` (79/79 stdlib tests passed; 7 optional `jsonschema` Draft 2020-12 tests cleanly skipped) — Exit Code `0`
  - `python -W error -m unittest discover -s tests/security -p "test_*.py"` → `Ran 57 tests in 3.777s — OK` — Exit Code `0`
  - `python scripts/core/license_guard.py` → `status: "passed"` — Exit Code `0`
  - `python scripts/core/validate_skill.py` → `status: "passed"` — Exit Code `0`

### 1.5 License, Dependency Allowlist & Secret Guard
- **Command:** `python scripts/core/license_guard.py`
- **Result:** `status: "passed"` (0 license file issues, 0 dependency issues, 0 prohibited license scan issues, 0 secret scan issues)
- **Exit Code:** `0` (PASS)

### 1.6 Agent Skills Specification Validator
- **Command:** `python scripts/core/validate_skill.py`
- **Result:** `status: "passed"`, `name: "optivance"`, `description_length: 213`, `errors: []`, 1 expected local warning for workspace folder name `'SEO Skill'` vs `'optivance'` (strict directory-name validation passes in `test_bootstrap_skill_placeholder_passes_spec_in_canonical_optivance_dir`).
- **Exit Code:** `0` (PASS)

---

## 2. Test Breakdown by Directory

| Test Suite | Total Tests | Full Env Result | Zero-Dep Venv Result |
|---|---:|---|---|
| `tests/contracts/test_contracts.py` | 11 | 11 passed | 11 passed |
| `tests/schemas/test_schemas.py` | 8 | 8 passed | 1 passed, 7 skipped (`jsonschema` optional) |
| `tests/structure/test_license_and_structure.py` | 10 | 10 passed | 10 passed |
| `tests/security/` (6 modules) | 57 | 57 passed | 57 passed |
| **Total** | **86** | **86 passed (0 skipped)** | **79 passed, 7 skipped** |
