"""JavaScript pages: find pages that look empty without JavaScript, and compare raw HTML with a rendered copy.

Optivance does not run a browser on remote sites: Chromium resolves DNS itself, which would bypass the
tool's network protection. Instead you save the rendered page from your own browser and the two versions
are compared. No page script is executed.
"""

from __future__ import annotations

from typing import Any

from scripts.audits.finding_builder import ok_pages
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult
from scripts.rendering.render_page import compare_raw_and_rendered_dom

HOW_TO_EN = ("In Chrome or Edge: open the page, press F12, open Elements, right-click the <html> line, choose Copy > Copy "
             "outerHTML, and save it to a file. Pass that file with --rendered.")
HOW_TO_AR = ("في Chrome أو Edge: افتح الصفحة، اضغط F12، افتح Elements، كليك يمين على سطر <html>، واختار Copy ثم Copy outerHTML، "
             "واحفظه في ملف، واديه للأداة بـ --rendered.")
_MEANING = {
    "title_js_modified": "The title is different after JavaScript runs.",
    "canonical_js_modified": "JavaScript changes the canonical. Google may see two conflicting values.",
    "meta_robots_js_modified": "JavaScript changes the robots tag. If raw HTML says noindex, Google may never run the script.",
    "h1_js_modified": "The main heading depends on JavaScript.",
    "links_js_injected": "Some links exist only after JavaScript. Most AI crawlers do not run it and will miss them.",
    "structured_data_js_injected": "Structured data is added by JavaScript.",
    "main_content_js_rendered": "Most of the text appears only after JavaScript. Most AI crawlers will see an almost empty page.",
}


def find_js_dependent_pages(crawl: CrawlResult, *, max_words: int = 50) -> list[dict[str, Any]]:
    """Pages whose raw HTML has almost no text, no H1 and hardly any links: likely rendered by JavaScript."""
    out = []
    for url, page in ok_pages(crawl):
        ext = page.extracted
        assert ext is not None
        has_h1 = any(h.level == 1 and h.text.strip() for h in ext.headings)
        if ext.visible_text_word_count < max_words and not has_h1 and len(ext.links) < 5:
            out.append({"url": redact_url(url), "words_in_raw_html": ext.visible_text_word_count, "links": len(ext.links)})
    return out


def compare_rendered(raw_html: bytes | str, rendered_html: bytes | str, *, url: str) -> dict[str, Any]:
    c = compare_raw_and_rendered_dom(raw_html, rendered_html, url=url)
    return {**c.to_dict(), "raw_title": c.raw_title, "rendered_title": c.rendered_title,
            "raw_canonical": c.raw_canonical, "rendered_canonical": c.rendered_canonical,
            "findings": [_MEANING[s] for s in c.js_dependent_signals],
            "verdict": "depends_on_javascript" if c.js_dependent_signals else "same_without_javascript"}
