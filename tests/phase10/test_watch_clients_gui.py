"""v1.1 beta: change monitoring, multi-site client reports, prioritization, and the local GUI."""

from __future__ import annotations

import http.client
import io
import json
import tempfile
import threading
import time
import unittest
from unittest import mock
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evals.benchmark_runner import _LocalFixtureServer
from optivance.__main__ import main as cli_main
from scripts.reporting.prioritize import health_index, prioritize_findings


def _page(title: str, links: str = "", words: int = 40) -> dict:
    return {
        "status": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": (f"<!doctype html><html lang='en'><head><title>{title}</title>"
                 f"<link rel='canonical' href='{{base_url}}/'></head>"
                 f"<body><h1>{title}</h1><p>{'word ' * words}</p>{links}</body></html>"),
    }


def _routes() -> dict:
    return {
        "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
        "/": _page("Home", "<a href='/services/'>s</a><a href='/blog/'>b</a>"),
        "/services/": _page("Web design services", "<a href='/'>h</a>"),
        "/blog/": _page("Blog", "<a href='/'>h</a>"),
    }


def _watch(srv, store: Path) -> tuple[int, dict]:
    out = store / "res.json"
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        code = cli_main(["monitor", "watch", srv.base_url + "/", "--store", str(store), "--allow-local-targets",
                         "--important", srv.base_url + "/services/", "--format", "json", "--fail-on", "critical",
                         "--output", str(out)])
    return code, json.loads(out.read_text(encoding="utf-8"))


class TestWatch(unittest.TestCase):
    def test_baseline_then_regressions(self) -> None:
        routes = _routes()
        with _LocalFixtureServer(routes) as srv, tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp)
            code, first = _watch(srv, store)
            self.assertEqual(code, 0)
            self.assertEqual(first["status"], "baseline_created")
            time.sleep(1.1)  # snapshot names are second-resolution
            routes["/blog/"] = _page("Blog — new title", "<a href='/'>h</a><a href='/gone/'>x</a>")
            routes["/services/"] = {"status": 404, "headers": {"Content-Type": "text/plain"}, "body": "nf"}
            code, second = _watch(srv, store)
        self.assertEqual(second["status"], "compared")
        cats = {a["category"] for a in second["alerts"]}
        self.assertIn("title_changed", cats)
        self.assertIn("page_status_changed", cats)
        self.assertIn("new_broken_links", cats)
        crit = [a for a in second["alerts"] if a["level"] == "CRITICAL"]
        self.assertTrue(any(a["category"] == "page_status_changed" for a in crit))
        self.assertEqual(code, 3)  # --fail-on critical


class TestPrioritize(unittest.TestCase):
    def test_order_and_health(self) -> None:
        fs = [
            {"finding_id": "a", "severity": "Low", "confidence": "Confirmed", "impact": "Low", "effort": "Low"},
            {"finding_id": "b", "severity": "Critical", "confidence": "Confirmed", "impact": "High", "effort": "Low",
             "affected_url_count": 30},
            {"finding_id": "c", "severity": "Informational", "confidence": "Confirmed", "impact": "High", "effort": "Low",
             "affected_url_count": 500},
        ]
        out = prioritize_findings(fs)
        self.assertEqual([f["finding_id"] for f in out][0], "b")
        self.assertEqual(out[0]["priority"], "P1")
        self.assertNotIn(next(f for f in out if f["finding_id"] == "c")["priority"], {"P1", "P2"})
        self.assertLess(health_index(fs)["health_index"], 100)
        self.assertEqual(health_index([])["health_index"], 100)

    def test_one_repeated_issue_does_not_sink_a_large_site(self) -> None:
        def f(title: str, sev: str, n: int = 1, url: str = "/") -> dict:
            return {"category": "on_page", "finding_title": title, "severity": sev, "affected_url_count": n, "affected_url": url}

        repeated = [f("Images missing sizes", "Low", url=f"/p{i}") for i in range(300)]
        score = health_index(repeated)["health_index"]
        self.assertGreater(score, 95)
        # Split per page or aggregated, the same problem gives the same score.
        self.assertEqual(score, health_index([f("Images missing sizes", "Low", 300)])["health_index"])
        topics = [f(f'Topic "t{i}": {i + 3} pages are not tied together', "Low") for i in range(40)]
        self.assertGreater(health_index(topics)["health_index"], 95)
        # Spread and severity still matter, and different issues still add up.
        self.assertLess(score, health_index(repeated[:1])["health_index"])
        self.assertLess(health_index([f("Site is noindex", "Critical", 300)])["health_index"], 70)
        many = [f(f"Issue {c}", "High", 50) for c in "abcdefgh"]
        self.assertLess(health_index(many)["health_index"], 10)


