"""Image SEO audit: alt text quality, file size, format, dimensions and lazy loading (stdlib only).

Complements ``on_page`` (which already reports missing alt attributes and missing width/height):
this module looks at alt *quality*, measured file sizes, formats and loading behavior.

File sizes come from a bounded sample of HEAD requests (``max_size_checks``) through the same
SSRF-safe, budgeted client as the crawl. With no client, size checks are skipped and reported as such.
Lazy-loading advice never targets the first image on a page (it is often the LCP image).
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from scripts.audits.finding_builder import make_finding, ok_pages, utc_now_iso
from scripts.core.errors import BudgetExceededError
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult

_IMAGE_REF = "https://developers.google.com/search/docs/appearance/google-images"
_LAZY_REF = "https://web.dev/articles/browser-level-image-lazy-loading"
_FORMAT_REF = "https://developers.google.com/search/docs/appearance/google-images#supported-image-formats"

_EXT_RE = re.compile(r"\.(jpe?g|png|gif|webp|avif|svg|bmp|tiff?|ico|heic)$", re.IGNORECASE)
_FILENAME_ALT = re.compile(
    r"^(?:img|image|dsc|dscn|pic|photo|screenshot|wp-image|untitled|صورة)?[\s_\-]*\d{2,}[\w\-]*(?:\.\w{3,4})?$|\.(?:jpe?g|png|gif|webp|avif|svg)$",
    re.IGNORECASE,
)
_GENERIC_ALT = frozenset(
    {"image", "img", "photo", "picture", "pic", "logo", "icon", "banner", "صورة", "صوره", "لوجو", "شعار", "بانر"}
)
LEGACY_FORMATS = frozenset({"bmp", "tif", "tiff"})
MODERN_FORMATS = frozenset({"webp", "avif", "svg"})


def image_format(src: str, content_type: str | None = None) -> str:
    if content_type and content_type.lower().startswith("image/"):
        sub = content_type.split("/", 1)[1].split(";", 1)[0].strip().lower()
        return {"jpeg": "jpg", "svg+xml": "svg", "x-icon": "ico", "vnd.microsoft.icon": "ico"}.get(sub, sub)
    m = _EXT_RE.search(unquote(urlsplit(src).path))
    if not m:
        return "unknown"
    ext = m.group(1).lower()
    return "jpg" if ext == "jpeg" else ("tiff" if ext == "tif" else ext)


def alt_problem(alt: str | None) -> str | None:
    """Return a problem label for a present alt text, or None if it looks descriptive."""
    if alt is None or alt == "":
        return None  # missing alt is on_page's job; empty alt is valid for decorative images
    text = alt.strip()
    if not text:
        return "whitespace_only"
    if _FILENAME_ALT.search(text):
        return "looks_like_filename"
    if text.casefold() in _GENERIC_ALT:
        return "generic_word"
    return None  # long, descriptive alt text is fine: Google sets no length limit


def audit_images(
    crawl: CrawlResult,
    *,
    http_client: Any | None = None,
    max_size_checks: int = 15,
    large_bytes: int = 300_000,
    very_large_bytes: int = 1_000_000,
) -> dict[str, Any]:
    """Return ``{"summary": {...}, "findings": [...]}``."""
    now_iso = utc_now_iso()
    findings: list[dict[str, Any]] = []
    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="IMG", seq=seq, observed_at=now_iso, **kw))

    total = 0
    formats: Counter[str] = Counter()
    first_seen_on: dict[str, str] = {}
    bad_alt: list[dict[str, Any]] = []
    repeated_alt_pages: list[dict[str, Any]] = []
    lazy_first: list[str] = []
    no_lazy_heavy: list[dict[str, Any]] = []

    for url, page in ok_pages(crawl):
        ext = page.extracted
        assert ext is not None
        imgs = [i for i in ext.images if i.src and not i.src.startswith("data:")]
        total += len(imgs)
        for img in imgs:
            abs_src = urljoin(page.final_url or url, img.src)
            formats[image_format(abs_src)] += 1
            first_seen_on.setdefault(abs_src, url)
            problem = alt_problem(img.alt)
            if problem and len(bad_alt) < 200:
                bad_alt.append({"page": url, "src": abs_src, "alt": (img.alt or "")[:80], "problem": problem})
        alts = Counter((i.alt or "").strip().casefold() for i in imgs if (i.alt or "").strip())
        rep = [(a, n) for a, n in alts.items() if n >= 3]
        if rep:
            repeated_alt_pages.append({"page": url, "alt": rep[0][0][:80], "times": rep[0][1]})
        if imgs and imgs[0].loading == "lazy":
            lazy_first.append(url)
        if len(imgs) >= 8 and not any(i.loading == "lazy" for i in imgs[1:]):
            no_lazy_heavy.append({"page": url, "images": len(imgs)})

    # Bounded HEAD sample for real file sizes and types.
    measured: list[dict[str, Any]] = []
    size_status = "skipped_no_client"
    if http_client is not None and max_size_checks > 0:
        size_status = "measured"
        for src in list(first_seen_on)[:max_size_checks]:
            if urlsplit(src).scheme not in {"http", "https"}:
                continue
            try:
                resp = http_client.head(src)
            except BudgetExceededError:
                size_status = "partial_budget_exhausted"
                break
            except Exception as exc:  # noqa: BLE001 - recorded, never fatal
                measured.append({"src": src, "error": type(exc).__name__})
                continue
            length = resp.get_header("content-length")
            ctype = resp.get_header("content-type")
            ok = getattr(resp, "status_code", None) == 200
            size = int(length) if ok and length and length.strip().isdigit() else None
            measured.append({
                "src": src, "status": getattr(resp, "status_code", None), "bytes": size,
                "format": image_format(src, ctype), "page": first_seen_on[src],
            })

    large = [m for m in measured if isinstance(m.get("bytes"), int) and m["bytes"] >= large_bytes]
    legacy = [s for s in first_seen_on if image_format(s) in LEGACY_FORMATS]
    modern = sum(n for f, n in formats.items() if f in MODERN_FORMATS)
    summary: dict[str, Any] = {
        "images_observed": total,
        "unique_images": len(first_seen_on),
        "formats": dict(sorted(formats.items())),
        "modern_format_share": round(modern / total, 3) if total else None,
        "alt_text_problems": len(bad_alt),
        "size_checks": {
            "status": size_status,
            "checked": len(measured),
            "with_size_header": sum(1 for m in measured if isinstance(m.get("bytes"), int)),
            "large_files": len(large),
            "large_threshold_bytes": large_bytes,
        },
        "note": (
            "Missing alt and missing width/height are reported by the on-page audit. File sizes come from "
            f"HEAD requests on up to {max_size_checks} images; thresholds are configurable defaults, not Google limits."
        ),
    }

    if bad_alt:
        by_problem = Counter(b["problem"] for b in bad_alt)
        add(
            category="on_page",
            affected_url="sitewide",
            affected_url_count=len({b["page"] for b in bad_alt}),
            title=f"{len(bad_alt)} image(s) have alt text that does not describe the image",
            description=(
                "These alt texts are file names or a single generic word (\"image\", \"logo\"). "
                "Alt text helps blind users and tells Google Images what the picture shows."
            ),
            evidence_summary=", ".join(f"{k}: {v}" for k, v in sorted(by_problem.items())),
            measured_values={
                "by_problem": dict(by_problem),
                "sample": [{**b, "page": redact_url(b["page"]), "src": redact_url(b["src"])} for b in bad_alt[:12]],
            },
            recommendation=(
                "Write a short sentence about what the image shows (for a product: name, color, angle). "
                "Use alt=\"\" only for purely decorative images."
            ),
            verification_method="Re-crawl and confirm alt texts describe the image content.",
            source_reference_url=_IMAGE_REF,
            rule_provenance="official_requirement",
            severity="Low",
            confidence="High",
            impact="Low",
            effort="Low",
        )
    if repeated_alt_pages:
        add(
            category="on_page",
            affected_url="sitewide",
            affected_url_count=len(repeated_alt_pages),
            title="The same alt text is repeated on many images of a page",
            description="Three or more images on the same page share one alt text, so they are indistinguishable.",
            evidence_summary=f"{len(repeated_alt_pages)} page(s) repeat one alt text on 3+ images.",
            measured_values={"sample": [{**r, "page": redact_url(r["page"])} for r in repeated_alt_pages[:10]]},
            recommendation="Give each informative image its own description.",
            verification_method="Re-crawl and confirm alt texts are distinct per image.",
            source_reference_url=_IMAGE_REF,
            severity="Low",
            confidence="High",
            impact="Low",
            effort="Low",
        )
    if large:
        very = [m for m in large if m["bytes"] >= very_large_bytes]
        add(
            category="cwv_performance",
            affected_url="sitewide",
            affected_url_count=len({m["page"] for m in large}),
            title=f"{len(large)} image file(s) over {large_bytes // 1000} KB",
            description=(
                "Large image files slow down page loading, especially on mobile data, and can delay the "
                "largest visible element (LCP)."
            ),
            evidence_summary=f"{len(large)} of {len(measured)} sampled image(s) >= {large_bytes} bytes ({len(very)} >= {very_large_bytes}).",
            measured_values={
                "threshold_bytes": large_bytes,
                "files": [
                    {"src": redact_url(m["src"]), "bytes": m["bytes"], "format": m["format"], "page": redact_url(m["page"])}
                    for m in sorted(large, key=lambda x: -x["bytes"])[:12]
                ],
            },
            recommendation=(
                "Resize images to the largest size they are shown at, compress them, and serve WebP or AVIF "
                "(keep a JPEG/PNG fallback if you need old-browser support)."
            ),
            verification_method="Re-run the audit and confirm the sampled files are below the threshold.",
            source_reference_url=_IMAGE_REF,
            rule_provenance="configurable_default",
            severity="Medium" if very else "Low",
            confidence="Confirmed",
            impact="Medium",
            effort="Low",
            limitations=[f"Sampled {len(measured)} image(s) via HEAD Content-Length; others were not measured."],
        )
    if legacy:
        add(
            category="on_page",
            affected_url="sitewide",
            affected_url_count=len(legacy),
            title="Images use formats browsers handle poorly (BMP/TIFF)",
            description="BMP and TIFF are not supported by Google Images and most browsers will not display TIFF.",
            evidence_summary=f"{len(legacy)} image(s) with .bmp/.tif/.tiff extension.",
            measured_values={"sample": [redact_url(s) for s in legacy[:10]]},
            recommendation="Convert these images to WebP, AVIF, JPEG or PNG.",
            verification_method="Re-crawl and confirm no BMP/TIFF images remain.",
            source_reference_url=_FORMAT_REF,
            rule_provenance="official_requirement",
            severity="Medium",
            confidence="High",
            impact="Medium",
            effort="Low",
        )
    if lazy_first:
        add(
            category="cwv_performance",
            affected_url="sitewide",
            affected_url_count=len(lazy_first),
            title="The first image on the page is lazy-loaded",
            description=(
                "The first image is often the hero/LCP image. loading=\"lazy\" delays it until layout is known, "
                "which can make the page feel slower."
            ),
            evidence_summary=f"{len(lazy_first)} page(s) where the first <img> has loading=\"lazy\".",
            measured_values={"sample_urls": [redact_url(u) for u in lazy_first[:10]]},
            recommendation="Remove loading=\"lazy\" from above-the-fold images; consider fetchpriority=\"high\" on the hero image.",
            verification_method="Check the LCP element in a lab test (Lighthouse) and confirm it is not lazy-loaded.",
            source_reference_url=_LAZY_REF,
            severity="Low",
            confidence="Medium",
            impact="Medium",
            effort="Low",
            limitations=["Raw HTML order is used; the first <img> may not be the visible hero on every layout."],
        )
    if no_lazy_heavy:
        add(
            category="cwv_performance",
            affected_url="sitewide",
            affected_url_count=len(no_lazy_heavy),
            title="Image-heavy pages load every image immediately",
            description="Pages with 8+ images use no lazy loading, so off-screen images compete with visible content.",
            evidence_summary=f"{len(no_lazy_heavy)} page(s) with >= 8 images and none lazy-loaded after the first.",
            measured_values={"sample": [{**x, "page": redact_url(x["page"])} for x in no_lazy_heavy[:10]]},
            recommendation="Add loading=\"lazy\" to images below the fold only; keep the first visible images eager.",
            verification_method="Re-crawl and confirm below-the-fold images use loading=\"lazy\".",
            source_reference_url=_LAZY_REF,
            rule_provenance="configurable_default",
            severity="Low",
            confidence="Medium",
            impact="Low",
            effort="Low",
        )

    return {"summary": summary, "findings": findings}
