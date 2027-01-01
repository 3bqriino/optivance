"""Migration assistant: old URL list, suggested redirect map, map checks, and old-vs-new comparison (stdlib only).

Workflow: snapshot the old site, suggest a map, review it by hand, check it (offline, then live after the
move), then compare the old snapshot with the new site. Suggestions are never final: each has a confidence
and a reason, and weak matches are left empty for you instead of pointing at the home page.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any
from urllib.parse import unquote, urlsplit

from scripts.agency.store import csv_safe
from scripts.content.cannibalization import _terms
from scripts.core.http_client import SafeHTTPClient
from scripts.core.url_safety import validate_url_syntax
from scripts.crawler.redirect_trace import trace_redirects
from scripts.search.arabic_seo import fold_arabic

_EXT = re.compile(r"(?:/index)?\.(?:html?|php|aspx?)$", re.I)
_SLUG = re.compile(r"[\W_]+")
MAP_FIELDS = ("old_url", "new_url", "confidence", "reason")
SERVERS = ("cloudflare", "netlify", "nginx", "apache")


def _path(url: str) -> str:
    return _EXT.sub("", unquote(urlsplit(url).path).lower()).rstrip("/") or "/"


def _abs_key(url: str) -> str:
    p = urlsplit(url)
    return f"{p.netloc.lower().removeprefix('www.')}{p.path.rstrip('/') or '/'}" + (f"?{p.query}" if p.query else "")


def _is_home(url: str) -> bool:
    return _path(url) == "/"


def live_pages(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Pages that answered 200 on their own URL in a watch snapshot."""
    return {u: p for u, p in snapshot["pages"].items() if p["status"] == 200 and not p["redirected"]}


def suggest_redirect_map(old: dict[str, Any], new: dict[str, Any]) -> list[dict[str, Any]]:
    """Match every live old URL to a new one: same path, same title/H1, same slug, then shared topic words."""
    targets = live_pages(new)
    norm = lambda v: " ".join(fold_arabic((v or "").casefold()).split())  # noqa: E731
    by_path: dict[str, list[str]] = {}
    by_text: dict[str, list[str]] = {}
    by_slug: dict[str, list[str]] = {}
    terms = {}
    for u, p in targets.items():
        by_path.setdefault(_path(u), []).append(u)
        for t in {norm(p["title"]), norm(p["h1"])} - {""}:
            by_text.setdefault(t, []).append(u)
        by_slug.setdefault(_path(u).rsplit("/", 1)[-1], []).append(u)
        terms[u] = _terms(f"{p['title'] or ''} {p['h1'] or ''}")
    rows = []
    for u, p in sorted(live_pages(old).items()):
        hit: tuple[str, str, str] | None = None
        same_path = by_path.get(_path(u), [])
        text = {c for t in (norm(p["title"]), norm(p["h1"])) if t for c in by_text.get(t, [])}
        slug = by_slug.get(_path(u).rsplit("/", 1)[-1], []) if not _is_home(u) else []
        if len(same_path) == 1:
            hit = (same_path[0], "high", "same path")
        elif len(text) == 1:
            hit = (next(iter(text)), "high", "same title or H1")
        elif len(slug) == 1:
            hit = (slug[0], "medium", "same last part of the path")
        else:
            mine = _terms(f"{p['title'] or ''} {p['h1'] or ''}")
            scored = sorted(((len(mine & t) / len(mine | t), c) for c, t in terms.items() if mine and t and not _is_home(c)), reverse=True)
            # A close runner-up means the match is ambiguous.
            if scored and scored[0][0] >= 0.5 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.1):
                hit = (scored[0][1], "low", f"{round(100 * scored[0][0])}% shared title words")
        rows.append({"old_url": u, "new_url": hit[0] if hit else "", "confidence": hit[1] if hit else "none",
                     "reason": hit[2] if hit else "no clear match: choose a page, or let it return 404/410",
                     "inbound_internal_links": p["inbound_internal_links"]})
    return rows