class TestClientsPortfolio(unittest.TestCase):
    def test_two_clients_one_failing_and_month_over_month(self) -> None:
        with _LocalFixtureServer(_routes()) as srv, tempfile.TemporaryDirectory() as tmp:
            logo = Path(tmp) / "logo.png"
            logo.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 40)
            cfg = {
                "agency": {"name": "Nile Agency", "logo": "logo.png", "accent_color": "#123456"},
                "report": {"language": "ar", "formats": ["html"]},
                "defaults": {"max_pages": 10, "max_seconds": 60},
                "clients": [
                    {"id": "good", "name": "عميل تجريبي", "url": srv.base_url + "/"},
                    {"id": "down", "name": "Down", "url": "http://127.0.0.1:9/"},
                ],
            }
            cfg_path = Path(tmp) / "clients.json"
            cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
            out = Path(tmp) / "out"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                cli_main(["clients", "run", "--config", str(cfg_path), "--out", str(out), "--period", "2026-11",
                          "--allow-local-targets"])
                code = cli_main(["clients", "run", "--config", str(cfg_path), "--out", str(out), "--period", "2026-12",
                                 "--allow-local-targets", "--only", "good"])
            self.assertEqual(code, 0)
            nov = json.loads((out / "portfolio-2026-11.json").read_text(encoding="utf-8"))
            dec = json.loads((out / "portfolio-2026-12.json").read_text(encoding="utf-8"))
            report = (out / "good" / "2026-12" / "report.html").read_text(encoding="utf-8")
            overview = (out / "portfolio-2026-11.html").read_text(encoding="utf-8")
        statuses = {c["id"]: c["status"] for c in nov["clients"]}
        self.assertEqual(statuses["good"], "ok")
        self.assertEqual(statuses["down"], "failed")
        self.assertTrue(dec["clients"][0]["has_previous"])
        self.assertIn('dir="rtl"', report)
        self.assertIn("عميل تجريبي", report)
        self.assertIn("data:image/png;base64,", report)
        self.assertIn("Nile Agency", report)
        self.assertNotIn("Optivance", report.split("<title>")[1].split("</title>")[0])
        self.assertIn("فشل الفحص", overview)


class TestGUI(unittest.TestCase):
    def test_token_host_and_full_audit_flow(self) -> None:
        from scripts.gui import server as gui

        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = mock.patch.dict("os.environ", {"OPTIVANCE_HOME": home.name})  # keep the user's real task store untouched
        env.start()
        self.addCleanup(env.stop)
        httpd, token = gui.create_server(0)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()

        def req(method: str, path: str, body: dict | None = None, *, tok: str | None = token,
                host: str | None = None) -> tuple[int, bytes]:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            headers = {"Host": host or f"127.0.0.1:{port}", "Content-Type": "application/json"}
            if tok:
                headers["X-Optivance-Token"] = tok
            conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
            r = conn.getresponse()
            data = r.read()
            conn.close()
            return r.status, data

        try:
            status, page = req("GET", "/")
            self.assertEqual(status, 200)
            self.assertIn(b"BETA", page)
            self.assertEqual(req("GET", "/api/version", tok=None)[0], 403)
            self.assertEqual(req("GET", "/", host="evil.example")[0], 421)
            with _LocalFixtureServer(_routes()) as srv:
                status, data = req("POST", "/api/audit", {"url": srv.base_url + "/", "max_pages": 10, "allow_local": True})
                self.assertEqual(status, 202)
                job = json.loads(data)["job_id"]
                for _ in range(100):
                    view = json.loads(req("GET", f"/api/jobs/{job}")[1])
                    if view["status"] != "running":
                        break
                    time.sleep(0.2)
            self.assertEqual(view["status"], "done", view.get("error"))
            self.assertIn("health_index", view["summary"])
            self.assertIn("ai", view)
            status, html_bytes = req("GET", f"/api/jobs/{job}/report.html?lang=en", tok=None)
            self.assertEqual(status, 403)
            status, html_bytes = req("GET", f"/api/jobs/{job}/report.html?lang=en&t={token}", tok=None)
            self.assertEqual(status, 200)
            self.assertIn(b"SEO Report", html_bytes)
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
