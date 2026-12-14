"""Internal/external link graph construction and structural link analysis (stdlib only)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class LinkEdge:
    """Directed hyperlink edge observed during crawling."""

    source_url: str
    target_url: str
    anchor_text: str
    rel: tuple[str, ...]
    is_nofollow: bool
    is_internal: bool


@dataclass
class LinkGraph:
    """Directed graph of discovered internal and external links."""

    edges: list[LinkEdge] = field(default_factory=list)
    inbound_internal: dict[str, list[LinkEdge]] = field(default_factory=dict)
    outbound_internal: dict[str, list[LinkEdge]] = field(default_factory=dict)
    outbound_external: dict[str, list[LinkEdge]] = field(default_factory=dict)

    def add_edge(self, edge: LinkEdge) -> None:
        self.edges.append(edge)
        if edge.is_internal:
            self.outbound_internal.setdefault(edge.source_url, []).append(edge)
            self.inbound_internal.setdefault(edge.target_url, []).append(edge)
        else:
            self.outbound_external.setdefault(edge.source_url, []).append(edge)

    def inbound_count(self, url: str) -> int:
        return len(self.inbound_internal.get(url, ()))

    def outbound_internal_count(self, url: str) -> int:
        return len(self.outbound_internal.get(url, ()))


@dataclass(frozen=True)
class LinkGraphAnalysis:
    """Structured diagnostic summary of the crawled link graph."""

    total_edges: int
    internal_edges: int
    external_edges: int
    broken_internal_links: tuple[dict[str, object], ...]
    redirecting_internal_links: tuple[dict[str, object], ...]
    orphan_candidates: tuple[str, ...]
    deep_pages: tuple[dict[str, object], ...]


def build_link_graph(
    edges: list[LinkEdge],
    *,
    page_statuses: dict[str, int | None],
    page_redirected: dict[str, bool],
    page_depths: dict[str, int | None],
    all_known_internal_urls: set[str],
    seed_urls: set[str],
    deep_page_threshold: int = 4,
) -> tuple[LinkGraph, LinkGraphAnalysis]:
    """Build ``LinkGraph`` and compute broken, redirecting, orphan-candidate, and deep pages."""
    graph = LinkGraph()
    for edge in edges:
        graph.add_edge(edge)

    broken_internal: list[dict[str, object]] = []
    redirecting_internal: list[dict[str, object]] = []
    seen_broken: set[tuple[str, str]] = set()
    seen_redir: set[tuple[str, str]] = set()

    for edge in graph.edges:
        if not edge.is_internal:
            continue
        status = page_statuses.get(edge.target_url)
        if status is not None and status >= 400:
            pair = (edge.source_url, edge.target_url)
            if pair not in seen_broken:
                seen_broken.add(pair)
                broken_internal.append(
                    {
                        "source_url": edge.source_url,
                        "target_url": edge.target_url,
                        "status_code": status,
                        "anchor_text": edge.anchor_text,
                    }
                )
        elif page_redirected.get(edge.target_url, False):
            pair = (edge.source_url, edge.target_url)
            if pair not in seen_redir:
                seen_redir.add(pair)
                redirecting_internal.append(
                    {
                        "source_url": edge.source_url,
                        "target_url": edge.target_url,
                        "anchor_text": edge.anchor_text,
                    }
                )

    # Orphan candidates: known internal URLs (e.g., from sitemaps) with zero observed inbound internal links,
    # excluding seed URLs. Explicitly labeled `orphan_candidate` because discovery may be incomplete.
    orphan_candidates = sorted(
        url
        for url in all_known_internal_urls
        if url not in seed_urls and graph.inbound_count(url) == 0
    )

    deep_pages = [
        {"url": url, "crawl_depth": depth}
        for url, depth in sorted(page_depths.items())
        if depth is not None and depth >= deep_page_threshold
    ]

    internal_count = sum(1 for e in graph.edges if e.is_internal)
    external_count = len(graph.edges) - internal_count

    analysis = LinkGraphAnalysis(
        total_edges=len(graph.edges),
        internal_edges=internal_count,
        external_edges=external_count,
        broken_internal_links=tuple(broken_internal),
        redirecting_internal_links=tuple(redirecting_internal),
        orphan_candidates=tuple(orphan_candidates),
        deep_pages=tuple(deep_pages),
    )
    return graph, analysis
