"""`content audit` and `geo analyze` can seed their crawl from XML sitemaps.

Without seeding, the BFS crawl (depth 2) only reaches pages linked near the seed URL; on a
real blog it saw 323 of ~537 pages. `--sitemap` adds every listed page as a crawl seed.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evals.benchmark_runner import _LocalFixtureServer
from optivance.__main__ import main as cli_main


def _page(title: str, links: str = "") -> dict:
    return {
        "status": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": (
            f"<!doctype html><html lang='en'><head><title>{title}</title></head>"
            f"<body><h1>{title}</h1><p>Some words about {title}.</p>{links}</body></html>"
        ),
    }


ROUTES = {
    "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
    "/": _page("Home", "<a href='/a/'>A</a>"),
    "/a/": _page("Page A", "<a href='/a/b/'>B</a>"),
    "/a/b/": _page("Page B", "<a href='/a/b/c/'>C</a>"),
    "/a/b/c/": _page("Page C (depth 3)"),
    "/orphan/": _page("Orphan page only in sitemap"),
    "/sitemap.xml": {
        "status": 200,
        "headers": {"Content-Type": "application/xml"},
        "body": (
            "<?xml version='1.0' encoding='UTF-8'?>"
            "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
            "<url><loc>{base_url}/</loc></url>"
            "<url><loc>{base_url}/a/b/c/</loc></url>"
            "<url><loc>{base_url}/orphan/</loc></url>"
            "</urlset>"
        ),
    },
}


def _run(argv: list[str]) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.json"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = cli_main([*argv, "--output", str(out)])
        assert code == 0, f"exit {code}"
        return json.loads(out.read_text(encoding="utf-8"))


class TestContentGeoSitemapSeeding(unittest.TestCase):
    def test_content_audit_without_sitemap_misses_unlinked_and_deep_pages(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _run(["content", "audit", srv.base_url + "/", "--allow-local-targets", "--max-pages", "20"])
        urls = {i["url"] for i in res["inventory"]}
        self.assertNotIn(srv.base_url + "/orphan/", urls)
        self.assertNotIn(srv.base_url + "/a/b/c/", urls)

    def test_content_audit_with_sitemap_reaches_listed_pages(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _run([
                "content", "audit", srv.base_url + "/", "--allow-local-targets", "--max-pages", "20",
                "--sitemap", srv.base_url + "/sitemap.xml",
            ])
        urls = {i["url"] for i in res["inventory"]}
        self.assertIn(srv.base_url + "/orphan/", urls)
        self.assertIn(srv.base_url + "/a/b/c/", urls)

    def test_geo_analyze_with_sitemap_and_depth(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _run([
                "geo", "analyze", srv.base_url + "/", "--allow-local-targets", "--max-pages", "20",
                "--sitemap", srv.base_url + "/sitemap.xml", "--max-depth", "3", "--max-seconds", "60",
            ])
        urls = {p["url"] for p in res["page_readiness"]}
        self.assertIn(srv.base_url + "/orphan/", urls)
        self.assertIn(srv.base_url + "/a/b/c/", urls)


if __name__ == "__main__":
    unittest.main()
