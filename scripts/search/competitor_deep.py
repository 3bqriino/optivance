"""Deep competitor intelligence from bounded public crawls (stdlib only).

Compares the target site against competitor sites on what can actually be observed:
topics covered in titles/headings, page types, content structure, internal-link hubs, and
structured data. Produces content opportunities with evidence URLs.

Epistemic invariants:
- Rankings, search volume and traffic are NEVER inferred from a crawl. Ranking gaps are computed
  only from a user-supplied rankings dataset whose every row names its source; without one the
  report says ``not_available`` and explains which data would unlock it.
- Topic and term gaps are *on-page coverage* observations, not ranking claims.
- Internal-link counts are bounded to the crawled pages of each site.
"""

from __future__ import annotations

import csv
import io
import json
import re
import statistics
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult
from scripts.search.arabic_seo import concept_terms, fold_arabic

DEEP_COMPETITOR_VERSION = "1.0.0"

_QUESTION_RE = re.compile(
    r"(\?|؟)\s*$|^(how|what|why|when|where|who|which|can|is|are|does|do)\b|"
    r"^(كيف|ما|ماذا|لماذا|متى|اين|أين|هل|ازاي|إزاي|ايه|إيه|ليه|فين|امتى|كم|بكام|شلون|وين)\s",
    re.I,
)

# (page_type, path/title patterns) checked in order; schema types are checked first.
_PAGE_TYPE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("pricing", re.compile(r"(pricing|prices|plans|packages|الاسعار|اسعار|الباقات|باقات)", re.I)),
    ("faq", re.compile(r"(^|/)(faq|faqs|questions|help|الاسئله|اسئله|الاسئلة|أسئلة)", re.I)),
    ("comparison", re.compile(r"(\bvs\b|-vs-|versus|comparison|compare|مقارنه|مقارنة|الفرق)", re.I)),
    ("product", re.compile(r"(^|/)(product|products|p|shop|item|منتج|منتجات)(/|$)", re.I)),
    ("category", re.compile(r"(^|/)(category|categories|collections?|tag|tags|topics?|تصنيف|قسم)(/|$)", re.I)),
    ("service", re.compile(r"(^|/)(services?|solutions?|خدمات|خدماتنا|خدمه)(/|$)|خدمات|services", re.I)),
    ("portfolio", re.compile(r"(^|/)(portfolio|case-stud(y|ies)|projects?|work|clients|اعمالنا|سابقه|مشاريع)(/|$)", re.I)),
    ("guide", re.compile(r"(guide|how-to|tutorial|دليل|شرح|خطوات|طريقه)", re.I)),
    ("location", re.compile(r"(^|/)(locations?|branches|areas|cities|فروع|فروعنا)(/|$)", re.I)),
    ("about", re.compile(r"(^|/)(about|about-us|team|من-نحن|عن-الشركه|عنا)(/|$)", re.I)),
    ("contact", re.compile(r"(^|/)(contact|contact-us|اتصل|تواصل)(/|$)", re.I)),
    ("careers", re.compile(r"(^|/)(careers|jobs|وظائف)(/|$)", re.I)),
    ("legal", re.compile(r"(privacy|terms|cookies|policy|الخصوصيه|الشروط)", re.I)),
    ("blog_post", re.compile(r"(^|/)(blog|articles?|news|posts?|مدونه|مقالات|مقال)(/|$)", re.I)),
)
_SCHEMA_PAGE_TYPES = {
    "product": "product",
    "faqpage": "faq",
    "howto": "guide",
    "blogposting": "blog_post",
    "newsarticle": "blog_post",
    "article": "blog_post",
    "service": "service",
    "localbusiness": "location",
    "aboutpage": "about",
    "contactpage": "contact",
    "collectionpage": "category",
    "offercatalog": "pricing",
}
# Page types whose absence is worth flagging as a structural gap.
_STRATEGIC_PAGE_TYPES = ("service", "pricing", "faq", "comparison", "guide", "portfolio", "location", "product", "category")


def _schema_types(page: CrawledPage) -> set[str]:
    types: set[str] = set()
    ext = page.extracted
    if ext is None:
        return types

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            t = node.get("@type")
            for v in (t if isinstance(t, list) else [t]):
                if isinstance(v, str) and v.strip():
                    types.add(v.strip())
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for block in ext.json_ld_blocks:
        try:
            walk(json.loads(block))
        except (ValueError, TypeError):
            continue
    for item in ext.microdata_items:
        if item.itemtype:
            types.add(item.itemtype.rstrip("/").rsplit("/", 1)[-1])
    return types


