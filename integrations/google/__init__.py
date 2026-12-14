"""Optional Google Search & Analytics adapters (OAuth 2.0 read-only / API key)."""

from integrations.google.ga4 import GA4Adapter
from integrations.google.gsc import GSCAdapter
from integrations.google.psi_crux import PSICrUXAdapter

__all__ = ["GSCAdapter", "PSICrUXAdapter", "GA4Adapter"]
