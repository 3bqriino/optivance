"""Shared page signals for v1.3 modules: page role, article detection, topic terms and body words (stdlib only)."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from scripts.audits.finding_builder import nodes_of_type, ok_pages
from scripts.audits.pagination import page_position
from scripts.content.cannibalization import _GENERIC, _terms, brand_terms
from scripts.crawler.crawl_site import CrawledPage, CrawlResult
from scripts.search.arabic_seo import fold_arabic
from scripts.search.competitor_deep import _schema_types, classify_page_type

ARTICLE_TYPES = ("Article", "BlogPosting", "NewsArticle", "TechArticle", "Report", "HowTo")
UTILITY_ROLES = frozenset({"home", "about", "contact", "legal", "careers"})
# Descriptive words that never name a topic on their own.
MODIFIER_WORDS = frozenset({
    "best", "top", "new", "free", "large", "small", "big", "guide", "review", "reviews", "complete", "ultimate",
    "vs", "versus", "how", "what", "why", "list", "tips", "ideas", "easy", "simple", "full", "latest", "update",
    "افضل", "أفضل", "احسن", "أحسن", "دليل", "شرح", "مجاني", "مجانا", "جديد", "كامل", "اهم", "أهم", "طريقه", "طريقة",
})
# Listing pages (categories, tags, date archives) collect content rather than carry it.
LISTING_ROLES = frozenset({"category"})
_DATE_ARCHIVE = re.compile(r"^/\d{4}(/\d{1,2}){0,2}/?$")
_LANG_ROOT = re.compile(r"^/[a-z]{2}(?:-[a-z]{2,4})?/?$", re.I)
_LISTING_SEGMENTS = frozenset({
    "blog", "news", "articles", "posts", "archive", "archives", "series", "desks", "desk", "tag", "tags",
    "category", "categories", "topics", "topic", "page", "authors", "مدونه", "مدونة", "مقالات", "ارشيف", "أرشيف",
})
_WORD = re.compile(r"[\w\u0600-\u06FF]{3,}")


def is_home(url: str) -> bool:
    """Site root or a language root such as /ar/ or /en-us/."""
    path = urlsplit(url).path
    return path in {"", "/"} or bool(_LANG_ROOT.match(path))


def page_lang(page: CrawledPage) -> str:
    ext = page.extracted
    return ((ext.html_lang or "") if ext else "").split("-")[0].lower()


def page_role(url: str, page: CrawledPage) -> str:
    ext = page.extracted
    title = (ext.title or "") if ext else ""
    return classify_page_type(url, title, _schema_types(page), is_root=is_home(url))


def is_listing(url: str, page: CrawledPage) -> bool:
    """Category/tag/date archives and section indexes (/blog/, /desks/x/, /series/)."""
    path = urlsplit(url).path
    if page_role(url, page) in LISTING_ROLES or _DATE_ARCHIVE.match(path):
        return True
    segs = [x for x in path.lower().split("/") if x and not _LANG_ROOT.match("/" + x)]
    if segs and (segs[-1] in _LISTING_SEGMENTS or (len(segs) >= 2 and segs[-2] in _LISTING_SEGMENTS - {"blog", "news", "articles", "posts"})):
        return True
    # Link density is deliberately not used: sitewide menus and footers make every page look link-dense.
    return False


def is_article(url: str, page: CrawledPage) -> bool:
    ext = page.extracted
    if ext is None:
        return False
    if is_home(url) or is_listing(url, page):
        return False  # an index page may embed BlogPosting entries for its list, it is still a listing
    if nodes_of_type(page, *ARTICLE_TYPES) or "article:published_time" in ext.meta_dates:
        return True
    # Path alone ("/blog/...") also matches policy pages, so a declared date is required too.
    return (page_role(url, page) in {"blog_post", "guide"} and ext.visible_text_word_count >= 150
            and bool(ext.time_datetimes or ext.meta_dates))


def h1_text(page: CrawledPage) -> str:
    ext = page.extracted
    if ext is None:
        return ""
    return next((h.text.strip() for h in ext.headings if h.level == 1 and h.text.strip()), "")


def topic_terms(page: CrawledPage, brand: set[str], *, with_h2: bool = False) -> set[str]:
    ext = page.extracted
    assert ext is not None
    text = f"{ext.title or ''} {h1_text(page)}"
    if with_h2:
        text += " " + " ".join(h.text for h in ext.headings if h.level == 2)
    return {t for t in _terms(text) if t not in brand and t not in _GENERIC}


def body_words(page: CrawledPage) -> set[str]:
    ext = page.extracted
    text = fold_arabic((ext.visible_text_sample if ext else "").casefold())
    return set(_WORD.findall(text)) | _terms(ext.visible_text_sample if ext else "")


def distinctive_words(pages: dict[str, CrawledPage], *, template_share: float = 0.5) -> dict[str, set[str]]:
    """Body words per page minus template words (menus, sidebars, footers) found on most pages."""
    words = {u: body_words(p) for u, p in pages.items()}
    if len(pages) < 4:
        return words
    df: dict[str, int] = {}
    for ws in words.values():
        for w in ws:
            df[w] = df.get(w, 0) + 1
    template = {w for w, n in df.items() if n / len(pages) >= template_share}
    return {u: ws - template for u, ws in words.items()}


def content_pages(crawl: CrawlResult) -> dict[str, CrawledPage]:
    """Indexable 200 pages without query strings or pagination: the pages that carry content."""
    out: dict[str, CrawledPage] = {}
    for url, page in ok_pages(crawl):
        if page.indexability == "indexable" and not urlsplit(url).query and not page_position(url):
            out[url] = page
    return out


__all__ = [
    "ARTICLE_TYPES", "LISTING_ROLES", "distinctive_words", "UTILITY_ROLES", "is_listing", "body_words", "brand_terms", "content_pages", "h1_text",
    "is_article", "is_home", "page_lang", "page_role", "topic_terms",
]
