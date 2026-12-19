"""v1.3 "Structure & links": internal link suggestions, schema generator, topical authority,
crawl budget, E-E-A-T evidence and content quality."""

from __future__ import annotations

import dataclasses
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evals.benchmark_runner import _LocalFixtureServer
from optivance.__main__ import main as cli_main
from scripts.audits.crawl_budget import audit_crawl_budget, parse_access_log
from scripts.audits.internal_links import suggest_internal_links
from scripts.audits.schema_generator import FILL, generate_schema
from scripts.content.content_quality import analyze_content_quality
from scripts.content.eeat import analyze_eeat
from scripts.content.page_signals import is_article, is_home, is_listing
from scripts.content.topical_authority import build_topic_map
from scripts.core.audit_gate import AuditGate, ExecutionMode
from scripts.gui.ui_html import render_ui
from scripts.reporting.technical_audit import run_technical_audit

HTML = {"Content-Type": "text/html; charset=utf-8"}
FILLER = ("Grind size water temperature and timing shape every cup you make at home each morning "
          "so small changes matter more than expensive gear for most people starting out today. ")
TEA = ("Tea arrived through long trade routes and changed daily rituals across many regions over centuries "
       "while growers refined leaves processing steaming rolling drying and blending for distinct cups. "
       "Merchants carried bricks of pressed leaf by caravan, ships later moved crates to distant harbors, "
       "monasteries kept careful gardens, emperors taxed harvests, and households invented ceremonies, "
       "kettles, porcelain bowls, strainers, sweeteners and recipes that still shape modern cafes. ") * 4


def _post(name: str, *, author: str | None = None, date: str | None = "2026-10-01") -> str:
    node: dict = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": name}
    if author:
        node["author"] = {"@type": "Person", "name": author}
    if date:
        node["datePublished"] = date
    return f"<script type='application/ld+json'>{json.dumps(node)}</script>"


def _page(title: str, body: str, head: str = "") -> dict:
    return {"status": 200, "headers": HTML, "body": (
        f"<!doctype html><html lang='en'><head><title>{title} | Nile Notes</title>"
        f"<meta property='og:site_name' content='Nile Notes'>{head}</head><body>{body}</body></html>")}


def _routes() -> dict:
    nav = "<a href='/'>Home</a><a href='/blog/'>Blog</a><a href='/about/'>About us</a><a href='/privacy/'>Privacy</a>"
    coffee = ["coffee-brewing-guide", "coffee-beans-roast", "coffee-grinder-tips", "coffee-water-ratio"]
    blog_links = "".join(f"<a href='/blog/{s}'>{s}</a>" for s in coffee + ["espresso-machine-basics", "short-note", "tea-history", "green-tea-facts"])
    return {
        "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"},
        "/": _page("Nile Notes", f"{nav}<h1>Nile Notes</h1><p>Coffee and tea notes.</p>"
                   "<a href='/blog/coffee-grinder-tips'>read more</a>"),
        "/about/": _page("About", f"{nav}<h1>About</h1><p>Who writes these notes.</p>"),
        "/privacy/": _page("Privacy", f"{nav}<h1>Privacy</h1><p>Our privacy policy.</p>"),
        "/blog/": _page("Blog", f"{nav}<h1>Blog</h1>{blog_links}"),
        "/blog/coffee-brewing-guide": _page("Coffee brewing guide", (
            f"{nav}<h1>Coffee brewing guide</h1><p>{FILLER * 9} A good espresso machine basics checklist helps too.</p>"
            "<h2>What is pour over coffee?</h2><p>Short.</p><h4>Gear</h4><p>Kettle.</p>"), _post("Coffee brewing guide")),
        "/blog/coffee-beans-roast": _page("Coffee beans roast levels", f"{nav}<h1>Coffee beans roast levels</h1><p>{FILLER * 9}</p>",
                                          _post("Coffee beans roast levels")),
        "/blog/coffee-grinder-tips": _page("Coffee grinder tips", (
            f"{nav}<h1>Coffee grinder tips</h1><time datetime='2026-09-01'>1 Sep</time><p>{FILLER * 9}</p>")),
        "/blog/coffee-water-ratio": _page("Coffee water ratio", f"{nav}<h1>Coffee water ratio</h1><p>{FILLER * 9}</p>",
                                          _post("Coffee water ratio", author="Mona Ali")),
        "/blog/espresso-machine-basics": _page("Espresso machine basics", (
            f"{nav}<h1>Espresso machine basics</h1><p>{FILLER * 9}</p><a href='https://example.org/study'>study</a>"),
            _post("Espresso machine basics", author="Mona Ali")),
        "/blog/short-note": _page("Short note", f"{nav}<h1>Short note</h1><p>Just a quick tip about storing beans.</p>",
                                  _post("Short note")),
        "/blog/tea-history": _page("Tea history", f"{nav}<h1>Tea history</h1><p>{TEA}</p>", _post("Tea history")),
        "/blog/green-tea-facts": _page("Green leaf facts", f"{nav}<h1>Green leaf facts</h1><p>{TEA}</p>", _post("Green leaf facts")),
    }


