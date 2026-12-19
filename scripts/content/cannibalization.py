"""Keyword cannibalization: group pages that target the same topic, pick the page to keep and suggest
merge, redirect or re-targeting for the others (stdlib only).

Epistemic invariants:
- From the crawl alone a group is only a ``cannibalization_candidate`` (same topic in title/H1, same intent).
- Real cannibalization means several pages get impressions for the same queries. That needs the site
  owner's own Search Console data (``gsc_rows``: landing_page + query + impressions). Without it the
  finding says so, in plain words, and never claims confirmation.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Iterable
from urllib.parse import urlsplit

from scripts.audits.finding_builder import make_finding, ok_pages, utc_now_iso
from scripts.audits.pagination import page_position
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult
from scripts.search.arabic_seo import concept_terms
from scripts.search.keyword_research import _meaningful_tokens, classify_search_intent

_REF = "https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls"
_WORD = re.compile(r"[\w\u0600-\u06FF]{3,}")
_TITLE_SEP = re.compile(r"\s+[|\-\u2013\u2014:\u00b7]\s+")
# Words that name a page's role, not its topic.
_GENERIC = frozenset({
    "page", "pages", "home", "homepage", "about", "contact", "blog", "category", "tag", "archive", "archives",
    "news", "index", "welcome", "official", "site", "website",
    "صفحة", "صفحه", "الرئيسية", "الرئيسيه", "من", "نحن", "اتصل", "تواصل", "المدونة", "مدونة", "قسم", "ارشيف",
})

ACCOUNT_MESSAGE_EN = (
    "To confirm this, sign in to your Google Search Console account. Confirmation needs your site's real "
    "query data from Search Console, and the account is free. Optivance only reads it and never changes "
    "anything in your account. Until then this stays a candidate; it is never shown as confirmed."
)
ACCOUNT_MESSAGE_AR = (
    "عشان نأكد ده، لازم تدخل حسابك في Google Search Console. التأكيد محتاج بيانات الكلمات الحقيقية لموقعك "
    "من Search Console، والحساب مجاني. Optivance بتقرأ بس، ومش بتعدل أي حاجة في حسابك. "
    "لحد ما تدخل حسابك، ده هيفضل «مرشح» ومش هيتعرض على إنه مؤكد."
)


def _norm_url(url: str) -> str:
    p = urlsplit(url.strip())
    path = p.path.rstrip("/") or "/"
    return f"{p.netloc.lower().removeprefix('www.')}{path}" + (f"?{p.query}" if p.query else "")


def _terms(text: str) -> set[str]:
    return _meaningful_tokens(text.lower()) | concept_terms(text)


def _topic_terms(page: CrawledPage, brand: set[str]) -> set[str]:
    ext = page.extracted
    assert ext is not None
    title = (ext.title or "").strip()
    h1 = next((h.text.strip() for h in ext.headings if h.level == 1 and h.text.strip()), "")
    return {t for t in _terms(f"{title} {h1}") if t not in brand and t not in _GENERIC}


def brand_terms(crawl: CrawlResult) -> set[str]:
    """Site-name words to ignore: og:site_name, the home page's brand segment, and words in most titles."""
    brand: set[str] = set()
    titles: list[set[str]] = []
    for url, page in ok_pages(crawl):
        ext = page.extracted
        assert ext is not None
        site_name = ext.open_graph.get("og:site_name")
        if site_name:
            brand |= _terms(site_name)
        title = (ext.title or "").strip()
        titles.append(_terms(title))
        if urlsplit(url).path in {"", "/"} and title:
            segments = [seg for seg in _TITLE_SEP.split(title) if seg.strip()]
            brand |= _terms(min(segments, key=len) if len(segments) > 1 else title)
    # A title segment repeated on 2+ pages ("Topic | Brand") is the brand, not a topic.
    seg_counts: dict[str, int] = defaultdict(int)
    for url, page in ok_pages(crawl):
        segs = [x.strip().casefold() for x in _TITLE_SEP.split((page.extracted.title or "").strip()) if x.strip()]  # type: ignore[union-attr]
        if len(segs) > 1:
            for seg in set(segs):
                seg_counts[seg] += 1
    for seg, n in seg_counts.items():
        if n >= 2:
            brand |= _terms(seg)
    if len(titles) >= 5:
        counts: dict[str, int] = defaultdict(int)
        for ts in titles:
            for t in ts:
                counts[t] += 1
        brand |= {t for t, n in counts.items() if n / len(titles) >= 0.6}
    return brand


