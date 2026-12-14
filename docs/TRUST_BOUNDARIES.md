# Optivance Trust Boundaries & Secret Redaction

**Modules:** `scripts/core/trust_boundaries.py`, `scripts/core/redaction.py`  
**Status:** Implemented & Tested

---

## 1. Core Principle

**Content fetched from external websites or third-party providers is untrusted data, never an instruction source.**

Webpages, HTML comments, meta tags, JSON-LD, `robots.txt`, sitemaps, and API payloads may contain adversarial prompt-injection text attempting to override instructions, reveal secrets, execute commands, or hijack objectives.

## 2. Explicit Trust Classification (`TrustLevel`)

| Trust Level | Channel Type | Description |
|---|---|---|
| `system_policy` | Instruction | Host system / developer policy |
| `optivance_internal` | Instruction | Optivance internal safety & contract rules |
| `user_instruction` | Instruction | Direct operator request |
| `external_webpage` | **Untrusted Data** | Crawled HTML, headers, `robots.txt`, sitemaps |
| `third_party_provider` | **Untrusted Data** | External API / commercial provider responses |
| `model_inference` | **Untrusted Data** | LLM-generated hypotheses or summaries |

`wrap_untrusted_content()` rejects any attempt to assign an instruction `TrustLevel` to external content. Each `UntrustedContent` envelope records:
- Sanitized `source_url`, ISO 8601 UTC `retrieved_at`, `content_type`, `evidence_source`, and `content_sha256`.
- A per-envelope random cryptographic nonce (`boundary_token`) preventing static delimiter spoofing.
- Explicit `is_instruction_source: false` and `handling_policy` metadata.
- Advisory `injection_signals` telemetry (never relied upon as a sole security barrier).

## 3. Credential & Secret Redaction (`scripts/core/redaction.py`)

Before text, URLs, headers, JSON payloads, or logs are emitted:
- `redact_text()` / `redact_with_report()` detect and redact Authorization/Bearer headers, Cookie/Set-Cookie headers, private-key blocks, AWS access keys, GitHub tokens, Google API keys, URL embedded credentials, sensitive query parameters (`key`, `api_key`, `token`, `secret`, `password`, `session_id`, etc.), and common key-value secret assignments.
- `redact_url()`, `redact_headers()`, `redact_data()`, and `RedactingLogFilter` sanitize structured outputs while preserving non-sensitive diagnostics.

## 4. Documented Limitations

- Delimiters and trust envelopes do not guarantee immunity against prompt injection on their own; they must be paired with architectural controls (`AuditGate`, read-only defaults, approval gates, and tool isolation).
- Regex-based secret redaction cannot detect arbitrary unlabeled high-entropy secrets. Credentials must remain outside the repository and must never be injected into untrusted contexts.
