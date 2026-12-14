"""Keyword research, Arabic/English normalization, search intent, and explainable opportunity modeling (stdlib only).

Epistemic invariants:
- NEVER fabricates search volume, keyword difficulty, CPC, rankings, or traffic.
- Unavailable provider metrics remain explicitly ``None`` / ``"unavailable"`` (never ``0``).
- Preserves original query text alongside normalized form and Arabic orthographic variants.
- Separates observed metrics, provider estimates, heuristic scores, and model inferences.
"""

from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from scripts.crawler.crawl_site import CrawlResult

INTENT_LABELS: frozenset[str] = frozenset(
    {
        "informational",
        "navigational",
        "commercial_investigation",
        "transactional",
        "local",
        "mixed",
        "unknown",
    }
)

# Arabic Unicode block detection & diacritics/tatweel stripping (for variant keys only; original preserved)
_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_TRIM_RE = re.compile(r"^[\s\.,;:!?\-\"'()\[\]{}]+|[\s\.,;:!?\-\"'()\[\]{}]+$")

# Deterministic lexical intent rules (English + Arabic)
_TRANSACTIONAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(buy|price|pricing|cost|order|shop|discount|coupon|deal|subscribe|download|hire|book|quote)\b", re.I),
    re.compile(r"(شراء|سعر|أسعار|اسعار|تكلفة|طلب|حجز|خصم|كوبون|تحميل|اشتراك|توصيل)"),
)
_COMMERCIAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(best|top|review|reviews|vs|versus|compare|comparison|alternative|alternatives|pros and cons)\b", re.I),
    re.compile(r"(أفضل|افضل|مراجعة|مقارنة|بديل|بدائل|الفرق بين|مقابل)"),
)
_LOCAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(near me|nearby|in [a-z]{3,}|clinic|restaurant|store|office|hours|directions|cairo|riyadh|dubai|london|new york)\b", re.I),
    re.compile(r"(بالقرب مني|قريب مني|في الرياض|في جدة|في القاهرة|في دبي|أقرب|اقرب|فروع|عنوان)"),
)
_NAVIGATIONAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(login|sign in|signin|portal|official site|dashboard|support|contact us|homepage)\b", re.I),
    re.compile(r"(تسجيل الدخول|دخول|الموقع الرسمي|الدعم الفني|تواصل معنا)"),
)
_INFORMATIONAL_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(how|what|why|when|where|who|guide|tutorial|definition|meaning|examples?|checklist|tips|learn|explained)\b", re.I),
    re.compile(r"(كيف|ما هو|ما هي|لماذا|متى|أين|اين|دليل|شرح|تعريف|أمثلة|امثلة|نصائح|خطوات)"),
)

_STOPWORDS: frozenset[str] = frozenset(
    {
        "the", "a", "an", "and", "or", "for", "of", "to", "in", "on", "with", "by", "at", "from", "is", "are",
        "how", "what", "why", "best", "top", "guide",
        "في", "من", "على", "إلى", "الى", "عن", "مع", "و", "أو", "او", "ما", "هو", "هي", "كيف",
    }
)


def detect_query_language(text: str) -> str:
    """Detect primary language script: 'ar', 'en', 'mixed', or 'unknown'."""
    has_ar = bool(_ARABIC_CHAR_RE.search(text))
    has_en = bool(_LATIN_CHAR_RE.search(text))
    if has_ar and has_en:
        return "mixed"
    if has_ar:
        return "ar"
    if has_en:
        return "en"
    return "unknown"


def _arabic_orthographic_key(text: str) -> str:
    """Compute an Arabic orthographic fold key for candidate variant linking without overwriting original text."""
    folded = _ARABIC_DIACRITICS_RE.sub("", text)
    folded = (
        folded.replace("\u0622", "\u0627")  # آ -> ا
        .replace("\u0623", "\u0627")  # أ -> ا
        .replace("\u0625", "\u0627")  # إ -> ا
        .replace("\u0649", "\u064a")  # ى -> ي
        .replace("\u0629", "\u0647")  # ة -> ه
    )
    return folded


