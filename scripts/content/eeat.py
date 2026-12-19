"""E-E-A-T evidence: who is behind the site and its articles, and whether claims are sourced (stdlib only).

Reports observable trust evidence only: About/Contact/privacy/editorial pages, named authors and
author pages, declared dates, and links to outside sources. It never scores "expertise" itself and
does not claim E-E-A-T is a direct ranking factor.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import unquote, urlsplit

from scripts.audits.finding_builder import first_str, make_finding, nodes_of_type, ok_pages, utc_now_iso
from scripts.content.freshness import page_dates
from scripts.content.page_signals import ARTICLE_TYPES, is_article
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult

_REF = "https://developers.google.com/search/docs/fundamentals/creating-helpful-content"
_PATTERNS = {
    "about": re.compile(r"(^|/)(about|about-us|who-we-are|our-story|team|من-نحن|عن-|عنا|من_نحن)", re.I),
    "contact": re.compile(r"(^|/)(contact|contact-us|اتصل|تواصل)", re.I),
    "privacy": re.compile(r"(privacy|الخصوصيه|الخصوصية|سياسة-الخصوصية)", re.I),
    "editorial": re.compile(r"(editorial|methodology|how-we-test|review-policy|corrections|ownership|transparency|"
                            r"سياسة-التحرير|منهجية|التصحيحات)", re.I),
    "author_page": re.compile(r"(^|/)(author|authors|writer|team/|كاتب|الكاتب)/", re.I),
}
_ANCHORS = {
    "about": re.compile(r"^(about( us)?|who we are|our story|من نحن|عن(ا| الشركة| المدونة)?)$", re.I),
    "contact": re.compile(r"^(contact( us)?|get in touch|تواصل( معنا)?|اتصل بنا)$", re.I),
    "privacy": re.compile(r"(privacy|الخصوصية)", re.I),
}
_BYLINE = re.compile(r"(?:^|\s)(?i:by|written by|بقلم|كتب|كتبه|الكاتب)[:\s]+([A-Z\u0600-\u06FF][\w\u0600-\u06FF.\-]+(?:\s[A-Z\u0600-\u06FF][\w\u0600-\u06FF.\-]+){0,2})")
_SOCIAL = ("facebook.com", "twitter.com", "x.com", "instagram.com", "linkedin.com", "youtube.com", "tiktok.com",
           "t.me", "wa.me", "whatsapp.com", "pinterest.com", "threads.net", "behance.net")


def _author_of(page: CrawledPage) -> tuple[str | None, str | None]:
    for node in nodes_of_type(page, *ARTICLE_TYPES, "WebPage"):
        name = first_str(node.get("author"))
        if name:
            return name, "jsonld.author"
    ext = page.extracted
    assert ext is not None
    if ext.meta_author:
        return ext.meta_author, "meta:author"
    m = _BYLINE.search(ext.visible_text_sample[:600])
    if m:
        return m.group(1).strip(), "byline_text"
    return None, None


def _external_sources(url: str, page: CrawledPage) -> list[str]:
    host = urlsplit(url).netloc.lower().removeprefix("www.")
    out = []
    for link in page.extracted.links:  # type: ignore[union-attr]
        target = link.resolved_url or ""
        t_host = urlsplit(target).netloc.lower().removeprefix("www.")
        if t_host and t_host != host and not any(t_host == s or t_host.endswith("." + s) for s in _SOCIAL):
            out.append(target)
    return out


def analyze_eeat(crawl: CrawlResult, *, min_articles: int = 2) -> dict[str, Any]:
    """Return ``{"summary", "articles", "findings"}``."""
    now_iso = utc_now_iso()
    site: dict[str, list[str]] = {k: [] for k in _PATTERNS}
    for url, page in ok_pages(crawl):
        path = unquote(urlsplit(url).path).lower()
        for kind, pat in _PATTERNS.items():
            if pat.search(path) and url not in site[kind]:
                site[kind].append(url)
        host = urlsplit(url).netloc.lower()
        for link in page.extracted.links:  # type: ignore[union-attr]
            target = link.resolved_url or ""
            if urlsplit(target).netloc.lower() != host:
                continue
            t_path = unquote(urlsplit(target).path).lower()
            for kind, pat in _PATTERNS.items():
                hit = pat.search(t_path) or (kind in _ANCHORS and _ANCHORS[kind].search(link.anchor_text.strip()))
                if hit and target not in site[kind]:
                    site[kind].append(target)

    org_same_as = False
    for url, page in ok_pages(crawl):
        for node in nodes_of_type(page, "Organization", "Person", "LocalBusiness"):
            if node.get("sameAs"):
                org_same_as = True

    articles: list[dict[str, Any]] = []
    for url, page in ok_pages(crawl):
        if page.indexability != "indexable" or not is_article(url, page):
            continue
        author, src = _author_of(page)
        dates = page_dates(page)
        sources = _external_sources(url, page)
        author_link = bool(page.extracted.author_links) or any(  # type: ignore[union-attr]
            _PATTERNS["author_page"].search(unquote(urlsplit(link.resolved_url or "").path).lower() + "/")
            for link in page.extracted.links  # type: ignore[union-attr]
        )
        articles.append({
            "url": redact_url(url), "author": author, "author_source": src, "author_page_linked": author_link,
            "has_date": bool(dates["published"] or dates["modified"]), "external_sources": len(sources),
        })

    summary = {
        "about_page": bool(site["about"]),
        "contact_page": bool(site["contact"]),
        "privacy_page": bool(site["privacy"]),
        "editorial_policy_page": bool(site["editorial"]),
        "author_pages": len(site["author_page"]),
        "organization_sameAs": org_same_as,
        "articles_checked": len(articles),
        "articles_with_author": sum(1 for a in articles if a["author"]),
        "articles_with_date": sum(1 for a in articles if a["has_date"]),
        "articles_with_sources": sum(1 for a in articles if a["external_sources"]),
        "note": "Observable trust evidence only. Optivance does not judge expertise and does not check facts.",
    }
    findings: list[dict[str, Any]] = []
    if len(articles) < min_articles:
        return {"summary": summary, "articles": articles, "findings": findings}
    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="EAT", seq=seq, observed_at=now_iso, source_reference_url=_REF, **kw))

    missing_site = [k for k in ("about", "contact") if not site[k]]
    if missing_site:
        add(
            category="content_quality", affected_url="sitewide",
            title="No " + " or ".join(f"{k.title()} page" for k in missing_site) + " linked on the site",
            description="Readers (and quality raters) look for who runs a site and how to reach them. No such page was found or linked.",
            evidence_summary=f"Not found among crawled pages or internal links: {', '.join(missing_site)}.",
            measured_values={"missing": missing_site},
            recommendation="Add an About page (who you are, why you write about this) and a Contact page, and link both from the menu or footer.",
            verification_method="Re-crawl and confirm the pages exist and are linked sitewide.",
            severity="Low", confidence="Medium", impact="Medium", effort="Low",
            limitations=["Bounded crawl; pages linked only from uncrawled pages may exist."],
        )
    no_author = [a["url"] for a in articles if not a["author"]]
    if no_author:
        add(
            category="content_quality", affected_url="sitewide", affected_url_count=len(no_author),
            title=f"{len(no_author)} article(s) do not name an author",
            description="No author was found in Article markup, <meta name=\"author\"> or a visible byline.",
            evidence_summary=f"{len(no_author)} of {len(articles)} article(s) without a named author.",
            measured_values={"sample_urls": no_author[:12]},
            recommendation="Show the author's name on each article, link it to an author page with their background, and add author to the Article markup.",
            verification_method="Re-crawl and confirm each article names its author.",
            severity="Low", confidence="Medium", impact="Medium", effort="Low",
        )
    no_author_page = [a["url"] for a in articles if a["author"] and not a["author_page_linked"]]
    if no_author_page and not site["author_page"]:
        add(
            category="content_quality", affected_url="sitewide", affected_url_count=len(no_author_page),
            title="Authors are named but have no author page",
            description="An author page shows who the person is and why they can be trusted on the topic.",
            evidence_summary=f"{len(no_author_page)} article(s) name an author without linking an author page.",
            measured_values={"sample_urls": no_author_page[:12]},
            recommendation="Create an author page (bio, experience, profiles) and link the byline to it.",
            verification_method="Re-crawl and confirm bylines link to author pages.",
            severity="Informational", confidence="Medium", impact="Low", effort="Low",
        )
    no_sources = [a["url"] for a in articles if a["external_sources"] == 0]
    if no_sources and len(no_sources) >= max(2, len(articles) // 2):
        add(
            category="content_quality", affected_url="sitewide", affected_url_count=len(no_sources),
            title=f"{len(no_sources)} article(s) link to no outside source",
            description="Articles with claims, numbers or advice are easier to trust when they cite where the information comes from.",
            evidence_summary=f"{len(no_sources)} of {len(articles)} article(s) with 0 external non-social links.",
            measured_values={"sample_urls": no_sources[:12]},
            recommendation="Link to the original studies, documentation or data behind key claims.",
            verification_method="Re-crawl and confirm articles cite external sources where they make claims.",
            severity="Informational", confidence="Medium", impact="Low", effort="Medium",
            limitations=["Opinion or personal pieces may legitimately have no sources."],
        )
    return {"summary": summary, "articles": articles[:50], "findings": findings}
