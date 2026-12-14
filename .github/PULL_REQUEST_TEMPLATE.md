## Summary

<!-- Describe what this pull request changes and why. -->

## Related Issue

<!-- Link any related issue, e.g., Closes #123 -->

## Architecture & Safety Checklist

- [ ] Preserves Python 3.11+ compatibility and **zero mandatory runtime dependencies** (`pyproject.toml` `dependencies = []`).
- [ ] Preserves the MIT clean-room license model (no copied third-party code or prohibited licenses).
- [ ] Does not bypass Phase 3 security controls (`url_safety.py`, `http_client.py`, `AuditGate`, `ExecutionMode`, `redaction.py`, `trust_boundaries.py`).
- [ ] Does not fabricate metrics, rankings, traffic, or provider responses.
- [ ] Does not introduce hardcoded credentials, tokens, or personal local paths.

## Verification

- [ ] `python -W error -m unittest discover -s tests -p "test_*.py"` passes.
- [ ] `python scripts/core/license_guard.py` passes.
- [ ] `python scripts/core/validate_skill.py --strict-dir-name .` passes (inside `optivance/`).
- [ ] Updated relevant documentation and tests.
