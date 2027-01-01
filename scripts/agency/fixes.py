"""Fix proposals: cause, before/after and ready code for each fixable issue (stdlib only).

Safety rules:
- Proposing never changes anything. Optivance has no access to your live site and never edits it.
- ``apply_fixes`` edits HTML files in a folder on your computer, and only for proposal ids you name,
  with the name of whoever approved them.
- Every edit is logged with a backup and can be reverted. A file that changed since is never overwritten.
- Values come from the page itself. Anything unknown is a ``FILL_IN`` you must complete; such proposals
  cannot be applied automatically.
"""

from __future__ import annotations

import hashlib
import html
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from scripts.agency.store import now_iso, read_json, write_json
from scripts.audits.finding_builder import ok_pages
from scripts.audits.schema_generator import FILL, _clean_title, _site_name, generate_schema
from scripts.content.page_signals import h1_text, is_home
from scripts.core.redaction import redact_url
from scripts.crawler.crawl_site import CrawlResult

CAUSES = {
    "title": ("The page has no <title>, so search engines invent one.", "الصفحة مفيهاش <title>، فجوجل بيألف عنوان من عنده."),
    "meta_description": ("No meta description; the search snippet is picked at random from the page.",
                         "مفيش وصف meta، فجوجل بيختار أي جملة من الصفحة للنتيجة."),
    "canonical": ("No canonical tag, so copies of this URL can compete with it.", "مفيش canonical، فأي نسخة من الرابط ممكن تنافسه."),
    "lang": ("The <html> tag does not declare the page language.", "وسم <html> مش محدد لغة الصفحة."),
    "viewport": ("No viewport tag, so phones show a shrunken desktop page.", "مفيش viewport، فالموبايل بيعرض نسخة الكمبيوتر مصغرة."),
    "open_graph": ("No og:title, so shared links look bare on social apps.", "مفيش og:title، فالرابط لما يتشارك بيبان من غير عنوان."),
    "lazy_first_image": ("The first image is lazy-loaded, which can delay the main visual.",
                         "أول صورة عليها تحميل كسول، وده ممكن يأخر ظهور الصورة الرئيسية."),
    "redirect_link": ("This internal link goes through a redirect.", "الرابط الداخلي ده بيعدي على تحويل."),
    "broken_link": ("This internal link leads to an error page.", "الرابط الداخلي ده بيوصل لصفحة خطأ."),
    "schema": ("The page has no structured data of this type.", "الصفحة مفيهاش بيانات منظمة من النوع ده."),
}
_ARABIC = re.compile(r"[\u0600-\u06FF]")
_HEAD_END = re.compile(r"</head\s*>", re.I)
_TITLE = re.compile(r"<title\b[^>]*>.*?</title\s*>", re.I | re.S)
_HTML_TAG = re.compile(r"<html\b[^>]*>", re.I)
_IMG = re.compile(r"<img\b[^>]*>", re.I)
_LAZY = re.compile(r"\s+loading\s*=\s*(?:\"lazy\"|'lazy'|lazy\b)", re.I)


def _proposal(kind: str, url: str, *, before: str, after: str, op: dict[str, Any], note: str = "") -> dict[str, Any]:
    en, ar = CAUSES[kind]
    needs = FILL in after
    return {
        "id": "FIX-" + hashlib.sha256(f"{kind}|{url}|{before}|{op.get('key', '')}".encode()).hexdigest()[:10].upper(),
        "type": kind, "url": redact_url(url), "cause": en, "cause_ar": ar, "before": before, "after": after,
        "needs_input": needs, "can_apply_locally": not needs and op["op"] != "manual", "operation": op, "note": note,
    }


def _description_draft(page: Any) -> str | None:
    """First substantial paragraph under a heading, cut at a word. Text is the page's own."""
    for _, _, lead in page.extracted.heading_sections:
        text = " ".join(lead.split())
        if len(text) >= 70:
            return text if len(text) <= 155 else text[:155].rsplit(" ", 1)[0].rstrip(" ,،.;:") + "…"
    return None


