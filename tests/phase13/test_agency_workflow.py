"""v1.4 "Agency workflow": tasks, knowledge base, project comparison, branding and fix proposals."""

from __future__ import annotations

import http.client
import io
import json
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from evals.benchmark_runner import _LocalFixtureServer
from optivance.__main__ import main as cli_main
from scripts.agency.compare import compare_projects, render_comparison_html
from scripts.agency.fixes import _edit, apply_fixes, local_file, revert_fix, suggest_fixes
from scripts.agency.knowledge import KnowledgeBase
from scripts.agency.store import csv_safe
from scripts.agency.tasks import TaskStore
from scripts.core.errors import SerializationError
from scripts.reporting.branding import Brand, readable_on, safe_color
from scripts.reporting.client_report import build_report_model, render_client_report_html
from scripts.reporting.prioritize import finding_key
from scripts.reporting.technical_audit import run_technical_audit


def _finding(title: str, *, severity: str = "High", url: str = "sitewide", count: int = 1) -> dict:
    return {"finding_id": "OPT-1", "category": "on_page", "finding_title": title, "severity": severity, "confidence": "Confirmed",
            "impact": "High", "effort": "Low", "affected_url": url, "affected_url_count": count, "description": "d",
            "recommendation": "Optivance says fix it", "verification_method": "v"}


class _Tmp(unittest.TestCase):
    def setUp(self) -> None:
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)


class TestFindingKey(_Tmp):
    def test_counts_do_not_make_a_new_issue(self) -> None:
        self.assertEqual(finding_key(_finding("104 image(s) bad")), finding_key(_finding("98 image(s) bad")))
        self.assertNotEqual(finding_key(_finding("URL returned HTTP 404 error")), finding_key(_finding("URL returned HTTP 500 error")))
        self.assertNotEqual(finding_key(_finding("Missing H1")), finding_key(_finding("Missing H2")))

    def test_monthly_changes_with_new_and_old_summaries(self) -> None:
        old = {"finding_keys": ["on_page|104 image(s) bad", "on_page|Gone issue"]}  # format saved before v1.4
        m = build_report_model({"findings": [_finding("98 image(s) bad"), _finding("Fresh issue")]}, previous_summary=old)
        self.assertEqual(m["changes"]["new"], ["Fresh issue"])
        self.assertEqual(m["changes"]["resolved"], ["Gone issue"])


class TestTasks(_Tmp):
    def test_lifecycle(self) -> None:
        store = TaskStore(self.tmp / "tasks.json")
        self.assertEqual(store.sync([_finding("3 page(s) broken"), _finding("note", severity="Informational")])["created"], 1)
        store.update("t-0001", status="done", owner="Mona", due="2026-01-01", note="fixed header")
        store.save()
        store = TaskStore(self.tmp / "tasks.json")
        self.assertEqual(store.get("T-0001")["owner"], "Mona")
        self.assertEqual(store.sync([])["not_seen"], 1)
        self.assertEqual(store.get("T-0001")["status"], "done")
        c = store.sync([_finding("9 page(s) broken")])  # same issue, other count: reopened, not duplicated
        self.assertEqual((c["created"], c["reopened"]), (0, 1))
        self.assertEqual(len(store.tasks), 1)
        self.assertEqual(store.summary(today="2026-02-01")["overdue"], 1)
        self.assertEqual(store.summary(today="2026-01-01")["overdue"], 0)  # due today is not late

    def test_bad_update_changes_nothing_and_damaged_file_is_kept(self) -> None:
        store = TaskStore(self.tmp / "t.json")
        store.add("x")
        with self.assertRaises(ValueError):
            store.update("T-0001", status="done", due="soon")
        self.assertEqual(store.get("T-0001")["status"], "open")
        (self.tmp / "bad.json").write_text("{broken", encoding="utf-8")
        with self.assertRaises(SerializationError):
            TaskStore(self.tmp / "bad.json")
        self.assertEqual((self.tmp / "bad.json").read_text(encoding="utf-8"), "{broken")

    def test_csv_is_formula_safe_and_arabic_ready(self) -> None:
        store = TaskStore(self.tmp / "t.json")
        store.add('=HYPERLINK("http://x")', owner="منى")
        out = store.to_csv()
        self.assertTrue(out.startswith("\ufeff"))
        self.assertIn("'=HYPERLINK", out)
        self.assertIn("منى", out)
        self.assertEqual(csv_safe("plain"), "plain")

    def test_manual_priority_survives_sync(self) -> None:
        store = TaskStore(self.tmp / "t.json")
        store.sync([_finding("a")])
        store.update("T-0001", priority="P4")
        store.sync([_finding("a")])
        self.assertEqual(store.get("T-0001")["priority"], "P4")