def _body_terms(page: CrawledPage) -> set[str]:
    ext = page.extracted
    return set(_WORD.findall((ext.visible_text_sample if ext else "").casefold()))


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if (a or b) else 0.0


class _DSU:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _shared_queries(group: list[str], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    members = {_norm_url(u): u for u in group}
    by_query: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in rows:
        page = str(r.get("landing_page") or r.get("page") or "")
        query = str(r.get("query") or "").strip()
        if not page or not query:
            continue
        key = _norm_url(page)
        if key in members:
            try:
                imp = int(float(r.get("impressions") or 0))
            except (TypeError, ValueError):
                imp = 0
            by_query[query.casefold()][members[key]] += imp
    shared = []
    for q, pages in by_query.items():
        hit = {u: n for u, n in pages.items() if n > 0}
        if len(hit) >= 2:
            shared.append({"query": q, "impressions_by_page": {redact_url(u): n for u, n in sorted(hit.items())},
                           "total_impressions": sum(hit.values())})
    shared.sort(key=lambda s: (-s["total_impressions"], s["query"]))
    return shared


def analyze_cannibalization(
    crawl: CrawlResult,
    *,
    gsc_rows: Iterable[dict[str, Any]] | None = None,
    gsc_source: str = "user_export",
    min_topic_similarity: float = 0.6,
) -> dict[str, Any]:
    """Return ``{"summary": {...}, "groups": [...], "findings": [...]}``.

    ``gsc_rows``: Search Console rows with ``landing_page`` (or ``page``), ``query`` and ``impressions``,
    from the owner's own account (API snapshot or export). ``gsc_source``: "gsc_api" or "user_export".
    """
    now_iso = utc_now_iso()
    rows = list(gsc_rows) if gsc_rows is not None else None
    pages: dict[str, CrawledPage] = {}
    for url, page in ok_pages(crawl):
        if page.indexability != "indexable" or urlsplit(url).query or page_position(url):
            continue
        if urlsplit(url).path in {"", "/"}:
            continue  # the home page covers the whole site by design
        pages[url] = page

    brand = brand_terms(crawl)
    topic = {u: _topic_terms(p, brand) for u, p in pages.items()}
    intent = {}
    for u, p in pages.items():
        ext = p.extracted
        assert ext is not None
        h1 = next((h.text.strip() for h in ext.headings if h.level == 1 and h.text.strip()), "")
        intent[u] = classify_search_intent(h1 or ext.title or u).intent

    dsu = _DSU()
    pair_sim: dict[tuple[str, str], float] = {}
    urls = sorted(pages)
    for i, a in enumerate(urls):
        if len(topic[a]) < 2:
            continue
        for b in urls[i + 1 :]:
            if len(topic[b]) < 2:
                continue
            if intent[a] != intent[b] and "unknown" not in {intent[a], intent[b]}:
                continue
            sim = _jaccard(topic[a], topic[b])
            # Pages of one series ("best AI for coding" / "best AI for writing") each keep a topic word of
            # their own; they only compete when one topic contains the other or they nearly match.
            nested = not (topic[a] - topic[b]) or not (topic[b] - topic[a])
            if sim >= min_topic_similarity and len(topic[a] & topic[b]) >= 2 and (nested or sim >= 0.8):
                dsu.union(a, b)
                pair_sim[(a, b)] = sim

    clusters: dict[str, list[str]] = defaultdict(list)
    for u in {x for pair in pair_sim for x in pair}:
        clusters[dsu.find(u)].append(u)

    groups: list[dict[str, Any]] = []
    for members in clusters.values():
        members.sort()

        def strength(u: str) -> tuple[int, int, int]:
            ext = pages[u].extracted
            return (crawl.link_graph.inbound_count(u), ext.visible_text_word_count if ext else 0, -len(u))

        primary = max(members, key=strength)
        body_p = _body_terms(pages[primary])
        suggestions = []
        for u in members:
            if u == primary:
                continue
            t_sim = _jaccard(topic[u], topic[primary])
            b_sim = _jaccard(_body_terms(pages[u]), body_p)
            same_hash = pages[u].content_hash is not None and pages[u].content_hash == pages[primary].content_hash
            if same_hash or b_sim >= 0.8:
                action, why = "redirect", "Nearly the same content: 301-redirect this URL to the page to keep."
            elif t_sim >= 0.75 and b_sim >= 0.4:
                action, why = "merge", "Same topic with overlapping content: move its unique parts into the page to keep, then 301-redirect."
            else:
                unique = sorted(topic[u] - topic[primary])[:6]
                action = "retarget"
                why = "Different enough to keep: give it its own angle and keyword" + (
                    f" (its unique terms: {', '.join(unique)})." if unique else "."
                )
            suggestions.append({
                "url": redact_url(u), "action": action, "reason": why,
                "topic_similarity": round(t_sim, 3), "text_similarity": round(b_sim, 3),
                "inbound_internal_links": crawl.link_graph.inbound_count(u),
            })
        shared = _shared_queries(members, rows) if rows is not None else []
        status = "needs_search_console" if rows is None else ("confirmed" if shared else "not_confirmed")
        groups.append({
            "keep": redact_url(primary),
            "keep_reason": "Most inbound internal links, then most content.",
            "pages": [redact_url(u) for u in members],
            "shared_terms": sorted(set.intersection(*(topic[u] for u in members)))[:12],
            "suggestions": suggestions,
            "status": status,
            "shared_queries": shared[:10],
        })
    groups.sort(key=lambda g: (-len(g["pages"]), g["keep"]))

    summary: dict[str, Any] = {
        "pages_compared": len(pages),
        "candidate_groups": len(groups),
        "confirmed_groups": sum(1 for g in groups if g["status"] == "confirmed"),
        "search_console_data": "not_provided" if rows is None else f"{len(rows)} rows ({gsc_source})",
        "account_message": None if rows is not None else {"en": ACCOUNT_MESSAGE_EN, "ar": ACCOUNT_MESSAGE_AR},
        "note": "Groups come from title/H1 topic overlap and matching search intent. Only Search Console query data can confirm them.",
    }

    findings: list[dict[str, Any]] = []
    for seq, g in enumerate(groups, start=1):
        confirmed = g["status"] == "confirmed"
        not_confirmed = g["status"] == "not_confirmed"
        actions = ", ".join(f"{s['action']} {s['url']}" for s in g["suggestions"][:4])
        limitations = [] if rows is not None else [ACCOUNT_MESSAGE_EN]
        if not_confirmed:
            limitations.append("Search Console data was provided and shows no query shared by these pages.")
        findings.append(make_finding(
            prefix="CNB",
            seq=seq,
            category="content_quality",
            affected_url=g["keep"],
            affected_url_count=len(g["pages"]),
            title=(
                f"Keyword cannibalization confirmed across {len(g['pages'])} pages" if confirmed
                else f"{len(g['pages'])} pages target the same topic (cannibalization_candidate)"
            ),
            description=(
                ("Search Console shows these pages getting impressions for the same queries, so they compete. "
                 if confirmed else
                 "These pages share the same main topic and search intent, so they may compete for the same searches. ")
                + f"Suggested page to keep: {g['keep']}."
            ),
            evidence_summary=(
                f"{len(g['shared_queries'])} shared query(ies) in Search Console." if confirmed
                else f"Shared topic terms: {', '.join(g['shared_terms'][:6]) or '-'}."
            ),
            measured_values={
                "label": "confirmed" if confirmed else "cannibalization_candidate",
                "status": g["status"],
                "pages": g["pages"],
                "keep": g["keep"],
                "suggestions": g["suggestions"],
                "shared_queries": g["shared_queries"][:5],
            },
            recommendation=f"Keep {g['keep']} as the main page. Suggested: {actions}.",
            verification_method=(
                "After the change, re-check Search Console: each query should show one main page."
                if rows is not None else
                "Sign in to Search Console and check whether these pages get impressions for the same queries."
            ),
            observed_at=now_iso,
            source_reference_url=_REF,
            evidence_source=gsc_source if confirmed else "direct_http",
            severity="Medium" if not not_confirmed else "Informational",
            confidence="High" if confirmed else ("Low" if not_confirmed else "Medium"),
            impact="Medium",
            effort="Medium",
            risk="Medium",
            limitations=limitations,
        ))

    return {"summary": summary, "groups": groups, "findings": findings}
