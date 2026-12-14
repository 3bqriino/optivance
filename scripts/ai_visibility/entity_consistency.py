"""Entity consistency audit across crawled pages, JSON-LD, Open Graph, and title branding (stdlib only).

Epistemic invariants (OPT-06):
- Never invents missing business facts and never infers sensitive personal attributes.
- Distinguishes evaluated-consistent (consistent=True, status='consistent'),
  evaluated-inconsistent (consistent=False, status='inconsistent'), and
  not-evaluated due to insufficient evidence (consistent=None, status='not_evaluated',
  reason='insufficient_entities').
- Never awards a passing consistency verdict when zero entities are observed.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from scripts.crawler.crawl_site import CrawlResult

_TITLE_SEP_RE = re.compile(r"\s(?:\||—|–|-)\s")


@dataclass(frozen=True)
class EntityConsistencyReport:
    observed_organization_names: tuple[str, ...]
    observed_brand_names: tuple[str, ...]
    observed_authors: tuple[str, ...]
    inconsistencies: tuple[str, ...]
    consistent: bool | None
    status: str = "not_evaluated"  # "consistent" | "inconsistent" | "not_evaluated"
    reason: str | None = None
    evidence_sources: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "consistent": self.consistent,
            "reason": self.reason,
            "observed_organization_names": list(self.observed_organization_names),
            "observed_brand_names": list(self.observed_brand_names),
            "observed_authors": list(self.observed_authors),
            "evidence_sources": list(self.evidence_sources),
            "inconsistencies": list(self.inconsistencies),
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
    """Compare organization/brand/author declarations across JSON-LD, Open Graph, and repeated title suffixes."""
    org_names: set[str] = set()
    brand_names: set[str] = set()
    authors: set[str] = set()
    sources: set[str] = set()
    title_suffixes: Counter[str] = Counter()

    for page in crawl.pages.values():
        if page.http_status != 200 or page.extracted is None:
            continue
        ext = page.extracted

        # 1. Open Graph og:site_name
        og_site = ext.open_graph.get("og:site_name", "").strip()
        if og_site:
            brand_names.add(og_site)
            sources.add("og:site_name")

        # 2. JSON-LD Organization / Corporation / LocalBusiness / Brand / Person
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
                    sources.add("json_ld:organization")
                if "Brand" in types and name:
                    brand_names.add(name)
                    sources.add("json_ld:brand")
                if "Person" in types and name:
                    # Track Person separately as author/person — never blindly treat as Organization
                    authors.add(name)
                    sources.add("json_ld:person")
                author = node.get("author")
                if isinstance(author, str) and author.strip():
                    authors.add(author.strip())
                    sources.add("json_ld:author")
                elif isinstance(author, dict) and str(author.get("name", "")).strip():
                    authors.add(str(author["name"]).strip())
                    sources.add("json_ld:author")

        # 3. Title brand suffix (only promoted when repeated consistently across >=2 pages)
        if ext.title:
            parts = _TITLE_SEP_RE.split(ext.title.strip())
            if len(parts) >= 2:
                candidate = parts[-1].strip()
                if 2 <= len(candidate) <= 50:
                    title_suffixes[candidate] += 1

    if not brand_names and not org_names:
        for suffix, count in title_suffixes.items():
            if count >= 2:
                brand_names.add(suffix)
                sources.add("html_title_suffix")

    # Determine if sufficient org/brand entities exist to evaluate consistency
    total_brand_org_entities = len(org_names) + len(brand_names)
    if total_brand_org_entities == 0:
        return EntityConsistencyReport(
            observed_organization_names=(),
            observed_brand_names=(),
            observed_authors=tuple(sorted(authors)),
            inconsistencies=(),
            consistent=None,
            status="not_evaluated",
            reason="insufficient_entities",
            evidence_sources=tuple(sorted(sources)),
        )

    inconsistencies: list[str] = []
    if len(org_names) > 1:
        inconsistencies.append(
            f"Multiple distinct Organization names observed in JSON-LD: {sorted(org_names)}."
        )
    if len(brand_names) > 1:
        inconsistencies.append(
            f"Multiple distinct Brand / og:site_name values observed: {sorted(brand_names)}."
        )
    if expected_organization_name:
        exp_clean = expected_organization_name.strip()
        observed_all = org_names | brand_names
        if observed_all and exp_clean not in observed_all:
            inconsistencies.append(
                f"Expected organization name {exp_clean!r} does not match observed names {sorted(observed_all)}."
            )
    if org_names and brand_names and not (org_names & brand_names):
        inconsistencies.append(
            f"JSON-LD Organization name(s) {sorted(org_names)} differ from og:site_name / Brand {sorted(brand_names)}."
        )

    is_consistent = len(inconsistencies) == 0
    return EntityConsistencyReport(
        observed_organization_names=tuple(sorted(org_names)),
        observed_brand_names=tuple(sorted(brand_names)),
        observed_authors=tuple(sorted(authors)),
        inconsistencies=tuple(inconsistencies),
        consistent=is_consistent,
        status="consistent" if is_consistent else "inconsistent",
        reason=None if is_consistent else "conflicting_entity_names",
        evidence_sources=tuple(sorted(sources)),
    )