def classify_page_type(url: str, title: str, schema_types: Iterable[str], *, is_root: bool = False) -> str:
    if is_root:
        return "home"
    for st in schema_types:
        mapped = _SCHEMA_PAGE_TYPES.get(st.lower())
        if mapped:
            return mapped
    path = unquote(urlsplit(url).path).lower()
    haystack = fold_arabic(path + " " + (title or ""))
    for ptype, pat in _PAGE_TYPE_RULES:
        if pat.search(path) or pat.search(haystack):
            return ptype
    return "other"


@dataclass(frozen=True)
class PageProfile:
    url: str
    page_type: str
    title: str
    h1: str
    h2: tuple[str, ...]
    word_count: int
    question_headings: int
    has_meta_description: bool
    schema_types: tuple[str, ...]
    inbound_internal_links: int
    outbound_internal_links: int
    list_count: int
    table_count: int
    terms: frozenset[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": redact_url(self.url),
            "page_type": self.page_type,
            "title": self.title,
            "h1": self.h1,
            "h2": list(self.h2[:12]),
            "word_count": self.word_count,
            "question_headings": self.question_headings,
            "has_meta_description": self.has_meta_description,
            "schema_types": list(self.schema_types),
            "inbound_internal_links_in_crawl": self.inbound_internal_links,
            "outbound_internal_links": self.outbound_internal_links,
            "lists": self.list_count,
            "tables": self.table_count,
        }


def _domain(url: str) -> str:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().removeprefix("www.")
    try:
        port = parts.port
    except ValueError:
        port = None
    default = {"http": 80, "https": 443}.get(parts.scheme)
    return f"{host}:{port}" if port and port != default else host


def _brand_tokens(domain: str) -> set[str]:
    label = domain.split(".")[0] if domain else ""
    return {fold_arabic(t) for t in re.split(r"[-_]", label) if len(t) >= 3}


def build_page_profiles(crawl: CrawlResult) -> list[PageProfile]:
    profiles: list[PageProfile] = []
    seed_norm = crawl.seed_url.rstrip("/")
    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        ext = page.extracted
        if page.http_status != 200 or ext is None:
            continue
        if "html" not in (page.content_type or "text/html").lower():
            continue
        title = (ext.title or "").strip()
        h1 = next((h.text for h in ext.headings if h.level == 1 and h.text.strip()), "")
        h2 = tuple(h.text for h in ext.headings if h.level == 2 and h.text.strip())
        qh = sum(1 for h in ext.headings if 2 <= h.level <= 4 and _QUESTION_RE.search(h.text.strip()))
        stypes = _schema_types(page)
        terms: set[str] = set()
        for text in (title, h1, *h2):
            terms |= concept_terms(text)
        profiles.append(
            PageProfile(
                url=url,
                page_type=classify_page_type(url, title, stypes, is_root=url.rstrip("/") == seed_norm),
                title=title,
                h1=h1,
                h2=h2,
                word_count=ext.visible_text_word_count,
                question_headings=qh,
                has_meta_description=bool(ext.meta_descriptions and ext.meta_descriptions[0].strip()),
                schema_types=tuple(sorted(stypes)),
                inbound_internal_links=crawl.link_graph.inbound_count(url),
                outbound_internal_links=crawl.link_graph.outbound_internal_count(url),
                list_count=ext.list_count,
                table_count=ext.table_count,
                terms=frozenset(terms),
            )
        )
    return profiles


def _site_terms(profiles: list[PageProfile], brand: set[str]) -> dict[str, list[PageProfile]]:
    """term -> pages using it in title/H1/H2, with boilerplate (on >60% of pages) and brand removed."""
    index: dict[str, list[PageProfile]] = {}
    for p in profiles:
        for t in p.terms:
            index.setdefault(t, []).append(p)
    n = len(profiles)
    if n >= 5:
        index = {t: ps for t, ps in index.items() if len(ps) / n <= 0.6}
    return {t: ps for t, ps in index.items() if t not in brand}


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 1) if values else None


