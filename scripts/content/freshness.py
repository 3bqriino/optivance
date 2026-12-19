"""Content freshness: article age from declared publish/update dates, past-year and figure mentions
to review, and an update priority queue (stdlib only).

Epistemic invariants:
- Dates are only ever read from the site (JSON-LD, <meta>, <time>, XML sitemap lastmod). A page with no
  declared date is reported as "date unknown"; its age is never guessed.
- Age alone is not a defect. Findings say "review", and the priority score is a transparent formula.
"""

from __future__ import annotations

import datetime as _dt
import re
from email.utils import parsedate_to_datetime
from typing import Any

from scripts.audits.finding_builder import first_str, make_finding, nodes_of_type, ok_pages, utc_now_iso
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult

_HELPFUL_REF = "https://developers.google.com/search/docs/fundamentals/creating-helpful-content"
_DATES_REF = "https://developers.google.com/search/docs/appearance/publication-dates"

_ARTICLE_TYPES = ("Article", "BlogPosting", "NewsArticle", "TechArticle", "Report", "HowTo", "Recipe")
_MODIFIED_META = ("article:modified_time", "og:updated_time", "dcterms.modified", "last-modified")
_PUBLISHED_META = ("article:published_time", "dcterms.created", "date", "pubdate", "publish_date")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_YEAR_RE = re.compile(r"(?<!\d)(20\d{2}|19\d{2})(?!\d)")
_SENT_SPLIT = re.compile(r"(?<=[.!?؟\n])\s+|\s*[|•·]\s*")
_FIGURE_RE = re.compile(
    r"\d[\d,.]*\s?(?:%|٪|percent|في المئة|بالمئة|مليون|مليار|ألف|million|billion|"
    r"\$|usd|egp|sar|aed|جنيه|ريال|درهم|دولار)|(?:\$|€|£)\s?\d",
    re.IGNORECASE,
)
_COPYRIGHT_RE = re.compile(r"©|copyright|all rights reserved|جميع الحقوق|حقوق النشر", re.IGNORECASE)
_LAST_DIGITS = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


def parse_date(raw: str | None) -> _dt.date | None:
    """Parse ISO 8601 (date or datetime) and RFC 2822 dates; returns None for anything else."""
    if not raw or not isinstance(raw, str):
        return None
    text = raw.strip().translate(_ARABIC_DIGITS)
    try:
        return _dt.datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    m = _LAST_DIGITS.match(text)
    if m:
        try:
            return _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    try:
        return parsedate_to_datetime(text).date()
    except (TypeError, ValueError, IndexError):
        return None


def page_dates(page: CrawledPage, *, sitemap_lastmod: str | None = None) -> dict[str, Any]:
    """Collect declared dates with their source. Never invents a date."""
    ext = page.extracted
    assert ext is not None
    published: tuple[_dt.date, str] | None = None
    modified: tuple[_dt.date, str] | None = None
    for node in nodes_of_type(page, *_ARTICLE_TYPES, "WebPage"):
        d_pub = parse_date(first_str(node.get("datePublished")))
        d_mod = parse_date(first_str(node.get("dateModified")))
        if d_pub and published is None:
            published = (d_pub, "jsonld.datePublished")
        if d_mod and modified is None:
            modified = (d_mod, "jsonld.dateModified")
    for key in _MODIFIED_META:
        d = parse_date(ext.meta_dates.get(key))
        if d and modified is None:
            modified = (d, f"meta:{key}")
    for key in _PUBLISHED_META:
        d = parse_date(ext.meta_dates.get(key))
        if d and published is None:
            published = (d, f"meta:{key}")
    if published is None:
        time_dates = sorted(d for d in (parse_date(t) for t in ext.time_datetimes) if d)
        if time_dates:
            published = (time_dates[0], "html:time")
    if modified is None and sitemap_lastmod:
        d = parse_date(sitemap_lastmod)
        if d:
            modified = (d, "sitemap.lastmod")
    return {"published": published, "modified": modified}


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text or "") if len(s.strip()) >= 12]


def mentions_to_review(text: str, *, current_year: int) -> dict[str, list[str]]:
    """Sentences that mention a past year, and sentences with figures (%, prices, counts) to re-check."""
    years: list[str] = []
    figures: list[str] = []
    for sent in _sentences(text.translate(_ARABIC_DIGITS)):
        if _COPYRIGHT_RE.search(sent):
            continue
        found = [int(y) for y in _YEAR_RE.findall(sent)]
        if any(1990 <= y < current_year for y in found) and len(years) < 8:
            years.append(sent[:220])
        elif _FIGURE_RE.search(sent) and len(figures) < 8:
            figures.append(sent[:220])
    return {"past_year_sentences": years, "figure_sentences": figures}