def map_to_csv(rows: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(MAP_FIELDS)
    for r in rows:
        w.writerow([csv_safe(r.get(k, "")) for k in MAP_FIELDS])
    return "\ufeff" + buf.getvalue()


def read_map(text: str) -> list[dict[str, str]]:
    """Read a map CSV. Needs ``old_url`` and ``new_url`` columns; other columns are ignored."""
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not {"old_url", "new_url"} <= set(reader.fieldnames or []):
        raise ValueError("The map CSV needs 'old_url' and 'new_url' columns.")
    rows = []
    for i, r in enumerate(reader, start=2):
        old, new = (r["old_url"] or "").strip(), (r["new_url"] or "").strip()
        if not old and not new:
            continue
        for label, v in (("old_url", old), ("new_url", new)):
            if (v or label == "old_url") and not v.startswith(("http://", "https://")):
                raise ValueError(f"Line {i}: {label} must be a full http(s) URL, got {v!r}.")
        rows.append({"old_url": old, "new_url": new})
    return rows


def check_map(rows: list[dict[str, str]], *, old: dict[str, Any] | None = None) -> dict[str, Any]:
    """Offline checks, no network: gaps, duplicates, chains, loops and mass redirects to the home page."""
    problems: list[dict[str, Any]] = []
    add = lambda level, kind, url, msg: problems.append({"level": level, "kind": kind, "url": url, "message": msg})  # noqa: E731
    target: dict[str, str] = {}
    for r in rows:
        k = _abs_key(r["old_url"])
        if k in target:
            level = "WARNING" if target[k] == r["new_url"] else "CRITICAL"
            add(level, "duplicate", r["old_url"], "Listed more than once" + ("." if level == "WARNING" else " with different targets."))
            continue
        target[k] = r["new_url"]
        if not r["new_url"]:
            add("WARNING", "no_target", r["old_url"], "No target: this URL will return an error after the move.")
    for r in rows:
        if not r["new_url"]:
            continue
        seen, cur, hops = {_abs_key(r["old_url"])}, r["new_url"], 0
        # A rule whose old and new differ only by www, scheme or slash is a normal host move, not a loop.
        while _abs_key(cur) in target and target[_abs_key(cur)] and not (hops == 0 and _abs_key(cur) in seen):
            if _abs_key(cur) in seen:
                add("CRITICAL", "loop", r["old_url"], "The map sends this URL in a circle.")
                break
            seen.add(_abs_key(cur))
            cur, hops = target[_abs_key(cur)], hops + 1
            if hops > len(target):
                break
        else:
            if hops:
                add("WARNING", "chain", r["old_url"], f"Goes through {hops + 1} redirects; point it straight at {cur}.")
    to_home = [r for r in rows if r["new_url"] and _is_home(r["new_url"]) and not _is_home(r["old_url"])]
    if len(to_home) >= 3 and len(to_home) > len(rows) * 0.1:
        add("WARNING", "mass_home", None, f"{len(to_home)} pages redirect to the home page. Google treats that as a soft 404; "
            "use the closest matching page, or return 404/410.")
    if old:
        for u, p in sorted(live_pages(old).items(), key=lambda kv: -kv[1]["inbound_internal_links"]):
            if _abs_key(u) not in target:
                add("CRITICAL" if u in old["important_urls"] else "WARNING", "missing_from_map", u, "On the old site but not in the map.")
    problems.sort(key=lambda x: (x["level"] != "CRITICAL", x["kind"]))
    return {"rules": len(rows), "critical": sum(1 for x in problems if x["level"] == "CRITICAL"),
            "warnings": sum(1 for x in problems if x["level"] == "WARNING"), "problems": problems}


def check_live(rows: list[dict[str, str]], client: SafeHTTPClient) -> dict[str, Any]:
    """After the move: request every old URL and confirm it lands on the planned page in one permanent hop."""
    results = []
    for r in rows:
        if not r["new_url"]:
            continue
        t = trace_redirects(r["old_url"], http_client=client)
        codes = [h.status_code for h in t.hops]
        issue = None
        if not t.ok:
            issue = f"failed: {t.failure_reason}"
        elif t.final_status != 200:
            issue = f"ends on HTTP {t.final_status}"
        elif validate_url_syntax(t.final_url or "").normalized_url.rstrip("/") != validate_url_syntax(r["new_url"]).normalized_url.rstrip("/"):
            issue = "not redirected" if not codes else f"lands on {t.final_url}"
        elif any(c not in (301, 308) for c in codes):
            issue = f"temporary redirect ({', '.join(map(str, codes))}); use 301 or 308 for a permanent move"
        elif len(codes) > 1:
            issue = f"{len(codes)} redirects in a row; make it one"
        results.append({"old_url": r["old_url"], "expected": r["new_url"], "final_url": t.final_url, "status_codes": codes,
                        "final_status": t.final_status, "ok": issue is None, "issue": issue})
        if (t.failure_reason or "").startswith("budget_exceeded"):
            break
    planned = sum(1 for r in rows if r["new_url"])
    return {"planned": planned, "checked": len(results), "ok": sum(1 for r in results if r["ok"]),
            "complete": len(results) == planned and not any("budget_exceeded" in (r["issue"] or "") for r in results),
            "failures": [r for r in results if not r["ok"]]}


def compare_sites(old: dict[str, Any], new: dict[str, Any], rows: list[dict[str, str]]) -> dict[str, Any]:
    """Post-move report: what each old page looked like and what its new page looks like."""
    new_by = {_abs_key(u): p for u, p in new["pages"].items()}
    target = {_abs_key(r["old_url"]): r["new_url"] for r in rows}
    issues, same = [], 0
    for u, p in live_pages(old).items():
        dest = target.get(_abs_key(u))
        if not dest:
            continue  # reported by check_map
        q = new_by.get(_abs_key(dest))
        found = []
        if q is None:
            found.append(("WARNING", "new page was not reached by the crawl"))
        elif q["status"] != 200:
            found.append(("CRITICAL", f"new page returns HTTP {q['status']}"))
        else:
            if p["indexability"] == "indexable" and q["indexability"] != "indexable":
                found.append(("CRITICAL", f"new page is not indexable ({q['indexability']})"))
            if q["canonical"] and urlsplit(q["canonical"]).netloc.lower() != urlsplit(dest).netloc.lower():
                found.append(("CRITICAL", f"canonical points to another host: {q['canonical']}"))
            for field, label in (("title", "title"), ("h1", "H1"), ("meta_description", "meta description")):
                if p[field] and not q[field]:
                    found.append(("WARNING", f"{label} is missing"))
                elif (p[field] or "") != (q[field] or ""):
                    found.append(("INFO", f"{label} changed"))
            bw, aw = p["word_count"] or 0, q["word_count"] or 0
            if bw >= 150 and aw < bw * 0.6:
                found.append(("WARNING", f"text shrank from {bw} to {aw} words"))
        if not found:
            same += 1
        issues += [{"level": lvl, "old_url": u, "new_url": dest, "message": m} for lvl, m in found]
    order = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
    issues.sort(key=lambda i: (order[i["level"]], i["old_url"]))
    return {"old_pages": len(live_pages(old)), "new_pages": len(live_pages(new)), "identical": same,
            "counts": {k: sum(1 for i in issues if i["level"] == k) for k in order}, "issues": issues}


def export_rules(rows: list[dict[str, str]], server: str) -> str:
    """Write the map as ready server rules. Query-string rules are skipped with a comment where unsupported."""
    if server not in SERVERS:
        raise ValueError(f"Server must be one of {SERVERS}.")
    out, skipped, unchanged = [], [], 0
    for r in rows:
        old, new = urlsplit(r["old_url"]), urlsplit(r["new_url"])
        if r["new_url"] and old.netloc.lower() == new.netloc.lower() and _abs_key(r["old_url"]) == _abs_key(r["new_url"]):
            unchanged += 1  # same address on the same host: a rule here would redirect the page to itself
            continue
        raw = old.path or "/"
        path = unquote(raw)  # nginx and Apache match the decoded path
        # Quotes, spaces, semicolons or line breaks could change the meaning of a server config line.
        if not r["new_url"] or old.query or re.search(r"[\s\"'`;{}$\\#\x00-\x1f]", path + r["new_url"]):
            skipped.append(r["old_url"])
        elif server in ("cloudflare", "netlify"):
            out.append(f"{raw} {r['new_url']} 301")
        elif server == "nginx":
            out.append(f"location = {path} {{ return 301 {r['new_url']}; }}")
        else:
            out.append(f'RedirectMatch 301 "^{re.escape(path)}$" {r["new_url"]}')
    head = [f"# {len(out)} redirect rule(s)"]
    if unchanged:
        head.append(f"# {unchanged} URL(s) keep the same address and need no rule")
    if skipped:
        head.append(f"# {len(skipped)} URL(s) skipped (no target, query string, or unsafe characters); add them by hand")
    return "\n".join(head + out) + "\n"
