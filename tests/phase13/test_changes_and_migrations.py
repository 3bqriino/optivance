"""v1.5 "Changes & migrations": site moves, competitor changes, change impact, experiments, JavaScript pages."""

from __future__ import annotations

import datetime as _dt
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from evals.benchmark_runner import _LocalFixtureServer
from optivance.__main__ import main as cli_main
from scripts.changes import migration as mig
from scripts.changes.competitor_watch import compare_competitor, watch_competitors
from scripts.changes.experiments import ExperimentTracker
from scripts.changes.impact import build_timeline, log_change, window_change
from scripts.changes.js_pages import compare_rendered, find_js_dependent_pages
from scripts.crawler.redirect_trace import RedirectTrace
from scripts.reporting.technical_audit import run_technical_audit


def _p(title: str = "T", **kw) -> dict:
    return {"status": 200, "final_url": "", "redirected": False, "indexability": "indexable", "title": title, "h1": title, "h2": [],
            "meta_description": "d", "canonical": None, "word_count": 300, "inbound_internal_links": 1, **kw}


def _snap(pages: dict, *, at: str = "2026-03-01T00:00:00Z", stopped: str = "queue_exhausted", important: list | None = None) -> dict:
    return {"site": "s.com", "taken_at": at, "pages": pages, "important_urls": important or [], "crawl_stopped_reason": stopped,
            "pages_crawled": len(pages), "indexable_pages": len(pages), "findings": [], "broken_internal_links": []}