def priority_score(*, age_days: int | None, inbound_links: int, past_year_mentions: int, figure_mentions: int) -> int:
    """Transparent 0-100 score: age (max 50) + internal importance (max 20) + outdated mentions (max 20) + figures (10)."""
    age_part = 0 if age_days is None else min(age_days / 730, 1.0) * 50
    link_part = min(inbound_links / 10, 1.0) * 20
    year_part = min(past_year_mentions, 5) * 4
    fig_part = 10 if figure_mentions else 0
    return int(round(age_part + link_part + year_part + fig_part))


def analyze_freshness(
    crawl: CrawlResult,
    *,
    sitemap_lastmod: dict[str, str] | None = None,
    today: _dt.date | None = None,
    stale_days: int = 365,
) -> dict[str, Any]:
    """Return ``{"summary": {...}, "update_queue": [...], "findings": [...]}``."""
    now_iso = utc_now_iso()
    today = today or _dt.datetime.now(tz=_dt.timezone.utc).date()
    lastmods = sitemap_lastmod or {}
    rows: list[dict[str, Any]] = []
    undated_articles: list[str] = []
    past_year_titles: list[dict[str, Any]] = []
    inverted: list[dict[str, Any]] = []

    from scripts.content.page_signals import is_home, is_listing  # local import: page_signals imports this package

    for url, page in ok_pages(crawl):
        ext = page.extracted
        assert ext is not None
        if is_home(url) or is_listing(url, page):
            continue  # home and index pages change constantly and embed other pages' dates
        is_article = bool(nodes_of_type(page, *_ARTICLE_TYPES)) or "article:published_time" in ext.meta_dates
        dates = page_dates(page, sitemap_lastmod=lastmods.get(url))
        pub, mod = dates["published"], dates["modified"]
        title = (ext.title or "").strip()
        title_years = [int(y) for y in _YEAR_RE.findall(title.translate(_ARABIC_DIGITS))]
        if title_years and max(title_years) < today.year and page.indexability == "indexable":
            past_year_titles.append({"url": url, "title": title[:140], "year": max(title_years)})
        if pub and mod and mod[0] < pub[0]:
            inverted.append({"url": url, "published": pub[0].isoformat(), "modified": mod[0].isoformat()})
        if not (pub or mod):
            if is_article:
                undated_articles.append(url)
            continue
        if not is_article and (pub is None or pub[1] == "html:time"):
            continue  # lastmod or a stray <time> on a non-article page says little about content freshness
        last = max(d for d in (pub[0] if pub else None, mod[0] if mod else None) if d)
        if last > today + _dt.timedelta(days=1):
            continue  # future date: unreliable, never used for age
        age = (today - last).days
        mentions = mentions_to_review(ext.visible_text_sample, current_year=today.year)
        inbound = crawl.link_graph.inbound_count(url)
        score = priority_score(
            age_days=age, inbound_links=inbound,
            past_year_mentions=len(mentions["past_year_sentences"]), figure_mentions=len(mentions["figure_sentences"]),
        )
        rows.append({
            "url": redact_url(url),
            "title": title[:140],
            "published": pub[0].isoformat() if pub else None,
            "published_source": pub[1] if pub else None,
            "last_updated": mod[0].isoformat() if mod else None,
            "last_updated_source": mod[1] if mod else None,
            "age_days": age,
            "inbound_internal_links": inbound,
            "past_year_sentences": mentions["past_year_sentences"],
            "figure_sentences": mentions["figure_sentences"],
            "priority_score": score,
            "priority": "high" if score >= 60 else ("medium" if score >= 35 else "low"),
        })

    rows.sort(key=lambda r: (-r["priority_score"], r["url"]))
    stale = [r for r in rows if r["age_days"] >= stale_days]
    with_years = [r for r in rows if r["past_year_sentences"]]
    summary: dict[str, Any] = {
        "dated_pages": len(rows),
        "undated_article_pages": len(undated_articles),
        "stale_pages": len(stale),
        "stale_threshold_days": stale_days,
        "pages_with_past_year_mentions": len(with_years),
        "pages_with_figures_to_check": sum(1 for r in rows if r["figure_sentences"]),
        "priority_formula": "age (max 50, full at 2 years) + inbound internal links (max 20) + past-year mentions (max 20) + figures (10)",
        "note": (
            "Dates come only from the site's own JSON-LD, meta tags, <time> elements and sitemap lastmod. "
            "Text checks read the first 4,000 characters of each page."
        ),
    }
    findings: list[dict[str, Any]] = []
    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="FRS", seq=seq, observed_at=now_iso, **kw))

    if stale:
        add(
            category="content_quality",
            affected_url="sitewide",
            affected_url_count=len(stale),
            title=f"{len(stale)} article(s) not updated in over {stale_days // 365} year(s)",
            description=(
                "These pages declare a last publish/update date older than the threshold. Old is not wrong by itself, "
                "but prices, statistics, screenshots and recommendations in them may be out of date."
            ),
            evidence_summary=f"{len(stale)} dated page(s) with age >= {stale_days} days.",
            measured_values={
                "threshold_days": stale_days,
                "top": [{k: r[k] for k in ("url", "age_days", "last_updated", "published", "priority")} for r in stale[:15]],
            },
            recommendation=(
                "Start with the highest-priority pages: re-check facts, numbers and links, add what changed, then "
                "update dateModified only when the content really changed."
            ),
            verification_method="Re-crawl and confirm updated pages declare a new dateModified.",
            source_reference_url=_HELPFUL_REF,
            rule_provenance="configurable_default",
            severity="Low",
            confidence="High",
            impact="Medium",
            effort="Medium",
        )
    if past_year_titles:
        add(
            category="content_quality",
            affected_url="sitewide",
            affected_url_count=len(past_year_titles),
            title=f"{len(past_year_titles)} page title(s) mention a past year",
            description=(
                "Titles like \"Best tools 2023\" look out of date in search results and usually lose clicks once the year passes."
            ),
            evidence_summary=f"{len(past_year_titles)} indexable page(s) with a year before {today.year} in <title>.",
            measured_values={"pages": [{**p, "url": redact_url(p["url"])} for p in past_year_titles[:15]]},
            recommendation="Update the content and the year together, or remove the year if the page is evergreen.",
            verification_method="Re-crawl and confirm titles no longer show a past year (or the content was refreshed).",
            source_reference_url=_HELPFUL_REF,
            severity="Medium",
            confidence="Confirmed",
            impact="Medium",
            effort="Low",
        )
    if with_years:
        add(
            category="content_quality",
            affected_url="sitewide",
            affected_url_count=len(with_years),
            title=f"{len(with_years)} page(s) have sentences with past years to review",
            description="Sentences that mention earlier years (\"in 2022 ...\", \"as of 2021\") often hold facts that have changed.",
            evidence_summary=f"{len(with_years)} page(s) with at least one past-year sentence.",
            measured_values={
                "sample": [{"url": r["url"], "sentences": r["past_year_sentences"][:3]} for r in with_years[:10]],
            },
            recommendation="Check each sentence: update the fact, or make clear it is historical.",
            verification_method="Re-run the freshness check and review the remaining sentences.",
            source_reference_url=_HELPFUL_REF,
            severity="Low",
            confidence="High",
            impact="Low",
            effort="Medium",
            limitations=["Historical references can be correct; this list is for human review."],
        )
    for item in inverted:
        add(
            category="structured_data",
            affected_url=item["url"],
            title="Update date is earlier than the publish date",
            description="The page says it was last updated before it was published, which confuses search engines.",
            evidence_summary=f"published {item['published']}, modified {item['modified']}.",
            measured_values={"published": item["published"], "modified": item["modified"]},
            recommendation="Fix the dates so dateModified is the same as or later than datePublished.",
            verification_method="Re-fetch the page and compare datePublished and dateModified.",
            source_reference_url=_DATES_REF,
            rule_provenance="official_requirement",
            severity="Low",
            confidence="Confirmed",
            impact="Low",
            effort="Low",
        )
    if undated_articles:
        add(
            category="structured_data",
            affected_url="sitewide",
            affected_url_count=len(undated_articles),
            title=f"{len(undated_articles)} article page(s) declare no publish or update date",
            description=(
                "Article pages without a machine-readable date leave Google to guess, and readers cannot tell how current they are."
            ),
            evidence_summary=f"{len(undated_articles)} article page(s) without datePublished/dateModified, date meta or <time>.",
            measured_values={"sample_urls": [redact_url(u) for u in undated_articles[:10]]},
            recommendation="Show the date on the page and add datePublished and dateModified to the Article markup.",
            verification_method="Re-fetch and confirm a visible date plus datePublished/dateModified in markup.",
            source_reference_url=_DATES_REF,
            severity="Informational",
            confidence="High",
            impact="Low",
            effort="Low",
        )

    return {"summary": summary, "update_queue": rows[:50], "findings": findings}
