"""End-to-end TLS handshake verification tests using an ephemeral generated test CA.

Verifies real OpenSSL TLS handshakes over pinned TCP sockets:
1. Valid pinned HTTPS request with real wire SNI ('secure.example.com') and X.509
   certificate chain + hostname validation against an ephemeral test CA.
2. Real OpenSSL hostname mismatch rejection ('wrong.example.com' vs SAN 'secure.example.com')
   resulting in HttpClientError(reason='tls_verification_failed') and closed socket.
3. Real OpenSSL untrusted CA rejection (system default trust store vs ephemeral test CA)
   resulting in HttpClientError(reason='tls_verification_failed') and closed socket.
4. Rejection of insecure custom ssl.SSLContext (CERT_NONE or check_hostname=False)
   with HttpClientError(reason='insecure_ssl_context').
"""

from __future__ import annotations

import os
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from scripts.core.cache import SafeResponseCache
from scripts.core.errors import HttpClientError
from scripts.core.http_client import HTTPResponse, SafeHTTPClient


def _find_openssl() -> str | None:
    found = shutil.which("openssl")
    if found:
        return found
    if os.name == "nt":
        for candidate in (
            r"C:\Program Files\Git\usr\bin\openssl.exe",
            r"C:\Program Files (x86)\Git\usr\bin\openssl.exe",
        ):
            if Path(candidate).is_file():
                return candidate
    return None


def _generate_test_ca_and_leaf(
    openssl_bin: str,
    workdir: Path,
    dns_name: str = "secure.example.com",
) -> tuple[Path, Path, Path]:
    """Generate an ephemeral test Root CA and a CA-signed leaf cert for ``dns_name``."""
    ca_key = workdir / "ca.key"
    ca_crt = workdir / "ca.crt"
    leaf_key = workdir / "leaf.key"
    leaf_csr = workdir / "leaf.csr"
    leaf_crt = workdir / "leaf.crt"
    ca_ext = workdir / "ca_ext.cnf"
    ext_cfg = workdir / "leaf_ext.cnf"

    ca_ext.write_text(
        "[req]\n"
        "distinguished_name=dn\n"
        "x509_extensions=v3_ca\n"
        "prompt=no\n"
        "[dn]\n"
        "CN=Optivance Ephemeral Test CA\n"
        "[v3_ca]\n"
        "basicConstraints=critical,CA:TRUE\n"
        "keyUsage=critical,keyCertSign,cRLSign\n"
        "subjectKeyIdentifier=hash\n"
        "authorityKeyIdentifier=keyid:always,issuer\n",
        encoding="utf-8",
    )

    ext_cfg.write_text(
        "basicConstraints=CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n"
        "subjectKeyIdentifier=hash\n"
        "authorityKeyIdentifier=keyid,issuer\n"
        f"subjectAltName=DNS:{dns_name}\n",
        encoding="utf-8",
    )

    # 1. Generate ephemeral test CA key & self-signed CA cert (RFC 5280 strict extensions)
    subprocess.run(
        [
            openssl_bin,
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            str(ca_key),
            "-out",
            str(ca_crt),
            "-days",
            "1",
            "-config",
            str(ca_ext),
        ],
        check=True,
        capture_output=True,
    )

    # 2. Generate leaf key & CSR
    subprocess.run(
        [
            openssl_bin,
            "req",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            str(leaf_key),
            "-out",
            str(leaf_csr),
            "-subj",
            f"/CN={dns_name}",
        ],
        check=True,
        capture_output=True,
    )

    # 3. Sign leaf cert with test CA and explicit DNS SAN
    subprocess.run(
        [
            openssl_bin,
            "x509",
            "-req",
            "-in",
            str(leaf_csr),
            "-CA",
            str(ca_crt),
            "-CAkey",
            str(ca_key),
            "-CAcreateserial",
            "-out",
            str(leaf_crt),
            "-days",
            "1",
            "-extfile",
            str(ext_cfg),
        ],
        check=True,
        capture_output=True,
    )

    return ca_crt, leaf_crt, leaf_key


class _LocalTLSServer:
    """Minimal local TLS HTTP/1.1 server capturing wire SNI hostnames."""

    def __init__(self, cert_path: Path, key_path: Path) -> None:
        self.observed_sni: list[str | None] = []
        self._ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self._ctx.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))
        self._ctx.sni_callback = self._on_sni

        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self.port: int = self._sock.getsockname()[1]
        self._sock.listen(5)
        self._sock.settimeout(0.2)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _on_sni(self, ssl_sock: ssl.SSLSocket, server_name: str | None, ctx: ssl.SSLContext) -> None:
        self.observed_sni.append(server_name)

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                raw_conn, _ = self._sock.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            try:
                raw_conn.settimeout(2.0)
                with self._ctx.wrap_socket(raw_conn, server_side=True) as tls_conn:
                    tls_conn.recv(4096)
                    body = b"tls-verified-ok"
                    response = (
                        b"HTTP/1.1 200 OK\r\n"
                        b"Content-Type: text/plain\r\n"
                        + f"Content-Length: {len(body)}\r\n".encode("ascii")
                        + b"Connection: close\r\n\r\n"
                        + body
                    )
                    tls_conn.sendall(response)
            except (ssl.SSLError, OSError):
                # Expected when client rejects untrusted CA or hostname mismatch
                pass
            finally:
                try:
                    raw_conn.close()
                except OSError:
                    pass

    def close(self) -> None:
        self._stop.set()
        try:
            self._sock.close()
        except OSError:
            pass
        self._thread.join(timeout=2.0)


