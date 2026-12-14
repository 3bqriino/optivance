"""Optivance optional Tier 2 safe JavaScript rendering and DOM parity comparison."""

from scripts.rendering.render_page import (
    DEFAULT_MAX_SUBRESOURCES,
    DEFAULT_RENDER_TIMEOUT_MS,
    DOMParityComparison,
    RenderResult,
    check_browser_request_allowed,
    compare_raw_and_rendered_dom,
    is_playwright_available,
    render_page_safe,
)

__all__ = [
    "DEFAULT_MAX_SUBRESOURCES",
    "DEFAULT_RENDER_TIMEOUT_MS",
    "DOMParityComparison",
    "RenderResult",
    "is_playwright_available",
    "check_browser_request_allowed",
    "compare_raw_and_rendered_dom",
    "render_page_safe",
]
