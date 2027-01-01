"""Schema generator: suggests the right structured-data type per page and writes copy-ready JSON-LD,
then checks it against the documented required properties (stdlib only).

Values come only from the page itself (title, H1, meta description, og:image, declared dates and
authors, breadcrumbs from crawled parent pages). Anything the page does not show is left as an
explicit ``FILL_IN: ...`` placeholder and listed in ``fill_in``; nothing is invented.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from scripts.audits.finding_builder import first_str, nodes_of_type, ok_pages
from scripts.audits.structured_data import DOCUMENTED_REQUIRED_PROPERTIES
from scripts.content.freshness import page_dates
from scripts.content.page_signals import h1_text, is_article, is_home, page_role
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult
from scripts.search.competitor_deep import _QUESTION_RE, _schema_types

FILL = "FILL_IN"
_TITLE_SEPS = (" | ", " - ", " – ", " — ")
_HOME_WORDS = frozenset({"home", "homepage", "home page", "welcome", "الرئيسية", "الصفحة الرئيسية", "مرحبا"})


def _clean_title(title: str) -> str:
    for sep in _TITLE_SEPS:
        if sep in title:
            return max(title.split(sep), key=len).strip()
    return title.strip()


def _site_name(crawl: CrawlResult) -> str | None:
    for url, page in ok_pages(crawl):
        name = page.extracted.open_graph.get("og:site_name") if page.extracted else None
        if name:
            return name.strip()
    for url, page in ok_pages(crawl):
        if is_home(url) and page.extracted and page.extracted.title:
            title = page.extracted.title
            for sep in _TITLE_SEPS:
                if sep in title:
                    parts = [p.strip() for p in title.split(sep) if p.strip()]
                    named = [p for p in parts if p.casefold() not in _HOME_WORDS]
                    return min(named or parts, key=len)
            return title.strip()
    return None


def _author(page: CrawledPage) -> str | None:
    for node in nodes_of_type(page, "Article", "BlogPosting", "NewsArticle", "TechArticle", "WebPage"):
        name = first_str(node.get("author"))
        if name:
            return name
    return page.extracted.meta_author if page.extracted else None


def _origin(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def _breadcrumbs(url: str, crawl: CrawlResult) -> list[dict[str, Any]]:
    parts = urlsplit(url)
    segs = [s for s in parts.path.split("/") if s]
    if not segs:
        return []
    items: list[dict[str, Any]] = []
    trail = ["/"] + ["/" + "/".join(segs[: i + 1]) for i in range(len(segs))]
    for path in trail:
        cand = [urlunsplit((parts.scheme, parts.netloc, p, "", "")) for p in (path, path.rstrip("/") + "/")]
        page = next((crawl.pages[c] for c in cand if c in crawl.pages and crawl.pages[c].http_status == 200), None)
        if page is None or page.extracted is None:
            continue
        name = h1_text(page) or _clean_title(page.extracted.title or "")
        if name:
            items.append({"name": name[:80], "item": page.final_url or cand[0]})
    if len(items) < 2:
        return []
    return [{"@type": "ListItem", "position": i, "name": it["name"], "item": it["item"]}
            for i, it in enumerate(items, start=1)]


def _missing_required(node: dict[str, Any]) -> list[str]:
    req = DOCUMENTED_REQUIRED_PROPERTIES.get(str(node.get("@type")), ())
    return [p for p in req if not node.get(p) or (isinstance(node.get(p), str) and node[p].startswith(FILL))]


def _suggest(url: str, page: CrawledPage, crawl: CrawlResult, site_name: str | None) -> list[dict[str, Any]]:
    ext = page.extracted
    assert ext is not None
    existing = {t.lower() for t in _schema_types(page)}
    role = page_role(url, page)
    title = _clean_title(ext.title or "") or h1_text(page)
    desc = ext.meta_descriptions[0].strip() if ext.meta_descriptions else None
    image = ext.open_graph.get("og:image")
    out: list[dict[str, Any]] = []

    def node(schema_type: str, data: dict[str, Any], fill: list[str], why: str) -> None:
        doc = {"@context": "https://schema.org", "@type": schema_type, **data}
        out.append({"type": schema_type, "reason": why, "jsonld": doc, "fill_in": fill,
                    "missing_required": _missing_required(doc)})

    if is_home(url):
        if "organization" not in existing and not existing & {"localbusiness", "corporation"}:
            fill = [] if site_name else ["name"]
            node("Organization", {"name": site_name or f"{FILL}: your organization name", "url": _origin(url) + "/",
                                  "logo": f"{FILL}: absolute URL of your logo (at least 112x112 px)",
                                  "sameAs": [f"{FILL}: your official social profile URLs"]},
                 fill + ["logo", "sameAs"], "The home page should say who runs the site.")
        if "website" not in existing:
            node("WebSite", {"name": site_name or f"{FILL}: site name", "url": _origin(url) + "/"},
                 [] if site_name else ["name"], "Tells search engines the site's name.")
    elif is_article(url, page) and not existing & {"article", "blogposting", "newsarticle", "techarticle"}:
        dates = page_dates(page)
        author = _author(page)
        data: dict[str, Any] = {"headline": (h1_text(page) or title)[:110], "mainEntityOfPage": url}
        fill: list[str] = []
        data["image"] = image or f"{FILL}: main image URL"
        if not image:
            fill.append("image")
        if dates["published"]:
            data["datePublished"] = dates["published"][0].isoformat()
        else:
            data["datePublished"] = f"{FILL}: publish date (YYYY-MM-DD)"
            fill.append("datePublished")
        if dates["modified"]:
            data["dateModified"] = dates["modified"][0].isoformat()
        data["author"] = {"@type": "Person", "name": author or f"{FILL}: author's name",
                          "url": f"{FILL}: author page URL"}
        fill += (["author.name"] if not author else []) + ["author.url"]
        if site_name:
            data["publisher"] = {"@type": "Organization", "name": site_name}
        node("BlogPosting", data, fill, "Article page without Article/BlogPosting markup.")
    elif role == "product" and "product" not in existing:
        node("Product", {"name": h1_text(page) or title, "description": desc or f"{FILL}: product description",
                         "image": image or f"{FILL}: product image URL",
                         "offers": {"@type": "Offer", "price": f"{FILL}: price", "priceCurrency": f"{FILL}: e.g. EGP",
                                    "availability": "https://schema.org/InStock"}},
             (["description"] if not desc else []) + (["image"] if not image else [])
             + ["offers.price", "offers.priceCurrency", "offers.availability (check)"],
             "Product page without Product markup.")
    elif role == "faq" and "faqpage" not in existing:
        qa = [(h, lead) for lvl, h, lead in ext.heading_sections if _QUESTION_RE.search(h.strip()) and len(lead.split()) >= 5]
        if len(qa) >= 2:
            node("FAQPage", {"mainEntity": [{"@type": "Question", "name": q[:200],
                                             "acceptedAnswer": {"@type": "Answer", "text": a[:500]}} for q, a in qa[:10]]},
                 [], "Question headings with answers. Google now shows FAQ rich results mainly for government and health sites.")
    elif role == "about" and "aboutpage" not in existing:
        node("AboutPage", {"name": title, "url": url}, [], "About page.")
    elif role == "contact" and "contactpage" not in existing:
        node("ContactPage", {"name": title, "url": url}, [], "Contact page.")

    if not is_home(url) and "breadcrumblist" not in existing:
        crumbs = _breadcrumbs(url, crawl)
        if crumbs:
            node("BreadcrumbList", {"itemListElement": crumbs}, [], "Shows the page's place in the site in search results.")
    return out


def generate_schema(crawl: CrawlResult, *, max_pages: int = 60) -> dict[str, Any]:
    """Return ``{"summary", "suggestions"}``; each suggestion holds copy-ready JSON-LD."""
    site_name = _site_name(crawl)
    suggestions: list[dict[str, Any]] = []
    for url, page in ok_pages(crawl):
        if page.indexability != "indexable" or urlsplit(url).query:
            continue
        for s in _suggest(url, page, crawl, site_name):
            s["jsonld_text"] = json.dumps(s["jsonld"], ensure_ascii=False, indent=2)
            suggestions.append({"url": redact_url(url), **s})
        if len({s["url"] for s in suggestions}) >= max_pages:
            break
    by_type: dict[str, int] = {}
    for s in suggestions:
        by_type[s["type"]] = by_type.get(s["type"], 0) + 1
    summary = {
        "pages_with_suggestions": len({s["url"] for s in suggestions}),
        "suggestions": len(suggestions),
        "by_type": dict(sorted(by_type.items())),
        "ready_without_edits": sum(1 for s in suggestions if not s["fill_in"]),
        "note": (
            "Values are copied from the page only. FILL_IN fields must be completed by you; "
            "markup must match what visitors see on the page."
        ),
    }
    return {"summary": summary, "suggestions": suggestions}