class TestEndToEndTLSAndAuditHardenings(unittest.TestCase):
    def test_insecure_custom_ssl_context_rejected_fail_closed(self) -> None:
        resolver = lambda h, p, f=0, s=0: [  # noqa: E731
            (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
        ]

        # check_hostname=False must be rejected
        no_host_ctx = ssl.create_default_context()
        no_host_ctx.check_hostname = False
        c1 = SafeHTTPClient(resolver=resolver, ssl_context=no_host_ctx)
        with self.assertRaises(HttpClientError) as ctx1:
            c1.get("https://secure.example.com/ok")
        self.assertEqual(ctx1.exception.reason, "insecure_ssl_context")

        # verify_mode=CERT_NONE must be rejected
        no_verify_ctx = ssl.create_default_context()
        no_verify_ctx.check_hostname = False
        no_verify_ctx.verify_mode = ssl.CERT_NONE
        c2 = SafeHTTPClient(resolver=resolver, ssl_context=no_verify_ctx)
        with self.assertRaises(HttpClientError) as ctx2:
            c2.get("https://secure.example.com/ok")
        self.assertEqual(ctx2.exception.reason, "insecure_ssl_context")

    def test_real_openssl_tls_handshake_sni_hostname_mismatch_and_untrusted_ca(self) -> None:
        openssl_bin = _find_openssl()
        if openssl_bin is None:
            if os.environ.get("OPTIVANCE_REQUIRE_TLS_E2E") == "1":
                self.fail("OPTIVANCE_REQUIRE_TLS_E2E=1 is set, but 'openssl' binary was not found.")
            self.skipTest("OpenSSL CLI binary not available in this environment.")

        with tempfile.TemporaryDirectory() as tmp:
            ca_crt, leaf_crt, leaf_key = _generate_test_ca_and_leaf(
                openssl_bin, Path(tmp), dns_name="secure.example.com"
            )
            server = _LocalTLSServer(leaf_crt, leaf_key)
            try:
                resolver = lambda h, p, f=0, s=0: [  # noqa: E731
                    (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("93.184.216.34", p))
                ]
                recorded_pins: list[tuple[str, int]] = []
                opened_sockets: list[socket.socket] = []

                def pinned_routed_factory(
                    pinned_ip: str, port: int, ip_family: int, timeout: float
                ) -> socket.socket:
                    recorded_pins.append((pinned_ip, port))
                    self.assertEqual(pinned_ip, "93.184.216.34")
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(timeout)
                    sock.connect(("127.0.0.1", server.port))
                    opened_sockets.append(sock)
                    return sock

                # 1. Valid CA + matching hostname -> real TLS 1.2/1.3 handshake succeeds
                trusted_ctx = ssl.create_default_context(cafile=str(ca_crt))
                trusted_ctx.check_hostname = True
                trusted_ctx.verify_mode = ssl.CERT_REQUIRED

                client_ok = SafeHTTPClient(
                    resolver=resolver,
                    ssl_context=trusted_ctx,
                    socket_factory=pinned_routed_factory,
                )
                resp = client_ok.get("https://secure.example.com/path?api_key=synth_tls_secret")
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.body, b"tls-verified-ok")
                self.assertEqual(recorded_pins[-1], ("93.184.216.34", 443))
                self.assertIn("secure.example.com", server.observed_sni)
                self.assertEqual(opened_sockets[-1].fileno(), -1)

                # Verify to_safe_metadata() redacts sensitive query param in URL
                safe_meta = resp.to_safe_metadata()
                self.assertNotIn("synth_tls_secret", safe_meta["requested_url"])
                self.assertNotIn("synth_tls_secret", safe_meta["final_url"])

                # Verify cache excludes URLs with sensitive query params
                cache = SafeResponseCache()
                self.assertFalse(cache.put("GET", "https://secure.example.com/path?api_key=synth_tls_secret", resp))

                # 2. Hostname mismatch -> real OpenSSL SSLCertVerificationError -> tls_verification_failed
                with self.assertRaises(HttpClientError) as ctx_mismatch:
                    client_ok.get("https://wrong.example.com/path")
                self.assertEqual(ctx_mismatch.exception.reason, "tls_verification_failed")
                self.assertIn("wrong.example.com", server.observed_sni)
                self.assertEqual(opened_sockets[-1].fileno(), -1)

                # 3. Untrusted CA (default system trust store) -> real OpenSSL rejection -> tls_verification_failed
                client_untrusted = SafeHTTPClient(
                    resolver=resolver,
                    ssl_context=None,  # uses default system trust store
                    socket_factory=pinned_routed_factory,
                )
                with self.assertRaises(HttpClientError) as ctx_untrusted:
                    client_untrusted.get("https://secure.example.com/path")
                self.assertEqual(ctx_untrusted.exception.reason, "tls_verification_failed")
                self.assertEqual(opened_sockets[-1].fileno(), -1)
            finally:
                server.close()


if __name__ == "__main__":
    unittest.main()
