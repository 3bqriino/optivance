# Optivance — Universal Data Contracts

**Version:** `1.0.0` (Draft Specification — Phase 1)  
**Schema Standard:** JSON Schema Draft 2020-12 (`https://json-schema.org/draft/2020-12/schema`)  
**Serialization Format:** UTF-8 JSON (single documents) or JSONL (streaming large URL inventories).

---

## 1. Versioning & Compatibility Policy

1. Every contract payload MUST include `"schema_version": "1.0.0"` following Semantic Versioning (`MAJOR.MINOR.PATCH`).
2. **Additive changes** (new optional fields) increment `MINOR` and remain backward-compatible.
3. **Breaking changes** (renaming/removing required fields or narrowing enums) increment `MAJOR` and require a migration helper in `scripts/core/contracts.py`.
4. Unknown optional fields SHOULD be preserved or ignored gracefully (`additionalProperties: true` only inside explicit `metadata` / `extensions` objects; strict at top level to catch typos).
5. All timestamps MUST be ISO 8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`).

---

## 2. Contract 1: `WebsiteProfile` (`schemas/website-profile.schema.json`)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://optivance.dev/schemas/website-profile.schema.json",
  "title": "WebsiteProfile",
  "type": "object",
  "required": ["schema_version", "website_url", "website_type", "observed_at"],
  "additionalProperties": false,
  "properties": {
    "schema_version": { "type": "string", "const": "1.0.0" },
    "website_url": { "type": "string", "format": "uri" },
    "canonical_host": { "type": "string" },
    "website_type": {
      "type": "string",
      "enum": ["saas", "ecommerce", "publisher", "local_business", "documentation", "marketplace", "agency", "portfolio", "hybrid", "unknown"]
    },
    "cms_or_framework": { "type": "string" },
    "rendering_model": { "type": "string", "enum": ["static", "ssr", "hybrid", "csr_spa", "unknown"] },
    "primary_language": { "type": "string", "description": "BCP 47 language tag (e.g. en, en-US, fr)" },
    "additional_languages": { "type": "array", "items": { "type": "string" } },
    "target_markets": { "type": "array", "items": { "type": "string", "description": "ISO 3166-1 alpha-2 country codes" } },
    "sitemap_locations": { "type": "array", "items": { "type": "string", "format": "uri" } },
    "robots_txt_url": { "type": "string", "format": "uri" },
    "known_integrations": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["provider", "status"],
        "properties": {
          "provider": { "type": "string" },
          "status": { "type": "string", "enum": ["connected", "export_only", "unavailable", "unconfigured"] },
          "access_level": { "type": "string", "enum": ["read_only", "read_write", "unknown"] }
        }
      }
    },
    "business_goals": { "type": "array", "items": { "type": "string" } },
    "observed_at": { "type": "string", "format": "date-time" },
    "metadata": { "type": "object" }
  }
}
```

---

## 3. Contract 2: `UrlInventory` (`schemas/url-inventory.schema.json`)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://optivance.dev/schemas/url-inventory.schema.json",
  "title": "UrlInventoryRecord",
  "type": "object",
  "required": ["schema_version", "url", "discovery_source", "http_status", "crawlability", "indexability", "last_observed_at"],
  "additionalProperties": false,
  "properties": {
    "schema_version": { "type": "string", "const": "1.0.0" },
    "url": { "type": "string", "format": "uri" },
    "final_url": { "type": "string", "format": "uri" },
    "discovery_source": {
      "type": "array",
      "minItems": 1,
      "items": { "type": "string", "enum": ["seed", "sitemap", "internal_link", "gsc", "analytics", "user_supplied", "redirect_target"] }
    },
    "http_status": { "type": ["integer", "null"], "minimum": 100, "maximum": 599 },
    "redirect_chain": { "type": "array", "items": { "type": "string", "format": "uri" } },
    "canonical_url": { "type": ["string", "null"], "format": "uri" },
    "robots_directives": {
      "type": "object",
      "properties": {
        "robots_txt_allowed": { "type": ["boolean", "null"] },
        "meta_robots": { "type": "array", "items": { "type": "string" } },
        "x_robots_tag": { "type": "array", "items": { "type": "string" } }
      }
    },
    "crawlability": { "type": "string", "enum": ["crawlable", "blocked_by_robots", "unreachable", "redirected", "error", "unknown"] },
    "indexability": { "type": "string", "enum": ["indexable", "noindex", "canonicalized_elsewhere", "non_200", "blocked", "unknown"] },
    "crawl_depth": { "type": ["integer", "null"], "minimum": 0 },
    "inbound_internal_links": { "type": ["integer", "null"], "minimum": 0 },
    "content_hash": { "type": ["string", "null"] },
    "rendered_dom_checked": { "type": "boolean", "default": false },
    "gsc_index_verdict": { "type": ["string", "null"] },
    "last_observed_at": { "type": "string", "format": "date-time" }
  }
}
```

---

## 4. Contract 3: `SeoFinding` (`schemas/finding.schema.json`)

Every finding emitted by any Optivance script, agent, or workflow MUST conform to this schema. **Severity and Confidence are strictly orthogonal.**

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://optivance.dev/schemas/finding.schema.json",
  "title": "SeoFinding",
  "type": "object",
  "required": [
    "schema_version", "finding_id", "category", "affected_url", "finding_title",
    "description", "evidence", "evidence_source", "rule_provenance", "observed_at",
    "severity", "confidence", "impact", "effort", "risk",
    "recommendation", "verification_method", "status"
  ],
  "additionalProperties": false,
  "properties": {
    "schema_version": { "type": "string", "const": "1.0.0" },
    "finding_id": { "type": "string", "pattern": "^OPT-[A-Z0-9-]+-[0-9]{4,}$" },
    "category": {
      "type": "string",
      "enum": ["discovery", "crawlability", "indexability", "technical_seo", "on_page", "structured_data", "cwv_performance", "js_rendering", "international", "content_quality", "geo_aeo", "internal_linking", "backlinks", "growth_cro", "analytics", "security_safety"]
    },
    "affected_url": { "type": "string", "description": "Exact URL, URL pattern, or 'sitewide'" },
    "affected_url_count": { "type": "integer", "minimum": 1, "default": 1 },
    "finding_title": { "type": "string", "minLength": 5, "maxLength": 160 },
    "description": { "type": "string", "minLength": 10 },
    "evidence": {
      "type": "object",
      "required": ["summary"],
      "properties": {
        "summary": { "type": "string" },
        "measured_values": { "type": "object" },
        "raw_snippet": { "type": "string" },
        "limitations": { "type": "array", "items": { "type": "string" } }
      }
    },
    "evidence_source": {
      "type": "string",
      "enum": ["direct_http", "rendered_dom", "robots_txt", "xml_sitemap", "gsc_api", "url_inspection_api", "psi_crux_api", "bing_api", "analytics_api", "commercial_provider", "user_export", "manual_observation", "model_inference"]
    },
    "rule_provenance": {
      "type": "string",
      "enum": ["official_requirement", "industry_practice", "experimental", "configurable_default"]
    },
    "source_reference_url": { "type": "string", "format": "uri" },
    "observed_at": { "type": "string", "format": "date-time" },
    "severity": { "type": "string", "enum": ["Critical", "High", "Medium", "Low", "Informational"] },
    "confidence": { "type": "string", "enum": ["Confirmed", "High", "Medium", "Low", "Hypothesis", "Unknown"] },
    "impact": { "type": "string", "enum": ["High", "Medium", "Low"] },
    "effort": { "type": "string", "enum": ["Low", "Medium", "High"] },
    "risk": { "type": "string", "enum": ["Low", "Medium", "High"] },
    "recommendation": { "type": "string", "minLength": 10 },
    "verification_method": { "type": "string", "minLength": 5 },
    "status": { "type": "string", "enum": ["open", "verified", "suppressed", "in_progress", "resolved", "wont_fix"] },
    "suppression_reason": { "type": ["string", "null"] }
  }
}
```

