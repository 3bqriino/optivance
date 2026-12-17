"""v1.1 beta: AI discoverability (readiness) vs AI Tracker (observed citations)."""

from __future__ import annotations

import datetime as dt
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evals.benchmark_runner import _LocalFixtureServer
from optivance.__main__ import main as cli_main
from scripts.ai_visibility import ai_tracker as trk

ARTICLE = (
    "<!doctype html><html lang='en'><head><title>What is technical SEO?</title>"
    "<meta name='description' content='A plain guide to technical SEO.'>"
    "<script type='application/ld+json'>{\"@context\":\"https://schema.org\",\"@type\":\"Article\","
    "\"author\":{\"@type\":\"Person\",\"name\":\"Mona\"},\"datePublished\":\"2026-11-02\"}</script></head><body>"
    "<h1>Technical SEO</h1><p>" + ("Technical SEO makes pages easy to crawl, render and index. " * 12) + "</p>"
    "<h2>What is crawl budget?</h2><p>Crawl budget is the number of URLs a search engine will fetch from a site in a given time.</p>"
    "<ul><li>a</li></ul><a href='https://developers.google.com/search'>Google docs</a></body></html>"
)
NOSNIPPET = (
    "<!doctype html><html><head><title>Thin</title><meta name='robots' content='nosnippet'></head>"
    "<body><div id='app'></div></body></html>"
)


def _html(body: str) -> dict:
    return {"status": 200, "headers": {"Content-Type": "text/html; charset=utf-8"}, "body": body}


ROUTES = {
    "/robots.txt": {"status": 200, "headers": {"Content-Type": "text/plain"},
                    "body": "User-agent: OAI-SearchBot\nDisallow: /\n\nUser-agent: ChatGPT-User\nDisallow: /\n\nUser-agent: *\nAllow: /\n"},
    "/": _html("<html><head><title>Home</title></head><body><h1>Home</h1><a href='/guide/'>g</a><a href='/thin/'>t</a></body></html>"),
    "/guide/": _html(ARTICLE),
    "/thin/": _html(NOSNIPPET),
}


class TestDiscoverability(unittest.TestCase):
    def test_readiness_report_separates_engines_and_pages(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv, tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "d.json"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = cli_main(["geo", "discoverability", srv.base_url + "/", "--allow-local-targets",
                                 "--max-pages", "10", "--output", str(out)])
            self.assertEqual(code, 0)
            rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(rep["engines"]["chatgpt"]["status"], "blocked")
        self.assertEqual(rep["engines"]["gemini_and_ai_overviews"]["status"], "open")
        pages = {p["url"].rsplit("/", 2)[-2]: p for p in rep["pages"]}
        guide = pages["guide"]["checks"]
        self.assertTrue(guide["question_led_sections_with_direct_answers"])
        self.assertTrue(guide["cites_external_sources"])
        self.assertTrue(guide["date_signal"])
        thin = pages["thin"]["checks"]
        self.assertFalse(thin["snippets_allowed"])
        self.assertFalse(thin["content_in_raw_html"])
        self.assertEqual(rep["llms_txt"]["status"], "absent")
        self.assertIn("does not show whether they DO", rep["what_this_measures"])

    def test_visibility_without_tracker_is_not_observed(self) -> None:
        with _LocalFixtureServer(ROUTES) as srv, tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "v.json"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                cli_main(["geo", "visibility", srv.base_url + "/", "--allow-local-targets", "--output", str(out)])
            rep = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(rep["observed_presence"]["visibility_status"], "not_observed")
        self.assertIn("readiness_score", rep["readiness"])


RECENT = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)).isoformat()


def _obs(**kw) -> dict:
    base = {
        "prompt": "أفضل شركة تصميم مواقع في مصر",
        "platform": "chatgpt",
        "observed_at": RECENT,
        "answer_text": "من الشركات المعروفة Noor Studio و Rival",
        "cited_urls": ["https://rival.com/x", "https://www.noor.example/services/"],
        "evidence": {"type": "screenshot", "reference": "shots/p1-chatgpt.png"},
        "source_type": "manual_observation",
    }
    base.update(kw)
    return base


class TestTracker(unittest.TestCase):
    def test_record_requires_evidence_and_dedupes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "s.jsonl"
            res = trk.record_observations(store, [_obs(), _obs(), _obs(evidence={}), _obs(source_type="model_prediction")])
            self.assertEqual(res["accepted"], 1)
            self.assertEqual(res["duplicates_skipped"], 1)
            self.assertEqual(len(res["rejected"]), 2)
            self.assertEqual(len(trk.load_store(store)), 1)

    def test_report_computes_citation_from_urls_not_claims(self) -> None:
        old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=40)).isoformat()
        records = [
            _obs(),
            _obs(platform="gemini", cited_urls=[], cited_domains=["rival.com"], answer_text="Rival is good",
                 evidence={"type": "share_link", "reference": "https://g.co/x"}),
            _obs(observed_at=old, cited_urls=["https://rival.com/"], evidence={"type": "screenshot", "reference": "old.png"}),
        ]
        obs = [trk.validate_observation(r)[0] for r in records]
        rep = trk.build_tracker_report(obs, site="https://noor.example", brand_names=["Noor Studio"], competitors=["rival.com"])
        self.assertEqual(rep["overall"]["tests"], 2)
        self.assertEqual(rep["overall"]["tests_citing_site"], 1)
        self.assertEqual(rep["by_platform"]["chatgpt"]["current"]["citation_rate"], 1.0)
        self.assertEqual(rep["by_platform"]["chatgpt"]["previous"]["citation_rate"], 0.0)
        self.assertEqual(rep["by_platform"]["chatgpt"]["citation_rate_change"], 1.0)
        self.assertEqual(rep["by_platform"]["gemini"]["current"]["tests_citing_site"], 0)
        self.assertEqual(rep["overall"]["competitor_citations"], {"rival.com": 2})

    def test_api_runs_parse_citations_with_mock_transport(self) -> None:
        openai_resp = {"id": "resp_1", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": "Try Noor.", "annotations": [
                {"type": "url_citation", "url": "https://noor.example/a"}]}]}]}
        gemini_resp = {"candidates": [{"content": {"parts": [{"text": "See sources."}]},
                                       "groundingMetadata": {"groundingChunks": [
                                           {"web": {"uri": "https://vertexaisearch.cloud.google.com/r/1", "title": "noor.example"}}]}}]}
        import os
        os.environ["OPTIVANCE_OPENAI_API_KEY"] = "test-key"
        os.environ["OPTIVANCE_GEMINI_API_KEY"] = "test-key"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                o = trk.run_api_test(provider="openai", prompt="q", model="m", evidence_dir=tmp,
                                     transport=lambda u, h, b: openai_resp)
                g = trk.run_api_test(provider="gemini", prompt="q", model="m", transport=lambda u, h, b: gemini_resp)
                self.assertTrue(list(Path(tmp).glob("*.json")))
        finally:
            os.environ.pop("OPTIVANCE_OPENAI_API_KEY")
            os.environ.pop("OPTIVANCE_GEMINI_API_KEY")
        self.assertEqual(o["cited_urls"], ["https://noor.example/a"])
        self.assertEqual(o["evidence"]["type"], "api_response_sha256")
        obs = [trk.validate_observation(x)[0] for x in (o, g)]
        rep = trk.build_tracker_report(obs, site="noor.example")
        self.assertEqual(rep["overall"]["tests_citing_site"], 2)
        self.assertEqual(rep["verification"]["api_observations"], 2)


if __name__ == "__main__":
    unittest.main()
