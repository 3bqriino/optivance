"""Optivance local GUI: a small web app served on 127.0.0.1 (stdlib only).

Paste a URL, start an audit, read issues ordered by priority, open an issue to see why it
matters and how to fix it, and download the report as HTML, PDF or JSON.

Safety: binds to loopback only, rejects foreign Host headers (DNS rebinding), requires a
per-launch random token on every API call (CSRF from other sites), and runs one audit at a time.
"""

from __future__ import annotations

import http.server
import json
import os
import re
import secrets
import tempfile
import threading
import time
import traceback
import uuid
import webbrowser
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from optivance import __version__
from scripts.gui.ui_html import render_ui

_JOBS: dict[str, dict[str, Any]] = {}
_LOCK = threading.Lock()
_TASK_LOCK = threading.Lock()


def site_dir(url: str) -> Path:
    """Local folder that keeps a site's tasks between audits (``OPTIVANCE_HOME`` or ``~/.optivance``)."""
    from scripts.monitoring.site_watch import site_key

    home = Path(os.environ.get("OPTIVANCE_HOME") or Path.home() / ".optivance")
    return home / "sites" / re.sub(r"[^\w.-]", "_", site_key(url))[:120].strip(".")


def _run_job(job: dict[str, Any], url: str, max_pages: int, ai: bool, allow_local: bool) -> None:
    from scripts.agency.fixes import suggest_fixes
    from scripts.agency.tasks import TaskStore
    from scripts.ai_visibility.ai_discoverability import analyze_ai_discoverability
    from scripts.core.budgets import BudgetConfig, ExecutionBudget
    from scripts.core.errors import SiteNotReadError
    from scripts.core.http_client import DEFAULT_USER_AGENT, SafeHTTPClient
    from scripts.core.url_safety import build_scoped_local_target
    from scripts.reporting.client_report import build_report_model
    from scripts.reporting.technical_audit import run_technical_audit

    try:
        budget = ExecutionBudget(BudgetConfig(max_requests=max_pages * 2 + 30, max_requests_per_host=max_pages * 2 + 30,
                                              max_execution_seconds=float(max(120, max_pages * 3))))
        local_env = None
        if allow_local and not os.environ.get("OPTIVANCE_LOCAL_TARGETS", "").strip():
            local_env = build_scoped_local_target(url)
        client = SafeHTTPClient(user_agent=DEFAULT_USER_AGENT, budget=budget, allow_local_targets=allow_local,
                                local_targets_env=local_env)
        job["budget"] = budget
        audit = run_technical_audit(url, http_client=client, max_pages=max_pages, max_depth=4)
        if audit.crawl_metadata.get("seed_policy_blocked"):
            raise RuntimeError(f"URL blocked by safety policy ({audit.crawl_metadata.get('seed_block_reason')}).")
        if audit.crawl_metadata.get("unread_reason"):
            job["error_code"] = "site_not_read"
            raise SiteNotReadError(url, str(audit.crawl_metadata["unread_reason"]))
        job["stage"] = "analyzing"
        audit_dict = audit.to_dict()
        disc = analyze_ai_discoverability(audit.crawl) if ai and audit.crawl is not None else None
        model = build_report_model(audit_dict, discoverability=disc)
        job["fixes"] = suggest_fixes(audit.crawl)
        with _TASK_LOCK:
            store = TaskStore(site_dir(url) / "tasks.json")
            store.sync(audit_dict.get("findings") or [])
            store.save()
        job.update({"audit": audit_dict, "model": model, "status": "done", "stage": "done", "finished_at": time.time()})
    except Exception as exc:  # noqa: BLE001 - surfaced to the UI
        job.update({"status": "failed", "stage": "failed", "error": f"{type(exc).__name__}: {exc}",
                    "trace": traceback.format_exc(limit=3)})


