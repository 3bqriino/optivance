# Optivance — Phase 9 Full Test Execution Report (`v1.0.0-rc.1`)

**Local Execution Environment:** Windows, Python 3.13.7, OpenSSL 4.1.0  
**CI Configured Matrix (`.github/workflows/ci.yml`):** Python `3.11`, `3.12`, `3.13` on `ubuntu-latest` *(Python 3.11 and 3.12 are configured in CI and were not executed locally).*

## Exact Test Results

| Suite | Command | Run | Passed | Skipped | Failed | Exit Code |
|---|---|---:|---:|---:|---:|---:|
| Compilation | `python -m compileall -q optivance scripts integrations adapters evals tests` | All `.py` | Pass | 0 | 0 | `0` |
| Full Strict Suite | `OPTIVANCE_REQUIRE_JSONSCHEMA=1 OPTIVANCE_REQUIRE_TLS_E2E=1 python -W error -m unittest discover -s tests -p "test_*.py"` | **149** | **149** | **0** | **0** | `0` |
| Dedicated Security Suite | `OPTIVANCE_REQUIRE_TLS_E2E=1 python -W error -m unittest discover -s tests/security -p "test_*.py"` | **59** | **59** | **0** | **0** | `0` |
| Zero-Dep Venv (`--without-pip`) | `OPTIVANCE_REQUIRE_TLS_E2E=1 <venv>/python -W error -m unittest discover -s tests -p "test_*.py"` | **149** | **142** | **7** *(optional `jsonschema`)* | **0** | `0` |
| License & Secret Guard | `python scripts/core/license_guard.py` | Repo | Pass | 0 | 0 | `0` |
| Agent Skills Strict Validator | `python scripts/core/validate_skill.py --strict-dir-name .` *(in extracted `optivance/`)* | Spec | Pass | 0 | 0 | `0` |
| Held-Out Routing Eval | `python -m optivance eval routing` | 45 | 44 (`97.78%`) | 0 | 1 (`R12`, unfitted) | `0` |
| Cross-Agent Contract Check | `python -m optivance compat validate` | 4 | 4 | 0 | 0 | `0` |
| Local Benchmarks (`F01`–`F16`) | `python -m optivance benchmark run` | 16 | 16 | 0 | 0 | `0` |
