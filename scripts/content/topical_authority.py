"""Topical authority map: main topics, sub-topics, hub pages, supporting-page links and topic gaps (stdlib only).

Topics come from the site's own titles, H1s and H2s (Arabic/English concept folding, brand words
removed). "Authority" here is structural only: how many pages cover a topic and how well they link
together. It is not a ranking prediction.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any
from urllib.parse import urlsplit

from scripts.audits.finding_builder import make_finding, utc_now_iso
from scripts.content.page_signals import (
    MODIFIER_WORDS, UTILITY_ROLES, brand_terms, content_pages, is_home, is_listing, page_role, topic_terms,
)
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult

_REF = "https://developers.google.com/search/docs/fundamentals/creating-helpful-content"
# Section words that appear in templates, not topics.
_H2_GENERIC = frozenset({
    "more", "related", "articles", "article", "posts", "saved", "share", "comments", "comment", "newsletter",
    "subscribe", "conclusion", "summary", "introduction", "contents", "table", "faq", "faqs", "questions",
    "read", "latest", "popular", "next", "previous", "comparisons", "sources", "references", "updates",
    "المزيد", "مقالات", "مقال", "المقالات", "ابحث", "بحث", "محفوظه", "محفوظة", "search", "مقالات ذات صلة", "الخلاصة", "الخلاصه", "المقدمة", "المقدمه", "المصادر", "تعليقات", "اشترك",
})


def _key(url: str) -> str:
    p = urlsplit(url)
    return f"{p.netloc.lower()}{p.path.rstrip('/') or '/'}"


def build_topic_map(crawl: CrawlResult, *, min_pages: int = 3) -> dict[str, Any]:
    """Return ``{"summary", "topics", "findings"}``."""
    now_iso = utc_now_iso()
    pages = {u: p for u, p in content_pages(crawl).items()
             if not is_home(u) and page_role(u, p) not in UTILITY_ROLES and not is_listing(u, p)}
    brand = brand_terms(crawl)
    core = {u: topic_terms(p, brand) for u, p in pages.items()}
    with_h2 = {u: topic_terms(p, brand, with_h2=True) for u, p in pages.items()}

    freq = Counter(t for ts in core.values() for t in ts)
    # H2 words shared by most pages come from the template (sidebars, "related articles"), not the topic.
    h2_freq = Counter(t for u in pages for t in with_h2[u] - core[u])
    template_h2 = {t for t, n in h2_freq.items() if pages and n / len(pages) >= 0.5}
    # Terms on (nearly) every page say nothing about topics.
    ceiling = max(min_pages, int(0.8 * len(pages)))
    candidates = sorted((t for t, n in freq.items() if min_pages <= n <= ceiling and len(t) >= 3 and t not in MODIFIER_WORDS
                         and not t.isdigit()),
                        key=lambda t: (-freq[t], t))
    assigned: dict[str, str] = {}
    clusters: dict[str, list[str]] = {}
    for term in candidates:
        members = sorted(u for u in pages if term in core[u] and u not in assigned)
        if len(members) >= min_pages:
            clusters[term] = members
            for u in members:
                assigned[u] = term

    outlinks = {u: {_key(e.target_url) for e in crawl.link_graph.outbound_internal.get(u, [])} for u in pages}
    topics: list[dict[str, Any]] = []
    for term, members in clusters.items():
        keys = {u: _key(u) for u in members}
        inbound_in = {u: sum(1 for v in members if v != u and keys[u] in outlinks[v]) for u in members}
        hub = max(members, key=lambda u: (sum(1 for v in members if v != u and keys[v] in outlinks[u]),
                                          crawl.link_graph.inbound_count(u), -len(u)))
        hub_links = sum(1 for v in members if v != hub and keys[v] in outlinks[hub])
        pairs = len(members) * (len(members) - 1)
        edges = sum(1 for u in members for v in members if u != v and keys[v] in outlinks[u])
        sub = Counter(t for u in members for t in with_h2[u] if t != term)
        min_sub = max(2, round(0.3 * len(members)))
        outside = [u for u in pages if u not in keys]
        outside_h2 = Counter(t for u in outside for t in with_h2[u] - core[u])
        local_template = {t for t, n in outside_h2.items() if outside and n / len(outside) >= 0.2}
        subtopics = [t for t, n in sub.most_common(20) if n >= min_sub and len(t) >= 4 and t not in _H2_GENERIC
                     and t not in template_h2 and t not in local_template and t not in MODIFIER_WORDS][:8]
        # Gap candidates: sub-topics discussed in H2s on 2+ pages that no page of the site has in its title/H1.
        gaps = [t for t in subtopics if not any(t in core[u] for u in pages)]
        topics.append({
            "topic": term,
            "pages": len(members),
            "hub": redact_url(hub),
            "hub_links_to_members": hub_links,
            "hub_coverage": round(hub_links / (len(members) - 1), 3),
            "link_density": round(edges / pairs, 3) if pairs else 0.0,
            "isolated_pages": [redact_url(u) for u in members if inbound_in[u] == 0 and u != hub],
            "subtopics": subtopics,
            "gap_candidates": gaps,
            "member_urls": [redact_url(u) for u in members[:25]],
        })
    topics.sort(key=lambda t: (-t["pages"], t["topic"]))

    summary = {
        "pages_mapped": len(pages),
        "topics": len(topics),
        "pages_in_a_topic": len(assigned),
        "rule": f"a topic is a title/H1 term shared by >= {min_pages} pages; hub = page linking to most of them",
        "note": "Structural view of your own content only; it does not predict rankings.",
    }
    findings: list[dict[str, Any]] = []
    seq = 0
    for t in topics:
        if t["pages"] < 4 or (t["hub_coverage"] >= 0.5 and not t["isolated_pages"]):
            continue  # small groups stay on the map without a finding
        seq += 1
        findings.append(make_finding(
            prefix="TOP", seq=seq, observed_at=now_iso,
            category="internal_linking",
            affected_url=t["hub"],
            affected_url_count=t["pages"],
            title=f"Topic \"{t['topic']}\": {t['pages']} pages are not tied together by a hub page",
            description=(
                f"{t['pages']} pages cover \"{t['topic']}\", but the strongest page links to only "
                f"{t['hub_links_to_members']} of the others"
                + (f" and {len(t['isolated_pages'])} get no link from the rest of the group." if t["isolated_pages"] else ".")
                + " A hub page that links to every supporting page makes the topic easy to follow."
            ),
            evidence_summary=f"hub coverage {t['hub_coverage']}, link density {t['link_density']}.",
            measured_values={k: t[k] for k in ("topic", "hub", "hub_coverage", "link_density", "isolated_pages", "member_urls")},
            recommendation=(
                f"Make {t['hub']} (or a new guide) the hub for \"{t['topic']}\": link it to every page in the group, "
                "and link each supporting page back to it."
            ),
            verification_method="Re-crawl and confirm the hub links to all pages in the topic.",
            source_reference_url=_REF,
            severity="Low",
            confidence="Medium",
            impact="Medium",
            effort="Medium",
        ))
    return {"summary": summary, "topics": topics[:30], "findings": findings}