def suggest_fixes(crawl: CrawlResult, *, max_fixes: int = 300) -> dict[str, Any]:
    """Return ``{"summary", "fixes"}`` for pages in the crawl. Changes nothing."""
    q = lambda v: html.escape(v, quote=True)  # noqa: E731
    fixes: list[dict[str, Any]] = []
    site = _site_name(crawl)

    def insert(kind: str, url: str, code: str, note: str = "", key: str = "") -> None:
        fixes.append(_proposal(kind, url, before="", after=code, op={"op": "insert_head", "key": key}, note=note))

    for url, page in ok_pages(crawl):
        ext = page.extracted
        if page.indexability != "indexable" or urlsplit(url).query:
            continue
        h1 = h1_text(page)
        title = (ext.title or "").strip()
        if not title:
            new = f"{h1} | {site}" if h1 and site and site.casefold() not in h1.casefold() else h1
            code = f"<title>{q(new) if new else FILL + ': page title'}</title>"
            fixes.append(_proposal("title", url, before="<title></title>" if ext.title_count else "", after=code,
                                   op={"op": "set_title"}, note="Built from the page's H1."))
        if not any(d.strip() for d in ext.meta_descriptions):
            draft = _description_draft(page)
            insert("meta_description", url, f'<meta name="description" content="{q(draft or FILL + ": 1-2 sentences about this page")}">',
                   note="Draft taken from the page's own text; read it before using it." if draft else "")
        if not page.html_canonicals and not page.http_canonicals:
            insert("canonical", url, f'<link rel="canonical" href="{q(page.final_url or url)}">')
        if not ext.html_lang:
            lang = "ar" if len(_ARABIC.findall(ext.visible_text_sample)) > len(ext.visible_text_sample) * 0.3 else None
            after = f'<html lang="{lang}" dir="rtl">' if lang else f'<html lang="{FILL}: language code, e.g. en">'
            fixes.append(_proposal("lang", url, before="<html>", after=after, op={"op": "set_lang", "lang": lang}))
        if not ext.viewport:
            insert("viewport", url, '<meta name="viewport" content="width=device-width, initial-scale=1">')
        if title and not ext.open_graph.get("og:title"):
            lines = [f'<meta property="og:title" content="{q(_clean_title(title))}">',
                     f'<meta property="og:url" content="{q(page.final_url or url)}">']
            if ext.meta_descriptions and ext.meta_descriptions[0].strip():
                lines.append(f'<meta property="og:description" content="{q(ext.meta_descriptions[0].strip())}">')
            insert("open_graph", url, "\n".join(lines))
        if ext.images and ext.images[0].loading == "lazy":
            src = q(ext.images[0].src)
            fixes.append(_proposal("lazy_first_image", url, before=f'<img src="{src}" loading="lazy">', after=f'<img src="{src}">',
                                   op={"op": "unlazy_first_image"}, note="Keep loading=\"lazy\" on images further down the page."))

    def raw_hrefs(source: str, target: str) -> list[str]:
        p = crawl.pages.get(source)
        links = p.extracted.links if p and p.extracted else []
        return sorted({k.href for k in links if k.href and (k.resolved_url or "").split("#")[0].rstrip("/") == target.rstrip("/")})

    for r in crawl.link_analysis.redirecting_internal_links:
        src, target = str(r["source_url"]), str(r["target_url"])
        tp = crawl.pages.get(target)
        final = tp.final_url if tp and tp.http_status == 200 else None
        for href in raw_hrefs(src, target) if final and final != target else []:
            new = final if href.startswith(("http://", "https://")) or urlsplit(final).netloc != urlsplit(src).netloc \
                else (urlsplit(final).path or "/")
            fixes.append(_proposal("redirect_link", src, before=f'<a href="{q(href)}">', after=f'<a href="{q(new)}">',
                                   op={"op": "replace_href", "old": href, "new": new, "key": href}))
    for b in crawl.link_analysis.broken_internal_links:
        src, target = str(b["source_url"]), str(b["target_url"])
        fixes.append(_proposal("broken_link", src, before=f'<a href="{q(redact_url(target))}">',
                               after=f'<a href="{FILL}: a working URL, or remove the link">',
                               op={"op": "manual", "key": target}, note=f"Target returned HTTP {b['status_code']}."))
    for s in generate_schema(crawl)["suggestions"]:
        # "</" inside JSON could close the script element early.
        body = s["jsonld_text"].replace("</", "<\\/")
        insert("schema", s["url"], f'<script type="application/ld+json">\n{body}\n</script>', note=s["reason"], key=s["type"])

    rank = {k: i for i, k in enumerate(("title", "broken_link", "canonical", "redirect_link", "meta_description", "viewport",
                                        "lang", "lazy_first_image", "schema", "open_graph"))}
    fixes = list({f["id"]: f for f in fixes}.values())
    fixes.sort(key=lambda f: (rank[f["type"]], not is_home(f["url"]), f["url"]))
    by_type: dict[str, int] = {}
    for f in fixes:
        by_type[f["type"]] = by_type.get(f["type"], 0) + 1
    return {"summary": {"fixes": len(fixes), "shown": min(len(fixes), max_fixes), "by_type": by_type,
                        "ready": sum(1 for f in fixes if not f["needs_input"]),
                        "needs_input": sum(1 for f in fixes if f["needs_input"]),
                        "note": "Proposals only. Nothing on your site was changed."},
            "fixes": fixes[:max_fixes]}