def _structure_summary(profiles: list[PageProfile]) -> dict[str, Any]:
    n = len(profiles)
    if n == 0:
        return {"pages_analyzed": 0}
    type_counts: dict[str, int] = {}
    schema_counts: dict[str, int] = {}
    for p in profiles:
        type_counts[p.page_type] = type_counts.get(p.page_type, 0) + 1
        for s in p.schema_types:
            schema_counts[s] = schema_counts.get(s, 0) + 1
    content = [p for p in profiles if p.page_type not in {"home", "contact", "legal", "category"}] or profiles
    return {
        "pages_analyzed": n,
        "page_types": dict(sorted(type_counts.items())),
        "median_word_count": _median([p.word_count for p in content]),
        "median_h2_per_page": _median([len(p.h2) for p in content]),
        "share_pages_with_question_headings": round(sum(1 for p in content if p.question_headings) / len(content), 3),
        "share_pages_with_structured_data": round(sum(1 for p in profiles if p.schema_types) / n, 3),
        "share_pages_with_meta_description": round(sum(1 for p in profiles if p.has_meta_description) / n, 3),
        "median_title_length": _median([len(p.title) for p in profiles if p.title]),
        "avg_lists_per_page": round(sum(p.list_count for p in content) / len(content), 2),
        "avg_tables_per_page": round(sum(p.table_count for p in content) / len(content), 2),
        "median_internal_links_out": _median([p.outbound_internal_links for p in profiles]),
        "top_schema_types": [k for k, _ in sorted(schema_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]],
    }


def _link_hubs(profiles: list[PageProfile], limit: int = 10) -> list[dict[str, Any]]:
    ranked = sorted(profiles, key=lambda p: (-p.inbound_internal_links, p.url))[:limit]
    return [
        {
            "url": redact_url(p.url),
            "page_type": p.page_type,
            "title": p.title,
            "inbound_internal_links_in_crawl": p.inbound_internal_links,
        }
        for p in ranked
    ]


# ---------------------------------------------------------------------------
# Optional rankings dataset (user supplied, source-attributed)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RankingObservation:
    keyword: str
    domain: str
    position: float
    url: str
    source: str
    observed_at: str
    locale: str
    search_volume: int | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "keyword": self.keyword,
            "domain": self.domain,
            "position": self.position,
            "url": redact_url(self.url) if self.url else "",
            "source": self.source,
            "observed_at": self.observed_at,
            "locale": self.locale,
            "search_volume": self.search_volume,
        }


def load_rankings_dataset(path: str | Path) -> tuple[list[RankingObservation], list[dict[str, Any]]]:
    """Load a rankings CSV/JSON export. Rows without a ``source`` are rejected, never guessed."""
    p = Path(path)
    text = p.read_text(encoding="utf-8-sig")
    rows: list[dict[str, Any]]
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        rows = data.get("rankings", data) if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError("Rankings JSON must be a list or an object with a 'rankings' list.")
    else:
        rows = [{str(k).strip().lower(): v for k, v in r.items() if k} for r in csv.DictReader(io.StringIO(text))]
    obs: list[RankingObservation] = []
    rejected: list[dict[str, Any]] = []
    for idx, raw in enumerate(rows):
        if not isinstance(raw, dict):
            rejected.append({"row": idx, "reason": "not_an_object"})
            continue
        r = {str(k).strip().lower(): (str(v).strip() if v is not None else "") for k, v in raw.items()}
        kw = r.get("keyword") or r.get("query") or ""
        url = r.get("url") or r.get("page") or ""
        domain = (r.get("domain") or (_domain(url) if url else "")).lower().removeprefix("www.")
        source = r.get("source") or ""
        pos_raw = r.get("position") or r.get("rank") or ""
        if not kw or not domain:
            rejected.append({"row": idx, "reason": "missing_keyword_or_domain"})
            continue
        if not source:
            rejected.append({"row": idx, "reason": "missing_source (e.g. 'gsc_export', 'semrush_export', 'manual_serp_check')"})
            continue
        try:
            pos = float(pos_raw)
            if pos <= 0:
                raise ValueError
        except ValueError:
            rejected.append({"row": idx, "reason": "invalid_position"})
            continue
        vol_raw = r.get("search_volume") or r.get("volume") or ""
        try:
            vol = int(float(vol_raw)) if vol_raw else None
        except ValueError:
            vol = None
        obs.append(
            RankingObservation(
                keyword=kw,
                domain=domain,
                position=pos,
                url=url,
                source=source,
                observed_at=r.get("observed_at") or r.get("date") or "",
                locale=r.get("locale") or r.get("country") or "",
                search_volume=vol,
            )
        )
    return obs, rejected