def normalize_keyword(raw_query: str) -> tuple[str, str, str]:
    """Deterministically normalize a keyword while preserving exact distinctions.

    Returns ``(normalized_query, variant_fold_key, language)``.
    - Unicode NFC normalized, collapsed whitespace, trimmed punctuation, lowercased Latin.
    - Arabic spelling variants (e.g. أ vs ا, ة vs ه) remain DISTINCT in ``normalized_query``
      and are linked only via ``variant_fold_key`` as candidate variants.
    """
    nfc = unicodedata.normalize("NFC", raw_query or "")
    cleaned = _WHITESPACE_RE.sub(" ", nfc).strip()
    cleaned = _PUNCT_TRIM_RE.sub("", cleaned)
    lang = detect_query_language(cleaned)
    normalized = cleaned.lower()
    variant_key = _arabic_orthographic_key(normalized) if lang in {"ar", "mixed"} else normalized
    return normalized, variant_key, lang


@dataclass(frozen=True)
class IntentClassification:
    """Explainable search intent classification with provenance."""

    intent: str
    confidence: str  # "Confirmed" | "High" | "Medium" | "Low" | "Unknown"
    evidence: tuple[str, ...]
    reasoning: str
    classification_source: str  # "manual_override" | "deterministic_lexical_rule" | "serp_evidence" | "model_inference"

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "confidence": self.confidence,
            "evidence": list(self.evidence),
            "reasoning": self.reasoning,
            "classification_source": self.classification_source,
        }


def classify_search_intent(
    query: str,
    *,
    manual_intent: str | None = None,
    brand_terms: Iterable[str] = (),
) -> IntentClassification:
    """Classify search intent deterministically with full reasoning and manual override support."""
    if manual_intent is not None:
        clean_manual = manual_intent.strip().lower()
        if clean_manual not in INTENT_LABELS:
            raise ValueError(f"Invalid manual_intent {manual_intent!r}; expected one of {sorted(INTENT_LABELS)}.")
        return IntentClassification(
            intent=clean_manual,
            confidence="High",
            evidence=(f"Manual operator override: {clean_manual}",),
            reasoning="Intent explicitly specified by user/operator override.",
            classification_source="manual_override",
        )

    norm, _, _ = normalize_keyword(query)
    if not norm:
        return IntentClassification(
            intent="unknown",
            confidence="Unknown",
            evidence=(),
            reasoning="Empty query cannot be classified.",
            classification_source="deterministic_lexical_rule",
        )

    matched: list[tuple[str, str]] = []
    brand_lower = [b.strip().lower() for b in brand_terms if b.strip()]
    if any(b in norm for b in brand_lower):
        matched.append(("navigational", "matches_supplied_brand_term"))

    for pat in _NAVIGATIONAL_PATTERNS:
        m = pat.search(norm)
        if m:
            matched.append(("navigational", f"token:{m.group(0)}"))
            break
    for pat in _TRANSACTIONAL_PATTERNS:
        m = pat.search(norm)
        if m:
            matched.append(("transactional", f"token:{m.group(0)}"))
            break
    for pat in _COMMERCIAL_PATTERNS:
        m = pat.search(norm)
        if m:
            matched.append(("commercial_investigation", f"token:{m.group(0)}"))
            break
    for pat in _LOCAL_PATTERNS:
        m = pat.search(norm)
        if m:
            matched.append(("local", f"token:{m.group(0)}"))
            break
    for pat in _INFORMATIONAL_PATTERNS:
        m = pat.search(norm)
        if m:
            matched.append(("informational", f"token:{m.group(0)}"))
            break

    unique_intents = list(dict.fromkeys(intent for intent, _ in matched))
    evidence = tuple(ev for _, ev in matched)

    if not unique_intents:
        return IntentClassification(
            intent="unknown",
            confidence="Low",
            evidence=("no_lexical_intent_modifier_detected",),
            reasoning="No explicit lexical intent modifier detected; SERP evidence or manual review needed.",
            classification_source="deterministic_lexical_rule",
        )
    if len(unique_intents) == 1:
        return IntentClassification(
            intent=unique_intents[0],
            confidence="Medium",
            evidence=evidence,
            reasoning=f"Matched deterministic lexical signal(s) for '{unique_intents[0]}' (SERP not verified).",
            classification_source="deterministic_lexical_rule",
        )
    return IntentClassification(
        intent="mixed",
        confidence="Medium",
        evidence=evidence,
        reasoning=f"Query contains overlapping intent signals: {', '.join(unique_intents)}.",
        classification_source="deterministic_lexical_rule",
    )