def _edit(text: str, fix: dict[str, Any]) -> str | None:
    """Apply one operation; None when the expected spot is missing or the fix is already there."""
    op = fix["operation"]
    kind = op["op"]
    if kind == "insert_head":
        m = _HEAD_END.search(text)
        if not m or fix["after"] in text:
            return None
        return text[: m.start()] + fix["after"] + "\n" + text[m.start():]
    if kind == "set_title":
        m = _TITLE.search(text)
        if m:
            inner = re.sub(r"<[^>]+>", "", m.group(0)).strip()
            return None if inner else text[: m.start()] + fix["after"] + text[m.end():]
        h = _HEAD_END.search(text)
        return text[: h.start()] + fix["after"] + "\n" + text[h.start():] if h else None
    if kind == "set_lang":
        m = _HTML_TAG.search(text)
        if not m or re.search(r"\slang\s*=", m.group(0), re.I):
            return None
        attrs = f' lang="{op["lang"]}"' + ("" if re.search(r"\sdir\s*=", m.group(0), re.I) else ' dir="rtl"')
        return text[: m.start()] + m.group(0)[:-1] + attrs + ">" + text[m.end():]
    if kind == "unlazy_first_image":
        m = _IMG.search(text)
        new = _LAZY.sub("", m.group(0), count=1) if m else None
        return text[: m.start()] + new + text[m.end():] if m and new != m.group(0) else None
    if kind == "replace_href":
        old = "(?:&amp;|&)".join(re.escape(x) for x in op["old"].split("&"))
        new_text, n = re.subn(rf"(<a\b[^>]*?\shref\s*=\s*)([\"']){old}\2",
                              lambda m: f"{m.group(1)}{m.group(2)}{html.escape(op['new'], quote=True)}{m.group(2)}", text, flags=re.I)
        return new_text if n else None
    return None


def local_file(root: Path, url: str) -> Path | None:
    """Map a page URL to its file inside ``root``; never returns a path outside it."""
    base = root.resolve()
    rel = unquote(urlsplit(url).path).strip("/")
    for cand in ((rel,) if rel.lower().endswith((".html", ".htm")) else (f"{rel}/index.html" if rel else "index.html", f"{rel}.html")):
        p = (base / cand).resolve()
        if p.is_relative_to(base) and p.is_file():
            return p
    return None


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def apply_fixes(fixes: list[dict[str, Any]], root: str | Path, log_dir: str | Path, *, ids: list[str],
                approved_by: str) -> dict[str, Any]:
    """Apply approved proposals to local HTML files, with a backup and a log entry for each."""
    if not approved_by.strip():
        raise ValueError("Applying fixes needs the name of the person who approved them (--approved-by).")
    if not ids:
        raise ValueError("Name the proposal ids to apply; nothing is applied by default.")
    rootp, logp = Path(root), Path(log_dir)
    if not rootp.is_dir():
        raise ValueError(f"Site folder not found: {rootp}")
    log = read_json(logp / "fixes-log.json", {"version": 1, "entries": []})
    by_id = {f["id"]: f for f in fixes}
    results = []
    for fid in dict.fromkeys(ids):
        fix = by_id.get(fid)
        reason = None
        if fix is None:
            reason = "unknown id"
        elif not fix["can_apply_locally"]:
            reason = "needs your input first (FILL_IN)" if fix["needs_input"] else "must be done by hand"
        path = local_file(rootp, fix["url"]) if fix and not reason else None
        if not reason and path is None:
            reason = "no matching HTML file in the folder"
        if not reason:
            data = path.read_bytes()
            try:
                new = _edit(data.decode("utf-8"), fix)
            except UnicodeDecodeError:
                new, reason = None, "file is not UTF-8"
            if new is None:
                reason = reason or "the file no longer matches this proposal"
        if reason:
            results.append({"id": fid, "status": "skipped", "reason": reason})
            continue
        out = new.encode("utf-8")
        n = len(log["entries"]) + 1
        backup = logp / "fixes-backup" / f"{n:04d}-{path.name}"
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(data)
        # Log before writing: if the write fails, the record and the backup already exist.
        log["entries"].append({"n": n, "id": fid, "type": fix["type"], "file": str(path), "backup": str(backup),
                               "before_sha256": _sha(data), "after_sha256": _sha(out), "approved_by": approved_by.strip(),
                               "applied_at": now_iso(), "reverted_at": None})
        write_json(logp / "fixes-log.json", log)
        path.write_bytes(out)
        results.append({"id": fid, "status": "applied", "file": str(path), "log_entry": n})
    return {"applied": sum(1 for r in results if r["status"] == "applied"), "results": results,
            "log": str(logp / "fixes-log.json"), "note": "Local files only. Review them, then publish the way you normally do."}


def revert_fix(log_dir: str | Path, entry: int) -> dict[str, Any]:
    """Restore the file to how it was before one log entry. Refuses if the file changed afterwards."""
    logp = Path(log_dir)
    log = read_json(logp / "fixes-log.json", {"version": 1, "entries": []})
    e = next((x for x in log["entries"] if x["n"] == entry), None)
    if e is None:
        raise ValueError(f"Log entry {entry} not found.")
    if e["reverted_at"]:
        raise ValueError(f"Log entry {entry} was already reverted.")
    path, backup = Path(e["file"]), Path(e["backup"])
    if not path.is_file() or _sha(path.read_bytes()) != e["after_sha256"]:
        raise ValueError("The file changed after this fix (or a later fix touched it). Revert later entries first, or edit by hand.")
    data = backup.read_bytes()
    if _sha(data) != e["before_sha256"]:
        raise ValueError("The backup file does not match the log; nothing was changed.")
    path.write_bytes(data)
    e["reverted_at"] = now_iso()
    write_json(logp / "fixes-log.json", log)
    return {"status": "reverted", "entry": entry, "file": str(path)}