def _ranking_gaps(
    obs: list[RankingObservation], target: str, competitors: list[str], *, top_n: int = 20
) -> list[dict[str, Any]]:
    by_kw: dict[str, dict[str, RankingObservation]] = {}
    for o in obs:
        key = fold_arabic(o.keyword)
        best = by_kw.setdefault(key, {})
        if o.domain not in best or o.position < best[o.domain].position:
            best[o.domain] = o
    gaps: list[dict[str, Any]] = []
    for key in sorted(by_kw):
        doms = by_kw[key]
        comp_hits = [doms[c] for c in competitors if c in doms and doms[c].position <= top_n]
        if not comp_hits:
            continue
        mine = doms.get(target)
        if mine is not None and mine.position <= top_n:
            continue
        best_comp = min(comp_hits, key=lambda o: o.position)
        gaps.append(
            {
                "keyword": best_comp.keyword,
                "target_position": mine.position if mine else None,
                "target_status": "ranks_below_top_n" if mine else "not_in_dataset",
                "competitors_ranking": [o.to_dict() for o in sorted(comp_hits, key=lambda o: o.position)],
                "search_volume": best_comp.search_volume,
                "search_volume_source": best_comp.source if best_comp.search_volume is not None else None,
            }
        )
    gaps.sort(key=lambda g: (-(g["search_volume"] or 0), g["competitors_ranking"][0]["position"], g["keyword"]))
    return gaps


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------