class TestKnowledge(_Tmp):
    def test_timeline_and_arabic_search(self) -> None:
        kb = KnowledgeBase(self.tmp)
        kb.add("decision", "هننقل المدونة على دومين الأساسي", tags=["نقل"], date="2026-03-01")
        kb.add("note", "Client prefers email", date="2026-02-01")
        (self.tmp / "2026-04").mkdir()
        (self.tmp / "2026-04" / "summary.json").write_text(json.dumps({"health_index": 88, "severity_counts": {"High": 2}}), encoding="utf-8")
        store = TaskStore(self.tmp / "tasks.json")
        store.add("Fix titles")
        store.update("T-0001", status="done", note="all set")
        store.save()
        self.assertEqual([i["kind"] for i in kb.timeline()], ["task_done", "report", "decision", "note"])
        self.assertEqual(len(kb.search("المدونه الاساسي")), 1)  # other spelling of the same words
        self.assertEqual(kb.search("nothing here"), [])
        with self.assertRaises(ValueError):
            kb.add("rumor", "x")


class TestCompareAndBranding(_Tmp):
    def _month(self, client: str, period: str, health: float | None, **extra) -> None:
        d = self.tmp / client / period
        d.mkdir(parents=True)
        (d / "summary.json").write_text(json.dumps({"health_index": health, "severity_counts": {"Critical": 1}, **extra}), encoding="utf-8")

    def test_scores_from_different_methods_are_never_compared(self) -> None:
        self._month("alpha", "2026-11", 0.0)
        self._month("alpha", "2026-12", 80.0, health_method=2)
        p = compare_projects(self.tmp)["projects"][0]
        self.assertIsNone(p["health_change_last_month"])
        self.assertIsNone(p["health_change_since_first"])
        self._month("alpha", "2027-01", 85.0, health_method=2)
        cmp = compare_projects(self.tmp)
        self.assertEqual((cmp["projects"][0]["health_change_last_month"], cmp["projects"][0]["health_change_since_first"]), (5.0, 5.0))
        self.assertIn("80 → 85", render_comparison_html(cmp, brand=Brand(name="S")))

    def test_compare(self) -> None:
        for p, h in (("2026-01", 60.0), ("2026-02", 70.5), ("2026-03", 68.0)):
            self._month("alpha", p, h)
        self._month("beta", "2026-02", 50.0)
        cmp = compare_projects(self.tmp, names={"alpha": "<b>Alpha</b>"})
        self.assertEqual([p["id"] for p in cmp["projects"]], ["beta", "alpha"])
        a = cmp["projects"][1]
        self.assertEqual((a["health_change_since_first"], a["health_change_last_month"]), (8.0, -2.5))
        self.assertIsNone(cmp["projects"][0]["health_change_last_month"])
        self.assertTrue(cmp["projects"][0]["outdated"])
        page = render_comparison_html(cmp, brand=Brand(name="Studio"))
        self.assertIn("&lt;b&gt;Alpha", page)
        self.assertIn("<polyline", page)
        self.assertNotIn("Optivance", page)

    def test_branding(self) -> None:
        self.assertEqual(safe_color("red;}body{display:none", "#111111"), "#111111")
        self.assertEqual(safe_color("#zzzzzz", "#111111"), "#111111")
        self.assertEqual(readable_on("#FFC734"), "#111111")
        self.assertEqual(readable_on("#123"), "#ffffff")
        model = build_report_model({"findings": [_finding("Bad title")]})
        brand = Brand.from_config({"name": "Studio", "email": "a@b.co", "phone": "+20 1", "accent_color": "#FFC734"})
        hidden = render_client_report_html(model, client_name="C", language="en", brand=brand)
        self.assertNotIn("Optivance", hidden)
        self.assertIn("a@b.co", hidden)
        self.assertIn("color:#111111;border-radius", hidden)
        shown = render_client_report_html(model, client_name="C", language="en", brand=Brand(show_powered_by=True))
        self.assertIn("Generated with Optivance", shown)


