"""Arabic SEO query intelligence: orthographic folding, loanword/transliteration bridging,
dialect detection (Egyptian / Gulf / Levantine / MSA), searcher need (information / product /
service), and meaning-based grouping of differently-worded queries (stdlib only).

Epistemic invariants:
- Every result here is a deterministic *lexical heuristic*. It never claims search volume,
  ranking, or that two queries share a SERP; it says *why* they look related so a human or a
  SERP/provider dataset can confirm.
- The original query text is always preserved next to its folded / conceptual forms.
- Unknown words are kept as residual stems instead of being guessed into a concept.

Example: "شركة تصميم موقع", "أفضل شركة تعمل موقع" and "حد يعمل موقع إلكتروني" all reduce to the
core concepts {build, website} with a *service* need, so they land in one group.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

LEXICON_VERSION = "1.0.0"

_ARABIC_DIACRITICS_RE = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
_TATWEEL = "ـ"
_TOKEN_SPLIT_RE = re.compile(r"[^\w؀-ۿ]+")
_ARABIC_CHAR_RE = re.compile(r"[؀-ۿ]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")

_CHAR_FOLDS = {
    "آ": "ا",  # آ -> ا
    "أ": "ا",  # أ -> ا
    "إ": "ا",  # إ -> ا
    "ٱ": "ا",  # ٱ -> ا
    "ى": "ي",  # ى -> ي
    "ة": "ه",  # ة -> ه
    "ؤ": "و",  # ؤ -> و
    "ئ": "ي",  # ئ -> ي
    "ی": "ي",  # Persian ی -> ي
    "ک": "ك",  # Persian ک -> ك
    "ہ": "ه",  # Urdu ہ -> ه
}
_DIGIT_FOLDS = {ord(a): str(i) for i, a in enumerate("٠١٢٣٤٥٦٧٨٩")} | {
    ord(a): str(i) for i, a in enumerate("۰۱۲۳۴۵۶۷۸۹")
}


def fold_arabic(text: str) -> str:
    """Deep orthographic fold used only for matching (never for display).

    Removes diacritics and tatweel, unifies alef/hamza seats, alef maqsura, taa marbuta,
    Persian letters and Arabic-Indic digits, and lowercases Latin text.
    """
    s = unicodedata.normalize("NFKC", text or "")
    s = _ARABIC_DIACRITICS_RE.sub("", s).replace(_TATWEEL, "")
    s = "".join(_CHAR_FOLDS.get(ch, ch) for ch in s).translate(_DIGIT_FOLDS)
    return " ".join(s.lower().split())


# Light stemming is deliberately conservative: loanwords such as "لابتوب" or "ايفون" must survive.
_DEFINITE_PREFIXES = ("وبال", "وال", "بال", "كال", "فال", "لل", "ال")
_PLURAL_SUFFIXES = ("ات", "ين", "ون")
_PRONOUN_SUFFIXES = ("ها", "هم", "كم", "نا")


def light_stem(token: str) -> str:
    """Strip a definite-article clitic and one plural/pronoun suffix from a folded Arabic token.

    Single-letter clitics (ب ل ف ك) are not stripped because they collide with loanword initials;
    a leading conjunction "و" is stripped only from tokens of five letters or more.
    """
    t = token
    if not _ARABIC_CHAR_RE.search(t):
        return t
    for p in _DEFINITE_PREFIXES:
        if t.startswith(p) and len(t) - len(p) >= 3:
            t = t[len(p):]
            break
    else:
        if t.startswith("و") and len(t) >= 5:
            t = t[1:]
    for s in _PLURAL_SUFFIXES + _PRONOUN_SUFFIXES:
        if t.endswith(s) and len(t) - len(s) >= 4:
            t = t[: -len(s)]
            break
    return t


# ---------------------------------------------------------------------------
# Concept lexicon. Surface forms are written naturally and folded at import time.
# Multi-word phrases are matched before single tokens (longest first).
# "modifier" concepts describe the query (best, price, provider) without changing its topic.
# ---------------------------------------------------------------------------

_CONCEPTS: dict[str, dict[str, Any]] = {
    "seo": {
        "kind": "topic",
        "forms": ["seo", "s.e.o", "سيو", "اس اي او", "تحسين محركات البحث", "تحسين محركات بحث",
                  "تهيئة محركات البحث", "تحسين الظهور في جوجل", "تصدر جوجل", "تصدر نتائج البحث",
                  "search engine optimization"],
    },
    "website": {
        "kind": "topic",
        "forms": ["موقع الكتروني", "موقع إلكتروني", "مواقع الكترونيه", "ويب سايت", "ويبسايت", "سايت",
                  "موقع", "مواقع", "website", "websites", "web site", "site", "web", "ويب", "صفحه هبوط",
                  "landing page", "لاندنج بيج"],
    },
    "online_store": {
        "kind": "topic",
        "forms": ["متجر الكتروني", "متجر إلكتروني", "متجر", "متاجر", "ستور", "اون لاين ستور", "online store",
                  "ecommerce", "e-commerce", "store", "shopify", "شوبيفاي", "سله", "زد", "woocommerce", "ووكومرس"],
    },
    "mobile_app": {
        "kind": "topic",
        "forms": ["تطبيق موبايل", "تطبيق جوال", "ابلكيشن", "ابليكيشن", "تطبيق", "تطبيقات", "app", "apps",
                  "mobile app", "android app", "ios app"],
    },
    "marketing": {
        "kind": "topic",
        "forms": ["تسويق الكتروني", "تسويق إلكتروني", "تسويق رقمي", "ديجيتال ماركتنج", "سوشيال ميديا", "تسويق",
                  "اعلانات ممولة", "اعلانات", "digital marketing", "marketing", "social media", "ads"],
    },
    "design": {
        "kind": "topic",
        "forms": ["تصميم جرافيك", "جرافيك", "لوجو", "شعار", "هويه بصريه", "graphic design", "logo", "branding"],
    },
    "wordpress": {"kind": "topic", "forms": ["ووردبريس", "وورد بريس", "wordpress", "wp"]},
    "hosting": {
        "kind": "topic",
        "forms": ["استضافه", "استضافة مواقع", "هوستنج", "دومين", "نطاق", "hosting", "domain"],
    },
    "build": {
        "kind": "action",
        "forms": ["تصميم", "تصميمات", "يصمم", "تصمم", "اصمم", "عمل", "يعمل", "تعمل", "اعمل", "يعملي", "يعملولي",
                  "انشاء", "إنشاء", "انشئ", "برمجه", "برمجة", "يبرمج", "تطوير", "يطور", "بناء", "يبني", "تركيب",
                  "build", "building", "design", "designing", "create", "make", "develop", "development"],
    },
    "learn": {
        "kind": "action",
        "forms": ["تعلم", "اتعلم", "تعليم", "كورس", "كورسات", "دوره", "دورات", "شرح", "دروس", "learn", "course",
                  "tutorial", "guide"],
    },
    "provider": {
        "kind": "modifier",
        "forms": ["خدمه", "خدمات", "service", "services", "شركه", "شركات", "وكاله", "وكالات", "مكتب", "حد", "حد يعرف", "مصمم", "مصممين", "مبرمج",
                  "مبرمجين", "مطور", "فريلانسر", "مستقل", "خبير", "متخصص", "agency", "company", "companies",
                  "freelancer", "developer", "designer", "expert", "studio", "استوديو"],
    },
    "best": {
        "kind": "modifier",
        "forms": ["افضل", "احسن", "اشطر", "اقوى", "انسب", "اكويس", "best", "top", "leading"],
    },
    "price": {
        "kind": "modifier",
        "forms": ["بكام", "بكم", "كم سعر", "كام سعر", "سعر", "اسعار", "تكلفه", "تكاليف", "تمن", "ثمن", "رخيص",
                  "ارخص", "عرض سعر", "price", "prices", "pricing", "cost", "cheap", "quote"],
    },
    "purchase": {
        "kind": "modifier",
        "forms": ["شراء", "اشتري", "اشترى", "شرا", "اطلب", "طلب", "اوردر", "buy", "order", "purchase", "shop"],
    },
    "location": {
        "kind": "modifier",
        "forms": ["قريب مني", "بالقرب مني", "جنبي", "في مصر", "مصر", "القاهره", "الجيزه", "اسكندريه", "الرياض",
                  "جده", "دبي", "الكويت", "near me", "egypt", "cairo", "riyadh", "dubai"],
    },
    "comparison": {
        "kind": "modifier",
        "forms": ["الفرق بين", "مقارنه", "ولا", "مقابل", "بديل", "بدائل", "vs", "versus", "compare", "alternative"],
    },
    "howto": {
        "kind": "modifier",
        "forms": ["ازاي", "ازاى", "إزاي", "كيف", "كيفيه", "طريقه", "خطوات", "شلون", "يعني ايه", "معنى", "ما هو",
                  "ما هي", "ايه هو", "ايه هي", "how to", "how", "what is", "what", "why", "steps"],
    },
}

MODIFIER_CONCEPTS = frozenset(k for k, v in _CONCEPTS.items() if v["kind"] == "modifier")


def _build_phrase_index() -> list[tuple[tuple[str, ...], str]]:
    entries: list[tuple[tuple[str, ...], str]] = []
    for cid, spec in _CONCEPTS.items():
        for form in spec["forms"]:
            toks = tuple(t for t in _TOKEN_SPLIT_RE.split(fold_arabic(form)) if t)
            if toks:
                entries.append((toks, cid))
    entries.sort(key=lambda e: (-len(e[0]), e[0]))
    return entries


_PHRASE_INDEX = _build_phrase_index()
_SINGLE_INDEX: dict[str, str] = {toks[0]: cid for toks, cid in _PHRASE_INDEX if len(toks) == 1}

_STOP_TOKENS = frozenset(
    fold_arabic(w)
    for w in (
        "في", "من", "على", "الى", "إلى", "عن", "مع", "او", "أو", "و", "ال", "اللي", "الي", "التي", "الذي", "ده", "دي",
        "دا", "هذا", "هذه", "عشان", "علشان", "لـ", "يا", "انا", "أنا", "عايز", "عاوز", "عايزه", "ابي", "ابغى", "ابغي",
        "اريد", "أريد", "بدي", "لي", "ليا", "لينا", "محتاج", "محتاجه", "نفسي", "هل", "ممكن", "the", "a", "an", "for", "of", "to", "in",
        "on", "and", "or", "with", "my", "me", "i", "need", "want",
    )
)

# Dialect markers (folded). A query may carry markers from several dialects; the strongest wins.
_DIALECT_MARKERS: dict[str, tuple[str, ...]] = {
    "egyptian": (
        "عايز", "عاوز", "عايزه", "عاوزه", "ازاي", "ازاى", "فين", "امتي", "امتى", "ليه", "بكام", "كام", "حد", "دلوقتي",
        "كده", "كدا", "مش", "ايه", "اللي", "بتاع", "بتاعت", "ده", "دي", "دا", "اوي", "قوي", "خالص", "عشان", "علشان",
        "يعملي", "يعملولي", "اكويس", "ينفع", "معلش", "جنبي", "تمن", "مين",
    ),
    "gulf": (
        "ابي", "ابغى", "ابغي", "ودي", "شلون", "وين", "ليش", "شنو", "زين", "وايد", "الحين", "حق", "يبي", "تبي",
        "عطني", "ابا", "اباه", "مب", "ماعندي", "شقد", "كم سعر", "يمديني", "يمدي",
    ),
    "levantine": ("بدي", "شو", "هلق", "هيك", "كتير", "منيح", "وين", "ليش", "قديش", "لهلق"),
    "msa": (
        "اريد", "كيف", "لماذا", "ماذا", "اين", "متى", "الذي", "التي", "هل", "يمكن", "كيفيه", "ما هو",
        "ما هي", "هذا", "هذه", "ذلك", "لذلك", "حيث",
    ),
}
_DIALECT_MARKERS = {d: tuple(fold_arabic(m) for m in ms) for d, ms in _DIALECT_MARKERS.items()}

# Need-type cue words beyond concepts (folded).
_SERVICE_VERBS = frozenset(fold_arabic(w) for w in ("يعمل", "يعملي", "يعملولي", "تعمل", "اعمل", "يصمم", "يبرمج",
                                                    "ينفذ", "تنفيذ", "خدمه", "خدمات", "service", "services", "hire",
                                                    "اوظف", "توظيف", "مطلوب"))
_PRODUCT_NOUNS = frozenset(fold_arabic(w) for w in (
    "موبايل", "تليفون", "هاتف", "لابتوب", "لاب توب", "كمبيوتر", "سماعه", "ساعه", "شاشه", "كاميرا", "جهاز", "اجهزه",
    "قالب", "قوالب", "ثيم", "اضافه", "بلجن", "plugin", "theme", "template", "laptop", "phone", "iphone", "ايفون",
    "سامسونج", "samsung", "منتج", "منتجات", "product", "اشتراك", "subscription", "license", "لايسنس",
))
_INFO_WORDS = frozenset(fold_arabic(w) for w in ("شرح", "تعريف", "معنى", "معني", "يعني", "مقال", "دليل", "نصايح",
                                                 "نصائح", "امثله", "مميزات", "عيوب", "فوايد", "فوائد", "guide",
                                                 "tutorial", "meaning", "definition", "tips", "examples"))


def _tokens(folded: str) -> list[str]:
    return [t for t in _TOKEN_SPLIT_RE.split(folded) if t]


def _match_concepts(tokens: list[str]) -> tuple[list[str], list[str], list[str]]:
    """Return (concept ids in order, matched surface phrases, residual stems)."""
    concepts: list[str] = []
    matched: list[str] = []
    residual: list[str] = []
    i = 0
    while i < len(tokens):
        hit = None
        for phrase, cid in _PHRASE_INDEX:
            n = len(phrase)
            if n > 1 and tuple(tokens[i:i + n]) == phrase:
                hit = (n, cid)
                break
        if hit is None:
            tok = tokens[i]
            cid = _SINGLE_INDEX.get(tok) or _SINGLE_INDEX.get(light_stem(tok))
            if cid is not None:
                hit = (1, cid)
        if hit is not None:
            n, cid = hit
            matched.append(" ".join(tokens[i:i + n]))
            if cid not in concepts:
                concepts.append(cid)
            i += n
            continue
        tok = tokens[i]
        if tok not in _STOP_TOKENS and len(tok) >= 2:
            stem = light_stem(tok)
            if stem not in _STOP_TOKENS:
                residual.append(stem)
        i += 1
    return concepts, matched, residual


def detect_dialect(text: str) -> dict[str, Any]:
    """Detect the most likely Arabic register of a query from explicit lexical markers."""
    folded = fold_arabic(text)
    toks = _tokens(folded)
    padded = " " + " ".join(toks) + " "
    hits: dict[str, list[str]] = {}
    for dialect, markers in _DIALECT_MARKERS.items():
        for m in markers:
            if (" " + m + " ") in padded:
                hits.setdefault(dialect, []).append(m)
    if not _ARABIC_CHAR_RE.search(folded):
        return {"dialect": "not_arabic", "confidence": "High", "markers": {}}
    if not hits:
        return {"dialect": "undetermined", "confidence": "Low", "markers": {}}
    # Colloquial markers are more distinctive than MSA function words.
    weight = {"egyptian": 1.5, "gulf": 1.5, "levantine": 1.5, "msa": 1.0}
    ranked = sorted(hits.items(), key=lambda kv: (-len(kv[1]) * weight[kv[0]], kv[0]))
    best, best_markers = ranked[0]
    if len(ranked) > 1 and len(ranked[1][1]) * weight[ranked[1][0]] == len(best_markers) * weight[best]:
        confidence = "Low"
    else:
        confidence = "Medium" if len(best_markers) == 1 else "High"
    return {"dialect": best, "confidence": confidence, "markers": {k: sorted(v) for k, v in sorted(hits.items())}}


def classify_need(text: str) -> dict[str, Any]:
    """Classify what the searcher wants: information, product, service, navigation, or local.

    Also maps the need onto the standard Optivance intent label so it can feed existing scoring.
    """
    folded = fold_arabic(text)
    toks = _tokens(folded)
    tokset = set(toks) | {light_stem(t) for t in toks}
    concepts, _, _ = _match_concepts(toks)
    cset = set(concepts)
    evidence: list[str] = []

    service_signal = bool(tokset & _SERVICE_VERBS) or "provider" in cset or (
        "build" in cset and bool(cset & {"website", "online_store", "mobile_app", "seo", "marketing", "design"})
    )
    if "seo" in cset and not ("howto" in cset or "learn" in cset):
        service_signal = True
    product_signal = bool(tokset & _PRODUCT_NOUNS) or ("purchase" in cset and not service_signal)
    info_signal = "howto" in cset or "learn" in cset or bool(tokset & _INFO_WORDS) or folded.endswith("?") or folded.endswith("؟")

    if "howto" in cset and "build" in cset and "provider" not in cset and not (tokset & _SERVICE_VERBS - {"اعمل"}):
        # "ازاي اعمل موقع" = learning how to do it yourself, not hiring.
        service_signal = False
        evidence.append("diy_howto_pattern")

    need = "unknown"
    if service_signal and not info_signal:
        need = "service"
    elif product_signal and not info_signal:
        need = "product"
    elif info_signal and not (service_signal or product_signal):
        need = "information"
    elif info_signal and (service_signal or product_signal):
        # "أفضل شركة تصميم مواقع وأسعارها" mixes research with hiring; "ازاي اختار شركة" is still research.
        need = "information" if cset & {"howto", "learn"} else ("service" if service_signal else "product")
        evidence.append("mixed_information_and_commercial_cues")
    if "location" in cset and need in {"service", "product", "unknown"}:
        evidence.append("location_modifier")

    if "service" == need:
        evidence.append("service_cue:" + ",".join(sorted((tokset & _SERVICE_VERBS) | (cset & {"provider", "build", "seo"}))))
    if "product" == need:
        evidence.append("product_cue:" + ",".join(sorted((tokset & _PRODUCT_NOUNS) | (cset & {"purchase"}))))
    if "information" == need:
        evidence.append("information_cue:" + ",".join(sorted((cset & {"howto", "learn"}) | (tokset & _INFO_WORDS))))

    # Map onto the standard intent vocabulary.
    if need == "information":
        intent = "informational"
    elif "location" in cset:
        intent = "local"
    elif "best" in cset or "comparison" in cset:
        intent = "commercial_investigation"
    elif need in {"service", "product"} and ("price" in cset or "purchase" in cset or "provider" in cset
                                             or bool(tokset & _SERVICE_VERBS)):
        intent = "transactional"
    elif need in {"service", "product"}:
        intent = "commercial_investigation"
    else:
        intent = "unknown"

    stage = {
        "information": "awareness",
        "service": "decision" if intent == "transactional" else "consideration",
        "product": "decision" if intent == "transactional" else "consideration",
    }.get(need, "unknown")
    return {
        "need": need,
        "mapped_intent": intent,
        "funnel_stage": stage,
        "confidence": "Medium" if need != "unknown" else "Low",
        "evidence": evidence,
        "classification_source": "deterministic_lexical_rule",
    }


@dataclass(frozen=True)
class ArabicQueryProfile:
    original_query: str
    folded_query: str
    script: str  # "ar" | "en" | "mixed" | "unknown"
    concepts: tuple[str, ...]
    core_concepts: tuple[str, ...]
    matched_phrases: tuple[str, ...]
    residual_terms: tuple[str, ...]
    dialect: dict[str, Any]
    need: dict[str, Any]

    @property
    def signature(self) -> frozenset[str]:
        topics = [c for c in self.core_concepts if _CONCEPTS[c]["kind"] == "topic"]
        base = topics or list(self.core_concepts)
        return frozenset(base) | frozenset("~" + r for r in self.residual_terms)

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_query": self.original_query,
            "folded_query": self.folded_query,
            "script": self.script,
            "concepts": list(self.concepts),
            "core_concepts": list(self.core_concepts),
            "matched_phrases": list(self.matched_phrases),
            "residual_terms": list(self.residual_terms),
            "dialect": self.dialect,
            "need": self.need,
        }


def _script(text: str) -> str:
    ar, en = bool(_ARABIC_CHAR_RE.search(text)), bool(_LATIN_CHAR_RE.search(text))
    return "mixed" if ar and en else "ar" if ar else "en" if en else "unknown"


def profile_query(query: str) -> ArabicQueryProfile:
    folded = fold_arabic(query)
    toks = _tokens(folded)
    concepts, matched, residual = _match_concepts(toks)
    core = tuple(c for c in concepts if c not in MODIFIER_CONCEPTS)
    return ArabicQueryProfile(
        original_query=query,
        folded_query=folded,
        script=_script(query),
        concepts=tuple(concepts),
        core_concepts=core,
        matched_phrases=tuple(matched),
        residual_terms=tuple(dict.fromkeys(residual)),
        dialect=detect_dialect(query),
        need=classify_need(query),
    )


def concept_terms(text: str) -> set[str]:
    """Language-independent topic terms for coverage comparison (concept ids + residual stems).

    "SEO" and "سيو" both yield ``{"seo"}``; "المواقع" and "موقع" both yield ``{"website"}``.
    """
    folded = fold_arabic(text)
    concepts, _, residual = _match_concepts(_tokens(folded))
    terms = {c for c in concepts if c not in MODIFIER_CONCEPTS}
    terms.update(r for r in residual if len(r) >= 3 and not r.isdigit())
    return terms


def _jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def _needs_compatible(a: ArabicQueryProfile, b: ArabicQueryProfile) -> bool:
    """Keep "how do I build it myself" (information) apart from "who can build it" (service/product)."""
    na, nb = a.need["need"], b.need["need"]
    return na == nb or "unknown" in {na, nb}


def group_queries_by_meaning(queries: Iterable[str], *, min_similarity: float = 0.6) -> dict[str, Any]:
    """Group queries that share topic meaning even when their wording, dialect, or script differ.

    Two queries join a group when their core-concept signature is identical or their Jaccard
    similarity reaches ``min_similarity``. Modifiers (best, price, provider, location) never split
    a group; they are reported per member instead.
    """
    seen: dict[str, ArabicQueryProfile] = {}
    for q in queries:
        q = (q or "").strip()
        if q and fold_arabic(q) not in seen:
            seen[fold_arabic(q)] = profile_query(q)
    profiles = [seen[k] for k in sorted(seen)]

    parent = list(range(len(profiles)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(profiles)):
        si = profiles[i].signature
        if not profiles[i].core_concepts:
            continue
        for j in range(i + 1, len(profiles)):
            sj = profiles[j].signature
            if not profiles[j].core_concepts:
                continue
            if not _needs_compatible(profiles[i], profiles[j]):
                continue
            if si == sj or _jaccard(si, sj) >= min_similarity:
                parent[find(j)] = find(i)

    buckets: dict[int, list[ArabicQueryProfile]] = {}
    for idx, p in enumerate(profiles):
        buckets.setdefault(find(idx), []).append(p)

    groups: list[dict[str, Any]] = []
    singles: list[str] = []
    seq = 0
    for members in sorted(buckets.values(), key=lambda m: (-len(m), m[0].folded_query)):
        if len(members) < 2:
            singles.append(members[0].original_query)
            continue
        seq += 1
        shared = set.intersection(*(set(m.core_concepts) for m in members))
        needs: dict[str, int] = {}
        dialects: dict[str, int] = {}
        for m in members:
            needs[m.need["need"]] = needs.get(m.need["need"], 0) + 1
            dialects[m.dialect["dialect"]] = dialects.get(m.dialect["dialect"], 0) + 1
        dominant_need = sorted(needs.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        primary = sorted(members, key=lambda m: (len(m.concepts) - len(m.core_concepts), len(m.folded_query)))[0]
        groups.append(
            {
                "group_id": f"ARG-{seq:04d}",
                "label": primary.original_query,
                "shared_core_concepts": sorted(shared),
                "dominant_need": dominant_need,
                "need_breakdown": dict(sorted(needs.items())),
                "dialect_breakdown": dict(sorted(dialects.items())),
                "members": [
                    {
                        "query": m.original_query,
                        "modifiers": [c for c in m.concepts if c in MODIFIER_CONCEPTS],
                        "need": m.need["need"],
                        "dialect": m.dialect["dialect"],
                    }
                    for m in members
                ],
                "why_grouped": (
                    "Members reduce to the same core concepts after folding hamza/taa-marbuta variants, "
                    "bridging Arabic/English spellings (e.g. سيو = SEO) and mapping dialect synonyms "
                    "(e.g. حد يعمل = شركة تصميم). Lexical heuristic only; confirm with SERP overlap or provider data."
                ),
                "recommendation": (
                    "Target this group with ONE page and use the member phrasings naturally in headings and copy; "
                    "separate pages for these variants risk cannibalization."
                ),
            }
        )
    return {
        "lexicon_version": LEXICON_VERSION,
        "method": "deterministic_concept_signature_grouping",
        "min_similarity": min_similarity,
        "groups": groups,
        "ungrouped_queries": sorted(singles),
        "disclaimer": (
            "Meaning-based grouping is a transparent lexical heuristic. It does not use search volume or "
            "rankings and does not prove that search engines treat these queries identically."
        ),
    }


def analyze_arabic_queries(queries: Iterable[str]) -> dict[str, Any]:
    """Full Arabic query intelligence: per-query profile, need mix, dialect mix, and meaning groups."""
    qs = [q for q in (str(x).strip() for x in queries) if q]
    profiles = [profile_query(q) for q in dict.fromkeys(qs)]
    need_mix: dict[str, int] = {}
    dialect_mix: dict[str, int] = {}
    variant_sets: dict[str, list[str]] = {}
    for p in profiles:
        need_mix[p.need["need"]] = need_mix.get(p.need["need"], 0) + 1
        dialect_mix[p.dialect["dialect"]] = dialect_mix.get(p.dialect["dialect"], 0) + 1
        variant_sets.setdefault(p.folded_query, []).append(p.original_query)
    return {
        "lexicon_version": LEXICON_VERSION,
        "query_count": len(profiles),
        "need_mix": dict(sorted(need_mix.items())),
        "dialect_mix": dict(sorted(dialect_mix.items())),
        "spelling_variants": [
            {"folded": k, "variants": sorted(v)} for k, v in sorted(variant_sets.items()) if len(v) > 1
        ],
        "profiles": [p.to_dict() for p in profiles],
        "meaning_groups": group_queries_by_meaning(qs),
    }
