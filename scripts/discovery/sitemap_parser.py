"""Secure, bounded XML sitemap and sitemap-index parser (stdlib only).

Security properties:
- Explicitly rejects any XML containing ``<!DOCTYPE`` or ``<!ENTITY`` declarations
  before invoking ``xml.etree.ElementTree``, preventing XXE and Billion Laughs
  entity-expansion attacks.
- Safe bounded gzip decompression (64 KiB streaming chunks) rejecting gzip bombs
  exceeding ``max_bytes`` (default 50 MiB per Sitemaps Protocol 0.9).
- Enforces 50,000 URL ceiling per sitemap (Sitemaps Protocol 0.9).
- Validates extracted URLs via Phase 3 ``validate_url_syntax`` (rejecting
  disallowed schemes and embedded credentials).
"""

from __future__ import annotations

import gzip
import io
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any

from scripts.core.errors import SecurityError, URLValidationError
from scripts.core.url_safety import validate_url_syntax

MAX_SITEMAP_BYTES = 50 * 1024 * 1024  # 50 MiB (Sitemaps Protocol 0.9)
MAX_SITEMAP_URLS = 50_000  # 50,000 URLs per sitemap
_GZIP_CHUNK_SIZE = 65536
_UNSAFE_XML_DECL_RE = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_UNSAFE_XML_DECL_TEXT_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


class SitemapSecurityError(SecurityError):
    """Raised when a sitemap violates XXE, entity-expansion, or size/bomb limits."""

    error_code = "SITEMAP_SECURITY_ERROR"
    exit_code = 15

    def __init__(self, message: str, *, reason: str, details: dict[str, Any] | None = None) -> None:
        self.reason = reason
        merged = dict(details or {})
        merged["reason"] = reason
        super().__init__(message, details=merged)


@dataclass(frozen=True)
class SitemapEntry:
    """Single URL entry extracted from a standard XML sitemap."""

    loc: str
    lastmod: str | None = None
    hreflang_alternates: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class SitemapIndexEntry:
    """Child sitemap entry extracted from a ``<sitemapindex>``."""

    loc: str
    lastmod: str | None = None


@dataclass(frozen=True)
class SitemapParseResult:
    """Structured result of parsing one XML sitemap or sitemap index."""

    kind: str  # "urlset" | "sitemapindex" | "invalid"
    urls: tuple[SitemapEntry, ...] = ()
    child_sitemaps: tuple[SitemapIndexEntry, ...] = ()
    invalid_urls: tuple[str, ...] = ()
    truncated_url_limit: bool = False
    warnings: tuple[str, ...] = ()
    error: str | None = None


def decompress_bounded_gzip(raw_bytes: bytes, *, max_bytes: int = MAX_SITEMAP_BYTES) -> bytes:
    """Safely decompress gzip bytes with a hard streaming byte cap (defeats gzip bombs)."""
    out = bytearray()
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw_bytes), mode="rb") as gz:
            while True:
                chunk = gz.read(_GZIP_CHUNK_SIZE)
                if not chunk:
                    break
                if len(out) + len(chunk) > max_bytes:
                    raise SitemapSecurityError(
                        f"Decompressed gzip sitemap exceeds maximum limit ({max_bytes} bytes).",
                        reason="gzip_bomb_or_oversized",
                        details={"limit_bytes": max_bytes},
                    )
                out.extend(chunk)
    except SitemapSecurityError:
        raise
    except (OSError, EOFError, ValueError) as exc:
        raise SitemapSecurityError(
            "Malformed or corrupted gzip sitemap payload.",
            reason="malformed_gzip",
        ) from exc
    return bytes(out)


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1].lower()
    return tag.lower()


