"""A site that cannot be read must never get a score, a clean report or an empty baseline."""

from __future__ import annotations

import http.server
import io
import json
import socket
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from optivance.__main__ import main as cli_main
from scripts.gui import server as gui
from scripts.monitoring.site_watch import run_watch
from scripts.reporting.client_report import build_report_model, render_client_report_html
from scripts.reporting.technical_audit import run_technical_audit


class _Site:
    """Tiny local site whose status, robots.txt and title can change between requests."""

    def __init__(self) -> None:
        site = self
        self.status, self.robots, self.title = 200, "User-agent: *\nAllow: /\n", "First title"

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/robots.txt":
                    code, ctype, body = 200, "text/plain", site.robots
                elif self.path == "/":
                    code, ctype = site.status, "text/html"
                    body = f"<html><head><title>{site.title}</title></head><body><h1>Hi</h1><p>Text</p></body></html>"
                else:
                    code, ctype, body = 404, "text/html", "no"
                raw = body.encode()
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()


def _closed_port_url() -> str:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{s.getsockname()[1]}/"


class TestUnreadableSite(unittest.TestCase):
    def setUp(self) -> None:
        self.site = _Site()
        self.addCleanup(self.site.close)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def _audit(self, url: str):
        return run_technical_audit(url, allow_local_targets=True, image_size_checks=0)

    def test_no_score_when_offline_erroring_or_blocked(self) -> None:
        offline = self._audit(_closed_port_url())
        self.assertTrue(offline.crawl_metadata["unread_reason"])
        self.assertNotIn("No XML sitemap", json.dumps(offline.findings))
        self.site.status = 503
        erroring = self._audit(self.site.url)
        self.assertEqual(erroring.crawl_metadata["unread_reason"], "http_503")
        self.site.status, self.site.robots = 200, "User-agent: *\nDisallow: /\n"
        blocked = self._audit(self.site.url)
        self.assertEqual(blocked.crawl_metadata["unread_reason"], "blocked_by_robots")
        for audit in (offline, erroring, blocked):
            model = build_report_model(audit.to_dict())
            self.assertIsNone(model["summary"]["health_index"])
            self.assertIn("—", render_client_report_html(model, client_name="C", language="en"))

    def test_readable_site_still_gets_a_score(self) -> None:
        audit = self._audit(self.site.url)
        self.assertIsNone(audit.crawl_metadata["unread_reason"])
        self.assertIsInstance(build_report_model(audit.to_dict())["summary"]["health_index"], float)

    def test_commands_fail_clearly(self) -> None:
        self.site.status = 503
        url = self.site.url
        for cmd in (["audit", url], ["store", "audit", url], ["structure", "audit", url], ["fixes", "suggest", url],
                    ["geo", "discoverability", url]):
            with self.subTest(cmd=cmd[:2]), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()), \
                    mock.patch("optivance.__main__.emit_error") as emit:
                self.assertEqual(cli_main([*cmd, "--allow-local-targets"]), 1)
                self.assertEqual(emit.call_args.args[0].error_code, "SITE_NOT_READ")

    def test_gui_reports_failure_and_creates_no_tasks(self) -> None:
        job: dict = {"id": "x", "status": "running"}
        self.site.status = 503
        gui._run_job(job, self.site.url, 5, True, True)
        self.assertEqual((job["status"], job["error_code"]), ("failed", "site_not_read"))
        self.assertNotIn("model", job)
        self.assertEqual(gui._job_view(job)["error_code"], "site_not_read")

    def test_watch_keeps_last_good_snapshot_through_an_outage(self) -> None:
        self.assertEqual(run_watch(self._audit(self.site.url), self.tmp)["status"], "baseline_created")
        self.site.status = 503
        down = run_watch(self._audit(self.site.url), self.tmp)
        self.assertEqual((down["status"], down["summary"]["CRITICAL"]), ("site_not_read", 1))
        self.assertEqual(len(list(self.tmp.glob("*/snapshots/*.json"))), 1)
        self.site.status, self.site.title = 200, "Changed title"
        back = run_watch(self._audit(self.site.url), self.tmp)
        self.assertIn("title_changed", [a["category"] for a in back["alerts"]])


if __name__ == "__main__":
    unittest.main()
