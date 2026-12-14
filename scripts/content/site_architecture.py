"""Site architecture planning (pillar/cluster pages & evidence-backed internal linking, stdlib only)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from scripts.content.topic_clustering import TopicCluster
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult
from scripts.search.keyword_research import _meaningful_tokens


@dataclass(frozen=True)
class PageArchitectureRecommendation:
    topic_id: str
    page_role: str  # "pillar" | "cluster" | "comparison" | "how_to" | "glossary" | "resource" | "local"
    action: str  # "optimize_existing" | "create_new"
    target_url: str
    primary_keyword: str
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic_id": self.topic_id,
            "page_role": self.page_role,
            "action": self.action,
            "target_url": redact_url(self.target_url) if self.target_url.startswith("http") else self.target_url,
            "primary_keyword": self.primary_keyword,
            "rationale": self.rationale,
        }


@dataclass(frozen=True)
class InternalLinkRecommendation:
    source_url: str
    target_url: str
    suggested_anchor_concept: str
    relationship: str
    priority: str  # "High" | "Medium" | "Low"
    evidence: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_url": redact_url(self.source_url),
            "target_url": redact_url(self.target_url),
            "suggested_anchor_concept": self.suggested_anchor_concept,
            "relationship": self.relationship,
            "priority": self.priority,
            "evidence": self.evidence,
        }


def _select_page_role(cluster: TopicCluster) -> str:
    intents = set(cluster.search_intents)
    main = cluster.main_topic.lower()
    if "local" in intents:
        return "local"
    if "commercial_investigation" in intents or " vs " in main or "compare" in main or "مقارنة" in main:
        return "comparison"
    if main.startswith(("how ", "كيف ")) or "guide" in main or "دليل" in main:
        return "how_to"
    if main.startswith(("what is ", "definition ", "تعريف ")):
        return "glossary"
    if len(cluster.subtopics) >= 2 or len(cluster.secondary_keywords) >= 3:
        return "pillar"
    return "cluster"


def build_site_architecture_plan(
    clusters: list[TopicCluster],
    *,
    crawl: CrawlResult | None = None,
) -> dict[str, Any]:
    """Recommend pillar/cluster page roles and topically relevant internal links from Phase 4 link graph."""
    page_recs: list[PageArchitectureRecommendation] = []
    link_recs: list[InternalLinkRecommendation] = []

    for cluster in clusters:
        role = _select_page_role(cluster)
        if cluster.existing_urls:
            page_recs.append(
                PageArchitectureRecommendation(
                    topic_id=cluster.topic_id,
                    page_role=role,
                    action="optimize_existing",
                    target_url=cluster.existing_urls[0],
                    primary_keyword=cluster.main_topic,
                    rationale=(
                        f"Existing URL covers core topic '{cluster.main_topic}'; strengthen as '{role}' "
                        "rather than creating a competing duplicate page."
                    ),
                )
            )
        else:
            suggested = cluster.suggested_new_urls[0] if cluster.suggested_new_urls else f"/{cluster.topic_id.lower()}/"
            page_recs.append(
                PageArchitectureRecommendation(
                    topic_id=cluster.topic_id,
                    page_role=role,
                    action="create_new",
                    target_url=suggested,
                    primary_keyword=cluster.main_topic,
                    rationale=(
                        f"No existing URL covers topic '{cluster.main_topic}' ({len(cluster.secondary_keywords) + 1} "
                        f"clustered keywords); recommend consolidated '{role}' page."
                    ),
                )
            )

    # Evidence-backed internal linking from actual Phase 4 crawl & link graph
    if crawl is not None:
        existing_edges = {(e.source_url, e.target_url) for e in crawl.link_graph.edges if e.is_internal}
        url_tokens: dict[str, set[str]] = {}
        url_titles: dict[str, str] = {}
        for url, page in sorted(crawl.pages.items()):
            if page.http_status != 200 or page.extracted is None:
                continue
            title = (page.extracted.title or "").strip()
            toks = _meaningful_tokens(title.lower())
            for h in page.extracted.headings:
                if h.level in (1, 2):
                    toks.update(_meaningful_tokens(h.text.lower()))
            if toks:
                url_tokens[url] = toks
                url_titles[url] = title or url

        # Recommend links to orphan candidates or low-inbound pages from topically related pages (>=2 shared tokens)
        for target_url in sorted(url_tokens):
            inbound = crawl.link_graph.inbound_count(target_url)
            if inbound > 1:
                continue
            t_toks = url_tokens[target_url]
            for source_url in sorted(url_tokens):
                if source_url == target_url or (source_url, target_url) in existing_edges:
                    continue
                shared = sorted(t_toks & url_tokens[source_url])
                if len(shared) >= 2:
                    link_recs.append(
                        InternalLinkRecommendation(
                            source_url=source_url,
                            target_url=target_url,
                            suggested_anchor_concept=url_titles[target_url][:80],
                            relationship=f"Shared topical concepts: {', '.join(shared[:5])}",
                            priority="High" if inbound == 0 else "Medium",
                            evidence=(
                                f"Target has {inbound} observed inbound internal link(s) and shares "
                                f"{len(shared)} topical tokens with source."
                            ),
                        )
                    )
                    if len(link_recs) >= 25:
                        break
            if len(link_recs) >= 25:
                break

    return {
        "page_recommendations": [p.to_dict() for p in page_recs],
        "internal_link_recommendations": [l.to_dict() for l in link_recs],
    }