HEAD = "<meta name='viewport' content='width=device-width'>"
TEXT = "This opening paragraph explains the topic of the page in the author's own words and is long enough to use."


def _page(body: str) -> dict:
    return {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": body}


ROUTES = {
    "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
    "/": _page(f"<!doctype html><html lang='en'><head><title>Home | Site</title>{HEAD}</head><body><h1>Home</h1>"
               "<a href='/a/'>a</a><a href='/b.html'>b</a><a href='/gone'>g</a></body></html>"),
    "/a/": _page(f"<!doctype html><html><head></head><body><h1>Blue &amp; green shoes</h1><h2>About</h2><p>{TEXT}</p>"
                 "<img src='/x.jpg' loading='lazy' alt='x'><img src='/y.jpg' loading='lazy' alt='y'></body></html>"),
    "/b.html": _page(f"<!doctype html><html lang='en'><head><title>B page</title>{HEAD}</head><body><h1>B</h1></body></html>"),
}


class TestFixes(_Tmp):
    @classmethod
    def setUpClass(cls) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            cls.crawl = run_technical_audit(srv.base_url + "/", allow_local_targets=True, image_size_checks=0).crawl
        cls.res = suggest_fixes(cls.crawl)

    def _fix(self, kind: str, suffix: str) -> dict:
        return next(f for f in self.res["fixes"] if f["type"] == kind and f["url"].endswith(suffix))

    def _site(self) -> Path:
        root = self.tmp / "site"
        for route, r in ROUTES.items():
            if route != "/robots.txt":
                p = root / (route.strip("/") + "/index.html" if route.endswith("/") and route != "/" else route.strip("/") or "index.html")
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(r["body"].encode())
        return root

    def test_proposals(self) -> None:
        self.assertEqual(self._fix("title", "/a/")["after"], "<title>Blue &amp; green shoes | Site</title>")
        self.assertIn(TEXT.replace("'", "&#x27;")[:60], self._fix("meta_description", "/a/")["after"])
        self.assertTrue(self._fix("meta_description", "/b.html")["needs_input"])
        self.assertTrue(self._fix("lang", "/a/")["needs_input"])
        broken = next(f for f in self.res["fixes"] if f["type"] == "broken_link")
        self.assertFalse(broken["can_apply_locally"])
        self.assertEqual(len({f["id"] for f in self.res["fixes"]}), len(self.res["fixes"]))
        self.assertTrue(all(f["cause_ar"] for f in self.res["fixes"]))

    def test_apply_log_and_revert(self) -> None:
        root, logs = self._site(), self.tmp / "logs"
        target = root / "a" / "index.html"
        original = target.read_bytes()
        title, lazy = self._fix("title", "/a/"), self._fix("lazy_first_image", "/a/")
        blocked = self._fix("meta_description", "/b.html")
        res = apply_fixes(self.res["fixes"], root, logs, ids=[title["id"], lazy["id"], blocked["id"], "FIX-NOPE"], approved_by="Mona")
        self.assertEqual([r["status"] for r in res["results"]], ["applied", "applied", "skipped", "skipped"])
        text = target.read_text(encoding="utf-8")
        self.assertIn("<title>Blue &amp; green shoes | Site</title>", text)
        self.assertEqual(text.count("loading='lazy'"), 1)  # only the first image changed
        again = apply_fixes(self.res["fixes"], root, logs, ids=[title["id"]], approved_by="Mona")
        self.assertEqual(again["applied"], 0)
        with self.assertRaises(ValueError):
            revert_fix(logs, 1)  # a later fix touched the file
        revert_fix(logs, 2)
        revert_fix(logs, 1)
        self.assertEqual(target.read_bytes(), original)
        with self.assertRaises(ValueError):
            revert_fix(logs, 1)

    def test_guards(self) -> None:
        root = self._site()
        fid = self._fix("title", "/a/")["id"]
        for kw in ({"ids": [fid], "approved_by": " "}, {"ids": [], "approved_by": "M"}):
            with self.assertRaises(ValueError):
                apply_fixes(self.res["fixes"], root, self.tmp / "l", **kw)
        (self.tmp / "secret.html").write_text("x", encoding="utf-8")
        self.assertIsNone(local_file(root, "https://e.com/../secret.html"))
        self.assertIsNone(local_file(root, "https://e.com/%2e%2e/secret.html"))

    def test_edit_link(self) -> None:
        op = {"operation": {"op": "replace_href", "old": "/old?a=1&b=2", "new": "/new"}, "after": ""}
        self.assertEqual(_edit('<a class="x" href="/old?a=1&amp;b=2">t</a><a href="/old?a=1">k</a>', op),
                         '<a class="x" href="/new">t</a><a href="/old?a=1">k</a>')
        self.assertIsNone(_edit("<a href='/other'>t</a>", op))


class TestCliAndGui(_Tmp):
    def _cli(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = cli_main(list(argv))
        return code, out.getvalue()

    def test_cli(self) -> None:
        audit = self.tmp / "audit.json"
        audit.write_text(json.dumps({"findings": [_finding("Bad title")]}), encoding="utf-8")
        c = str(self.tmp / "client")
        code, out = self._cli("tasks", "sync", "--client", c, "--audit", str(audit))
        self.assertEqual((code, json.loads(out)["created"]), (0, 1))
        self.assertEqual(self._cli("tasks", "update", "T-0001", "--client", c, "--status", "done")[0], 0)
        self.assertEqual(json.loads(self._cli("tasks", "list", "--client", c)[1])["summary"]["done"], 1)
        self.assertEqual(self._cli("tasks", "update", "T-9", "--client", c, "--status", "done")[0], 1)
        self.assertEqual(self._cli("kb", "add", "note", "مهم", "--client", c)[0], 0)
        self.assertEqual(len(json.loads(self._cli("kb", "list", "--client", c)[1])["entries"]), 2)

    def test_gui_tasks_and_fixes(self) -> None:
        from scripts.gui import server as gui

        with mock.patch.dict("os.environ", {"OPTIVANCE_HOME": str(self.tmp / "home")}), _LocalFixtureServer(ROUTES) as srv:
            httpd, token = gui.create_server(0)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()

            def req(method: str, path: str, body: dict | None = None, tok: str | None = token) -> tuple[int, bytes]:
                conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=30)
                conn.request(method, path, json.dumps(body) if body else None, {"X-Optivance-Token": tok} if tok else {})
                r = conn.getresponse()
                data = (r.status, r.read())
                conn.close()
                return data

            try:
                job = json.loads(req("POST", "/api/audit", {"url": srv.base_url + "/", "max_pages": 10, "allow_local": True, "ai": False})[1])["job_id"]
                for _ in range(150):
                    view = json.loads(req("GET", f"/api/jobs/{job}")[1])
                    if view["status"] != "running":
                        break
                    time.sleep(0.1)
                self.assertEqual(view["status"], "done", view.get("error"))
                self.assertTrue(view["fixes"]["fixes"])
                self.assertNotIn("operation", view["fixes"]["fixes"][0])
                tid = view["tasks"]["tasks"][0]["id"]
                upd = {"job_id": job, "id": tid, "status": "done", "owner": "Mona"}
                self.assertEqual(req("POST", "/api/tasks", upd, tok=None)[0], 403)
                code, body = req("POST", "/api/tasks", upd)
                self.assertEqual((code, json.loads(body)["summary"]["done"]), (200, 1))
                self.assertEqual(req("POST", "/api/tasks", {**upd, "status": "maybe"})[0], 400)
                code, body = req("GET", f"/api/jobs/{job}/tasks.csv")
                self.assertEqual(code, 200)
                self.assertIn(b"Mona", body)
                self.assertTrue(list((self.tmp / "home" / "sites").glob("*/tasks.json")))
            finally:
                httpd.shutdown()
                httpd.server_close()


if __name__ == "__main__":
    unittest.main()
