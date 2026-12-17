"""AI Tracker: record and report *observed* appearances of a site in AI answers (stdlib only).

How it works
1. A tracking plan lists prompts (questions real customers ask), locales and platforms.
2. Each test run becomes an observation: the prompt, the platform, when, the answer text, the
   URLs the answer cited, and a piece of evidence (screenshot path, share link, or the SHA-256 of
   a saved API response). Records without evidence are rejected.
3. Optivance decides "cited / mentioned" itself from the cited URLs and the answer text; it never
   trusts a typed "yes it was cited" flag.
4. Reports show citation and mention rates per platform and prompt over a period, compared with
   the previous period, with the number of tests behind every figure.

Readiness (``ai_discoverability``) and observed presence (this module) are separate on purpose:
a page can be perfectly readable by AI crawlers and still never be cited.

Optional automated runs use official APIs with web search/grounding enabled (OpenAI Responses
API, Gemini API with Google Search grounding). API answers can differ from what chatgpt.com or
gemini.google.com show a signed-in user, and every such record says so.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from scripts.core.redaction import redact_url
from scripts.core.serialization import dumps_deterministic
from scripts.search.arabic_seo import fold_arabic

TRACKER_VERSION = "1.0.0"
PLATFORMS = frozenset({"chatgpt", "gemini", "google_ai_overviews", "google_ai_mode", "claude", "perplexity", "copilot", "other"})
SOURCE_TYPES = frozenset({"manual_observation", "authorized_provider", "user_export"})
EVIDENCE_TYPES = frozenset({"screenshot", "share_link", "api_response_sha256", "screen_recording", "export_file"})


def _now_iso() -> str:
    return _dt.datetime.now(tz=_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _parse_ts(value: str) -> _dt.datetime:
    ts = _dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    return ts if ts.tzinfo else ts.replace(tzinfo=_dt.timezone.utc)


def _host(url: str) -> str:
    try:
        return (urlsplit(url.strip()).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


def _domain_matches(host: str, domain: str) -> bool:
    d = domain.lower().removeprefix("www.")
    return bool(host) and (host == d or host.endswith("." + d))


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------

def create_plan(
    *,
    site: str,
    prompts: list[str],
    platforms: list[str],
    locale: str = "ar-EG",
    brand_names: list[str] | None = None,
    competitors: list[str] | None = None,
) -> dict[str, Any]:
    bad = [p for p in platforms if p not in PLATFORMS]
    if bad:
        raise ValueError(f"Unknown platform(s) {bad}; expected {sorted(PLATFORMS)}.")
    domain = _host(site) or site.lower().removeprefix("www.")
    return {
        "tracker_version": TRACKER_VERSION,
        "site": domain,
        "brand_names": list(brand_names or []),
        "competitors": [(_host(c) or c.lower().removeprefix("www.")) for c in (competitors or [])],
        "prompts": [
            {"id": f"P{i:03d}", "prompt": p.strip(), "locale": locale, "platforms": list(platforms)}
            for i, p in enumerate((x for x in prompts if x.strip()), start=1)
        ],
        "how_to_test_manually": [
            "Use a clean session (logged out or a fresh chat) so history does not steer the answer.",
            "Paste the prompt exactly as written; note the platform, model/mode and your country.",
            "Copy the answer text and every cited link; save a screenshot or share link as evidence.",
            "Record it with: optivance geo tracker record --store <store.jsonl> --input <observations.json>",
        ],
    }


# ---------------------------------------------------------------------------
# Observations
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TrackerObservation:
    prompt_id: str
    prompt: str
    platform: str
    mode: str
    locale: str
    observed_at: str
    answer_text: str
    cited_urls: tuple[str, ...]
    cited_domains: tuple[str, ...]
    evidence_type: str
    evidence_reference: str
    source_type: str
    observer: str
    record_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "prompt_id": self.prompt_id,
            "prompt": self.prompt,
            "platform": self.platform,
            "mode": self.mode,
            "locale": self.locale,
            "observed_at": self.observed_at,
            "answer_text": self.answer_text,
            "cited_urls": list(self.cited_urls),
            "cited_domains": list(self.cited_domains),
            "evidence_type": self.evidence_type,
            "evidence_reference": self.evidence_reference,
            "source_type": self.source_type,
            "observer": self.observer,
            "record_sha256": self.record_sha256,
        }


def _record_hash(body: dict[str, Any]) -> str:
    return hashlib.sha256(dumps_deterministic(body).encode("utf-8")).hexdigest()


def validate_observation(raw: Any) -> tuple[TrackerObservation | None, str | None]:
    if not isinstance(raw, dict):
        return None, "record must be a JSON object"
    g = {k: (v.strip() if isinstance(v, str) else v) for k, v in raw.items()}
    platform = str(g.get("platform") or "").lower()
    if platform not in PLATFORMS:
        return None, f"platform must be one of {sorted(PLATFORMS)}"
    source_type = str(g.get("source_type") or "manual_observation")
    if source_type not in SOURCE_TYPES:
        return None, f"source_type must be one of {sorted(SOURCE_TYPES)} (model predictions are not observations)"
    prompt = str(g.get("prompt") or "")
    if not prompt:
        return None, "prompt is required"
    observed_at = str(g.get("observed_at") or "")
    try:
        ts = _parse_ts(observed_at)
    except ValueError:
        return None, "observed_at must be an ISO 8601 timestamp"
    if ts > _dt.datetime.now(tz=_dt.timezone.utc) + _dt.timedelta(minutes=10):
        return None, "observed_at is in the future"
    ev = g.get("evidence") if isinstance(g.get("evidence"), dict) else {}
    ev_type = str(ev.get("type") or g.get("evidence_type") or "")
    ev_ref = str(ev.get("reference") or g.get("evidence_reference") or "").strip()
    if ev_type not in EVIDENCE_TYPES or not ev_ref:
        return None, f"evidence {{type, reference}} is required (type one of {sorted(EVIDENCE_TYPES)})"
    urls_raw = g.get("cited_urls") or []
    if not isinstance(urls_raw, list):
        return None, "cited_urls must be a list"
    urls = tuple(dict.fromkeys(str(u).strip() for u in urls_raw if str(u).strip()))
    domains_raw = g.get("cited_domains") or []
    domains = {(_host(u)) for u in urls if _host(u)}
    domains |= {str(d).strip().lower().removeprefix("www.") for d in domains_raw if isinstance(d, str) and "." in d}
    body = {
        "prompt_id": str(g.get("prompt_id") or ""),
        "prompt": prompt,
        "platform": platform,
        "mode": str(g.get("mode") or ("manual" if source_type == "manual_observation" else "api")),
        "locale": str(g.get("locale") or ""),
        "observed_at": observed_at,
        "answer_text": str(g.get("answer_text") or "")[:20000],
        "cited_urls": list(urls),
        "cited_domains": sorted(domains),
        "evidence_type": ev_type,
        "evidence_reference": ev_ref,
        "source_type": source_type,
        "observer": str(g.get("observer") or ""),
    }
    return TrackerObservation(**{**body, "cited_urls": urls, "cited_domains": tuple(body["cited_domains"]),
                                 "record_sha256": _record_hash(body)}), None


def load_store(path: str | Path) -> list[TrackerObservation]:
    p = Path(path)
    if not p.exists():
        return []
    out: list[TrackerObservation] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obs, err = validate_observation(json.loads(line))
        if obs is not None and err is None:
            out.append(obs)
    return out


def record_observations(store_path: str | Path, records: list[Any]) -> dict[str, Any]:
    existing = {o.record_sha256 for o in load_store(store_path)}
    accepted: list[TrackerObservation] = []
    rejected: list[dict[str, Any]] = []
    duplicates = 0
    for idx, raw in enumerate(records):
        obs, err = validate_observation(raw)
        if obs is None:
            rejected.append({"index": idx, "reason": err})
            continue
        if obs.record_sha256 in existing:
            duplicates += 1
            continue
        existing.add(obs.record_sha256)
        accepted.append(obs)
    if accepted:
        p = Path(store_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            for o in accepted:
                fh.write(json.dumps(o.to_dict(), ensure_ascii=False, sort_keys=True) + "\n")
    return {"accepted": len(accepted), "duplicates_skipped": duplicates, "rejected": rejected, "store": str(store_path)}


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

def _evaluate(o: TrackerObservation, site: str, brands: list[str], competitors: list[str]) -> dict[str, Any]:
    cited = [u for u in o.cited_urls if _domain_matches(_host(u), site)]
    cited_by_domain = any(_domain_matches(d, site) for d in o.cited_domains)
    rank = None
    for i, d in enumerate(o.cited_domains if not o.cited_urls else [_host(u) for u in o.cited_urls], start=1):
        if _domain_matches(d, site):
            rank = i
            break
    text = fold_arabic(o.answer_text)
    names = [site.split(".")[0]] + list(brands)
    mentioned = any(fold_arabic(n) in text for n in names if n and len(n) >= 3)
    comp = {c: any(_domain_matches(d, c) for d in o.cited_domains) for c in competitors}
    return {
        "cited": bool(cited) or cited_by_domain,
        "cited_urls": [redact_url(u) for u in cited],
        "citation_rank": rank,
        "brand_mentioned": mentioned,
        "competitors_cited": sorted(c for c, v in comp.items() if v),
    }


def _rate(n: int, d: int) -> float | None:
    return round(n / d, 3) if d else None


def build_tracker_report(
    observations: list[TrackerObservation],
    *,
    site: str,
    brand_names: list[str] | None = None,
    competitors: list[str] | None = None,
    period_days: int = 30,
    now: _dt.datetime | None = None,
) -> dict[str, Any]:
    site = _host(site) or site.lower().removeprefix("www.")
    brands = list(brand_names or [])
    comps = [(_host(c) or c.lower()) for c in (competitors or [])]
    now = now or _dt.datetime.now(tz=_dt.timezone.utc)
    cur_start = now - _dt.timedelta(days=period_days)
    prev_start = cur_start - _dt.timedelta(days=period_days)

    def bucket(o: TrackerObservation) -> str | None:
        ts = _parse_ts(o.observed_at)
        if cur_start <= ts <= now:
            return "current"
        if prev_start <= ts < cur_start:
            return "previous"
        return None

    rows = []
    for o in observations:
        b = bucket(o)
        if b is None:
            continue
        rows.append((b, o, _evaluate(o, site, brands, comps)))

    def summarize(items: list[tuple[str, TrackerObservation, dict[str, Any]]]) -> dict[str, Any]:
        n = len(items)
        c = sum(1 for _, _, e in items if e["cited"])
        m = sum(1 for _, _, e in items if e["brand_mentioned"])
        ranks = [e["citation_rank"] for _, _, e in items if e["citation_rank"]]
        comp_counts: dict[str, int] = {}
        for _, _, e in items:
            for cd in e["competitors_cited"]:
                comp_counts[cd] = comp_counts.get(cd, 0) + 1
        return {
            "tests": n,
            "tests_citing_site": c,
            "citation_rate": _rate(c, n),
            "tests_mentioning_brand": m,
            "mention_rate": _rate(m, n),
            "best_citation_rank": min(ranks) if ranks else None,
            "competitor_citations": dict(sorted(comp_counts.items())),
        }

    by_platform: dict[str, Any] = {}
    for plat in sorted({o.platform for _, o, _ in rows}):
        cur = summarize([r for r in rows if r[0] == "current" and r[1].platform == plat])
        prev = summarize([r for r in rows if r[0] == "previous" and r[1].platform == plat])
        delta = (
            round(cur["citation_rate"] - prev["citation_rate"], 3)
            if cur["citation_rate"] is not None and prev["citation_rate"] is not None else None
        )
        by_platform[plat] = {"current": cur, "previous": prev, "citation_rate_change": delta}

    by_prompt: dict[str, Any] = {}
    for _, o, e in sorted((r for r in rows if r[0] == "current"), key=lambda r: r[1].observed_at):
        key = fold_arabic(o.prompt)
        entry = by_prompt.setdefault(key, {"prompt": o.prompt, "platforms": {}})
        plat = entry["platforms"].setdefault(o.platform, {"tests": 0, "cited": 0, "last": None})
        plat["tests"] += 1
        plat["cited"] += 1 if e["cited"] else 0
        plat["last"] = {"observed_at": o.observed_at, "cited": e["cited"], "citation_rank": e["citation_rank"],
                        "brand_mentioned": e["brand_mentioned"], "mode": o.mode, "evidence": o.evidence_reference}

    cur_all = summarize([r for r in rows if r[0] == "current"])
    never_cited = sorted(p["prompt"] for p in by_prompt.values() if all(v["cited"] == 0 for v in p["platforms"].values()))
    return {
        "report_version": TRACKER_VERSION,
        "section": "observed_ai_presence",
        "what_this_measures": (
            "How often the site was actually cited or mentioned in RECORDED AI answer tests. "
            "Every rate states how many tests it is based on."
        ),
        "site": site,
        "period_days": period_days,
        "current_period": {"from": cur_start.isoformat(), "to": now.isoformat()},
        "overall": cur_all,
        "by_platform": by_platform,
        "by_prompt": list(by_prompt.values()),
        "prompts_never_cited_this_period": never_cited,
        "verification": {
            "manual_observations": sum(1 for _, o, _ in rows if o.source_type == "manual_observation"),
            "api_observations": sum(1 for _, o, _ in rows if o.source_type == "authorized_provider"),
            "all_records_have_evidence": True,
        },
        "visibility_status": "observed" if cur_all["tests"] else "not_observed",
        "limitations": [
            "AI answers vary by run, account, location, language and time; small samples swing widely.",
            "API answers (with web search/grounding) can differ from consumer apps such as chatgpt.com.",
            "Rates describe recorded tests only and are not a share of all real user conversations.",
        ],
    }


# ---------------------------------------------------------------------------
# Optional automated runs through official APIs
# ---------------------------------------------------------------------------

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]


def _http_post_json(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:  # noqa: S310 - fixed https API hosts
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"API returned HTTP {exc.code}: {detail}") from None


def _collect(node: Any, pred: Callable[[dict[str, Any]], bool], out: list[dict[str, Any]]) -> None:
    if isinstance(node, dict):
        if pred(node):
            out.append(node)
        for v in node.values():
            _collect(v, pred, out)
    elif isinstance(node, list):
        for v in node:
            _collect(v, pred, out)


def parse_openai_response(resp: dict[str, Any]) -> tuple[str, list[str], list[str]]:
    texts: list[dict[str, Any]] = []
    _collect(resp, lambda d: d.get("type") == "output_text" and isinstance(d.get("text"), str), texts)
    cites: list[dict[str, Any]] = []
    _collect(resp, lambda d: d.get("type") == "url_citation" and isinstance(d.get("url"), str), cites)
    urls = list(dict.fromkeys(c["url"] for c in cites))
    return "\n".join(t["text"] for t in texts), urls, []


def parse_gemini_response(resp: dict[str, Any]) -> tuple[str, list[str], list[str]]:
    parts: list[dict[str, Any]] = []
    for cand in resp.get("candidates") or []:
        for part in ((cand.get("content") or {}).get("parts") or []):
            if isinstance(part.get("text"), str):
                parts.append(part)
    chunks: list[dict[str, Any]] = []
    _collect(resp, lambda d: isinstance(d.get("web"), dict) and isinstance(d["web"].get("uri"), str), chunks)
    urls = list(dict.fromkeys(c["web"]["uri"] for c in chunks))
    # Grounding URIs are redirect links; the chunk title carries the source domain.
    domains = list(dict.fromkeys(str(c["web"].get("title") or "").strip().lower() for c in chunks
                                 if "." in str(c["web"].get("title") or "")))
    return "\n".join(p["text"] for p in parts), urls, domains


def run_api_test(
    *,
    provider: str,
    prompt: str,
    model: str,
    locale: str = "",
    prompt_id: str = "",
    evidence_dir: str | Path | None = None,
    transport: Transport | None = None,
) -> dict[str, Any]:
    """Run one prompt through an official API with web search enabled and return a raw observation."""
    post = transport or _http_post_json
    if provider == "openai":
        key = os.environ.get("OPTIVANCE_OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("Set OPTIVANCE_OPENAI_API_KEY (or OPENAI_API_KEY) to run OpenAI tests.")
        resp = post(
            "https://api.openai.com/v1/responses",
            {"Authorization": f"Bearer {key}"},
            {"model": model, "input": prompt, "tools": [{"type": "web_search"}]},
        )
        text, urls, domains = parse_openai_response(resp)
        platform, mode = "chatgpt", f"api:openai-responses:{model}+web_search"
    elif provider == "gemini":
        key = os.environ.get("OPTIVANCE_GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("Set OPTIVANCE_GEMINI_API_KEY (or GEMINI_API_KEY) to run Gemini tests.")
        resp = post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"x-goog-api-key": key},
            {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]},
        )
        text, urls, domains = parse_gemini_response(resp)
        platform, mode = "gemini", f"api:gemini:{model}+google_search_grounding"
    else:
        raise ValueError("provider must be 'openai' or 'gemini'")

    raw = json.dumps(resp, ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if evidence_dir is not None:
        d = Path(evidence_dir)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{digest}.json").write_text(raw, encoding="utf-8")
    return {
        "prompt_id": prompt_id,
        "prompt": prompt,
        "platform": platform,
        "mode": mode,
        "locale": locale,
        "observed_at": _now_iso(),
        "answer_text": text,
        "cited_urls": urls,
        "cited_domains": domains,
        "evidence": {"type": "api_response_sha256", "reference": digest},
        "source_type": "authorized_provider",
        "observer": "optivance-ai-tracker",
    }


def render_tracker_markdown(rep: dict[str, Any]) -> str:
    o = rep["overall"]
    lines = [
        f"# AI Tracker — {rep['site']}",
        "",
        f"Last {rep['period_days']} days · {o['tests']} recorded tests",
        "",
        f"- Cited in **{o['tests_citing_site']} / {o['tests']}** tests"
        + (f" ({o['citation_rate']:.0%})" if o["citation_rate"] is not None else ""),
        f"- Brand mentioned in **{o['tests_mentioning_brand']} / {o['tests']}** tests",
        "",
        "| Platform | Tests | Cited | Rate | Change vs previous |",
        "|---|---:|---:|---:|---:|",
    ]
    for plat, v in rep["by_platform"].items():
        c = v["current"]
        rate = f"{c['citation_rate']:.0%}" if c["citation_rate"] is not None else "—"
        ch = f"{v['citation_rate_change']:+.0%}" if v["citation_rate_change"] is not None else "—"
        lines.append(f"| {plat} | {c['tests']} | {c['tests_citing_site']} | {rate} | {ch} |")
    if rep["prompts_never_cited_this_period"]:
        lines += ["", "## Prompts where the site was never cited", ""]
        lines += [f"- {p}" for p in rep["prompts_never_cited_this_period"]]
    lines += ["", "## Limitations", ""] + [f"- {x}" for x in rep["limitations"]] + [""]
    return "\n".join(lines)
