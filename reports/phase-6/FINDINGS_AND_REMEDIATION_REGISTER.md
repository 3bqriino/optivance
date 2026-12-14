# Optivance — Phase 6 Self-Audit Findings & Remediation Register

**Date:** 2026-12-13

| Finding ID | Severity | File / Module | Description | Evidence | Fix Applied | Retest Result |
|---|---|---|---|---|---|---|
| `F6-001` | **Medium** | `scripts/growth/link_pr.py` | `qualify_link_opportunity()` checked URL syntax only for a fixed tuple of schemes and did not classify IP literals (`169.254.169.254`, `127.0.0.1`) via `classify_ip_address()`. | Code review of `qualify_link_opportunity()` | Checked any `://` / `javascript:` / `data:` / `file:` URL via `validate_url_syntax()` AND classified IP literals via Phase 3 `classify_ip_address()`, rejecting non-public/metadata IPs. | **PASS** (regression test added for `http://169.254.169.254/latest/meta-data/`) |
| `F6-002` | **Medium** | `scripts/growth/distribution.py` | `repurpose_content()` wrapped input in `UntrustedContent` but did not surface detected `injection_signals` in `RepurposedAsset` output for human editors. | Code review of `RepurposedAsset` | Added `security_warnings` field to `RepurposedAsset` and populated it from `wrapped.injection_signals`. | **PASS** (121/121 green) |
| `F6-003` | **Low** | `scripts/growth/experiments.py` | `LearningRepository` used raw `json.loads`/`json.dumps` instead of Phase 3 strict `loads_strict`/`dumps_deterministic` (which reject `NaN`/`Infinity`). | Code review of `LearningRepository` | Switched `LearningRepository` to Phase 3 `loads_strict` and `dumps_deterministic`. | **PASS** (121/121 green) |

**Unresolved Critical / High / Medium Findings:** `0`.
