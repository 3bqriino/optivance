# Optivance — Phase 4 Test Report

**Date:** 2026-12-13  
**Platform:** Windows, Python 3.13.7  

## Executed Commands & Actual Results

| Verification Command | Tests | Result | Warnings | Exit Code |
|---|---:|---|---:|---:|
| `python -m compileall -q optivance scripts tests` | — | PASS | 0 | `0` |
| `$env:OPTIVANCE_REQUIRE_JSONSCHEMA="1"; $env:OPTIVANCE_REQUIRE_TLS_E2E="1"; python -W error -m unittest discover -s tests -p "test_*.py"` | 104 | **104 passed, 0 skipped** (6.948s) | 0 | `0` |
| `python -W error -m unittest discover -s tests/phase4 -p "test_*.py"` | 16 | **16 passed, 0 skipped** (2.161s) | 0 | `0` |
| Isolated `--without-pip` venv full suite (`OPTIVANCE_REQUIRE_TLS_E2E=1`, `-W error`) | 104 | **97 stdlib passed, 7 skipped** (`jsonschema` optional) (6.413s) | 0 | `0` |
| Isolated `--without-pip` venv Phase 4 suite (`-W error`) | 16 | **16 passed, 0 skipped** (1.166s) | 0 | `0` |
| Isolated `--without-pip` venv CLI: `python -m optivance audit https://example.com --dry-run` | — | PASS (valid JSON stdout) | 0 | `0` |
| `python scripts/core/license_guard.py` | — | `status: "passed"` | 0 | `0` |
| `python scripts/core/validate_skill.py` | — | `status: "passed"` (1 expected local dir-name warning) | 0 | `0` |
