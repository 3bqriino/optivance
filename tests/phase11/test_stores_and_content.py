"""v1.2 "Stores & content": e-commerce SEO, faceted navigation, pagination, image SEO,
content freshness and keyword cannibalization."""

from __future__ import annotations

import datetime as _dt
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evals.benchmark_runner import _LocalFixtureServer
from optivance.__main__ import main as cli_main
from scripts.audits.ecommerce import audit_ecommerce
from scripts.audits.faceted_navigation import audit_faceted_navigation, param_role
from scripts.audits.image_seo import alt_problem, audit_images, image_format
from scripts.audits.pagination import audit_pagination, page_position
from scripts.content.cannibalization import ACCOUNT_MESSAGE_AR, analyze_cannibalization
from scripts.content.freshness import analyze_freshness, mentions_to_review, parse_date, priority_score
from scripts.core.audit_gate import AuditGate, ExecutionMode
from scripts.crawler.html_extract import extract_html_signals
from scripts.reporting.technical_audit import run_technical_audit

HTML = {"Content-Type": "text/html; charset=utf-8"}
DESC = "Classic leather design made by our factory partner with a durable sole and a soft inner lining for daily use."


def _html(title: str, body: str, head: str = "", canonical: str | None = None) -> str:
    canon = "" if canonical is None else f"<link rel='canonical' href='{canonical}'>"
    return (f"<!doctype html><html lang='en'><head><title>{title}</title>{canon}{head}</head>"
            f"<body>{body}</body></html>")


def _route(body: str) -> dict:
    return {"status": 200, "headers": HTML, "body": body}


def _product(name: str, *, offers: dict | None, rating: dict | None = None, desc: str = DESC) -> str:
    node: dict = {"@context": "https://schema.org", "@type": "Product", "name": name, "description": desc}
    if offers is not None:
        node["offers"] = {"@type": "Offer", **offers}
    if rating is not None:
        node["aggregateRating"] = rating
    return f"<script type='application/ld+json'>{json.dumps(node)}</script>"


def _article(published: str | None, modified: str | None) -> str:
    node: dict = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": "x"}
    if published:
        node["datePublished"] = published
    if modified:
        node["dateModified"] = modified
    return f"<script type='application/ld+json'>{json.dumps(node)}</script>"