@dataclass
class KeywordRecord:
    """Normalized keyword with explicit provenance and optional provider metrics (never fabricated)."""

    original_query: str
    normalized_query: str
    variant_fold_key: str
    language: str
    source: str  # "seed" | "csv_import" | "json_import" | "crawl_title" | "crawl_heading" | "sitemap_slug" | "competitor_supplied" | "provider_dataset"
    collection_method: str
    intent: IntentClassification
    provider_volume: int | None = None
    provider_difficulty: float | None = None
    provider_cpc: float | None = None
    metrics_status: str = "unavailable"  # "unavailable" | "provider_supplied"
    business_relevance: float | None = None  # User-supplied 0..1 optional relevance
    existing_urls: list[str] = field(default_factory=list)
    arabic_variants: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_query": self.original_query,
            "normalized_query": self.normalized_query,
            "variant_fold_key": self.variant_fold_key,
            "language": self.language,
            "source": self.source,
            "collection_method": self.collection_method,
            "intent": self.intent.to_dict(),
            "metrics_status": self.metrics_status,
            "provider_metrics": {
                "search_volume": self.provider_volume,
                "keyword_difficulty": self.provider_difficulty,
                "cpc": self.provider_cpc,
            },
            "business_relevance": self.business_relevance,
            "existing_urls": list(self.existing_urls),
            "arabic_variants": list(self.arabic_variants),
        }


@dataclass(frozen=True)
class KeywordOpportunity:
    """Transparent, decomposable heuristic opportunity assessment (zero fabricated volume)."""

    normalized_query: str
    intent: str
    heuristic_score: float  # 0..100 transparent internal heuristic only
    score_components: dict[str, float]
    metrics_status: str  # "unavailable" | "provider_supplied"
    existing_coverage: str  # "covered" | "uncovered"
    competitor_coverage: bool
    serp_evidence_available: bool
    estimated_effort: str  # "Low" | "Medium" | "High"
    methodology_note: str = (
        "Internal Optivance heuristic score decomposed by intent fit, relevance, coverage gap, "
        "and evidence availability. NOT a search-volume or ranking guarantee."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "normalized_query": self.normalized_query,
            "intent": self.intent,
            "heuristic_score": self.heuristic_score,
            "score_components": dict(self.score_components),
            "metrics_status": self.metrics_status,
            "existing_coverage": self.existing_coverage,
            "competitor_coverage": self.competitor_coverage,
            "serp_evidence_available": self.serp_evidence_available,
            "estimated_effort": self.estimated_effort,
            "methodology_note": self.methodology_note,
        }


@dataclass(frozen=True)
class KeywordCluster:
    """Deterministic keyword cluster preserving primary/secondary roles and shared intent."""

    cluster_id: str
    primary_keyword: str
    secondary_keywords: tuple[str, ...]
    shared_intent: str
    language: str
    shared_tokens: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "cluster_id": self.cluster_id,
            "primary_keyword": self.primary_keyword,
            "secondary_keywords": list(self.secondary_keywords),
            "shared_intent": self.shared_intent,
            "language": self.language,
            "shared_tokens": list(self.shared_tokens),
        }


def _optional_int(val: Any) -> int | None:
    if val is None or str(val).strip() == "":
        return None
    try:
        parsed = int(float(str(val).strip()))
        return parsed if parsed >= 0 else None
    except ValueError:
        return None


def _optional_float(val: Any) -> float | None:
    if val is None or str(val).strip() == "":
        return None
    try:
        parsed = float(str(val).strip())
        return parsed if parsed >= 0 else None
    except ValueError:
        return None


