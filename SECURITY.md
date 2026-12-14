# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in Optivance (for example, an SSRF bypass, credential leak, prompt-injection escape, or unsafe execution-mode transition):

1. **Do NOT open a public GitHub issue** with exploit details.
2. Report the issue privately to the repository maintainers via GitHub Security Advisories (once hosted) or the designated security contact listed in project metadata.
3. Include a clear description, reproduction steps, affected files/versions, and potential impact.

We aim to acknowledge security reports promptly and provide a remediation plan before public disclosure.

## Security Architecture Summary

Optivance enforces a **Security-First, Read-Only-By-Default** design:

1. **Four-Mode Execution State Machine:** Defaults to `Discovery` (read-only) and `Strategy` (analysis/planning). `Controlled Execution` is strictly opt-in and requires explicit itemized human approval, pre-change backups, audit logs, and rollback manifests.
2. **Network & SSRF Hardening (Planned Phase 3):** HTTP/HTTPS-only, credential-in-URL rejection, full `A`/`AAAA` resolution, public-IP verification, cloud metadata hard-blocking, socket-level DNS pinning with TLS SNI & hostname verification, redirect-hop revalidation, proxy env isolation, and strict timeouts/size caps.
3. **Prompt-Injection Isolation:** All crawled HTML, headers, `robots.txt`, sitemaps, and API payloads are treated strictly as untrusted data, never executable instructions.
4. **Credential Isolation:** Secrets are never stored inside the repository and must be redacted from stdout, stderr, logs, and reports.

See [docs/security.md](docs/security.md) and `research/phase-2/ARCHITECTURE_SPECIFICATION_V1.2.md` for full details.