def _store_routes() -> dict:
    b = "{base_url}"
    imgs = ("<img src='/img/IMG_1234.jpg' alt='IMG_1234.jpg' loading='lazy' width='10' height='10'>"
            "<img src='/img/scan.tiff' alt='Shoe sole close-up' width='10' height='10'>")
    shoes_list = (
        "<h1>Shoes</h1><p>All our shoes in one place for every season.</p>"
        "<a href='/collections/shoes?color=red&amp;size=42'>red 42</a>"
        "<a href='/collections/shoes?size=42&amp;color=red'>42 red</a>"
        "<a href='/collections/shoes?sort=price'>sort</a>"
        "<a href='/collections/shoes?page=2'>2</a><a href='/collections/shoes?page=3'>3</a>"
    )
    return {
        "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"},
                        "body": f"User-agent: *\nAllow: /\nSitemap: {b}/sitemap.xml\n"},
        "/sitemap.xml": {"status": 200, "headers": {"Content-Type": "application/xml"},
                         "body": ("<?xml version='1.0'?><urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
                                  f"<url><loc>{b}/</loc></url>"
                                  f"<url><loc>{b}/collections/shoes?page=4</loc></url></urlset>")},
        "/": _route(_html("Stride Store", (
            "<h1>Stride Store</h1><a href='/collections/shoes'>Shoes</a><a href='/products/red-shoe'>a</a>"
            "<a href='/products/red-shoe-2'>b</a><a href='/products/blue-hat'>c</a><a href='/products/plain'>d</a>"
            "<a href='/blog/old-post'>old</a><a href='/blog/undated'>u</a><a href='/blog/inverted'>i</a>"
            "<a href='/blog/seo-tools-guide'>g1</a><a href='/blog/seo-tools-beginners'>g2</a>"
            "<a href='/?utm_source=nav'>tracked</a>"), canonical=f"{b}/")),
        "/products/red-shoe": _route(_html("Red Shoe", "<h1>Red Shoe</h1>" + imgs, canonical=f"{b}/products/red-shoe",
                                           head=_product("Red Shoe", offers={"price": "900", "priceCurrency": "EGP",
                                                         "availability": "https://schema.org/InStock"},
                                                         rating={"@type": "AggregateRating", "ratingValue": "4.6"}))),
        "/products/red-shoe-2": _route(_html("Red Shoe", "<h1>Red Shoe</h1>", canonical=f"{b}/products/red-shoe-2",
                                             head=_product("Red Shoe", offers={"price": "900", "priceCurrency": "EGP",
                                                           "availability": "https://schema.org/InStock"}))),
        "/products/blue-hat": _route(_html("Blue Hat", "<h1>Blue Hat</h1>", canonical=f"{b}/",
                                           head=_product("Blue Hat", offers={"priceCurrency": "EGP",
                                                         "availability": "https://schema.org/OutOfStock"}))),
        "/products/plain": _route(_html("Plain Tee", "<h1>Plain Tee</h1><p>Cotton tee.</p>")),
        "/collections/shoes": _route(_html("Shoes", shoes_list, canonical=f"{b}/collections/shoes")),
        "/collections/shoes?sort=price": _route(_html("Shoes", shoes_list, canonical=None)),
        "/collections/shoes?color=red&size=42": _route(_html(
            "Red shoes size 42", "<h1>Red 42</h1><p>Filtered.</p>",
            canonical=f"{b}/collections/shoes?color=red&amp;size=42")),
        "/collections/shoes?size=42&color=red": _route(_html(
            "Red shoes size 42", "<h1>Red 42</h1><p>Filtered.</p>",
            canonical=f"{b}/collections/shoes?color=red&amp;size=42")),
        "/collections/shoes?page=2": _route(_html("Shoes page 2", "<h1>Shoes</h1><p>More shoes.</p>",
                                                  canonical=f"{b}/collections/shoes")),
        "/collections/shoes?page=3": _route(_html("Shoes page 3", "<h1>Shoes</h1><p>Even more.</p>",
                                                  canonical=f"{b}/collections/shoes?page=3")),
        "/collections/shoes?page=4": _route(_html("Shoes page 4", "<h1>Shoes</h1><p>Last.</p>",
                                                  canonical=f"{b}/collections/shoes?page=4")),
        "/blog/old-post": _route(_html("Best running tools 2023", (
            "<h1>Best running tools 2023</h1><p>In 2022 the running market grew by 15% across the region. "
            "Prices start at 500 EGP for basic models.</p>"), head=_article("2023-01-10", "2023-02-01"))),
        "/blog/undated": _route(_html("Trail notes", "<h1>Trail notes</h1><p>Notes.</p>", head=_article(None, None))),
        "/blog/inverted": _route(_html("Race diary", "<h1>Race diary</h1><p>Diary.</p>",
                                       head=_article("2026-05-01", "2026-01-01"))),
        "/blog/seo-tools-guide": _route(_html("SEO tools guide for beginners", "<h1>SEO tools guide for beginners</h1>"
                                              "<p>Pick keyword research tools and audit tools step by step.</p>")),
        "/blog/seo-tools-beginners": _route(_html("Beginner SEO tools guide", "<h1>SEO tools guide for beginners</h1>"
                                                  "<p>Pick keyword research tools and audit tools step by step.</p>")),
    }


class _StoreSite:
    """Audit the fixture store once and share the crawl across tests."""

    report = None

    @classmethod
    def get(cls):
        if cls.report is None:
            with _LocalFixtureServer(_store_routes()) as srv:
                cls.base = srv.base_url
                cls.report = run_technical_audit(srv.base_url + "/", allow_local_targets=True, max_pages=60,
                                                 max_requests=120, image_size_checks=0)
        return cls.report


def _group(res: dict, keep_suffix: str) -> dict:
    return next(g for g in res["groups"] if g["keep"].endswith(keep_suffix))


def _titles(findings: list[dict]) -> list[str]:
    return [f["finding_title"] for f in findings]