def _tasks_view(url: str) -> dict[str, Any]:
    from scripts.agency.tasks import TaskStore

    with _TASK_LOCK:
        store = TaskStore(site_dir(url) / "tasks.json")
    return {"summary": store.summary(), "tasks": store.list(), "stored_in": str(store.path)}


def _job_view(job: dict[str, Any]) -> dict[str, Any]:
    view = {k: job.get(k) for k in ("id", "url", "status", "stage", "error", "error_code", "started_at", "finished_at", "max_pages")}
    b = job.get("budget")
    if b is not None:
        snap = b.snapshot()
        view["progress"] = {"requests": snap["total_requests"], "max_requests": snap["max_requests"],
                            "elapsed_seconds": snap["elapsed_seconds"]}
    if job.get("status") == "done":
        m = job["model"]
        view["summary"] = m["summary"]
        view["findings"] = m["findings"]
        audit = job.get("audit") or {}
        view["store"] = audit.get("store_content_summary") or {}
        st = dict(audit.get("structure_summary") or {})
        if st.get("schema"):
            st["schema"] = {"summary": st["schema"].get("summary", {}),
                            "suggestions": st["schema"].get("suggestions", [])[:30]}
        view["structure"] = st
        fx = job.get("fixes") or {"summary": {}, "fixes": []}
        view["fixes"] = {"summary": fx["summary"], "fixes": [{k: v for k, v in f.items() if k != "operation"} for f in fx["fixes"][:80]]}
        view["tasks"] = _tasks_view(job["url"])
        d = m.get("discoverability")
        if d:
            view["ai"] = {k: d.get(k) for k in ("readiness_score", "engines", "site_checks", "priorities",
                                                 "check_pass_rates", "what_this_measures", "disclaimer")}
    return view