class _Site:
    report = None

    @classmethod
    def get(cls):
        if cls.report is None:
            with _LocalFixtureServer(_routes()) as srv:
                cls.base = srv.base_url
                prev = os.environ.get("OPTIVANCE_LOCAL_TARGETS")
                os.environ["OPTIVANCE_LOCAL_TARGETS"] = f"127.0.0.1:{srv.port}"  # lets the local redirect resolve
                try:
                        cls.report = run_technical_audit(srv.base_url + "/", allow_local_targets=True, max_pages=40,
                                                     image_size_checks=0, local_targets_env=f"127.0.0.1:{srv.port}")
                finally:
                    if prev is None:
                        os.environ.pop("OPTIVANCE_LOCAL_TARGETS", None)
                    else:
                        os.environ["OPTIVANCE_LOCAL_TARGETS"] = prev
        return cls.report


def _titles(res: dict) -> list[str]:
    return [f["finding_title"] for f in res["findings"]]


class TestPageSignals(unittest.TestCase):
    def test_roles(self) -> None:
        crawl = _Site.get().crawl
        pages = {u.replace(_Site.base, ""): p for u, p in crawl.pages.items()}
        self.assertTrue(is_home(_Site.base + "/ar/"))
        self.assertTrue(is_listing(_Site.base + "/blog/", pages["/blog/"]))
        self.assertFalse(is_article(_Site.base + "/blog/", pages["/blog/"]))
        self.assertTrue(is_article(_Site.base + "/blog/coffee-grinder-tips", pages["/blog/coffee-grinder-tips"]))


class TestInternalLinks(unittest.TestCase):
    def test_suggestions_and_vague_anchors(self) -> None:
        res = suggest_internal_links(_Site.get().crawl)
        pairs = {(s["from"].replace(_Site.base, ""), s["to"].replace(_Site.base, "")) for s in res["suggestions"]}
        self.assertIn(("/blog/coffee-brewing-guide", "/blog/espresso-machine-basics"), pairs)
        self.assertFalse(any(f == "/blog/" for f, _ in pairs))  # listing pages never suggested as sources
        sug = next(s for s in res["suggestions"] if s["to"].endswith("/espresso-machine-basics"))
        self.assertEqual(sug["anchor"], "Espresso machine basics")
        self.assertTrue(sug["anchor_found_in_text"])
        self.assertTrue(any("vague anchor text" in t for t in _titles(res)))


class TestSchema(unittest.TestCase):
    def test_generated_jsonld(self) -> None:
        res = generate_schema(_Site.get().crawl)
        by = {(s["url"].replace(_Site.base, ""), s["type"]): s for s in res["suggestions"]}
        org = by[("/", "Organization")]
        self.assertEqual(org["jsonld"]["name"], "Nile Notes")
        self.assertIn("logo", org["fill_in"])
        post = by[("/blog/coffee-grinder-tips", "BlogPosting")]
        self.assertEqual(post["jsonld"]["datePublished"], "2026-09-01")  # from <time>, never invented
        self.assertTrue(post["jsonld"]["author"]["name"].startswith(FILL))
        self.assertEqual(post["missing_required"], [])
        crumbs = by[("/blog/coffee-grinder-tips", "BreadcrumbList")]["jsonld"]["itemListElement"]
        self.assertEqual([c["name"] for c in crumbs], ["Nile Notes", "Blog", "Coffee grinder tips"])
        json.loads(post["jsonld_text"])
        self.assertNotIn(("/blog/coffee-water-ratio", "BlogPosting"), by)  # already has markup


class TestTopics(unittest.TestCase):
    def test_topic_map(self) -> None:
        res = build_topic_map(_Site.get().crawl)
        topic = next(t for t in res["topics"] if t["topic"] == "coffee")
        self.assertEqual(topic["pages"], 4)
        self.assertTrue(any('Topic "coffee"' in t for t in _titles(res)))