def analyze_competitors_deep(
    target_crawl: CrawlResult,
    competitor_crawls: list[CrawlResult],
    *,
    rankings: list[RankingObservation] | None = None,
    rankings_rejected: list[dict[str, Any]] | None = None,
    max_opportunities: int = 30,
) -> dict[str, Any]:
    target_domain = _domain(target_crawl.seed_url)
    target_profiles = build_page_profiles(target_crawl)
    target_terms = _site_terms(target_profiles, _brand_tokens(target_domain))

    comp_sites: list[dict[str, Any]] = []
    comp_term_maps: dict[str, dict[str, list[PageProfile]]] = {}
    comp_profiles_by_domain: dict[str, list[PageProfile]] = {}
    for crawl in competitor_crawls:
        dom = _domain(crawl.seed_url)
        profs = build_page_profiles(crawl)
        comp_profiles_by_domain[dom] = profs
        comp_term_maps[dom] = _site_terms(profs, _brand_tokens(dom) | _brand_tokens(target_domain))
        comp_sites.append(
            {
                "domain": dom,
                "pages_crawled": len(crawl.pages),
                "crawl_stopped_reason": crawl.stopped_reason,
                "structure": _structure_summary(profs),
                "internal_link_hubs": _link_hubs(profs),
            }
        )

    # 1. Topic coverage gaps (on-page terms competitors use in titles/headings that the target never does)
    topic_gaps: list[dict[str, Any]] = []
    all_comp_terms = sorted({t for m in comp_term_maps.values() for t in m})
    for term in all_comp_terms:
        if term in target_terms:
            continue
        covering = {d: m[term] for d, m in comp_term_maps.items() if term in m}
        pages = [p for ps in covering.values() for p in ps]
        topic_gaps.append(
            {
                "term": term,
                "competitors_covering": sorted(covering),
                "competitor_page_count": len(pages),
                "example_pages": [
                    {"domain": d, "url": redact_url(p.url), "title": p.title}
                    for d, ps in sorted(covering.items())
                    for p in sorted(ps, key=lambda x: (-x.inbound_internal_links, x.url))[:2]
                ][:4],
            }
        )
    topic_gaps.sort(key=lambda g: (-len(g["competitors_covering"]), -g["competitor_page_count"], g["term"]))

    shared_terms = sorted(t for t in target_terms if any(t in m for m in comp_term_maps.values()))
    target_only = sorted(t for t in target_terms if not any(t in m for m in comp_term_maps.values()))

    # 2. Page-type gaps
    target_types = {p.page_type for p in target_profiles}
    page_type_gaps: list[dict[str, Any]] = []
    for ptype in _STRATEGIC_PAGE_TYPES:
        if ptype in target_types:
            continue
        holders = {d: [p for p in ps if p.page_type == ptype] for d, ps in comp_profiles_by_domain.items()}
        holders = {d: ps for d, ps in holders.items() if ps}
        if holders:
            page_type_gaps.append(
                {
                    "page_type": ptype,
                    "competitors_with_type": {d: len(ps) for d, ps in sorted(holders.items())},
                    "examples": [
                        {"domain": d, "url": redact_url(ps[0].url), "title": ps[0].title}
                        for d, ps in sorted(holders.items())
                    ][:3],
                }
            )

    # 3. Content opportunities: competitor pages that carry several gap terms become page ideas.
    gap_set = {g["term"] for g in topic_gaps}
    candidates: list[tuple[float, dict[str, Any], frozenset[str]]] = []
    for dom, profs in sorted(comp_profiles_by_domain.items()):
        for p in profs:
            if p.page_type in {"home", "contact", "legal", "about", "careers", "category"}:
                continue
            missing = frozenset(p.terms & gap_set)
            if not missing:
                continue
            breadth = sum(1 for t in missing if sum(1 for m in comp_term_maps.values() if t in m) > 1)
            score = round(
                min(40.0, 12.0 * len(missing))
                + min(25.0, 8.0 * breadth)
                + min(20.0, 2.0 * p.inbound_internal_links)
                + (15.0 if p.page_type in {"service", "pricing", "comparison", "faq", "product", "guide"} else 5.0),
                1,
            )
            candidates.append(
                (
                    score,
                    {
                        "suggested_topic": p.h1 or p.title,
                        "suggested_page_type": p.page_type,
                        "missing_terms": sorted(missing),
                        "evidence": {"domain": dom, "url": redact_url(p.url), "title": p.title,
                                     "word_count": p.word_count, "h2": list(p.h2[:8]),
                                     "inbound_internal_links_in_crawl": p.inbound_internal_links},
                        "heuristic_priority": score,
                    },
                    missing,
                )
            )
    candidates.sort(key=lambda c: (-c[0], c[1]["evidence"]["url"]))
    opportunities: list[dict[str, Any]] = []
    taken: list[frozenset[str]] = []
    for _, item, terms in candidates:
        if any(len(terms & t) / len(terms | t) >= 0.6 for t in taken):
            continue
        taken.append(terms)
        item["opportunity_id"] = f"CMP-OPP-{len(opportunities) + 1:03d}"
        opportunities.append(item)
        if len(opportunities) >= max_opportunities:
            break
    for g in page_type_gaps:
        opportunities.append(
            {
                "opportunity_id": f"CMP-OPP-{len(opportunities) + 1:03d}",
                "suggested_topic": f"Add a {g['page_type'].replace('_', ' ')} page",
                "suggested_page_type": g["page_type"],
                "missing_terms": [],
                "evidence": g["examples"][0] if g["examples"] else {},
                "heuristic_priority": 50.0 + 5 * len(g["competitors_with_type"]),
            }
        )

    # 4. Structure comparison vs competitor medians
    target_structure = _structure_summary(target_profiles)
    structure_notes: list[str] = []
    comp_struct = [s["structure"] for s in comp_sites if s["structure"].get("pages_analyzed")]

    def _cmp(metric: str, label: str, fmt: str = "{:.0f}") -> None:
        vals = [s[metric] for s in comp_struct if s.get(metric) is not None]
        mine = target_structure.get(metric)
        if not vals or mine is None:
            return
        med = statistics.median(vals)
        if med > 0 and mine < med * 0.7:
            structure_notes.append(
                f"{label}: yours {fmt.format(mine)} vs competitor median {fmt.format(med)}."
            )

    _cmp("median_word_count", "Median words on content pages")
    _cmp("median_h2_per_page", "Median H2 sections per content page", "{:.1f}")
    _cmp("share_pages_with_question_headings", "Share of pages with question-style headings", "{:.0%}")
    _cmp("share_pages_with_structured_data", "Share of pages with structured data", "{:.0%}")
    _cmp("avg_tables_per_page", "Tables per content page", "{:.2f}")

    ranking_section: dict[str, Any]
    if rankings:
        comps = [s["domain"] for s in comp_sites]
        ranking_section = {
            "status": "computed_from_supplied_dataset",
            "sources": sorted({o.source for o in rankings}),
            "observations_used": len(rankings),
            "rows_rejected": rankings_rejected or [],
            "keyword_gaps": _ranking_gaps(rankings, target_domain, comps),
        }
    else:
        ranking_section = {
            "status": "not_available",
            "reason": (
                "A crawl cannot reveal which keywords a site ranks for. Supply --rankings with a CSV/JSON "
                "export (columns: keyword, domain or url, position, source[, search_volume, observed_at, locale]) "
                "from Google Search Console (your site) or a rank-tracking tool / manual SERP checks (competitors)."
            ),
            "rows_rejected": rankings_rejected or [],
            "keyword_gaps": [],
        }

    return {
        "report_version": DEEP_COMPETITOR_VERSION,
        "target": {
            "domain": target_domain,
            "pages_crawled": len(target_crawl.pages),
            "structure": target_structure,
            "internal_link_hubs": _link_hubs(target_profiles),
        },
        "competitors": comp_sites,
        "ranking_gaps": ranking_section,
        "topic_gaps": topic_gaps[:80],
        "shared_topics": shared_terms[:80],
        "target_only_topics": target_only[:80],
        "page_type_gaps": page_type_gaps,
        "structure_gaps": structure_notes,
        "content_opportunities": opportunities,
        "data_provenance": {
            "observed": ["public pages fetched within crawl bounds", "titles, H1/H2 headings, schema types",
                         "internal links between crawled pages"],
            "not_observed": ["rankings (unless --rankings supplied)", "search volume (unless in supplied dataset)",
                             "traffic", "backlinks", "pages outside the crawl bound"],
        },
        "disclaimer": (
            "Topic, page-type and structure gaps describe publicly observed content only. They are not "
            "ranking or traffic claims. heuristic_priority is an internal Optivance ordering aid."
        ),
    }


