"""Entity consistency audit across crawled pages, JSON-LD, and supplied brand metadata (stdlib only).

Never invents missing business facts and never infers sensitive personal attributes.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from scripts.crawler.crawl_site import CrawlResult


@dataclass(frozen=True)
class EntityConsistencyReport:
    observed_organization_names: tuple[str, ...]
    observed_brand_names: tuple[str, ...]
    observed_authors: tuple[str, ...]
    inconsistencies: tuple[str, ...]
    consistent: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "observed_organization_names": list(self.observed_organization_names),
            "observed_brand_names": list(self.observed_brand_names),
            "observed_authors": list(self.observed_authors),
            "inconsistencies": list(self.inconsistencies),
            "consistent": self.consistent,
        }


def _collect_nodes(obj: Any) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    if isinstance(obj, list):
        for item in obj:
            nodes.extend(_collect_nodes(item))
    elif isinstance(obj, dict):
        if "@graph" in obj and isinstance(obj["@graph"], list):
            nodes.extend(_collect_nodes(obj["@graph"]))
        else:
            nodes.append(obj)
    return nodes


def check_entity_consistency(
    crawl: CrawlResult,
    *,
    expected_organization_name: str | None = None,
) -> EntityConsistencyReport:
    """Compare organization/brand/author declarations across JSON-LD, Open Graph, and supplied expectations."""
    org_names: set[str] = set()
    brand_names: set[str] = set()
    authors: set[str] = set()

    for page in crawl.pages.values():
        if page.http_status != 200 or page.extracted is None:
            continue
        ext = page.extracted
        og_site = ext.open_graph.get("og:site_name", "").strip()
        if og_site:
            brand_names.add(og_site)

        for raw_block in ext.json_ld_blocks:
            try:
                parsed = json.loads(raw_block)
            except json.JSONDecodeError:
                continue
            for node in _collect_nodes(parsed):
                ntype = node.get("@type")
                types = ntype if isinstance(ntype, list) else [ntype]
                name = str(node.get("name", "")).strip()
                if any(t in {"Organization", "Corporation", "LocalBusiness"} for t in types) and name:
                    org_names.add(name)
                if "Brand" in types and name:
                    brand_names.add(name)
                author = node.get("author")
                if isinstance(author, str) and author.strip():
                    authors.add(author.strip())
                elif isinstance(author, dict) and str(author.get("name", "")).strip():
                    authors.add(str(author["name"]).strip())

    inconsistencies: list[str] = []
    if len(org_names) > 1:
        inconsistencies.append(
            f"Multiple distinct Organization names observed in JSON-LD: {sorted(org_names)}."
        )
    if expected_organization_name:
        exp_clean = expected_organization_name.strip()
        if org_names and exp_clean not in org_names:
            inconsistencies.append(
                f"Expected organization name {exp_clean!r} does not match observed JSON-LD names {sorted(org_names)}."
            )
    if org_names and brand_names and not (org_names & brand_names):
        inconsistencies.append(
            f"JSON-LD Organization name(s) {sorted(org_names)} differ from og:site_name / Brand {sorted(brand_names)}."
        )

    return EntityConsistencyReport(
        observed_organization_names=tuple(sorted(org_names)),
        observed_brand_names=tuple(sorted(brand_names)),
        observed_authors=tuple(sorted(authors)),
        inconsistencies=tuple(inconsistencies),
        consistent=len(inconsistencies) == 0,
    )
