"""Optivance Phase 4 technical SEO audit orchestration and report rendering."""

from scripts.reporting.opportunity_model import UnifiedOpportunity, build_unified_opportunities
from scripts.reporting.technical_audit import (
    TechnicalAuditReport,
    deduplicate_and_prioritize_findings,
    render_markdown_report,
    run_technical_audit,
)

__all__ = [
    "UnifiedOpportunity",
    "build_unified_opportunities",
    "TechnicalAuditReport",
    "deduplicate_and_prioritize_findings",
    "render_markdown_report",
    "run_technical_audit",
]
