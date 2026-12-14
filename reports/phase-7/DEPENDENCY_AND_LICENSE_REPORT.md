# Optivance — Phase 7 + Phase 8 Dependency & License Compliance Report

## 1. Dependency Audit (`pyproject.toml`)

- **Mandatory Runtime Dependencies (`[project].dependencies`):** `[]` (**ZERO** mandatory third-party packages).
- **Python Version Requirement:** `>=3.11`.
- **Optional Extras (unchanged allowlisted set):**
  - `validation`: `jsonschema>=4.23,<5`
  - `dev`: `jsonschema>=4.23,<5`, `pytest>=8.0,<9`
  - `html`: `beautifulsoup4>=4.12,<5`
  - `browser`: `playwright>=1.45,<2`
  - `google`: `google-auth>=2.30,<3`, `google-api-python-client>=2.140,<3`
- **No `pandas`, `requests`, `urllib3`, or template-engine dependencies** were introduced for CSV import, provider adapters, monitoring, reporting, or benchmarking.

## 2. Zero-Dependency Isolation Proof

Verified via an isolated standard-library-only virtual environment (`python -m venv --without-pip`):

- Command: `OPTIVANCE_REQUIRE_TLS_E2E=1 <venv>\Scripts\python.exe -W error -m unittest discover -s tests -p "test_*.py"`
- Result: **139 tests discovered; 132 passed; 7 optional `jsonschema` tests skipped cleanly; 0 failures; 0 errors; exit code `0`.**

## 3. License & Clean-Room Compliance

- **Project License:** MIT (`LICENSE`).
- **Automated Guard (`python scripts/core/license_guard.py`):** Passed with `0` license issues, `0` unapproved dependencies, and `0` detected secrets across `optivance/`, `scripts/`, `integrations/`, `adapters/`, `evals/`, `tests/`, `docs/`, and `reports/`.
- **Clean-Room Verification:** All Phase 7 + Phase 8 modules, fixtures, held-out routing cases, adapters, and reports are 100% original implementations.