class _Handler(http.server.BaseHTTPRequestHandler):
    server_version = "OptivanceGUI"
    token: str = ""
    port: int = 0

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}

    def _send(self, code: int, body: bytes, ctype: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj: Any) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _authorized(self, query: dict[str, list[str]]) -> bool:
        supplied = self.headers.get("X-Optivance-Token") or (query.get("t") or [""])[0]
        return secrets.compare_digest(supplied, self.token)

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            return self._send(421, b"Misdirected request", "text/plain")
        parts = urlsplit(self.path)
        q = parse_qs(parts.query)
        if parts.path in {"/", "/index.html"}:
            page = render_ui(token=self.token, version=__version__).encode("utf-8")
            return self._send(200, page, "text/html; charset=utf-8", {
                "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                                           "connect-src 'self'; img-src data:; frame-ancestors 'none'",
            })
        if not parts.path.startswith("/api/"):
            return self._send(404, b"Not found", "text/plain")
        if not self._authorized(q):
            return self._json(403, {"error": "invalid token"})
        segs = [s for s in parts.path.split("/") if s][1:]
        if segs == ["version"]:
            return self._json(200, {"version": __version__})
        if len(segs) >= 2 and segs[0] == "jobs":
            job = _JOBS.get(segs[1])
            if job is None:
                return self._json(404, {"error": "unknown job"})
            if len(segs) == 2:
                return self._json(200, _job_view(job))
            if job.get("status") != "done":
                return self._json(409, {"error": "job not finished"})
            return self._download(job, segs[2], (q.get("lang") or ["ar"])[0])
        return self._json(404, {"error": "unknown endpoint"})

    def _download(self, job: dict[str, Any], what: str, lang: str) -> None:
        from scripts.reporting.client_report import html_to_pdf, render_client_report_html

        host = (urlsplit(job["url"]).hostname or "site").replace(".", "-")
        if what == "audit.json":
            body = json.dumps(job["audit"], ensure_ascii=False, indent=1).encode("utf-8")
            return self._send(200, body, "application/json; charset=utf-8",
                              {"Content-Disposition": f'attachment; filename="optivance-{host}.json"'})
        if what == "tasks.csv":
            from scripts.agency.tasks import TaskStore

            with _TASK_LOCK:
                body = TaskStore(site_dir(job["url"]) / "tasks.json").to_csv().encode("utf-8")
            return self._send(200, body, "text/csv; charset=utf-8",
                              {"Content-Disposition": f'attachment; filename="tasks-{host}.csv"'})
        page = render_client_report_html(job["model"], client_name=urlsplit(job["url"]).hostname or job["url"],
                                         language="ar" if lang == "ar" else "en",
                                         report_date=time.strftime("%Y-%m-%d"), show_powered_by=True)
        if what == "report.html":
            return self._send(200, page.encode("utf-8"), "text/html; charset=utf-8",
                              {"Content-Disposition": f'attachment; filename="optivance-{host}.html"'})
        if what == "report.pdf":
            with tempfile.TemporaryDirectory() as tmp:
                hp = Path(tmp) / "report.html"
                hp.write_text(page, encoding="utf-8")
                res = html_to_pdf(hp, Path(tmp) / "report.pdf")
                if res["status"] != "created":
                    return self._json(501, {"error": "pdf_unavailable", "reason": res.get("reason")})
                data = (Path(tmp) / "report.pdf").read_bytes()
            return self._send(200, data, "application/pdf",
                              {"Content-Disposition": f'attachment; filename="optivance-{host}.pdf"'})
        return self._json(404, {"error": "unknown download"})

    def _update_task(self, body: dict[str, Any]) -> None:
        from scripts.agency.tasks import TaskStore

        job = _JOBS.get(str(body.get("job_id")))
        if job is None:
            return self._json(404, {"error": "unknown job"})
        changes = {k: str(body[k])[:2000] for k in ("status", "owner", "due", "priority", "note") if body.get(k) is not None}
        try:
            with _TASK_LOCK:
                store = TaskStore(site_dir(job["url"]) / "tasks.json")
                store.update(str(body.get("id")), **changes)
                store.save()
        except ValueError as exc:
            return self._json(400, {"error": str(exc)})
        return self._json(200, _tasks_view(job["url"]))

    def do_POST(self) -> None:  # noqa: N802
        if not self._host_ok():
            return self._send(421, b"Misdirected request", "text/plain")
        parts = urlsplit(self.path)
        if not self._authorized({}):
            return self._json(403, {"error": "invalid token"})
        if parts.path not in {"/api/audit", "/api/tasks"}:
            return self._json(404, {"error": "unknown endpoint"})
        try:
            length = min(int(self.headers.get("Content-Length") or 0), 10_000)
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json(400, {"error": "invalid json"})
        if not isinstance(body, dict):
            return self._json(400, {"error": "invalid json"})
        if parts.path == "/api/tasks":
            return self._update_task(body)
        url = str(body.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        try:
            max_pages = max(1, min(int(body.get("max_pages") or 50), 2000))
        except (TypeError, ValueError):
            max_pages = 50
        with _LOCK:
            if any(j.get("status") == "running" for j in _JOBS.values()):
                return self._json(409, {"error": "an audit is already running"})
            job_id = uuid.uuid4().hex[:12]
            job = {"id": job_id, "url": url, "status": "running", "stage": "crawling", "started_at": time.time(),
                   "max_pages": max_pages}
            _JOBS[job_id] = job
        threading.Thread(target=_run_job, args=(job, url, max_pages, bool(body.get("ai", True)),
                                                bool(body.get("allow_local", False))), daemon=True).start()
        return self._json(202, {"job_id": job_id})


def create_server(port: int = 0) -> tuple[http.server.ThreadingHTTPServer, str]:
    """Bind the GUI to loopback and return (server, token)."""
    token = secrets.token_urlsafe(24)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    _Handler.token = token
    _Handler.port = int(server.server_address[1])
    return server, token


def serve(*, port: int = 0, open_browser: bool = True) -> None:
    server, _ = create_server(port)
    url = f"http://127.0.0.1:{_Handler.port}/"
    print(f"Optivance GUI {__version__} running at {url}  (Ctrl+C to stop)", flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