class TestMigration(unittest.TestCase):
    OLD = _snap({
        "https://old.com/": _p("Home"), "https://old.com/about.html": _p("About our studio"),
        "https://old.com/p?id=7": _p("تصميم مواقع احترافي"), "https://old.com/x/red-shoes": _p("Red shoes sale"),
        "https://old.com/coffee": _p("Coffee brewing guide basics"), "https://old.com/lost": _p("Quarterly tax memo"),
        "https://old.com/dead": _p(status=404),
    }, important=["https://old.com/lost"])
    NEW = _snap({
        "https://new.com/": _p("Home new"), "https://new.com/about/": _p("About our studio", h1="Us"),
        "https://new.com/web-design/": _p("تصميم مواقع إحترافي"), "https://new.com/shop/red-shoes/": _p("Scarlet sneakers"),
        "https://new.com/brew/": _p("Coffee brewing guide"),
    })

    def test_suggested_map(self) -> None:
        rows = {r["old_url"].removeprefix("https://old.com"): r for r in mig.suggest_redirect_map(self.OLD, self.NEW)}
        self.assertNotIn("/dead", rows)
        got = {k: (r["new_url"].removeprefix("https://new.com"), r["confidence"]) for k, r in rows.items()}
        self.assertEqual(got["/"], ("/", "high"))
        self.assertEqual(got["/about.html"], ("/about/", "high"))
        self.assertEqual(got["/p?id=7"], ("/web-design/", "high"))  # hamza spelling differs
        self.assertEqual(got["/x/red-shoes"], ("/shop/red-shoes/", "medium"))
        self.assertEqual(got["/coffee"], ("/brew/", "low"))
        self.assertEqual(got["/lost"], ("", "none"))  # never dumped on the home page

    def test_map_roundtrip_and_offline_check(self) -> None:
        rows = mig.read_map(mig.map_to_csv(mig.suggest_redirect_map(self.OLD, self.NEW)))
        self.assertEqual(len(rows), 6)
        self.assertEqual([p["kind"] for p in mig.check_map(rows, old=self.OLD)["problems"]], ["no_target"])
        res = mig.check_map(rows[:-2], old=self.OLD)
        self.assertEqual({p["kind"] for p in res["problems"]} & {"missing_from_map"}, {"missing_from_map"})
        with self.assertRaises(ValueError):
            mig.read_map("a,b\n1,2\n")
        with self.assertRaises(ValueError):
            mig.read_map("old_url,new_url\nhttps://a.com/,/relative\n")

    def _kinds(self, *pairs: tuple[str, str]) -> set[str]:
        return {p["kind"] for p in mig.check_map([{"old_url": a, "new_url": b} for a, b in pairs])["problems"]}

    def test_loops_chains_and_home(self) -> None:
        a = "https://a.com"
        self.assertEqual(self._kinds((a + "/1", a + "/2"), (a + "/2", a + "/1")), {"loop"})
        self.assertEqual(self._kinds((a + "/1", a + "/2"), (a + "/2", a + "/3")), {"chain"})
        self.assertEqual(self._kinds(("http://www.a.com/1", a + "/1")), set())  # plain host move
        self.assertEqual(self._kinds((a + "/1", a + "/2"), (a + "/1", a + "/3")), {"duplicate"})
        self.assertEqual(self._kinds(*[(f"{a}/{i}", "https://b.com/") for i in range(4)]), {"mass_home"})

    def test_live_check(self) -> None:
        def trace(url: str, **_: object) -> RedirectTrace:
            hop = lambda c: SimpleNamespace(status_code=c)  # noqa: E731
            return {
                "https://a.com/ok": RedirectTrace(url, (hop(301),), "https://b.com/ok/", 200),
                "https://a.com/temp": RedirectTrace(url, (hop(302),), "https://b.com/temp", 200),
                "https://a.com/wrong": RedirectTrace(url, (hop(301),), "https://b.com/", 200),
                "https://a.com/two": RedirectTrace(url, (hop(301), hop(301)), "https://b.com/two", 200),
                "https://a.com/none": RedirectTrace(url, (), "https://a.com/none", 200),
                "https://a.com/404": RedirectTrace(url, (hop(301),), "https://b.com/404", 404),
            }[url]
        rows = [{"old_url": f"https://a.com/{k}", "new_url": f"https://b.com/{k}"} for k in ("ok", "temp", "wrong", "two", "none", "404")]
        with mock.patch.object(mig, "trace_redirects", trace):
            res = mig.check_live(rows, None)
        self.assertEqual((res["ok"], res["checked"], res["complete"]), (1, 6, True))
        issues = {f["old_url"].rsplit("/", 1)[-1]: f["issue"] for f in res["failures"]}
        for key, word in (("temp", "temporary"), ("wrong", "lands on"), ("two", "in a row"), ("none", "not redirected"), ("404", "404")):
            self.assertIn(word, issues[key])

    def test_compare_sites(self) -> None:
        new = _snap({"https://new.com/about/": _p("About our studio", h1="", word_count=100, indexability="noindex",
                                                   canonical="https://staging.new.com/about/")})
        rows = [{"old_url": "https://old.com/about.html", "new_url": "https://new.com/about/"},
                {"old_url": "https://old.com/", "new_url": "https://new.com/"}]
        res = mig.compare_sites(self.OLD, new, rows)
        text = " ".join(i["message"] for i in res["issues"])
        for w in ("not indexable", "another host", "H1 is missing", "text shrank", "not reached"):
            self.assertIn(w, text)
        self.assertEqual(res["counts"]["CRITICAL"], 2)

    def test_rules(self) -> None:
        rows = [{"old_url": "https://a.com/o", "new_url": "https://b.com/n"}, {"old_url": "https://a.com/same/", "new_url": "https://a.com/same"},
                {"old_url": "https://a.com/q?x=1", "new_url": "https://b.com/q"}, {"old_url": "https://a.com/e%22%3B%7D", "new_url": "https://b.com/e"},
                {"old_url": "https://a.com/%D9%85", "new_url": "https://b.com/m"}]
        ng = mig.export_rules(rows, "nginx")
        self.assertIn("location = /o { return 301 https://b.com/n; }", ng)
        self.assertIn("location = /م {", ng)
        self.assertIn("# 1 URL(s) keep the same address", ng)
        self.assertIn("# 2 URL(s) skipped", ng)
        self.assertNotIn("/same", ng)
        self.assertIn("/o https://b.com/n 301", mig.export_rules(rows, "cloudflare"))
        self.assertIn('RedirectMatch 301 "^/o$" https://b.com/n', mig.export_rules(rows, "apache"))


