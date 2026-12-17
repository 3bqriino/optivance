"""E-commerce SEO audit: product and category pages, Product structured data, duplicates,
out-of-stock products, product canonicals and product descriptions (stdlib only).

Epistemic invariants:
- A site is treated as a store only when product pages are observed (Product markup, og:type=product,
  or a product URL pattern). Otherwise the module reports ``store_detected: false`` and emits nothing.
- Structured data is read from raw HTML. Markup injected by JavaScript is not seen; every finding
  about missing markup says so in its limitations.
- Never judges description quality by length; only missing or reused (identical) descriptions are reported.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote, urlsplit

from scripts.audits.finding_builder import (
    first_str,
    make_finding,
    microdata_of_type,
    nodes_of_type,
    ok_pages,
    utc_now_iso,
)
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawledPage, CrawlResult

_PRODUCT_REF = "https://developers.google.com/search/docs/appearance/structured-data/product"
_MERCHANT_REF = "https://developers.google.com/search/docs/appearance/structured-data/merchant-listing"
_ECOM_REF = "https://developers.google.com/search/docs/specialty/ecommerce"
_CANON_REF = "https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls"
_JS_LIMITATION = "Structured data is read from raw HTML; markup injected by JavaScript is not observed."

_PRODUCT_SEGMENTS = frozenset({"product", "products", "p", "item", "items", "dp", "منتج", "منتجات"})
_CATEGORY_SEGMENTS = frozenset(
    {"category", "categories", "collection", "collections", "product-category", "shop", "store", "c",
     "department", "قسم", "اقسام", "أقسام", "تصنيف", "تصنيفات", "متجر"}
)
_OUT_OF_STOCK = ("outofstock", "soldout", "discontinued")
_WS = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _WS.sub(" ", text or "").strip().casefold()


def _path_segments(url: str) -> list[str]:
    return [s for s in unquote(urlsplit(url).path).lower().split("/") if s]


def _url_looks_like_product(url: str) -> bool:
    segs = _path_segments(url)
    return any(seg in _PRODUCT_SEGMENTS and i < len(segs) - 1 for i, seg in enumerate(segs))


def _url_looks_like_category(url: str) -> bool:
    segs = _path_segments(url)
    return bool(segs) and any(seg in _CATEGORY_SEGMENTS for seg in segs)


def _effective_canonical(page: CrawledPage) -> str | None:
    if page.html_canonicals:
        return page.html_canonicals[0]
    if page.http_canonicals:
        return page.http_canonicals[0]
    return None


def _strip_url(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/') or '/'}"


@dataclass
class _Product:
    url: str
    name: str
    has_markup: bool
    markup_source: str  # "json-ld" | "microdata" | "none"
    has_offers: bool = False
    has_price: bool = False
    has_currency: bool = False
    has_availability: bool = False
    availability: str | None = None
    has_rating: bool = False
    rating_missing_count: bool = False
    description: str = ""
    meta_description: str = ""
    canonical: str | None = None
    content_hash: str | None = None
    missing: list[str] = field(default_factory=list)


def _offer_fields(offers: Any) -> dict[str, Any]:
    items = offers if isinstance(offers, list) else [offers]
    got = {"price": False, "currency": False, "availability": None}
    for off in items:
        if not isinstance(off, dict):
            continue
        spec = off.get("priceSpecification")
        spec = spec[0] if isinstance(spec, list) and spec else spec
        price = first_str(off.get("price")) or first_str(off.get("lowPrice"))
        if not price and isinstance(spec, dict):
            price = first_str(spec.get("price"))
        currency = first_str(off.get("priceCurrency"))
        if not currency and isinstance(spec, dict):
            currency = first_str(spec.get("priceCurrency"))
        got["price"] = got["price"] or bool(price)
        got["currency"] = got["currency"] or bool(currency)
        if got["availability"] is None:
            got["availability"] = first_str(off.get("availability"))
    return got


def _read_product(url: str, page: CrawledPage) -> _Product | None:
    ext = page.extracted
    assert ext is not None
    nodes = nodes_of_type(page, "Product", "ProductGroup", "IndividualProduct")
    micro = microdata_of_type(page, "Product", "ProductGroup", "IndividualProduct")
    og_product = ext.open_graph.get("og:type", "").lower() in {"product", "og:product", "product.item"}
    by_url = _url_looks_like_product(url)
    # Several Product entities on one page usually means a listing (category), not a product page.
    if len(nodes) + len(micro) >= 3:
        return None
    if not (nodes or micro or og_product or by_url):
        return None

    h1 = next((h.text.strip() for h in ext.headings if h.level == 1 and h.text.strip()), "")
    prod = _Product(
        url=url,
        name=h1 or (ext.title or "").strip(),
        has_markup=bool(nodes or micro),
        markup_source="json-ld" if nodes else ("microdata" if micro else "none"),
        meta_description=(ext.meta_descriptions[0] if ext.meta_descriptions else "").strip(),
        canonical=_effective_canonical(page),
        content_hash=page.content_hash,
    )
    if nodes:
        node = nodes[0]
        prod.name = first_str(node.get("name")) or prod.name
        prod.description = first_str(node.get("description")) or ""
        offers = node.get("offers")
        if offers:
            prod.has_offers = True
            of = _offer_fields(offers)
            prod.has_price, prod.has_currency = of["price"], of["currency"]
            prod.availability = of["availability"]
            prod.has_availability = bool(of["availability"])
        rating = node.get("aggregateRating")
        if isinstance(rating, dict):
            prod.has_rating = True
            if first_str(rating.get("ratingValue")) and not (
                first_str(rating.get("reviewCount")) or first_str(rating.get("ratingCount"))
            ):
                prod.rating_missing_count = True
        elif node.get("review"):
            prod.has_rating = True
    elif micro:
        props = micro[0]
        prod.name = (props.get("name") or [prod.name])[0]
        prod.description = (props.get("description") or [""])[0]
        prod.has_offers = bool(props.get("offers") or props.get("price"))
        prod.has_price = bool(props.get("price") or props.get("lowPrice"))
        prod.has_currency = bool(props.get("priceCurrency"))
        avail = props.get("availability")
        prod.availability = avail[0] if avail else None
        prod.has_availability = bool(avail)
        prod.has_rating = bool(props.get("aggregateRating") or props.get("ratingValue") or props.get("review"))

    if prod.has_markup:
        if not prod.has_offers:
            prod.missing.append("offers")
        else:
            if not prod.has_price:
                prod.missing.append("offers.price")
            if not prod.has_currency:
                prod.missing.append("offers.priceCurrency")
            if not prod.has_availability:
                prod.missing.append("offers.availability")
    return prod


def _is_out_of_stock(availability: str | None) -> bool:
    if not availability:
        return False
    key = availability.rsplit("/", 1)[-1].replace(" ", "").replace("_", "").lower()
    return any(k in key for k in _OUT_OF_STOCK)


def audit_ecommerce(crawl: CrawlResult) -> dict[str, Any]:
    """Audit product and category pages. Returns ``{"summary": {...}, "findings": [...]}``."""
    now_iso = utc_now_iso()
    products: list[_Product] = []
    category_pages: list[str] = []
    for url, page in ok_pages(crawl):
        prod = _read_product(url, page)
        if prod is not None:
            products.append(prod)
            continue
        listing = bool(nodes_of_type(page, "CollectionPage", "ItemList", "OfferCatalog")) or len(
            nodes_of_type(page, "Product")
        ) >= 3
        if listing or _url_looks_like_category(url):
            category_pages.append(url)

    summary: dict[str, Any] = {
        "store_detected": bool(products),
        "product_pages": len(products),
        "category_pages": len(category_pages),
        "with_product_markup": sum(1 for p in products if p.has_markup),
        "with_offers": sum(1 for p in products if p.has_offers),
        "with_price": sum(1 for p in products if p.has_price),
        "with_rating": sum(1 for p in products if p.has_rating),
        "out_of_stock": sum(1 for p in products if _is_out_of_stock(p.availability)),
        "sample_product_urls": [redact_url(p.url) for p in products[:10]],
        "sample_category_urls": [redact_url(u) for u in category_pages[:10]],
        "note": (
            "Page types come from Product markup, og:type and URL patterns. Prices, stock and ratings are "
            "read from the site's own markup only; nothing is estimated."
        ),
    }
    findings: list[dict[str, Any]] = []
    if not products:
        return {"summary": summary, "findings": findings}

    seq = 0

    def add(**kw: Any) -> None:
        nonlocal seq
        seq += 1
        findings.append(make_finding(prefix="ECM", seq=seq, observed_at=now_iso, **kw))

    # 1. Product-looking URLs with no Product markup at all.
    no_markup = [p for p in products if not p.has_markup]
    for p in no_markup:
        add(
            category="structured_data",
            affected_url=p.url,
            title="Product page has no Product structured data",
            description=(
                "This page looks like a product page (URL pattern or og:type=product) but no Product markup "
                "was found. Without it, price, stock and rating cannot appear in Google's product results."
            ),
            evidence_summary="0 Product entities in JSON-LD or microdata.",
            measured_values={"product_markup": False, "detected_by": "url_or_og_type", "name": p.name[:120]},
            recommendation=(
                "Add Product JSON-LD with name, image, description and an Offer (price, priceCurrency, "
                "availability). Add aggregateRating only if real reviews are shown on the page."
            ),
            verification_method="Fetch the page HTML and confirm a Product entity with offers is present.",
            source_reference_url=_PRODUCT_REF,
            severity="Medium",
            confidence="Medium",
            impact="High",
            effort="Low",
            limitations=[_JS_LIMITATION, "Page type inferred from URL pattern or og:type; confirm it is a product."],
        )

    # 2. Product markup without full offer details.
    for p in products:
        if p.has_markup and p.missing:
            required_missing = [m for m in p.missing if m != "offers.availability"]
            add(
                category="structured_data",
                affected_url=p.url,
                title=(
                    "Product structured data is missing offer details"
                    if required_missing
                    else "Product structured data has no stock availability"
                ),
                description=(
                    f"The Product markup on this page is missing: {', '.join(p.missing)}. Google's merchant "
                    "listing results need a price and currency; availability tells shoppers if it is in stock."
                ),
                evidence_summary=f"Missing Product properties: {', '.join(p.missing)}.",
                measured_values={"missing_properties": p.missing, "markup_source": p.markup_source},
                recommendation=(
                    "Complete the Offer: price, priceCurrency (ISO 4217, e.g. EGP or SAR) and availability "
                    "(https://schema.org/InStock or OutOfStock). Keep values identical to what the page shows."
                ),
                verification_method="Re-fetch the page and confirm the Offer has price, priceCurrency and availability.",
                source_reference_url=_MERCHANT_REF,
                rule_provenance="official_requirement" if required_missing else "industry_practice",
                severity="Medium" if required_missing else "Low",
                confidence="High",
                impact="Medium",
                effort="Low",
                limitations=[_JS_LIMITATION],
            )
        if p.rating_missing_count:
            add(
                category="structured_data",
                affected_url=p.url,
                title="Product rating has no review or rating count",
                description="aggregateRating has a ratingValue but neither reviewCount nor ratingCount.",
                evidence_summary="aggregateRating.ratingValue present; reviewCount and ratingCount absent.",
                measured_values={"aggregateRating": "ratingValue_only"},
                recommendation="Add reviewCount or ratingCount that matches the reviews visible on the page.",
                verification_method="Re-fetch the page and confirm aggregateRating includes reviewCount or ratingCount.",
                source_reference_url=_PRODUCT_REF,
                rule_provenance="official_requirement",
                severity="Low",
                confidence="High",
                impact="Low",
                effort="Low",
            )

    # 3. Out-of-stock products (one sitewide summary).
    oos = [p for p in products if _is_out_of_stock(p.availability)]
    if oos:
        add(
            category="content_quality",
            affected_url="sitewide",
            affected_url_count=len(oos),
            title=f"{len(oos)} product page(s) marked out of stock or discontinued",
            description=(
                "These products declare OutOfStock, SoldOut or Discontinued in their markup. Temporarily "
                "unavailable products should usually stay live; permanently removed ones need a plan."
            ),
            evidence_summary=f"{len(oos)} product(s) with out-of-stock availability in Offer markup.",
            measured_values={
                "count": len(oos),
                "sample": [{"url": redact_url(p.url), "availability": p.availability} for p in oos[:15]],
            },
            recommendation=(
                "Temporarily out of stock: keep the page indexable, show a restock date or close alternatives. "
                "Discontinued for good: 301-redirect to the closest replacement or its category, or return 404/410 "
                "if nothing fits. Do not noindex pages that will come back."
            ),
            verification_method="Review each listed product's status and confirm the chosen handling is live.",
            source_reference_url=_ECOM_REF,
            severity="Informational",
            confidence="High",
            impact="Medium",
            effort="Medium",
        )

    # 4. Duplicate products: same name (or same body hash) on several URLs that do not share a canonical.
    groups: dict[str, list[_Product]] = defaultdict(list)
    for p in products:
        if p.name:
            groups["n:" + _norm(p.name)].append(p)
    hash_groups: dict[str, list[_Product]] = defaultdict(list)
    for p in products:
        if p.content_hash:
            hash_groups[p.content_hash].append(p)
    seen_sets: set[frozenset[str]] = set()
    for key, members in list(groups.items()) + [("h:" + k, v) for k, v in hash_groups.items()]:
        if len(members) < 2:
            continue
        urls = frozenset(m.url for m in members)
        if urls in seen_sets:
            continue
        targets = {_strip_url(m.canonical or m.url) for m in members}
        if len(targets) <= 1:
            continue  # already consolidated to one canonical
        seen_sets.add(urls)
        add(
            category="indexability",
            affected_url=members[0].url,
            affected_url_count=len(members),
            title=f"Same product appears on {len(members)} URLs without one canonical",
            description=(
                "Several product URLs show the same product "
                + ("name" if key.startswith("n:") else "page body")
                + " but each points to a different canonical, so they compete with each other in search."
            ),
            evidence_summary=f"{len(members)} URLs, {len(targets)} different canonical targets.",
            measured_values={
                "match_on": "product_name" if key.startswith("n:") else "identical_html_hash",
                "product_name": members[0].name[:120],
                "urls": [redact_url(m.url) for m in members[:10]],
                "canonicals": sorted(redact_url(t) for t in targets)[:10],
            },
            recommendation=(
                "Pick one main URL for the product and point the others' rel=canonical to it, or 301-redirect "
                "the extras. If they are real variants (size, color), give each a distinct name and description."
            ),
            verification_method="Re-crawl the URLs and confirm they share one canonical target.",
            source_reference_url=_CANON_REF,
            severity="Medium",
            confidence="High" if key.startswith("h:") else "Medium",
            impact="Medium",
            effort="Low",
            limitations=["Name match can include legitimate variants; review before consolidating."],
        )

    # 5. Product canonicals pointing at a non-product page (home or category).
    product_roots = {_strip_url(p.url) for p in products}
    for p in products:
        if not p.canonical:
            continue
        target = _strip_url(p.canonical)
        if target == _strip_url(p.url) or target in product_roots:
            continue
        path = urlsplit(target).path.strip("/")
        if path == "" or _url_looks_like_category(target):
            add(
                category="indexability",
                affected_url=p.url,
                title="Product page canonical points to the home or a category page",
                description=(
                    "The canonical tag tells Google to index a different, non-product page instead of this "
                    "product, so the product may never appear in search."
                ),
                evidence_summary=f"rel=canonical -> {redact_url(p.canonical)}",
                measured_values={"canonical": redact_url(p.canonical), "target_kind": "home" if not path else "category"},
                recommendation="Make the product's canonical point to itself (or to its main variant URL).",
                verification_method="Fetch the page and confirm rel=canonical references the product URL.",
                source_reference_url=_CANON_REF,
                severity="High",
                confidence="High",
                impact="High",
                effort="Low",
            )
    no_canonical = [p for p in products if not p.canonical]
    if no_canonical:
        add(
            category="indexability",
            affected_url="sitewide",
            affected_url_count=len(no_canonical),
            title=f"{len(no_canonical)} product page(s) have no canonical tag",
            description=(
                "Product pages are often reachable through several URLs (category paths, tracking or filter "
                "parameters). A self-referencing canonical tells Google which one to index."
            ),
            evidence_summary=f"{len(no_canonical)} product page(s) without rel=canonical (HTML or HTTP header).",
            measured_values={"count": len(no_canonical), "sample_urls": [redact_url(p.url) for p in no_canonical[:10]]},
            recommendation="Add <link rel=\"canonical\" href=\"...\"> with the product's preferred URL to every product page.",
            verification_method="Fetch product pages and confirm a canonical is present.",
            source_reference_url=_CANON_REF,
            severity="Low",
            confidence="Confirmed",
            impact="Medium",
            effort="Low",
        )

    # 6. Descriptions: missing everywhere, or the same text reused across different products.
    no_desc = [p for p in products if not p.description and not p.meta_description]
    if no_desc:
        add(
            category="content_quality",
            affected_url="sitewide",
            affected_url_count=len(no_desc),
            title=f"{len(no_desc)} product page(s) have no product or meta description",
            description="Neither the Product markup nor a meta description gives a description for these products.",
            evidence_summary=f"{len(no_desc)} product(s): no Product.description and no meta description.",
            measured_values={"count": len(no_desc), "sample_urls": [redact_url(p.url) for p in no_desc[:10]]},
            recommendation=(
                "Write a short original description for each product: what it is, who it is for, key specs "
                "and what makes it different. Use it in the page, the meta description and Product.description."
            ),
            verification_method="Re-fetch the pages and confirm a description is present.",
            source_reference_url=_PRODUCT_REF,
            severity="Low",
            confidence="High",
            impact="Medium",
            effort="Medium",
            limitations=[_JS_LIMITATION],
        )
    desc_groups: dict[str, list[_Product]] = defaultdict(list)
    for p in products:
        text = _norm(p.description or p.meta_description)
        if len(text) >= 40:
            desc_groups[text].append(p)
    for text, members in desc_groups.items():
        names = {_norm(m.name) for m in members}
        if len(members) < 2 or len(names) < 2:
            continue
        add(
            category="content_quality",
            affected_url=members[0].url,
            affected_url_count=len(members),
            title=f"Same description reused on {len(members)} different products",
            description=(
                "Different products share an identical description (often copied from the manufacturer), "
                "which gives search engines nothing to tell the pages apart."
            ),
            evidence_summary=f"Identical description text on {len(members)} product pages with different names.",
            measured_values={
                "description_excerpt": text[:140],
                "urls": [redact_url(m.url) for m in members[:10]],
            },
            recommendation="Rewrite each product's description in your own words with the details that are unique to it.",
            verification_method="Re-crawl and confirm each product has a distinct description.",
            source_reference_url=_ECOM_REF,
            severity="Medium",
            confidence="High",
            impact="Medium",
            effort="Medium",
        )

    return {"summary": summary, "findings": findings}
