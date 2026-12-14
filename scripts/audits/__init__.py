"""Optivance Tier 1 technical SEO audit modules."""

from scripts.audits.hreflang import audit_hreflang, is_valid_hreflang_code
from scripts.audits.indexability import audit_indexability
from scripts.audits.on_page import audit_on_page
from scripts.audits.structured_data import StructuredDataAuditResult, audit_structured_data

__all__ = [
    "audit_indexability",
    "audit_on_page",
    "StructuredDataAuditResult",
    "audit_structured_data",
    "is_valid_hreflang_code",
    "audit_hreflang",
]