def parse_sitemap_bytes(
    raw_bytes: bytes,
    *,
    max_bytes: int = MAX_SITEMAP_BYTES,
    max_urls: int = MAX_SITEMAP_URLS,
    allow_gzip: bool = True,
) -> SitemapParseResult:
    """Parse XML sitemap or sitemap index bytes with XXE, gzip-bomb, and limit enforcement."""
    if len(raw_bytes) > max_bytes:
        raise SitemapSecurityError(
            f"Sitemap payload ({len(raw_bytes)} bytes) exceeds maximum limit ({max_bytes} bytes).",
            reason="sitemap_too_large",
            details={"size_bytes": len(raw_bytes), "limit_bytes": max_bytes},
        )

    xml_bytes = raw_bytes
    # Detect gzip magic header (1f 8b)
    if xml_bytes.startswith(b"\x1f\x8b"):
        if not allow_gzip:
            raise SitemapSecurityError(
                "Gzip-compressed sitemaps are disabled by policy.",
                reason="gzip_disallowed",
            )
        xml_bytes = decompress_bounded_gzip(xml_bytes, max_bytes=max_bytes)

    # Reject UTF-16 / UTF-32 BOMs or NUL-padded encodings to prevent encoding-based XXE regex bypasses
    if xml_bytes.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00")) or b"\x00" in xml_bytes[:64]:
        try:
            decoded_check = xml_bytes.decode("utf-16", errors="ignore")
        except Exception:
            decoded_check = ""
        if _UNSAFE_XML_DECL_TEXT_RE.search(decoded_check):
            raise SitemapSecurityError(
                "XML DOCTYPE/ENTITY declarations are strictly forbidden in sitemaps (UTF-16 XXE defense).",
                reason="xml_doctype_or_entity_forbidden",
            )
        raise SitemapSecurityError(
            "Only UTF-8 XML sitemaps are permitted (UTF-16/UTF-32/NUL-byte encodings rejected).",
            reason="unsupported_xml_encoding",
        )

    # Strip UTF-8 BOM if present
    if xml_bytes.startswith(b"\xef\xbb\xbf"):
        xml_bytes = xml_bytes[3:]

    # Explicit XXE & entity-expansion defense BEFORE XML parsing (both bytes and decoded UTF-8)
    if _UNSAFE_XML_DECL_RE.search(xml_bytes) or _UNSAFE_XML_DECL_TEXT_RE.search(
        xml_bytes.decode("utf-8", errors="ignore")
    ):
        raise SitemapSecurityError(
            "XML DOCTYPE/ENTITY declarations are strictly forbidden in sitemaps (XXE/entity defense).",
            reason="xml_doctype_or_entity_forbidden",
        )

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        return SitemapParseResult(
            kind="invalid",
            error=f"Malformed XML sitemap: {exc}",
        )

    root_tag = _strip_ns(root.tag)
    invalid_urls: list[str] = []
    warnings: list[str] = []

    if root_tag == "urlset":
        entries: list[SitemapEntry] = []
        truncated = False
        for child in root:
            if _strip_ns(child.tag) != "url":
                continue
            if len(entries) >= max_urls:
                truncated = True
                warnings.append(f"Sitemap exceeded max URL limit ({max_urls}); remaining entries truncated.")
                break

            loc: str | None = None
            lastmod: str | None = None
            alternates: list[tuple[str, str]] = []

            for sub in child:
                sub_tag = _strip_ns(sub.tag)
                if sub_tag == "loc" and sub.text:
                    loc = sub.text.strip()
                elif sub_tag == "lastmod" and sub.text:
                    lastmod = sub.text.strip()
                elif sub_tag == "link":
                    rel = (sub.attrib.get("rel") or "").strip().lower()
                    hreflang = (sub.attrib.get("hreflang") or "").strip()
                    href = (sub.attrib.get("href") or "").strip()
                    if rel == "alternate" and hreflang and href:
                        try:
                            validate_url_syntax(href)
                            alternates.append((hreflang, href))
                        except URLValidationError:
                            invalid_urls.append(href)

            if not loc:
                continue
            try:
                validate_url_syntax(loc)
            except URLValidationError:
                invalid_urls.append(loc)
                continue

            entries.append(
                SitemapEntry(
                    loc=loc,
                    lastmod=lastmod,
                    hreflang_alternates=tuple(alternates),
                )
            )

        return SitemapParseResult(
            kind="urlset",
            urls=tuple(entries),
            invalid_urls=tuple(invalid_urls),
            truncated_url_limit=truncated,
            warnings=tuple(warnings),
        )

    if root_tag == "sitemapindex":
        children: list[SitemapIndexEntry] = []
        truncated = False
        for child in root:
            if _strip_ns(child.tag) != "sitemap":
                continue
            if len(children) >= max_urls:
                truncated = True
                warnings.append(f"Sitemap index exceeded limit ({max_urls}); remaining entries truncated.")
                break
            loc = None
            lastmod = None
            for sub in child:
                sub_tag = _strip_ns(sub.tag)
                if sub_tag == "loc" and sub.text:
                    loc = sub.text.strip()
                elif sub_tag == "lastmod" and sub.text:
                    lastmod = sub.text.strip()
            if not loc:
                continue
            try:
                validate_url_syntax(loc)
            except URLValidationError:
                invalid_urls.append(loc)
                continue
            children.append(SitemapIndexEntry(loc=loc, lastmod=lastmod))

        return SitemapParseResult(
            kind="sitemapindex",
            child_sitemaps=tuple(children),
            invalid_urls=tuple(invalid_urls),
            truncated_url_limit=truncated,
            warnings=tuple(warnings),
        )

    return SitemapParseResult(
        kind="invalid",
        error=f"Unsupported XML root element <{root_tag}> (expected <urlset> or <sitemapindex>).",
    )