---

## 5. Contract 4: `ActionPlan` (`schemas/action-plan.schema.json`)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://optivance.dev/schemas/action-plan.schema.json",
  "title": "ActionPlanItem",
  "type": "object",
  "required": [
    "schema_version", "action_id", "related_finding_ids", "objective",
    "proposed_changes", "risk", "approval_required", "validation_procedure", "rollback_instructions"
  ],
  "additionalProperties": false,
  "properties": {
    "schema_version": { "type": "string", "const": "1.0.0" },
    "action_id": { "type": "string", "pattern": "^ACT-[0-9]{4,}$" },
    "related_finding_ids": { "type": "array", "minItems": 1, "items": { "type": "string" } },
    "objective": { "type": "string" },
    "proposed_changes": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["target", "operation", "summary"],
        "properties": {
          "target": { "type": "string" },
          "operation": { "type": "string", "enum": ["create", "modify", "delete", "redirect", "configure", "publish"] },
          "summary": { "type": "string" },
          "dry_run_diff": { "type": "string" }
        }
      }
    },
    "dependencies": { "type": "array", "items": { "type": "string" } },
    "priority_score": { "type": "number", "minimum": 0, "maximum": 100, "description": "Internal decision-support score only; NOT a traffic/ranking forecast." },
    "risk": { "type": "string", "enum": ["Low", "Medium", "High"] },
    "approval_required": { "type": "boolean" },
    "approval_status": { "type": "string", "enum": ["pending", "approved", "rejected", "not_required"] },
    "validation_procedure": { "type": "string" },
    "rollback_instructions": { "type": "string" },
    "backup_reference": { "type": ["string", "null"] }
  }
}
```

---

## 6. Contract 5: `PerformanceSnapshot` (`schemas/performance-snapshot.schema.json`)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://optivance.dev/schemas/performance-snapshot.schema.json",
  "title": "PerformanceSnapshot",
  "type": "object",
  "required": ["schema_version", "source", "date_range", "data_freshness", "rows"],
  "additionalProperties": false,
  "properties": {
    "schema_version": { "type": "string", "const": "1.0.0" },
    "source": { "type": "string", "enum": ["gsc_api", "bing_webmaster_api", "ga4_api", "matomo_api", "user_export", "commercial_provider"] },
    "property_id": { "type": "string" },
    "date_range": {
      "type": "object",
      "required": ["start_date", "end_date"],
      "properties": {
        "start_date": { "type": "string", "format": "date" },
        "end_date": { "type": "string", "format": "date" }
      }
    },
    "data_freshness": {
      "type": "object",
      "required": ["fetched_at", "estimated_lag_days"],
      "properties": {
        "fetched_at": { "type": "string", "format": "date-time" },
        "estimated_lag_days": { "type": "integer", "minimum": 0 },
        "truncated": { "type": "boolean", "default": false },
        "notes": { "type": "string" }
      }
    },
    "rows": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "landing_page": { "type": ["string", "null"] },
          "query": { "type": ["string", "null"] },
          "country": { "type": ["string", "null"] },
          "device": { "type": ["string", "null"], "enum": ["desktop", "mobile", "tablet", null] },
          "clicks": { "type": ["number", "null"] },
          "impressions": { "type": ["number", "null"] },
          "ctr": { "type": ["number", "null"], "minimum": 0, "maximum": 1 },
          "average_position": { "type": ["number", "null"], "minimum": 1 }
        }
      }
    }
  }
}
```