class TestExtraction(unittest.TestCase):
    def test_meta_dates_and_rel_next(self) -> None:
        ext = extract_html_signals(
            "<html><head><meta property='article:published_time' content='2024-01-02T10:00:00Z'>"
            "<meta name='last-modified' content='2024-03-04'><link rel='next' href='/p/2'></head></html>",
            base_url="https://ex.com/p/1",
        )
        self.assertEqual(ext.meta_dates["article:published_time"], "2024-01-02T10:00:00Z")
        self.assertEqual(ext.meta_dates["last-modified"], "2024-03-04")
        self.assertEqual(ext.pagination_links["next"], "https://ex.com/p/2")


class TestEcommerce(unittest.TestCase):
    def test_store_checks(self) -> None:
        rep = _StoreSite.get()
        res = audit_ecommerce(rep.crawl)
        s = res["summary"]
        self.assertTrue(s["store_detected"])
        self.assertEqual(s["product_pages"], 4)
        self.assertEqual(s["out_of_stock"], 1)
        titles = _titles(res["findings"])
        self.assertIn("Product page has no Product structured data", titles)
        self.assertIn("Product structured data is missing offer details", titles)
        self.assertIn("Product rating has no review or rating count", titles)
        self.assertIn("1 product page(s) marked out of stock or discontinued", titles)
        self.assertIn("Same product appears on 2 URLs without one canonical", titles)
        self.assertIn("Product page canonical points to the home or a category page", titles)
        self.assertIn("1 product page(s) have no canonical tag", titles)
        self.assertTrue(any(t.startswith("Same description reused on 3 different products") for t in titles))

    def test_not_a_store(self) -> None:
        routes = {"/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\n"},
                  "/": _route(_html("Blog", "<h1>Blog</h1><a href='/about'>a</a>")),
                  "/about": _route(_html("About", "<h1>About</h1>"))}
        with _LocalFixtureServer(routes) as srv:
            rep = run_technical_audit(srv.base_url + "/", allow_local_targets=True, image_size_checks=0)
        res = audit_ecommerce(rep.crawl)
        self.assertFalse(res["summary"]["store_detected"])
        self.assertEqual(res["findings"], [])


class TestFacetsAndPagination(unittest.TestCase):
    def test_param_roles(self) -> None:
        self.assertEqual(param_role("utm_source"), "tracking")
        self.assertEqual(param_role("PHPSESSID"), "session")
        self.assertEqual(param_role("page"), "pagination")
        self.assertEqual(param_role("orderby"), "sort")
        self.assertEqual(param_role("color"), "filter")

    def test_faceted(self) -> None:
        res = audit_faceted_navigation(_StoreSite.get().crawl)
        titles = _titles(res["findings"])
        self.assertIn("Filter URLs can create a crawl trap", titles)  # same filters, different order
        self.assertIn("1 multi-filter URL(s) are indexable", titles)  # crawler merges the reordered twin
        self.assertIn("1 filter/sort URL(s) duplicate their base page", titles)
        self.assertIn("Internal links carry tracking parameters (utm_, gclid, ...)", titles)

    def test_page_position(self) -> None:
        self.assertEqual(page_position("https://ex.com/blog/page/3/"), ("https://ex.com/blog/", 3))
        self.assertEqual(page_position("https://ex.com/c?sort=a&page=2"), ("https://ex.com/c?sort=a", 2))
        self.assertIsNone(page_position("https://ex.com/c?color=red"))

    def test_pagination(self) -> None:
        res = audit_pagination(_StoreSite.get().crawl)
        self.assertEqual(res["summary"]["series_detected"], 1)
        titles = _titles(res["findings"])
        self.assertIn("Paginated pages canonicalize to page 1", titles)
        self.assertIn("Paginated pages do not link to the next page", titles)
        self.assertIn("Paginated pages cannot be reached through links", titles)  # page 4 only in sitemap


class _Resp:
    def __init__(self, size: int) -> None:
        self.status_code = 200
        self._size = size

    def get_header(self, name: str):
        return {"content-length": str(self._size), "content-type": "image/jpeg"}.get(name.lower())