def import_keywords_from_csv(
    csv_text_or_path: str | Path,
    *,
    source: str = "csv_import",
    brand_terms: Iterable[str] = (),
) -> list[KeywordRecord]:
    """Import keywords from a CSV file or CSV string preserving provider metrics only if explicitly present."""
    if isinstance(csv_text_or_path, Path) or (
        isinstance(csv_text_or_path, str) and "\n" not in csv_text_or_path and Path(csv_text_or_path).is_file()
    ):
        raw_text = Path(csv_text_or_path).read_text(encoding="utf-8-sig")
    else:
        raw_text = str(csv_text_or_path)

    reader = csv.DictReader(io.StringIO(raw_text))
    records: list[KeywordRecord] = []
    for row in reader:
        norm_row = {str(k).strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
        q = norm_row.get("keyword") or norm_row.get("query") or norm_row.get("term") or ""
        if not q:
            continue
        norm_q, vkey, lang = normalize_keyword(q)
        if not norm_q:
            continue
        manual_intent = norm_row.get("intent") or None
        intent = classify_search_intent(q, manual_intent=manual_intent, brand_terms=brand_terms)
        vol = _optional_int(norm_row.get("search_volume") or norm_row.get("volume"))
        kd = _optional_float(norm_row.get("keyword_difficulty") or norm_row.get("kd"))
        cpc = _optional_float(norm_row.get("cpc"))
        rel = _optional_float(norm_row.get("business_relevance"))
        if rel is not None:
            rel = min(1.0, max(0.0, rel))
        has_provider_metrics = any(m is not None for m in (vol, kd, cpc))
        records.append(
            KeywordRecord(
                original_query=q,
                normalized_query=norm_q,
                variant_fold_key=vkey,
                language=norm_row.get("language") or lang,
                source=source,
                collection_method="csv_import",
                intent=intent,
                provider_volume=vol,
                provider_difficulty=kd,
                provider_cpc=cpc,
                metrics_status="provider_supplied" if has_provider_metrics else "unavailable",
                business_relevance=rel,
            )
        )
    return records


def import_keywords_from_json(
    json_text_or_path: str | Path | dict[str, Any] | list[Any],
    *,
    source: str = "json_import",
    brand_terms: Iterable[str] = (),
) -> list[KeywordRecord]:
    """Import keywords from a JSON file, JSON string, or already-parsed dict/list."""
    if isinstance(json_text_or_path, (dict, list)):
        data: Any = json_text_or_path
    elif isinstance(json_text_or_path, Path) or (
        isinstance(json_text_or_path, str) and not json_text_or_path.lstrip().startswith(("[", "{")) and Path(json_text_or_path).is_file()
    ):
        data = json.loads(Path(json_text_or_path).read_text(encoding="utf-8-sig"))
    else:
        data = json.loads(str(json_text_or_path))

    items = data.get("keywords", []) if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ValueError("JSON keyword import must be a list or an object containing a 'keywords' list.")

    records: list[KeywordRecord] = []
    for item in items:
        if isinstance(item, str):
            q = item.strip()
            meta: Mapping[str, Any] = {}
        elif isinstance(item, dict):
            q = str(item.get("keyword") or item.get("query") or "").strip()
            meta = item
        else:
            continue
        if not q:
            continue
        norm_q, vkey, lang = normalize_keyword(q)
        if not norm_q:
            continue
        intent = classify_search_intent(
            q,
            manual_intent=meta.get("intent") if isinstance(meta.get("intent"), str) else None,
            brand_terms=brand_terms,
        )
        vol = _optional_int(meta.get("search_volume") or meta.get("volume"))
        kd = _optional_float(meta.get("keyword_difficulty") or meta.get("kd"))
        cpc = _optional_float(meta.get("cpc"))
        rel = _optional_float(meta.get("business_relevance"))
        if rel is not None:
            rel = min(1.0, max(0.0, rel))
        has_provider_metrics = any(m is not None for m in (vol, kd, cpc))
        records.append(
            KeywordRecord(
                original_query=q,
                normalized_query=norm_q,
                variant_fold_key=vkey,
                language=str(meta.get("language") or lang),
                source=str(meta.get("source") or source),
                collection_method="json_import",
                intent=intent,
                provider_volume=vol,
                provider_difficulty=kd,
                provider_cpc=cpc,
                metrics_status="provider_supplied" if has_provider_metrics else "unavailable",
                business_relevance=rel,
            )
        )
    return records


def extract_keywords_from_crawl(
    crawl: CrawlResult,
    *,
    brand_terms: Iterable[str] = (),
) -> list[KeywordRecord]:
    """Extract candidate keywords from Phase 4 crawled titles and H1 headings."""
    records: list[KeywordRecord] = []
    for url in sorted(crawl.pages):
        page = crawl.pages[url]
        if page.http_status != 200 or page.extracted is None:
            continue
        if page.extracted.title and page.extracted.title.strip():
            raw = page.extracted.title.strip()
            norm_q, vkey, lang = normalize_keyword(raw)
            if norm_q:
                rec = KeywordRecord(
                    original_query=raw,
                    normalized_query=norm_q,
                    variant_fold_key=vkey,
                    language=lang,
                    source="crawl_title",
                    collection_method="phase4_html_title_extraction",
                    intent=classify_search_intent(raw, brand_terms=brand_terms),
                    existing_urls=[url],
                )
                records.append(rec)
        for h in page.extracted.headings:
            if h.level == 1 and h.text.strip():
                raw = h.text.strip()
                norm_q, vkey, lang = normalize_keyword(raw)
                if norm_q:
                    rec = KeywordRecord(
                        original_query=raw,
                        normalized_query=norm_q,
                        variant_fold_key=vkey,
                        language=lang,
                        source="crawl_heading",
                        collection_method="phase4_html_h1_extraction",
                        intent=classify_search_intent(raw, brand_terms=brand_terms),
                        existing_urls=[url],
                    )
                    records.append(rec)
    return records


def _meaningful_tokens(text: str) -> set[str]:
    folded = _arabic_orthographic_key(text)
    tokens = [t for t in re.split(r"[^\w\u0600-\u06FF]+", folded) if len(t) >= 2 and t not in _STOPWORDS]
    return set(tokens)


def cluster_keywords(records: list[KeywordRecord]) -> tuple[list[KeywordCluster], list[str]]:
    """Deterministically cluster keywords sharing intent and >=50% meaningful token overlap.

    Returns ``(clusters, unclustered_keywords)`` — unresolved keywords remain independent.
    """
    deduped = _deduplicate_records(records)
    used: set[str] = set()
    clusters: list[KeywordCluster] = []
    unclustered: list[str] = []

    ordered = sorted(deduped, key=lambda r: (len(r.normalized_query), r.normalized_query))
    token_map = {r.normalized_query: _meaningful_tokens(r.normalized_query) for r in ordered}

    seq = 0
    for rec in ordered:
        q = rec.normalized_query
        if q in used:
            continue
        q_tokens = token_map[q]
        if not q_tokens:
            unclustered.append(q)
            used.add(q)
            continue

        members: list[KeywordRecord] = [rec]
        for other in ordered:
            oq = other.normalized_query
            if oq == q or oq in used:
                continue
            # Preserve intent boundaries: do not merge clearly different intents
            if (
                rec.intent.intent != "unknown"
                and other.intent.intent != "unknown"
                and rec.intent.intent != other.intent.intent
            ):
                continue
            o_tokens = token_map[oq]
            if not o_tokens:
                continue
            overlap = q_tokens & o_tokens
            min_len = min(len(q_tokens), len(o_tokens))
            # Match if exact Arabic orthographic variant OR strong token overlap (>= 50% of shorter query, at least 1 shared)
            if rec.variant_fold_key == other.variant_fold_key or (
                len(overlap) >= max(1, (min_len + 1) // 2) and len(overlap) / len(q_tokens | o_tokens) >= 0.4
            ):
                members.append(other)

        if len(members) >= 2:
            seq += 1
            for m in members:
                used.add(m.normalized_query)
            shared = set.intersection(*(token_map[m.normalized_query] for m in members))
            clusters.append(
                KeywordCluster(
                    cluster_id=f"KWC-{seq:04d}",
                    primary_keyword=members[0].normalized_query,
                    secondary_keywords=tuple(m.normalized_query for m in members[1:]),
                    shared_intent=rec.intent.intent,
                    language=rec.language,
                    shared_tokens=tuple(sorted(shared)),
                )
            )
        else:
            used.add(q)
            unclustered.append(q)

    return clusters, sorted(unclustered)


def _deduplicate_records(records: list[KeywordRecord]) -> list[KeywordRecord]:
    by_norm: dict[str, KeywordRecord] = {}
    by_fold: dict[str, list[str]] = {}
    for rec in records:
        existing = by_norm.get(rec.normalized_query)
        if existing is None:
            copy_rec = KeywordRecord(
                original_query=rec.original_query,
                normalized_query=rec.normalized_query,
                variant_fold_key=rec.variant_fold_key,
                language=rec.language,
                source=rec.source,
                collection_method=rec.collection_method,
                intent=rec.intent,
                provider_volume=rec.provider_volume,
                provider_difficulty=rec.provider_difficulty,
                provider_cpc=rec.provider_cpc,
                metrics_status=rec.metrics_status,
                business_relevance=rec.business_relevance,
                existing_urls=list(rec.existing_urls),
                arabic_variants=list(rec.arabic_variants),
            )
            by_norm[rec.normalized_query] = copy_rec
            by_fold.setdefault(rec.variant_fold_key, []).append(rec.normalized_query)
        else:
            for u in rec.existing_urls:
                if u not in existing.existing_urls:
                    existing.existing_urls.append(u)
            if existing.provider_volume is None and rec.provider_volume is not None:
                existing.provider_volume = rec.provider_volume
                existing.metrics_status = "provider_supplied"

    # Link distinct Arabic orthographic variants without merging them
    for fold_key, norms in by_fold.items():
        if len(norms) > 1:
            for n in norms:
                by_norm[n].arabic_variants = sorted(other for other in norms if other != n)

    return [by_norm[k] for k in sorted(by_norm)]


def analyze_keywords(
    records: list[KeywordRecord],
    *,
    competitor_keywords: set[str] | None = None,
    serp_available_queries: set[str] | None = None,
) -> dict[str, Any]:
    """Deduplicate, cluster, and score keyword opportunities without fabricating provider metrics."""
    deduped = _deduplicate_records(records)
    clusters, unclustered = cluster_keywords(deduped)
    comp_set = {normalize_keyword(k)[0] for k in (competitor_keywords or set())}
    serp_set = {normalize_keyword(k)[0] for k in (serp_available_queries or set())}

    opportunities: list[KeywordOpportunity] = []
    for rec in deduped:
        has_coverage = len(rec.existing_urls) > 0
        comp_cov = rec.normalized_query in comp_set
        serp_avail = rec.normalized_query in serp_set

        # Transparent, decomposable heuristic components (sum max 100)
        intent_pts = {
            "transactional": 25.0,
            "commercial_investigation": 25.0,
            "local": 22.0,
            "informational": 18.0,
            "mixed": 15.0,
            "navigational": 12.0,
            "unknown": 8.0,
        }.get(rec.intent.intent, 8.0)
        relevance_pts = round((rec.business_relevance if rec.business_relevance is not None else 0.5) * 30.0, 2)
        gap_pts = 25.0 if not has_coverage else 10.0
        comp_pts = 10.0 if comp_cov else 0.0
        serp_pts = 10.0 if serp_avail else 0.0
        total = round(intent_pts + relevance_pts + gap_pts + comp_pts + serp_pts, 2)

        effort = "Low" if has_coverage else ("High" if rec.intent.intent in {"commercial_investigation", "mixed"} else "Medium")

        opportunities.append(
            KeywordOpportunity(
                normalized_query=rec.normalized_query,
                intent=rec.intent.intent,
                heuristic_score=total,
                score_components={
                    "intent_fit": intent_pts,
                    "business_relevance": relevance_pts,
                    "coverage_gap": gap_pts,
                    "competitor_signal": comp_pts,
                    "serp_evidence_bonus": serp_pts,
                },
                metrics_status=rec.metrics_status,
                existing_coverage="covered" if has_coverage else "uncovered",
                competitor_coverage=comp_cov,
                serp_evidence_available=serp_avail,
                estimated_effort=effort,
            )
        )

    opportunities.sort(key=lambda o: (-o.heuristic_score, o.normalized_query))

    return {
        "total_input_records": len(records),
        "unique_keywords": len(deduped),
        "provider_metrics_available_count": sum(1 for r in deduped if r.metrics_status == "provider_supplied"),
        "keywords": [r.to_dict() for r in deduped],
        "clusters": [c.to_dict() for c in clusters],
        "unclustered_keywords": unclustered,
        "opportunities": [o.to_dict() for o in opportunities],
    }
