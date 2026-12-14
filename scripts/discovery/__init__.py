"""Optivance URL discovery, sitemap analysis, and RFC 9309 robots.txt parser."""

from scripts.discovery.robots_parser import (
    DEFAULT_ROBOTS_USER_AGENT,
    MAX_ROBOTS_BYTES,
    MAX_ROBOTS_REDIRECTS,
    RobotsEvaluation,
    RobotsFetchResult,
    RobotsRule,
    RobotsTxtParser,
    fetch_and_parse_robots,
    parse_robots_txt,
)
from scripts.discovery.sitemap_index import (
    DEFAULT_MAX_SITEMAP_COUNT,
    DEFAULT_MAX_SITEMAP_DEPTH,
    SitemapDiscoveryResult,
    discover_sitemaps_from_url,
)
from scripts.discovery.sitemap_parser import (
    MAX_SITEMAP_BYTES,
    MAX_SITEMAP_URLS,
    SitemapEntry,
    SitemapParseResult,
    SitemapSecurityError,
    decompress_bounded_gzip,
    parse_sitemap_bytes,
)
from scripts.discovery.url_discovery import (
    DEFAULT_TRACKING_PARAMS,
    DiscoveredURL,
    URLInventoryBuilder,
    normalize_url,
)

__all__ = [
    "DEFAULT_ROBOTS_USER_AGENT",
    "MAX_ROBOTS_BYTES",
    "MAX_ROBOTS_REDIRECTS",
    "RobotsRule",
    "RobotsEvaluation",
    "RobotsFetchResult",
    "RobotsTxtParser",
    "parse_robots_txt",
    "fetch_and_parse_robots",
    "DEFAULT_TRACKING_PARAMS",
    "DiscoveredURL",
    "URLInventoryBuilder",
    "normalize_url",
    "MAX_SITEMAP_BYTES",
    "MAX_SITEMAP_URLS",
    "SitemapEntry",
    "SitemapParseResult",
    "SitemapSecurityError",
    "decompress_bounded_gzip",
    "parse_sitemap_bytes",
    "DEFAULT_MAX_SITEMAP_COUNT",
    "DEFAULT_MAX_SITEMAP_DEPTH",
    "SitemapDiscoveryResult",
    "discover_sitemaps_from_url",
]