class _FakeClient:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def head(self, url: str) -> _Resp:
        self.calls.append(url)
        return _Resp(1_500_000 if "IMG_1234" in url else 20_000)


class TestImages(unittest.TestCase):
    def test_helpers(self) -> None:
        self.assertEqual(alt_problem("IMG_1234.jpg"), "looks_like_filename")
        self.assertEqual(alt_problem("logo"), "generic_word")
        self.assertIsNone(alt_problem("Red leather shoe, side view"))
        self.assertIsNone(alt_problem(""))  # decorative is valid
        self.assertEqual(image_format("https://x/a.JPEG"), "jpg")
        self.assertEqual(image_format("https://x/a", "image/webp"), "webp")

    def test_images(self) -> None:
        client = _FakeClient()
        res = audit_images(_StoreSite.get().crawl, http_client=client, max_size_checks=5)
        self.assertLessEqual(len(client.calls), 5)
        titles = _titles(res["findings"])
        self.assertIn("1 image(s) have alt text that does not describe the image", titles)
        self.assertIn("1 image file(s) over 300 KB", titles)
        self.assertIn("Images use formats browsers handle poorly (BMP/TIFF)", titles)
        self.assertIn("The first image on the page is lazy-loaded", titles)
        big = next(f for f in res["findings"] if f["finding_title"].startswith("1 image file"))
        self.assertEqual(big["severity"], "Medium")

    def test_no_client_skips_sizes(self) -> None:
        res = audit_images(_StoreSite.get().crawl)
        self.assertEqual(res["summary"]["size_checks"]["status"], "skipped_no_client")


class TestFreshness(unittest.TestCase):
    def test_helpers(self) -> None:
        self.assertEqual(parse_date("2024-05-01T10:00:00Z"), _dt.date(2024, 5, 1))
        self.assertEqual(parse_date("٢٠٢٤-٠٥-٠١"), _dt.date(2024, 5, 1))
        self.assertEqual(parse_date("Wed, 01 May 2024 10:00:00 GMT"), _dt.date(2024, 5, 1))
        self.assertIsNone(parse_date("last spring"))
        m = mentions_to_review("In 2022 sales rose. © 2021 Shop. Prices start at 500 EGP today.", current_year=2026)
        self.assertEqual(len(m["past_year_sentences"]), 1)
        self.assertEqual(len(m["figure_sentences"]), 1)
        self.assertEqual(priority_score(age_days=730, inbound_links=10, past_year_mentions=5, figure_mentions=1), 100)
        self.assertEqual(priority_score(age_days=None, inbound_links=0, past_year_mentions=0, figure_mentions=0), 0)

    def test_freshness(self) -> None:
        res = analyze_freshness(_StoreSite.get().crawl, today=_dt.date(2026, 12, 18))
        titles = _titles(res["findings"])
        self.assertIn("1 article(s) not updated in over 1 year(s)", titles)
        self.assertIn("1 page title(s) mention a past year", titles)
        self.assertIn("1 page(s) have sentences with past years to review", titles)
        self.assertIn("Update date is earlier than the publish date", titles)
        self.assertIn("1 article page(s) declare no publish or update date", titles)
        top = res["update_queue"][0]
        self.assertTrue(top["url"].endswith("/blog/old-post"))
        self.assertEqual(top["last_updated_source"], "jsonld.dateModified")