class TestCrawlBudget(unittest.TestCase):
    def test_budget_and_log(self) -> None:
        crawl = _Site.get().crawl
        # Redirects to local addresses are blocked by the SSRF policy, so inject one observed redirect link.
        la = dataclasses.replace(crawl.link_analysis, redirecting_internal_links=(
            {"source_url": _Site.base + "/", "target_url": _Site.base + "/old-page", "anchor_text": "Old"},))
        res = audit_crawl_budget(dataclasses.replace(crawl, link_analysis=la))
        self.assertEqual(res["summary"]["internal_links_to_redirects"], 1)
        self.assertIn("1 internal link(s) point to a redirect", _titles(res))
        lines = ['66.249.66.1 - - [18/Dec/2026:10:00:00 +0000] "GET /a?sort=x HTTP/1.1" 200 512 "-" "Mozilla/5.0 (compatible; Googlebot/2.1)"'] * 30
        lines += ['66.249.66.1 - - [18/Dec/2026:10:00:01 +0000] "GET /b HTTP/1.1" 200 512 "-" "Googlebot/2.1"'] * 30
        lines += ['1.2.3.4 - - [18/Dec/2026:10:00:02 +0000] "GET /c HTTP/1.1" 404 0 "-" "Mozilla/5.0"', "garbage"]
        log = parse_access_log(lines)
        gb = log["bots"]["Googlebot"]
        self.assertEqual(gb["hits"], 60)
        self.assertEqual(gb["wasted_share"], 0.5)
        res2 = audit_crawl_budget(_Site.get().crawl, log_summary=log)
        f = next(x for x in res2["findings"] if "Googlebot" in x["finding_title"])
        self.assertEqual(f["evidence_source"], "user_export")


class TestEeat(unittest.TestCase):
    def test_trust_evidence(self) -> None:
        res = analyze_eeat(_Site.get().crawl)
        s = res["summary"]
        self.assertTrue(s["about_page"])
        self.assertFalse(s["contact_page"])
        self.assertGreaterEqual(s["articles_checked"], 6)
        self.assertEqual(s["articles_with_author"], 2)
        titles = _titles(res)
        self.assertIn("No Contact page linked on the site", titles)
        self.assertTrue(any("do not name an author" in t for t in titles))


class TestContentQuality(unittest.TestCase):
    def test_quality(self) -> None:
        res = analyze_content_quality(_Site.get().crawl)
        titles = _titles(res)
        self.assertIn("1 pair(s) of pages with nearly the same text under different titles", titles)
        self.assertIn("1 question heading(s) are not followed by a direct answer", titles)
        self.assertTrue(any("skip heading levels" in t for t in titles))
        self.assertIn("1 article(s) are short and have no lists, tables or images", titles)


class TestIntegration(unittest.TestCase):
    def test_audit_summary_and_gate(self) -> None:
        rep = _Site.get()
        st = rep.to_dict()["structure_summary"]
        for key in ("internal_links", "schema", "topical_authority", "crawl_budget", "eeat", "content_quality"):
            self.assertIn(key, st)
        self.assertEqual(rep.rejected_findings, [])
        gate = AuditGate(default_mode=ExecutionMode.DISCOVERY)
        for f in rep.findings:
            self.assertTrue(gate.evaluate_finding(f).allowed, f["finding_title"])

    def test_cli_structure_command(self) -> None:
        with _LocalFixtureServer(_routes()) as srv, tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "s.json"
            schema_dir = Path(tmp) / "schema"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = cli_main(["structure", "audit", srv.base_url + "/", "--allow-local-targets",
                                 "--schema-dir", str(schema_dir), "--format", "json", "--output", str(out)])
                md = Path(tmp) / "s.md"
                code2 = cli_main(["structure", "audit", srv.base_url + "/", "--allow-local-targets",
                                  "--only", "internal_links", "--format", "markdown", "--output", str(md)])
            data = json.loads(out.read_text(encoding="utf-8"))
            files = sorted(p.name for p in schema_dir.iterdir())
            md_text = md.read_text(encoding="utf-8")
        self.assertEqual((code, code2), (0, 0))
        self.assertIsInstance(data["checks"]["internal_links"]["links"], list)
        self.assertTrue(any(f.endswith("Organization.json") for f in files))
        self.assertIn("## Link suggestions", md_text)

    def test_gui_page(self) -> None:
        page = render_ui(token="t", version="9.9.9")
        for marker in ('id="pane-store"', 'id="pane-structure"', "navigator.clipboard", "v9.9.9", "#FFC734"):
            self.assertIn(marker, page)


if __name__ == "__main__":
    unittest.main()
