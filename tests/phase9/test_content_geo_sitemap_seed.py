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
from scripts.core.http_client import SafeHTTPClient
from scripts.discovery.sitemap_index import discover_sitemaps_from_url, url_origin


def _page(title: str, links: str = "") -> dict:
    return {
        "status": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": (
            f"<!doctype html><html lang='en'><head><title>{title}</title></head>"
            f"<body><h1>{title}</h1><p>Some words about {title}.</p>{links}</body></html>"
        ),
    }


def _xml(body: str) -> dict:
    return {"status": 200, "headers": {"Content-Type": "application/xml"}, "body": body}


URLSET = "<?xml version='1.0' encoding='UTF-8'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>{}</urlset>"
INDEX = "<?xml version='1.0' encoding='UTF-8'?><sitemapindex xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>{}</sitemapindex>"

# Link chain: / (depth 0) -> /a/ (1) -> /a/b/ (2) -> /a/b/c/ (3). /orphan/ is linked from nowhere.
ROUTES = {
    "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
    "/": _page("Home", "<a href='/a/'>A</a>"),
    "/a/": _page("Page A", "<a href='/a/b/'>B</a>"),
    "/a/b/": _page("Page B", "<a href='/a/b/c/'>C</a>"),
    "/a/b/c/": _page("Page C (depth 3)"),
    "/orphan/": _page("Orphan page only in sitemap"),
    "/sitemap.xml": _xml(URLSET.format(
        "<url><loc>{base_url}/</loc></url>"
        "<url><loc>{base_url}/orphan/</loc><lastmod>2026-12-01</lastmod></url>"
    )),
    "/sitemap-index.xml": _xml(INDEX.format(
        "<sitemap><loc>{base_url}/sitemap.xml</loc></sitemap>"
        "<sitemap><loc>https://other.example.net/sitemap.xml</loc></sitemap>"
    )),
}


def _run(argv: list[str]) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.json"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = cli_main([*argv, "--output", str(out)])
        assert code == 0, f"exit {code}"
        return json.loads(out.read_text(encoding="utf-8"))


def _content(srv, *extra: str) -> dict:
    return _run(["content", "audit", srv.base_url + "/", "--allow-local-targets", "--max-pages", "20", *extra])


class TestContentGeoSitemapSeeding(unittest.TestCase):
    def test_without_sitemap_unlinked_page_is_missed_and_no_seeding_block(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _content(srv)
        urls = {i["url"] for i in res["inventory"]}
        self.assertNotIn(srv.base_url + "/orphan/", urls)
        self.assertNotIn("sitemap_seeding", res)

    def test_with_sitemap_reaches_unlinked_page_and_keeps_lastmod(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _content(srv, "--sitemap", srv.base_url + "/sitemap.xml")
        by_url = {i["url"]: i for i in res["inventory"]}
        self.assertIn(srv.base_url + "/orphan/", by_url)
        self.assertEqual(by_url[srv.base_url + "/orphan/"]["lastmod_observed"], "2026-12-01")
        seeding = res["sitemap_seeding"]
        self.assertEqual(seeding["seed_url_count"], 2)
        self.assertEqual(seeding["failed_sitemaps"], [])
        self.assertNotIn("sitemap_lastmod", seeding)

    def test_max_depth_controls_link_reach(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            shallow = _content(srv)
            deep = _content(srv, "--max-depth", "3")
        self.assertNotIn(srv.base_url + "/a/b/c/", {i["url"] for i in shallow["inventory"]})
        self.assertIn(srv.base_url + "/a/b/c/", {i["url"] for i in deep["inventory"]})

    def test_depth_zero_still_fetches_sitemap_pages(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _content(srv, "--sitemap", srv.base_url + "/sitemap.xml", "--max-depth", "0")
        self.assertIn(srv.base_url + "/orphan/", {i["url"] for i in res["inventory"]})
        self.assertTrue(any("raised from 0 to 1" in w for w in res["sitemap_seeding"]["warnings"]))

    def test_seeds_are_capped_at_max_pages(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _run([
                "content", "audit", srv.base_url + "/", "--allow-local-targets", "--max-pages", "1",
                "--sitemap", srv.base_url + "/sitemap.xml",
            ])
        seeding = res["sitemap_seeding"]
        self.assertEqual(seeding["sitemap_url_count"], 2)
        self.assertEqual(seeding["seed_url_count"], 1)
        self.assertTrue(any("only the first 1" in w for w in seeding["warnings"]))

    def test_failed_sitemap_is_reported(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _content(srv, "--sitemap", srv.base_url + "/missing-sitemap.xml")
        failed = res["sitemap_seeding"]["failed_sitemaps"]
        self.assertEqual(len(failed), 1)
        self.assertEqual(failed[0]["reason"], "http_404")

    def test_geo_analyze_with_sitemap(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            res = _run([
                "geo", "analyze", srv.base_url + "/", "--allow-local-targets", "--max-pages", "20",
                "--sitemap", srv.base_url + "/sitemap.xml", "--max-seconds", "60",
            ])
        self.assertIn(srv.base_url + "/orphan/", {p["url"] for p in res["page_readiness"]})
        self.assertEqual(res["sitemap_seeding"]["seed_url_count"], 2)


class TestSitemapSafety(unittest.TestCase):
    def test_cross_origin_sitemap_argument_is_rejected(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv, tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.json"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = cli_main([
                    "content", "audit", srv.base_url + "/", "--allow-local-targets",
                    "--sitemap", "https://other.example.net/sitemap.xml", "--output", str(out),
                ])
            self.assertNotEqual(code, 0)
            self.assertFalse(out.exists())

    def test_nested_sitemaps_on_other_origins_are_not_fetched(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv:
            client = SafeHTTPClient(allow_local_targets=True, local_targets_env=f"127.0.0.1:{srv.port}")
            res = discover_sitemaps_from_url(
                [srv.base_url + "/sitemap-index.xml"],
                http_client=client,
                allowed_origins={url_origin(srv.base_url)},
            )
        self.assertEqual(len(res.fetched_sitemaps), 2)  # the index and the same-origin child
        self.assertEqual(res.failed_sitemaps, [])
        self.assertTrue(any("outside the allowed origin" in w for w in res.warnings))

    def test_invalid_reach_values_are_cli_errors(self) -> None:
        for bad in (["--max-depth", "-1"], ["--max-seconds", "0"], ["--max-seconds", "nan"], ["--max-seconds", "inf"]):
            with self.subTest(bad=bad), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    cli_main(["geo", "analyze", "https://example.com/", *bad])
                self.assertEqual(cm.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