class TestCompetitors(unittest.TestCase):
    def test_changes(self) -> None:
        u = "https://c.com"
        prev = _snap({u + "/": _p("Home"), u + "/pricing": _p("Pricing", h2=["Basic", "12 reviews"]), u + "/old": _p("Old"), u + "/gone": _p("G")})
        cur = _snap({u + "/": _p("Home"), u + "/pricing": _p("Plans and pricing", h2=["Basic", "15 reviews", "Enterprise"], word_count=700),
                     u + "/new-service": _p("New"), u + "/gone": _p("G", status=404)})
        got = [(c["kind"], c["url"].removeprefix(u)) for c in compare_competitor(prev, cur)]
        self.assertEqual(set(got), {("title_changed", "/pricing"), ("h1_changed", "/pricing"), ("sections_changed", "/pricing"),
                                    ("content_grew", "/pricing"), ("new_page", "/new-service"), ("page_unlinked", "/old"), ("page_gone", "/gone")})
        self.assertEqual(got[0][1], "/pricing")  # strategic page types first
        sec = next(c for c in compare_competitor(prev, cur) if c["kind"] == "sections_changed")
        self.assertEqual((sec["before"], sec["after"]), ([], ["Enterprise"]))  # "12 reviews" -> "15 reviews" is not a change

    def test_truncated_crawls_make_no_claims(self) -> None:
        a = _snap({"https://c.com/1": _p()}, stopped="max_pages_reached")
        b = _snap({"https://c.com/2": _p()}, stopped="max_pages_reached")
        self.assertEqual([c["kind"] for c in compare_competitor(a, b)], ["newly_seen"])

    def test_one_failure_does_not_stop_the_rest(self) -> None:
        routes = {"/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
                  "/": {"status": 200, "headers": {"Content-Type": "text/html"}, "body": "<html><head><title>One</title></head><body><h1>x</h1></body></html>"}}
        with _LocalFixtureServer(routes) as srv, tempfile.TemporaryDirectory() as tmp:
            def audit(url: str):
                if "bad" in url:
                    raise RuntimeError("down")
                return run_technical_audit(url, allow_local_targets=True, store_content_checks=False, structure_checks=False)
            with mock.patch("scripts.monitoring.site_watch._now_iso", side_effect=["2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"]):
                first = watch_competitors(["https://bad.example/", srv.base_url + "/"], tmp, audit=audit)
                routes["/"]["body"] = routes["/"]["body"].replace("One", "Two")
                second = watch_competitors([srv.base_url + "/"], tmp, audit=audit)
        self.assertEqual([c["status"] for c in first["competitors"]], ["failed", "baseline_created"])
        self.assertEqual([c["kind"] for c in second["competitors"][0]["changes"]], ["title_changed"])


def _rows(day0: str, days: int, clicks: dict[str, tuple[int, int]], change: str) -> list[dict]:
    """Daily rows: clicks[url] = (per day before the change, per day after it)."""
    d0, ch = _dt.date.fromisoformat(day0), _dt.date.fromisoformat(change)
    return [{"date": (d0 + _dt.timedelta(days=i)).isoformat(), "landing_page": u, "clicks": a if d0 + _dt.timedelta(days=i) > ch else b}
            for i in range(days) for u, (b, a) in clicks.items()]


A, B = "https://s.com/a", "https://s.com/b"


class TestImpact(unittest.TestCase):
    def test_window(self) -> None:
        rows = _rows("2026-03-01", 29, {A: (10, 15), B: (100, 110)}, "2026-03-15")
        w = window_change(rows, day=_dt.date(2026, 3, 15), urls={"s.com/a"}, days=14)
        self.assertEqual((w["pages_before"], w["pages_after"]), (140, 210))
        self.assertEqual((w["pages_change_pct"], w["rest_of_site_change_pct"]), (50.0, 10.0))
        self.assertEqual((w["before"], w["after"]), (["2026-03-01", "2026-03-14"], ["2026-03-16", "2026-03-29"]))
        self.assertEqual(window_change(rows, day=_dt.date(2026, 3, 16), urls={"s.com/a"}, days=14)["status"], "unavailable")

    def test_timeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "s.com" / "snapshots"
            d.mkdir(parents=True)
            snaps = [_snap({A: _p("Old", h1="H", inbound_internal_links=9), B: _p("B")}, at="2026-03-14T00:00:00Z"),
                     _snap({A: _p("New", h1="H", inbound_internal_links=9), B: _p("B", meta_description="z")}, at="2026-03-15T00:00:00Z"),
                     _snap({A: _p("Newer", h1="H", inbound_internal_links=9), B: _p("B", meta_description="z")}, at="2026-04-20T00:00:00Z")]
            for i, s in enumerate(snaps):
                (d / f"{i}.json").write_text(json.dumps(s), encoding="utf-8")
            log_change(tmp, "New header", date="2026-03-20")
            res = build_timeline(tmp)
            self.assertEqual([e["kind"] for e in res["events"]], ["title_changed", "logged", "title_changed", "meta_description_changed"])
            self.assertEqual(res["worth_a_look"][0]["attention"], 59)
            self.assertIn("Search Console", res["account_message"]["ar"])
            self.assertNotIn("performance", res["events"][0])
            perf = build_timeline(tmp, gsc_rows=_rows("2026-02-20", 80, {A: (10, 20), B: (5, 5)}, "2026-03-15"))["events"]
            self.assertEqual(perf[2]["performance"]["pages_change_pct"], 100.0)
            self.assertIn("36-day gap", perf[0]["performance"]["reason"])  # unknown day: no number is shown


