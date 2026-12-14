"""Deterministic topic clustering and parent/child topic hierarchy modeling (stdlib only)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from scripts.crawler.crawl_site import CrawlResult
from scripts.search.keyword_research import (
    KeywordRecord,
    _meaningful_tokens,
    cluster_keywords,
)

_QUESTION_STARTERS = ("how ", "what ", "why ", "when ", "where ", "who ", "كيف ", "ما ", "لماذا ", "متى ")


@dataclass(frozen=True)
class TopicCluster:
    """Evidence-backed topic cluster connecting keywords, intents, entities, and URLs."""

    topic_id: str
    main_topic: str
    subtopics: tuple[str, ...]
    related_entities: tuple[str, ...]
    search_intents: tuple[str, ...]
    supporting_questions: tuple[str, ...]
    primary_keywords: tuple[str, ...]
    secondary_keywords: tuple[str, ...]
    existing_urls: tuple[str, ...]
    suggested_new_urls: tuple[str, ...]
    evidence: tuple[str, ...]
    confidence: str
    language: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic_id": self.topic_id,
            "main_topic": self.main_topic,
            "subtopics": list(self.subtopics),
            "related_entities": list(self.related_entities),
            "search_intents": list(self.search_intents),
            "supporting_questions": list(self.supporting_questions),
            "primary_keywords": list(self.primary_keywords),
            "secondary_keywords": list(self.secondary_keywords),
            "existing_urls": list(self.existing_urls),
            "suggested_new_urls": list(self.suggested_new_urls),
            "evidence": list(self.evidence),
            "confidence": self.confidence,
            "language": self.language,
        }


def _slugify(topic: str) -> str:
    cleaned = re.sub(r"[^\w\u0600-\u06FF\s-]+", "", topic.lower()).strip()
    slug = re.sub(r"[\s_]+", "-", cleaned).strip("-")
    return slug or "topic"


def build_topic_clusters(
    keywords: list[KeywordRecord],
    *,
    crawl: CrawlResult | None = None,
    competitor_topics: set[str] | None = None,
) -> tuple[list[TopicCluster], list[str]]:
    """Build deterministic topic clusters from keywords, crawled pages, and competitor topics.

    Leaves genuinely unrelated keywords unclustered rather than forcing artificial groups.
    """
    kw_clusters, unclustered = cluster_keywords(keywords)
    rec_by_norm = {r.normalized_query: r for r in keywords}

    # Map crawled URLs to their title/H1 tokens for matching existing coverage
    page_tokens: dict[str, set[str]] = {}
    if crawl is not None:
        for url, page in crawl.pages.items():
            if page.http_status != 200 or page.extracted is None:
                continue
            toks: set[str] = set()
            if page.extracted.title:
                toks.update(_meaningful_tokens(page.extracted.title.lower()))
            for h in page.extracted.headings:
                if h.level in (1, 2):
                    toks.update(_meaningful_tokens(h.text.lower()))
            if toks:
                page_tokens[url] = toks

    comp_set = set(competitor_topics or set())
    topics: list[TopicCluster] = []

    for idx, kc in enumerate(kw_clusters, start=1):
        all_kws = [kc.primary_keyword, *kc.secondary_keywords]
        intents = sorted({rec_by_norm[k].intent.intent for k in all_kws if k in rec_by_norm})
        questions = sorted(k for k in all_kws if k.startswith(_QUESTION_STARTERS) or k.endswith("?"))
        subtopics = sorted(k for k in kc.secondary_keywords if k not in questions)

        # Match existing URLs via token overlap with cluster shared/primary tokens
        cluster_toks = _meaningful_tokens(kc.primary_keyword) | set(kc.shared_tokens)
        matched_urls: list[str] = []
        for k in all_kws:
            if k in rec_by_norm:
                for u in rec_by_norm[k].existing_urls:
                    if u not in matched_urls:
                        matched_urls.append(u)
        for url, ptoks in sorted(page_tokens.items()):
            if cluster_toks and len(cluster_toks & ptoks) >= max(1, (len(cluster_toks) + 1) // 2):
                if url not in matched_urls:
                    matched_urls.append(url)

        evidence = [f"Clustered {len(all_kws)} related keyword(s) with intent '{kc.shared_intent}'."]
        if matched_urls:
            evidence.append(f"Matched {len(matched_urls)} existing crawled URL(s).")
        if cluster_toks & comp_set:
            evidence.append("Overlaps with observed public competitor topics.")

        suggested_new = () if matched_urls else (f"/{_slugify(kc.primary_keyword)}/",)
        topics.append(
            TopicCluster(
                topic_id=f"TOP-{idx:04d}",
                main_topic=kc.primary_keyword,
                subtopics=tuple(subtopics),
                related_entities=kc.shared_tokens,
                search_intents=tuple(intents),
                supporting_questions=tuple(questions),
                primary_keywords=(kc.primary_keyword,),
                secondary_keywords=kc.secondary_keywords,
                existing_urls=tuple(matched_urls),
                suggested_new_urls=suggested_new,
                evidence=tuple(evidence),
                confidence="Medium",
                language=kc.language,
            )
        )

    return topics, unclustered
