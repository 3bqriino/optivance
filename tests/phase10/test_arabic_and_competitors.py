"""v1.1 beta: Arabic query intelligence and deep competitor analysis."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evals.benchmark_runner import _LocalFixtureServer
from optivance.__main__ import main as cli_main
from scripts.search.arabic_seo import (
    analyze_arabic_queries,
    classify_need,
    concept_terms,
    detect_dialect,
    fold_arabic,
    group_queries_by_meaning,
    profile_query,
)


def _page(title: str, body: str = "", lang: str = "ar") -> dict:
    return {
        "status": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": f"<!doctype html><html lang='{lang}'><head><title>{title}</title></head><body>{body}</body></html>",
    }


ROBOTS = {"status": 200, "headers": {"Content-Type": "text/plain"}, "body": "User-agent: *\nAllow: /\n"}


class TestArabicNormalization(unittest.TestCase):
    def test_hamza_taa_and_alef_maqsura_fold(self) -> None:
        self.assertEqual(fold_arabic("أفضل شركة"), fold_arabic("افضل شركه"))
        self.assertEqual(fold_arabic("إنشاء مستشفى"), fold_arabic("انشاء مستشفي"))
        self.assertEqual(fold_arabic("مُبَرْمِجـــين ٢٠٢٦"), "مبرمجين 2026")

    def test_seo_in_arabic_and_english_is_one_concept(self) -> None:
        self.assertEqual(concept_terms("SEO"), concept_terms("سيو"))
        self.assertEqual(concept_terms("تحسين محركات البحث"), {"seo"})
        self.assertEqual(concept_terms("المواقع"), concept_terms("موقع"))

    def test_loanwords_survive_stemming(self) -> None:
        self.assertIn("~لابتوب", profile_query("لابتوب بكام").signature)
        self.assertIn("~ايفون", profile_query("شراء ايفون").signature)


class TestDialectAndNeed(unittest.TestCase):
    def test_dialects(self) -> None:
        self.assertEqual(detect_dialect("عايز حد يعمل لي موقع")["dialect"], "egyptian")
        self.assertEqual(detect_dialect("ابغى شركة تصميم مواقع")["dialect"], "gulf")
        self.assertEqual(detect_dialect("كيف أختار شركة تصميم مواقع")["dialect"], "msa")
        self.assertEqual(detect_dialect("web design agency")["dialect"], "not_arabic")

    def test_needs(self) -> None:
        self.assertEqual(classify_need("شركة تصميم موقع")["need"], "service")
        self.assertEqual(classify_need("حد يعمل موقع إلكتروني")["need"], "service")
        self.assertEqual(classify_need("ازاي اعمل موقع ووردبريس")["need"], "information")
        self.assertEqual(classify_need("تعلم تصميم المواقع")["need"], "information")
        self.assertEqual(classify_need("لابتوب بكام")["need"], "product")
        self.assertEqual(classify_need("ابغى شركة تصميم مواقع في الرياض")["mapped_intent"], "local")
        self.assertEqual(classify_need("أفضل شركة تعمل موقع")["mapped_intent"], "commercial_investigation")


class TestMeaningGroups(unittest.TestCase):
    def test_users_three_examples_share_one_group(self) -> None:
        res = group_queries_by_meaning(["شركة تصميم موقع", "أفضل شركة تعمل موقع", "حد يعمل موقع إلكتروني",
                                        "ازاي اعمل موقع ووردبريس", "لابتوب بكام"])
        groups = [{m["query"] for m in g["members"]} for g in res["groups"]]
        self.assertIn({"شركة تصميم موقع", "أفضل شركة تعمل موقع", "حد يعمل موقع إلكتروني"}, groups)
        # The do-it-yourself question stays out of the hiring group.
        self.assertIn("ازاي اعمل موقع ووردبريس", res["ungrouped_queries"])

    def test_spelling_variants_are_reported(self) -> None:
        res = analyze_arabic_queries(["شركة سيو", "شركه سيو"])
        self.assertEqual(len(res["spelling_variants"]), 1)

    def test_cli_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "a.md"
            with redirect_stdout(io.StringIO()):
                code = cli_main(["keywords", "arabic", "--query", "شركة تصميم موقع", "--query", "حد يعمل موقع",
                                 "--format", "markdown", "--output", str(out)])
            self.assertEqual(code, 0)
            self.assertIn("ARG-0001", out.read_text(encoding="utf-8"))


TARGET = {
    "/robots.txt": ROBOTS,
    "/": _page("شركة نور للبرمجة", "<h1>شركة نور</h1><a href='/services/'>خدمات</a><a href='/blog/seo-tips/'>مقال</a>"),
    "/services/": _page("خدمات تصميم المواقع", "<h1>تصميم مواقع</h1><h2>تصميم متجر</h2><p>نص</p>"),
    "/blog/seo-tips/": _page("نصائح سيو", "<h1>نصائح SEO</h1><h2>سرعة الموقع</h2>"),
}
COMPETITOR = {
    "/robots.txt": ROBOTS,
    "/": _page("وكالة رقمية", "<h1>وكالة</h1><a href='/pricing/'>الأسعار</a><a href='/services/app/'>تطبيقات</a>"
                               "<a href='/faq/'>اسئلة</a><a href='/services/'>خدمات</a>"),
    "/services/": _page("خدمات", "<h1>خدماتنا</h1><a href='/services/app/'>app</a><a href='/pricing/'>p</a>"),
    "/services/app/": _page("تصميم تطبيقات الموبايل", "<h1>تطبيق موبايل لشركتك</h1><h2>كم تكلفة تطبيق الجوال؟</h2>"
                                                      "<p>تبدأ التكلفة من مبلغ واضح حسب عدد الشاشات.</p>"
                                                      "<h2>استضافة السيرفر</h2><p>نص</p>"),
    "/pricing/": _page("أسعار الباقات", "<h1>الباقات</h1><table><tr><td>1</td></tr></table>"),
    "/faq/": _page("الأسئلة الشائعة", "<h1>أسئلة</h1><h2>هل تقدمون استضافة؟</h2><p>نعم نقدم استضافة سريعة.</p>"),
}


class TestDeepCompetitors(unittest.TestCase):
    def _run(self, *extra: str) -> dict:
        with _LocalFixtureServer(TARGET) as t, _LocalFixtureServer(COMPETITOR) as c, tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "c.json"
            args = ["competitors", "deep", "--domain", t.base_url + "/", "--competitor", c.base_url + "/",
                    "--allow-local-targets", "--max-pages", "10", "--output", str(out)]
            rank_args: list[str] = []
            if "rankings" in extra:
                rp = Path(tmp) / "r.csv"
                rp.write_text(
                    "keyword,url,position,source,search_volume\n"
                    f"تصميم تطبيقات,{c.base_url}/services/app/,3,manual_serp_check,320\n"
                    f"تصميم تطبيقات,{t.base_url}/services/,45,gsc_export,\n"
                    f"اسعار تصميم مواقع,{c.base_url}/pricing/,5,,\n",
                    encoding="utf-8",
                )
                rank_args = ["--rankings", str(rp)]
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                code = cli_main([*args, *rank_args])
            self.assertEqual(code, 0)
            return json.loads(out.read_text(encoding="utf-8"))

    def test_gaps_without_rankings_make_no_ranking_claims(self) -> None:
        rep = self._run()
        self.assertEqual(rep["ranking_gaps"]["status"], "not_available")
        self.assertEqual(rep["ranking_gaps"]["keyword_gaps"], [])
        gap_terms = {g["term"] for g in rep["topic_gaps"]}
        self.assertIn("mobile_app", gap_terms)
        self.assertIn("hosting", gap_terms)
        self.assertNotIn("seo", gap_terms)  # target covers SEO (in Arabic and English)
        types = {g["page_type"] for g in rep["page_type_gaps"]}
        self.assertIn("pricing", types)
        self.assertIn("faq", types)
        self.assertTrue(rep["content_opportunities"])
        self.assertTrue(rep["competitors"][0]["internal_link_hubs"])

    def test_rankings_dataset_needs_sources(self) -> None:
        rep = self._run("rankings")
        rg = rep["ranking_gaps"]
        self.assertEqual(rg["status"], "computed_from_supplied_dataset")
        self.assertEqual(len(rg["rows_rejected"]), 1)
        self.assertIn("missing_source", rg["rows_rejected"][0]["reason"])
        gap = rg["keyword_gaps"][0]
        self.assertEqual(gap["target_position"], 45.0)
        self.assertEqual(gap["search_volume"], 320)
        self.assertEqual(gap["search_volume_source"], "manual_serp_check")


if __name__ == "__main__":
    unittest.main()