class TestExperiments(unittest.TestCase):
    def _run(self, clicks: dict, **kw) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            tr = ExperimentTracker(tmp)
            tr.add("Shorter titles get more clicks", pages=[A], change="title", start="2026-03-15", days=14)
            return tr.finish("exp-0001", _rows("2026-03-01", 29, clicks, "2026-03-15"), **kw)["result"]["outcome"]

    def test_outcomes(self) -> None:
        self.assertEqual(self._run({A: (10, 15), B: (100, 100)}), "observed_improvement")
        self.assertEqual(self._run({A: (10, 15), B: (100, 150)}), "no_measurable_change")  # the whole site rose
        self.assertEqual(self._run({A: (10, 5), B: (100, 100)}), "observed_decline")
        self.assertEqual(self._run({A: (1, 2), B: (100, 100)}), "insufficient_data")
        self.assertEqual(self._run({A: (10, 15)}), "inconclusive_experiment")  # nothing to compare against

    def test_stays_open_without_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tr = ExperimentTracker(tmp)
            tr.add("h", pages=[A], change="c", start="2026-03-15")
            self.assertEqual(tr.finish("EXP-0001", None)["status"], "unavailable")
            self.assertEqual(tr.finish("EXP-0001", [{"date": "2026-03-15", "landing_page": A, "clicks": 1}])["status"], "unavailable")
            self.assertIsNone(ExperimentTracker(tmp).get("EXP-0001")["result"])
            self.assertIn("EXP-0001", tr.add("h2", pages=[A + "/"], change="c", start="2026-03-20")["warning"])
            with self.assertRaises(ValueError):
                tr.add("h", pages=["/relative"], change="c", start="2026-03-20")


class TestJavaScript(unittest.TestCase):
    def test_scan_and_compare(self) -> None:
        shell = "<html><head><title>App</title></head><body><div id='root'></div><script src='/app.js'></script></body></html>"
        full = ("<html><head><title>Shop</title></head><body><h1>Shop</h1>" + "<p>words here</p>" * 60 + "<a href='/x'>x</a></body></html>")
        routes = {"/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
                  "/": {"status": 200, "headers": {"Content-Type": "text/html"}, "body": shell}}
        with _LocalFixtureServer(routes) as srv:
            crawl = run_technical_audit(srv.base_url + "/", allow_local_targets=True, image_size_checks=0).crawl
        self.assertEqual(len(find_js_dependent_pages(crawl)), 1)
        res = compare_rendered(shell, full, url="https://s.com/")
        self.assertEqual(res["verdict"], "depends_on_javascript")
        self.assertIn("main_content_js_rendered", res["js_dependent_signals"])
        self.assertEqual(compare_rendered(full, full, url="https://s.com/")["verdict"], "same_without_javascript")


class TestCli(unittest.TestCase):
    def test_migration_flow_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            t = Path(tmp)
            (t / "old.json").write_text(json.dumps(TestMigration.OLD), encoding="utf-8")
            (t / "new.json").write_text(json.dumps(TestMigration.NEW), encoding="utf-8")
            o, n, m = (str(t / x) for x in ("old.json", "new.json", "map.csv"))
            self.assertEqual(cli_main(["migrate", "map", "--old", o, "--new", n, "--output", m]), 0)
            self.assertNotIn(b"\r\r\n", (t / "map.csv").read_bytes())
            self.assertEqual(cli_main(["migrate", "check", "--map", m, "--old", o, "--output", str(t / "c.json")]), 0)
            self.assertEqual(json.loads((t / "c.json").read_text(encoding="utf-8"))["map"]["warnings"], 1)
            self.assertEqual(cli_main(["migrate", "rules", "--map", m, "--server", "nginx"]), 0)
            self.assertEqual(cli_main(["migrate", "compare", "--old", o, "--new", n, "--map", m]), 0)
            self.assertEqual(cli_main(["migrate", "compare", "--old", m, "--new", n, "--map", m]), 1)
            self.assertEqual(cli_main(["changes", "log", "x", "--store", tmp, "--date", "tomorrow"]), 1)


if __name__ == "__main__":
    unittest.main()
