# Optivance Security Model (Phase 3)

**Status:** Implemented & Tested (Tier 1 Stdlib Core)  
**Architecture Reference:** `research/phase-2/ARCHITECTURE_SPECIFICATION_V1.2.md`, ADR-002, ADR-005

---

## 1. Security Architecture Summary

Optivance enforces security deterministically in code (`scripts/core/`) rather than relying on prose instructions alone. Every control fails closed when inputs, network destinations, credentials, or approvals are invalid or missing.

| Control Domain | Implementation Module | Status |
|---|---|---|
| URL validation, IP classification & SSRF defense | `scripts/core/url_safety.py` | Implemented & tested |
| DNS-pinned, proxy-isolated bounded HTTP/1.1 client | `scripts/core/http_client.py` | Implemented & tested |
| Request, host, byte, redirect & time budgets | `scripts/core/budgets.py` | Implemented & tested |
| Origin-isolated, credential-safe response cache | `scripts/core/cache.py` | Implemented & tested |
| Credential & secret redaction | `scripts/core/redaction.py` | Implemented & tested |
| Prompt-injection isolation & trust boundaries | `scripts/core/trust_boundaries.py` | Implemented & tested |
| Epistemic finding verification | `scripts/core/verify_findings.py` | Implemented & tested |
| Independent audit gate & 4-mode safety state machine | `scripts/core/audit_gate.py` | Implemented & tested |
| Clean-room RFC 9309 `robots.txt` parser | Planned Phase 4 | Deferred (ADR-003) |
| Production SEO crawlers & integrations | Planned Phases 4–8 | Deferred |

---

## 2. SSRF & Network Defense Model

1. **Strict URL Parsing (`validate_url_syntax`):**
   - Permits only `http` and `https`.
   - Rejects embedded credentials (`user:pass@host`), control characters, whitespace, backslashes in authority, percent-encoding in hostnames, IPv6 zone IDs, malformed ports, and ambiguous numeric IPv4 representations (single integer, octal, hexadecimal, shorthand dotted).
   - Normalizes IDNA domains to ASCII lowercase and strips URL fragments before transmission.
2. **Explicit IP Classification (`classify_ip_address`):**
   - Unwraps IPv4-mapped IPv6 addresses (`::ffff:a.b.c.d`) before classification.
   - Explicitly blocks loopback, RFC 1918 private, ULA (`fc00::/7`), link-local (`169.254.0.0/16`, `fe80::/10`), CGNAT (`100.64.0.0/10`), unspecified (`0.0.0.0/8`, `::`), multicast, reserved/broadcast, documentation, benchmarking, IETF protocol, NAT64, 6to4, Teredo, ORCHID, discard, deprecated IPv4-compatible/site-local ranges, and cloud metadata IPs (`169.254.169.254`, `169.254.170.2`, `100.100.100.200`, `fd00:ec2::254`).
   - Applies Python `ipaddress.is_global` and special-purpose flags as defense-in-depth.
3. **All-Records DNS Check (`resolve_public_addresses`):**
   - Resolves `A` and `AAAA` records and rejects the destination if **any** returned IP is non-public.
4. **Socket-Level DNS Pinning (`_PinnedHTTPConnection`, `_PinnedHTTPSConnection`):**
   - Opens raw TCP sockets directly to `(pinned_ip, port)` without a second DNS lookup, defeating DNS rebinding (TOCTOU).
   - Preserves original hostname in HTTP `Host`, TLS SNI (`server_hostname`), and X.509 certificate hostname verification (`check_hostname=True`, `verify_mode=ssl.CERT_REQUIRED`).
5. **Proxy Isolation & Manual Redirects:**
   - Ignores ambient `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, and lowercase variants.
   - Re-validates every redirect hop independently, detects redirect loops, blocks HTTPS-to-HTTP downgrades by default, strips sensitive headers (`Authorization`, `Cookie`, `X-Api-Key`, `X-Auth-Token`, `Proxy-Authorization`) across origins, and never applies `OPTIVANCE_LOCAL_TARGETS` to redirect hops.

---

## 3. Known Limitations

- Tier 1 HTTP transport is synchronous HTTP/1.1-only (ADR-002).
- Python's standard library cannot enforce a native socket-level timeout on `socket.getaddrinfo()` on all platforms without spawning threads; total request deadlines bound overall elapsed time between operations.
- Regex-based secret redaction (`scripts/core/redaction.py`) is defense-in-depth and cannot guarantee detection of arbitrary unlabeled secrets.
- Prompt-injection isolation (`scripts/core/trust_boundaries.py`) provides structured trust boundaries and nonce delimiters, but LLM-level adherence to trust boundaries also depends on the host model and prompt architecture.
- Live end-to-end TLS handshake verification against a dynamically minted X.509 CA certificate requires external certificate tooling (`openssl` or a crypto package) and is not executed in the zero-dependency stdlib test suite; `_PinnedHTTPSConnection` SNI, `CERT_REQUIRED`, `check_hostname`, and fail-closed socket cleanup are verified deterministically.
