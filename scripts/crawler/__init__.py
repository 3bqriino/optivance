"""Optivance bounded crawler, HTML extraction, redirect tracing, and link graph."""

from scripts.crawler.crawl_site import (
    CrawlConfig,
    CrawledPage,
    CrawlResult,
    crawl_site,
    is_url_in_scope,
)
from scripts.crawler.html_extract import (
    ExtractedHTML,
    ExtractedHeading,
    ExtractedImage,
    ExtractedLink,
    ExtractedMicrodataItem,
    extract_html_signals,
    parse_link_header,
)
from scripts.crawler.link_graph import LinkEdge, LinkGraph, LinkGraphAnalysis, build_link_graph
from scripts.crawler.redirect_trace import RedirectTrace, trace_redirects

__all__ = [
    "ExtractedHeading",
    "ExtractedLink",
    "ExtractedImage",
    "ExtractedMicrodataItem",
    "ExtractedHTML",
    "extract_html_signals",
    "parse_link_header",
    "RedirectTrace",
    "trace_redirects",
    "LinkEdge",
    "LinkGraph",
    "LinkGraphAnalysis",
    "build_link_graph",
    "CrawlConfig",
    "CrawledPage",
    "CrawlResult",
    "is_url_in_scope",
    "crawl_site",
]
