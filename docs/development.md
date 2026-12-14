# Development & Testing Guide

## Repository Verification Commands

Run all foundation quality gates locally:

```bash
# 1. Python syntax compilation
python -m compileall -q scripts tests

# 2. Full foundation test suite (works with zero external dependencies;
#    automatically runs full Draft 2020-12 schema tests when jsonschema is installed)
python -m unittest discover -s tests -p "test_*.py" -v

# 3. License & provenance compliance guard
python scripts/core/license_guard.py

# 4. Agent Skills Specification validation (bootstrap placeholder)
python scripts/core/validate_skill.py
```

## Working With JSON Schemas

All five contracts live in `schemas/` and follow **JSON Schema Draft 2020-12**:
1. `schemas/website-profile.schema.json`
2. `schemas/url-inventory.schema.json`
3. `schemas/finding.schema.json`
4. `schemas/action-plan.schema.json`
5. `schemas/performance-snapshot.schema.json`

### Contract Change Procedure

Never silently modify field names or enum values. Any contract modification MUST:
1. Document the technical reason and compatibility impact in `research/phase-2/ARCHITECTURE_DECISIONS.md` (or a new ADR).
2. Update the JSON Schema file in `schemas/`.
3. Update `scripts/core/contracts.py` if runtime invariants are affected.
4. Update Architecture Specification and `CHANGELOG.md`.
5. Add positive and negative unit tests in `tests/schemas/` and `tests/contracts/`.

## Clean-Environment Verification

To verify zero-dependency Tier 1 operation in an isolated Python environment:

```bash
python -m venv .venv-clean
# Windows PowerShell:
.\.venv-clean\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```
