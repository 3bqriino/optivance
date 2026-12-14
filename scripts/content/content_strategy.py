"""Unified content strategy orchestration combining inventory, clusters, audit, and briefs (stdlib only)."""

from __future__ import annotations

from typing import Any

from scripts.content.content_audit import audit_content
from scripts.content.content_briefs import generate_content_brief
from scripts.content.site_architecture import build_site_architecture_plan
from scripts.content.topic_clustering import build_topic_clusters
from scripts.crawler.crawl_site import CrawlResult
from scripts.search.keyword_research import KeywordRecord, extract_keywords_from_crawl


def build_content_strategy(
    crawl: CrawlResult,
    *,
    seed_keywords: list[KeywordRecord] | None = None,
    competitor_topics: set[str] | None = None,
    max_briefs: int = 5,
) -> dict[str, Any]:
    """Build an integrated content strategy from crawl data, keywords, and competitor topics."""
    combined_kws = list(seed_keywords or [])
    combined_kws.extend(extract_keywords_from_crawl(crawl))

    clusters, unclustered = build_topic_clusters(
        combined_kws,
        crawl=crawl,
        competitor_topics=competitor_topics,
    )
    architecture = build_site_architecture_plan(clusters, crawl=crawl)
    audit = audit_content(crawl)

    briefs = [
        generate_content_brief(
            c.main_topic,
            secondary_keywords=list(c.secondary_keywords),
            related_entities=list(c.related_entities),
        ).to_dict()
        for c in clusters[:max_briefs]
    ]

    return {
        "topic_clusters": [c.to_dict() for c in clusters],
        "unclustered_keywords": unclustered,
        "site_architecture": architecture,
        "content_audit": audit,
        "sample_briefs": briefs,
    }
