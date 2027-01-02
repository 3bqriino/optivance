"""Scheduled site change monitoring ("watch"): snapshot every run, compare with the last one,
and alert on regressions (stdlib only).

Detects: important pages that disappeared or became non-indexable, changed SEO titles,
meta descriptions, H1s and canonicals, new broken internal links, a drop in indexable pages,
new redirects on important pages, large content shrinkage, and new Critical/High findings.

Important pages = the home page, the most internally linked pages, and any URL the user lists.
They are always re-fetched as crawl seeds so a crawl budget can't hide their disappearance.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from scripts.core.serialization import dumps_deterministic
from scripts.crawler.crawl_site import unread_site_reason
from scripts.reporting.prioritize import normalize_key

WATCH_VERSION = "1.0.0"
def _is_truncated(reason: Any) -> bool:
    r = str(reason or "")
    return r == "max_pages_reached" or r.startswith("budget_exceeded")


def _now_iso() -> str:
    return _dt.datetime.now(tz=_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def site_key(url: str) -> str:
    parts = urlsplit(url)
    host = (parts.hostname or "site").lower().removeprefix("www.")
    path = parts.path.strip("/").replace("/", "_")
    return host + (("_" + path) if path else "")


def build_watch_snapshot(audit: Any, *, important_urls: list[str] | None = None, top_hubs: int = 10) -> dict[str, Any]:
    """Build a portable snapshot from a TechnicalAuditReport (uses its in-memory crawl)."""
    crawl = audit.crawl
    if crawl is None:
        raise ValueError("Audit report has no in-memory crawl; run it through run_technical_audit().")
    pages: dict[str, Any] = {}
    for url in sorted(crawl.pages):
        p = crawl.pages[url]
        ext = p.extracted
        pages[url] = {
            "status": p.http_status,
            "final_url": p.final_url,
            "redirected": bool(p.redirect_chain),
            "indexability": p.indexability,
            "crawlability": p.crawlability,
            "title": (ext.title or "").strip() if ext else None,
            "meta_description": (ext.meta_descriptions[0].strip() if ext and ext.meta_descriptions else None),
            "h1": next((h.text for h in ext.headings if h.level == 1 and h.text.strip()), None) if ext else None,
            "h2": [h.text.strip()[:200] for h in ext.headings if h.level == 2 and h.text.strip()][:40] if ext else [],
            "canonical": (ext.canonical_urls[0] if ext and ext.canonical_urls else None),
            "word_count": ext.visible_text_word_count if ext else None,
            "content_hash": p.content_hash,
            "inbound_internal_links": crawl.link_graph.inbound_count(url),
        }
    hubs = [
        u for u, _ in sorted(
            ((u, v["inbound_internal_links"]) for u, v in pages.items() if v["status"] == 200),
            key=lambda kv: (-kv[1], kv[0]),
        )[:top_hubs]
    ]
    important = list(dict.fromkeys([crawl.seed_url, *(important_urls or []), *hubs]))
    broken = sorted(
        {(str(b.get("source_url") or b.get("source") or ""), str(b.get("target_url") or b.get("target") or ""),
          str(b.get("status_code") or b.get("status") or "")) for b in crawl.link_analysis.broken_internal_links}
    )
    sev_counts: dict[str, int] = {}
    for f in audit.findings:
        sev_counts[str(f.get("severity"))] = sev_counts.get(str(f.get("severity")), 0) + 1
    body = {
        "watch_version": WATCH_VERSION,
        "site": site_key(crawl.seed_url),
        "seed_url": crawl.seed_url,
        "taken_at": _now_iso(),
        "crawl_stopped_reason": crawl.stopped_reason,
        "pages_crawled": len(pages),
        "indexable_pages": sum(1 for v in pages.values() if v["indexability"] == "indexable" and v["status"] == 200),
        "important_urls": important,
        "pages": pages,
        "broken_internal_links": [{"source": s, "target": t, "status": st} for s, t, st in broken],
        "findings_by_severity": dict(sorted(sev_counts.items())),
        "findings": [
            {"key": f"{f.get('category')}|{f.get('finding_title')}|{f.get('affected_url')}",
             "severity": f.get("severity"), "title": f.get("finding_title"), "url": f.get("affected_url")}
            for f in audit.findings
        ],
    }
    body["snapshot_sha256"] = hashlib.sha256(dumps_deterministic(body).encode("utf-8")).hexdigest()
    return body


def _alert(level: str, category: str, url: str | None, message: str, before: Any = None, after: Any = None) -> dict[str, Any]:
    return {"level": level, "category": category, "url": url, "message": message, "before": before, "after": after}


def compare_watch_snapshots(prev: dict[str, Any], cur: dict[str, Any]) -> dict[str, Any]:
    alerts: list[dict[str, Any]] = []
    pp, cp = prev.get("pages", {}), cur.get("pages", {})
    important = set(prev.get("important_urls", [])) | set(cur.get("important_urls", []))
    truncated = _is_truncated(prev.get("crawl_stopped_reason")) or _is_truncated(cur.get("crawl_stopped_reason"))

    for url in sorted(pp):
        b = pp[url]
        if b.get("status") != 200:
            continue
        a = cp.get(url)
        imp = url in important
        if a is None:
            if imp:
                alerts.append(_alert("CRITICAL", "important_page_missing", url,
                                     "Important page was not found in this crawl.", 200, None))
            elif not truncated:
                alerts.append(_alert("WARNING", "page_missing", url, "Page no longer reachable from the crawl.", 200, None))
            continue
        if a.get("status") != 200:
            alerts.append(_alert("CRITICAL" if imp else "WARNING", "page_status_changed", url,
                                 f"Page now returns HTTP {a.get('status')}.", b.get("status"), a.get("status")))
            continue
        if b.get("indexability") == "indexable" and a.get("indexability") != "indexable":
            alerts.append(_alert("CRITICAL" if imp else "WARNING", "became_non_indexable", url,
                                 f"Page became '{a.get('indexability')}'.", b.get("indexability"), a.get("indexability")))
        if (b.get("title") or "") != (a.get("title") or ""):
            alerts.append(_alert("WARNING" if imp else "INFO", "title_changed", url, "SEO title changed.",
                                 b.get("title"), a.get("title")))
        if (b.get("meta_description") or "") != (a.get("meta_description") or ""):
            alerts.append(_alert("INFO", "meta_description_changed", url, "Meta description changed.",
                                 b.get("meta_description"), a.get("meta_description")))
        if (b.get("h1") or "") != (a.get("h1") or ""):
            alerts.append(_alert("WARNING" if imp else "INFO", "h1_changed", url, "H1 changed.", b.get("h1"), a.get("h1")))
        if (b.get("canonical") or "") != (a.get("canonical") or ""):
            alerts.append(_alert("WARNING", "canonical_changed", url, "Canonical URL changed.",
                                 b.get("canonical"), a.get("canonical")))
        if imp and not b.get("redirected") and a.get("redirected"):
            alerts.append(_alert("WARNING", "important_page_redirects", url, f"Page now redirects to {a.get('final_url')}.",
                                 url, a.get("final_url")))
        bw, aw = b.get("word_count") or 0, a.get("word_count") or 0
        if imp and bw >= 200 and aw < bw * 0.5:
            alerts.append(_alert("WARNING", "content_shrank", url, f"Visible words dropped from {bw} to {aw}.", bw, aw))

    prev_broken = {(x["source"], x["target"]) for x in prev.get("broken_internal_links", [])}
    new_broken = [x for x in cur.get("broken_internal_links", []) if (x["source"], x["target"]) not in prev_broken]
    if new_broken:
        alerts.append(_alert("CRITICAL" if len(new_broken) > 10 else "WARNING", "new_broken_links", None,
                             f"{len(new_broken)} new broken internal link(s).", None, new_broken[:50]))
    fixed_broken = len(prev_broken - {(x["source"], x["target"]) for x in cur.get("broken_internal_links", [])})
    if fixed_broken:
        alerts.append(_alert("INFO", "broken_links_fixed", None, f"{fixed_broken} broken link(s) fixed."))

    bi, ai = prev.get("indexable_pages") or 0, cur.get("indexable_pages") or 0
    if bi and ai < bi * 0.9:
        level = "CRITICAL" if ai < bi * 0.75 else "WARNING"
        note = " (one of the crawls hit its budget; compare with care)" if truncated else ""
        alerts.append(_alert(level, "indexable_pages_dropped", None,
                             f"Indexable pages fell from {bi} to {ai}{note}.", bi, ai))
    new_pages = sorted(set(cp) - set(pp))
    if new_pages:
        alerts.append(_alert("INFO", "new_pages", None, f"{len(new_pages)} new page(s) found.", None, new_pages[:50]))

    prev_keys = {normalize_key(f["key"]) for f in prev.get("findings", [])}
    new_serious = [f for f in cur.get("findings", []) if normalize_key(f["key"]) not in prev_keys and f.get("severity") in {"Critical", "High"}]
    for f in new_serious[:20]:
        alerts.append(_alert("CRITICAL" if f["severity"] == "Critical" else "WARNING", "new_serious_finding",
                             f.get("url"), f"New {f['severity']} issue: {f.get('title')}"))

    order = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
    alerts.sort(key=lambda a: (order[a["level"]], a["category"], a["url"] or ""))
    return {
        "watch_version": WATCH_VERSION,
        "previous_snapshot": {"taken_at": prev.get("taken_at"), "sha256": prev.get("snapshot_sha256")},
        "current_snapshot": {"taken_at": cur.get("taken_at"), "sha256": cur.get("snapshot_sha256")},
        "summary": {lvl: sum(1 for a in alerts if a["level"] == lvl) for lvl in ("CRITICAL", "WARNING", "INFO")},
        "comparison_note": "One of the two crawls stopped on its budget; missing non-important pages are not alerted."
        if truncated else "Both crawls completed within their bounds.",
        "alerts": alerts,
    }


def latest_snapshot(store_dir: Path, key: str) -> tuple[Path | None, dict[str, Any] | None]:
    d = store_dir / key / "snapshots"
    files = sorted(d.glob("*.json")) if d.exists() else []
    for path in reversed(files):
        snap = json.loads(path.read_text(encoding="utf-8"))
        # Older versions could save a snapshot of a site that was down; comparing with it hides real changes.
        if any(p.get("status") == 200 for p in (snap.get("pages") or {}).values()):
            return path, snap
    return None, None


def save_snapshot(store_dir: Path, snap: dict[str, Any]) -> Path:
    d = store_dir / snap["site"] / "snapshots"
    d.mkdir(parents=True, exist_ok=True)
    stamp = snap["taken_at"].replace(":", "").replace("-", "")
    path = d / f"{stamp}.json"
    path.write_text(json.dumps(snap, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return path


def run_watch(audit: Any, store_dir: str | Path, *, important_urls: list[str] | None = None) -> dict[str, Any]:
    store = Path(store_dir)
    cur = build_watch_snapshot(audit, important_urls=important_urls)
    prev_path, prev = latest_snapshot(store, cur["site"])
    unread = unread_site_reason(audit.crawl)
    if unread:
        # Keep the last good snapshot: an empty one would hide what changed once the site is back.
        result = {
            "status": "site_not_read",
            "message": "No page could be read, so nothing was compared and the last good snapshot was kept.",
            "summary": {"CRITICAL": 1, "WARNING": 0, "INFO": 0},
            "alerts": [_alert("CRITICAL", "site_not_read", cur["seed_url"], f"No page of the site could be read ({unread}).")],
            "site": cur["site"], "snapshot_path": None,
            "previous_snapshot_path": str(prev_path) if prev_path else None,
            "pages_crawled": cur["pages_crawled"], "indexable_pages": 0,
        }
        (store / cur["site"]).mkdir(parents=True, exist_ok=True)
        (store / cur["site"] / "latest-alerts.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        return result
    saved = save_snapshot(store, cur)
    if prev is None:
        result = {
            "status": "baseline_created",
            "message": "First snapshot stored; alerts start from the next run.",
            "summary": {"CRITICAL": 0, "WARNING": 0, "INFO": 0},
            "alerts": [],
        }
    else:
        result = {"status": "compared", **compare_watch_snapshots(prev, cur)}
    result.update({"site": cur["site"], "snapshot_path": str(saved),
                   "previous_snapshot_path": str(prev_path) if prev_path else None,
                   "pages_crawled": cur["pages_crawled"], "indexable_pages": cur["indexable_pages"]})
    (store / cur["site"] / "latest-alerts.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
    )
    return result


def render_watch_markdown(res: dict[str, Any]) -> str:
    s = res.get("summary", {})
    lines = [
        f"# Optivance Watch — {res.get('site')}",
        "",
        f"Status: **{res.get('status')}** · Critical {s.get('CRITICAL', 0)} · Warning {s.get('WARNING', 0)} · Info {s.get('INFO', 0)}",
        "",
    ]
    if res.get("message"):
        lines += [res["message"], ""]
    for a in res.get("alerts", []):
        where = f" — {a['url']}" if a.get("url") else ""
        lines.append(f"- **{a['level']}** `{a['category']}`{where}: {a['message']}")
        if a["category"] in {"title_changed", "h1_changed", "canonical_changed"}:
            lines.append(f"  - before: {a.get('before')!s}\n  - after: {a.get('after')!s}")
    return "\n".join(lines) + "\n"