def render_competitors_markdown(rep: dict[str, Any]) -> str:
    t = rep["target"]
    lines = [
        f"# Competitor Deep Analysis — {t['domain']}",
        "",
        f"Competitors: {', '.join(c['domain'] for c in rep['competitors']) or 'none'}",
        "",
        "## Ranking gaps",
        "",
    ]
    rg = rep["ranking_gaps"]
    if rg["status"] == "not_available":
        lines += [f"_Not available._ {rg['reason']}", ""]
    else:
        lines += [f"Sources: {', '.join(rg['sources'])}", "", "| Keyword | You | Best competitor | Volume (source) |",
                  "|---|---|---|---|"]
        for g in rg["keyword_gaps"][:30]:
            best = g["competitors_ranking"][0]
            vol = f"{g['search_volume']} ({g['search_volume_source']})" if g["search_volume"] is not None else "—"
            lines.append(f"| {g['keyword']} | {g['target_position'] or '—'} | {best['domain']} #{best['position']:g} | {vol} |")
        lines.append("")
    lines += ["## Content opportunities", "", "| # | Suggested topic | Type | Missing terms | Evidence |", "|---|---|---|---|---|"]
    for o in rep["content_opportunities"][:30]:
        ev = o.get("evidence") or {}
        lines.append(
            f"| {o['opportunity_id']} | {o['suggested_topic']} | {o['suggested_page_type']} | "
            f"{', '.join(o['missing_terms'][:6])} | {ev.get('url', '')} |"
        )
    lines += ["", "## Page types competitors have and you don't", ""]
    for g in rep["page_type_gaps"] or []:
        lines.append(f"- **{g['page_type']}**: " + ", ".join(f"{d} ({n})" for d, n in g["competitors_with_type"].items()))
    if not rep["page_type_gaps"]:
        lines.append("- None detected within crawl bounds.")
    lines += ["", "## Structure gaps", ""]
    lines += [f"- {n}" for n in rep["structure_gaps"]] or ["- No major gap against competitor medians."]
    lines += ["", "## Strongest internal-link hubs", ""]
    for site in [{"domain": t["domain"], "internal_link_hubs": t["internal_link_hubs"]}] + rep["competitors"]:
        lines.append(f"**{site['domain']}**")
        for h in site["internal_link_hubs"][:5]:
            lines.append(f"- {h['inbound_internal_links_in_crawl']} links → {h['title'] or h['url']} ({h['page_type']})")
        lines.append("")
    lines += [f"> {rep['disclaimer']}", ""]
    return "\n".join(lines)
