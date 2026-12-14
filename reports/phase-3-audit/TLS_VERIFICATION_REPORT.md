# Optivance — Phase 3 TLS Verification Audit Report

**Date:** 2026-12-13  
**Audited Code:** `scripts/core/http_client.py` (`_PinnedHTTPSConnection`, `_execute_single_hop`), `tests/security/test_tls_e2e.py`, `tests/security/test_http_client.py`, `.github/workflows/ci.yml`

---

## 1. Code Audit Findings

1. **Default TLS Configuration (`_PinnedHTTPSConnection`):**
   - Uses `ssl.create_default_context()` with `ctx.check_hostname = True` and `ctx.verify_mode = ssl.CERT_REQUIRED`.
   - Wraps the already-connected pinned raw socket via `self._ssl_ctx.wrap_socket(raw_sock, server_hostname=self._validated.hostname)` — preserving both **TLS SNI** and **X.509 hostname verification** against the original hostname while TCP connects strictly to `pinned_ip`.
2. **Audit Hardening Applied (`insecure_ssl_context`):**
   - During audit, we observed that a caller supplying a custom `ssl.SSLContext` could theoretically pass `verify_mode = ssl.CERT_NONE` or `check_hostname = False`.
   - Hardened `_PinnedHTTPSConnection.__init__()` to explicitly verify `ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname is True` for any `ssl.SSLContext` instance, failing closed with `HttpClientError(reason="insecure_ssl_context")`.
3. **Socket Cleanup & No Insecure Fallback:**
   - If `wrap_socket()` raises any exception, `raw_sock.close()` runs immediately in `except BaseException:` before re-raising.
   - `_execute_single_hop()` maps `ssl.SSLCertVerificationError` to `HttpClientError(reason="tls_verification_failed")` and other `ssl.SSLError` to `HttpClientError(reason="tls_error")`, closes `conn` in `finally:`, and never falls back to HTTP or unverified TLS.

## 2. Live End-to-End OpenSSL TLS Handshake Verification

During this audit, we discovered Git-bundled OpenSSL (`C:\Program Files\Git\usr\bin\openssl.exe`, OpenSSL 4.1.0) on the local Windows host and authored `tests/security/test_tls_e2e.py` (which uses `shutil.which("openssl")` on Linux/macOS/Windows and falls back to Git-for-Windows OpenSSL on Windows).

### Executed Scenarios (Real Local TLS Server + Ephemeral RFC 5280 Root CA + CA-Signed Leaf Cert)
1. **Valid Pinned HTTPS Handshake:**
   - Generated ephemeral Root CA (`basicConstraints=critical,CA:TRUE`, `keyUsage=critical,keyCertSign,cRLSign`, `subjectKeyIdentifier`, `authorityKeyIdentifier`) and CA-signed leaf cert with `subjectAltName=DNS:secure.example.com`.
   - Connected `SafeHTTPClient` to `https://secure.example.com/path` pinned to `93.184.216.34` (routed to local `ssl.PROTOCOL_TLS_SERVER` socket).
   - **Verified:** Real OpenSSL TLS handshake succeeded; server `sni_callback` observed wire SNI `"secure.example.com"`; HTTP `200 OK` (`b"tls-verified-ok"`) returned; socket closed (`fileno() == -1`).
2. **Hostname Mismatch Rejection:**
   - Requested `https://wrong.example.com/path` against the same server presenting cert for `secure.example.com`.
   - **Verified:** Real OpenSSL `SSLCertVerificationError` triggered `HttpClientError(reason="tls_verification_failed")`; wire SNI `"wrong.example.com"` observed; socket closed (`fileno() == -1`).
3. **Untrusted CA Rejection:**
   - Requested `https://secure.example.com/path` using default system trust store (`ssl_context=None`) against the ephemeral test CA.
   - **Verified:** Real OpenSSL `SSLCertVerificationError` triggered `HttpClientError(reason="tls_verification_failed")`; socket closed (`fileno() == -1`).
4. **Insecure Custom `ssl.SSLContext` Rejection:**
   - Verified both `check_hostname=False` and `verify_mode=ssl.CERT_NONE` raise `HttpClientError(reason="insecure_ssl_context")`.

## 3. CI Configuration

`.github/workflows/ci.yml` now sets `OPTIVANCE_REQUIRE_TLS_E2E: "1"` in the `foundation-stdlib` Linux matrix job (`ubuntu-latest`, Python 3.11/3.12/3.13) so OpenSSL E2E TLS verification is mandatory in CI and cannot silently skip.