class TestCannibalization(unittest.TestCase):
    def test_candidate_without_search_console(self) -> None:
        res = analyze_cannibalization(_StoreSite.get().crawl)
        # Two groups: the SEO-tools articles and the duplicated "Red Shoe" product. The home page is never grouped.
        self.assertEqual(res["summary"]["candidate_groups"], 2)
        self.assertEqual(res["summary"]["account_message"]["ar"], ACCOUNT_MESSAGE_AR)
        g = _group(res, "/blog/seo-tools-guide")
        self.assertEqual(g["status"], "needs_search_console")
        self.assertEqual(len(g["pages"]), 2)
        self.assertEqual(g["suggestions"][0]["action"], "redirect")  # same body text
        f = next(x for x in res["findings"] if x["affected_url"].endswith("/blog/seo-tools-guide"))
        self.assertIn("cannibalization_candidate", f["finding_title"])
        self.assertEqual(f["confidence"], "Medium")
        self.assertTrue(any("Search Console" in lim for lim in f["evidence"]["limitations"]))

    def test_series_pages_are_not_grouped(self) -> None:
        routes = {"/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\n"},
                  "/": _route(_html("Home", "<h1>Home</h1><a href='/coding'>c</a><a href='/writing'>w</a>")),
                  "/coding": _route(_html("Best AI for coding: arena snapshot", "<h1>Best AI for coding</h1><p>Code.</p>")),
                  "/writing": _route(_html("Best AI for writing: arena snapshot", "<h1>Best AI for writing</h1><p>Prose.</p>"))}
        with _LocalFixtureServer(routes) as srv:
            rep = run_technical_audit(srv.base_url + "/", allow_local_targets=True, image_size_checks=0)
        self.assertEqual(analyze_cannibalization(rep.crawl)["summary"]["candidate_groups"], 0)
        self.assertIsNone(alt_problem("A" * 300))  # long descriptive alt text is not a problem

    def test_confirmed_and_not_confirmed_with_gsc_rows(self) -> None:
        rep = _StoreSite.get()
        base = _StoreSite.base
        rows = [{"landing_page": base + "/blog/seo-tools-guide", "query": "seo tools", "impressions": 120},
                {"landing_page": base + "/blog/seo-tools-beginners/", "query": "SEO tools", "impressions": 40}]
        res = analyze_cannibalization(rep.crawl, gsc_rows=rows)
        f = next(x for x in res["findings"] if x["affected_url"].endswith("/blog/seo-tools-guide"))
        self.assertTrue(f["finding_title"].startswith("Keyword cannibalization confirmed"))
        self.assertEqual(f["evidence_source"], "user_export")
        self.assertEqual(f["confidence"], "High")
        self.assertEqual(_group(res, "/blog/seo-tools-guide")["shared_queries"][0]["total_impressions"], 160)
        self.assertEqual(res["summary"]["confirmed_groups"], 1)
        res2 = analyze_cannibalization(rep.crawl, gsc_rows=rows[:1])
        self.assertEqual(_group(res2, "/blog/seo-tools-guide")["status"], "not_confirmed")
        self.assertTrue(all(x["severity"] == "Informational" for x in res2["findings"]))


class TestIntegration(unittest.TestCase):
    def test_audit_includes_v12_and_passes_gate(self) -> None:
        rep = _StoreSite.get()
        d = rep.to_dict()
        sc = d["store_content_summary"]
        for key in ("ecommerce", "faceted_navigation", "pagination", "images", "freshness", "cannibalization"):
            self.assertIn(key, sc)
        self.assertTrue(sc["ecommerce"]["store_detected"])
        self.assertEqual(rep.rejected_findings, [])
        gate = AuditGate(default_mode=ExecutionMode.DISCOVERY)
        res = analyze_cannibalization(rep.crawl, gsc_rows=[])
        for f in res["findings"] + audit_images(rep.crawl, http_client=_FakeClient())["findings"]:
            self.assertTrue(gate.evaluate_finding(f).allowed, f["finding_title"])

    def test_cli_store_command(self) -> None:
        with _LocalFixtureServer(_store_routes()) as srv, tempfile.TemporaryDirectory() as tmp:
            gsc = Path(tmp) / "gsc.csv"
            gsc.write_text("landing_page,query,clicks,impressions\n"
                           f"{srv.base_url}/blog/seo-tools-guide,seo tools,3,100\n"
                           f"{srv.base_url}/blog/seo-tools-beginners,seo tools,1,50\n", encoding="utf-8")
            out = Path(tmp) / "store.json"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = cli_main(["store", "audit", srv.base_url + "/", "--allow-local-targets", "--max-pages", "60",
                                 "--gsc-csv", str(gsc), "--format", "json", "--output", str(out)])
            data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(data["checks"]["cannibalization"]["confirmed_groups"], 1)
        self.assertTrue(data["checks"]["ecommerce"]["store_detected"])
        self.assertGreater(len(data["findings"]), 10)


if __name__ == "__main__":
    unittest.main()
