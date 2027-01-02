"""CLI for v1.4 (agency workflow) and v1.5 (changes & migrations)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from scripts.core.budgets import BudgetConfig, ExecutionBudget
from scripts.core.errors import OptivanceError, URLValidationError
from scripts.core.http_client import DEFAULT_USER_AGENT, SafeHTTPClient
from scripts.core.serialization import dumps_deterministic
from scripts.core.url_safety import build_scoped_local_target

COMMANDS = frozenset({"tasks", "kb", "projects", "fixes", "migrate", "changes", "experiments", "js"})


def _crawl_args(p: argparse.ArgumentParser, *, pages: int = 60) -> None:
    p.add_argument("--max-pages", type=int, default=pages)
    p.add_argument("--max-depth", type=int, default=3)
    p.add_argument("--max-seconds", type=float, default=300.0)
    p.add_argument("--allow-local-targets", action="store_true")


def register(sub: Any, comp_sub: Any) -> None:
    """Add the v1.4 and v1.5 commands to the main parser."""
    def group(name: str, help_: str) -> Any:
        return sub.add_parser(name, help=help_).add_subparsers(dest="wf_action", required=True)

    def cmd(parent: Any, name: str, help_: str, *, client: bool = False) -> argparse.ArgumentParser:
        p = parent.add_parser(name, help=help_)
        if client:
            p.add_argument("--client", required=True, help="The client's folder (e.g. reports/client-one).")
        p.add_argument("--output", default=None)
        return p

    g = group("tasks", "Turn audit issues into tasks with owner, due date, status and notes.")
    p = cmd(g, "sync", "Create or refresh tasks from an audit JSON.", client=True)
    p.add_argument("--audit", required=True)
    p.add_argument("--include-informational", action="store_true")
    p = cmd(g, "list", "List tasks.", client=True)
    p.add_argument("--status", choices=("open", "in_progress", "done", "wont_fix"))
    p.add_argument("--owner")
    p.add_argument("--overdue", action="store_true")
    p = cmd(g, "add", "Add a task by hand.", client=True)
    p.add_argument("title")
    p.add_argument("--priority", choices=("P1", "P2", "P3", "P4"), default="P3")
    p.add_argument("--owner")
    p.add_argument("--due", help="YYYY-MM-DD")
    p.add_argument("--url")
    p = cmd(g, "update", "Change a task.", client=True)
    p.add_argument("id")
    p.add_argument("--status", choices=("open", "in_progress", "done", "wont_fix"))
    p.add_argument("--priority", choices=("P1", "P2", "P3", "P4"))
    p.add_argument("--owner")
    p.add_argument("--due", help="YYYY-MM-DD, or an empty string to clear it")
    p.add_argument("--note")
    cmd(g, "export", "Export all tasks as CSV.", client=True)

    g = group("kb", "Per-client history: decisions, recommendations, notes, reports, finished tasks.")
    p = cmd(g, "add", "Save a decision, recommendation or note.", client=True)
    p.add_argument("kind", choices=("decision", "recommendation", "note"))
    p.add_argument("text")
    p.add_argument("--tag", action="append", default=[])
    p.add_argument("--date", help="YYYY-MM-DD (default: today)")
    cmd(g, "list", "Show the whole history, newest first.", client=True)
    p = cmd(g, "search", "Search the history (Arabic spelling variants match).", client=True)
    p.add_argument("query")

    g = group("projects", "Compare all clients side by side.")
    p = cmd(g, "compare", "Build the comparison from saved monthly reports (no crawling).")
    p.add_argument("--reports", required=True, help="The --out folder of `clients run`.")
    p.add_argument("--config", help="Clients config, for names and branding.")
    p.add_argument("--format", choices=("json", "html"), default="json")

    g = group("fixes", "Before/after fix proposals with ready code.")
    p = cmd(g, "suggest", "Propose fixes for a site. Changes nothing.")
    p.add_argument("url")
    _crawl_args(p)
    p = cmd(g, "apply", "Apply approved fixes to a local folder of HTML files.")
    p.add_argument("--fixes", required=True, help="JSON from `fixes suggest`.")
    p.add_argument("--root", required=True, help="Local folder holding the site's HTML files.")
    p.add_argument("--id", action="append", required=True, help="Proposal id to apply (repeatable).")
    p.add_argument("--approved-by", required=True)
    p.add_argument("--log-dir", required=True, help="Where backups and the log are kept (outside the site folder).")
    p = cmd(g, "revert", "Undo one logged fix.")
    p.add_argument("--log-dir", required=True)
    p.add_argument("--entry", type=int, required=True)

    g = group("migrate", "Site migration assistant.")
    p = cmd(g, "snapshot", "Save a full picture of a site (run on the old site before moving).")
    p.add_argument("url")
    _crawl_args(p, pages=500)
    p = cmd(g, "map", "Suggest a redirect map (CSV) from old and new snapshots.")
    p.add_argument("--old", required=True)
    p.add_argument("--new", required=True)
    p = cmd(g, "check", "Check a redirect map; with --live, request every old URL.")
    p.add_argument("--map", required=True)
    p.add_argument("--old", help="Old snapshot, to find pages missing from the map.")
    p.add_argument("--live", action="store_true")
    p.add_argument("--max-seconds", type=float, default=600.0)
    p = cmd(g, "rules", "Write the map as server rules.")
    p.add_argument("--map", required=True)
    p.add_argument("--server", choices=("cloudflare", "netlify", "nginx", "apache"), required=True)
    p = cmd(g, "compare", "Post-move report: old pages vs their new pages.")
    p.add_argument("--old", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--map", required=True)

    g = group("changes", "Timeline of changes on your site and which deserve a look.")
    p = cmd(g, "timeline", "Build the timeline from saved monitoring snapshots.")
    p.add_argument("--store", required=True, help="Folder used by `monitor watch` (or <client>/watch).")
    p.add_argument("--site")
    p.add_argument("--gsc-csv", help="Your Search Console export with date, landing_page, clicks, impressions.")
    p.add_argument("--days", type=int, default=14, help="Days compared before and after each change.")
    p = cmd(g, "log", "Record a change you made.")
    p.add_argument("text")
    p.add_argument("--store", required=True)
    p.add_argument("--url")
    p.add_argument("--date", help="YYYY-MM-DD (default: today)")

    g = group("experiments", "Track SEO experiments with an honest before/after.")
    p = cmd(g, "add", "Start tracking an experiment.", client=True)
    p.add_argument("hypothesis")
    p.add_argument("--page", action="append", required=True)
    p.add_argument("--change", required=True)
    p.add_argument("--start", required=True, help="YYYY-MM-DD, the day the change went live")
    p.add_argument("--days", type=int, default=28)
    cmd(g, "list", "List experiments.", client=True)
    p = cmd(g, "finish", "Compare before and after from your Search Console export.", client=True)
    p.add_argument("id")
    p.add_argument("--gsc-csv")
    p.add_argument("--lesson", default="")

    g = group("js", "Pages that depend on JavaScript.")
    p = cmd(g, "scan", "Find pages that look empty without JavaScript.")
    p.add_argument("url")
    _crawl_args(p)
    p = cmd(g, "compare", "Compare a page's raw HTML with the rendered copy you saved from your browser.")
    p.add_argument("url")
    p.add_argument("--rendered", required=True, help="File holding the rendered HTML.")
    p.add_argument("--allow-local-targets", action="store_true")

    p = comp_sub.add_parser("watch", help="Compare competitors' public pages with your last visit.")
    p.add_argument("--competitor", action="append", required=True)
    p.add_argument("--store", required=True)
    _crawl_args(p, pages=40)
    p.add_argument("--output", default=None)


def _client(seed: str | None, *, requests: int, seconds: float, local: bool) -> SafeHTTPClient:
    return SafeHTTPClient(
        user_agent=DEFAULT_USER_AGENT,
        budget=ExecutionBudget(BudgetConfig(max_requests=requests, max_requests_per_host=requests, max_execution_seconds=seconds)),
        allow_local_targets=local, local_targets_env=build_scoped_local_target(seed) if local and seed else None)


def _audit(url: str, args: argparse.Namespace, *, checks: bool = False) -> Any:
    from scripts.reporting.technical_audit import ensure_site_read, run_technical_audit

    client = _client(url, requests=args.max_pages * 2 + 40, seconds=args.max_seconds, local=args.allow_local_targets)
    audit = run_technical_audit(url, http_client=client, max_pages=args.max_pages, max_depth=args.max_depth,
                                store_content_checks=checks, structure_checks=checks)
    if audit.crawl_metadata.get("seed_policy_blocked"):
        reason = str(audit.crawl_metadata.get("seed_block_reason") or "policy_blocked")
        raise URLValidationError(f"Seed URL was blocked by safety policy ({reason}).", reason=reason)
    ensure_site_read(audit)
    return audit


def _gsc(path: str | None) -> list[dict[str, Any]] | None:
    if not path:
        return None
    from integrations.optional.csv_import import import_csv_dataset

    res = import_csv_dataset(Path(path), dataset_type="search_performance", reject_unknown_columns=False)
    if res.status == "rejected":
        raise ValueError(f"Search Console file rejected: {res.rejected_rows[0]['reason'] if res.rejected_rows else 'no rows'}")
    if res.rejected_rows:
        print(f"[optivance] {len(res.rejected_rows)} row(s) of the export were unreadable and skipped.", file=sys.stderr)
    return list(res.rows)


def _load(path: str) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        raise ValueError(f"{path} is not valid JSON ({exc}).") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a valid Optivance file.")
    return data


def _snapshot(path: str) -> dict[str, Any]:
    data = _load(path)
    if "pages" not in data or "important_urls" not in data:
        raise ValueError(f"{path} is not a site snapshot; create one with `migrate snapshot`.")
    return data


def _run(args: argparse.Namespace) -> Any:
    """Return a JSON-able result, or a string to be written as is."""
    action = (args.command, getattr(args, "wf_action", None))
    if args.command == "tasks":
        from scripts.agency.tasks import TaskStore

        store = TaskStore(Path(args.client) / "tasks.json")
        if action[1] == "sync":
            findings = _load(args.audit).get("findings")
            if not isinstance(findings, list):
                raise ValueError("That file has no findings; pass the JSON from `audit --format json`.")
            counts = store.sync(findings, include_informational=args.include_informational)
            store.save()
            return {**counts, "summary": store.summary()}
        if action[1] == "add":
            t = store.add(args.title, priority=args.priority, owner=args.owner, due=args.due, url=args.url)
            store.save()
            return t
        if action[1] == "update":
            t = store.update(args.id, status=args.status, owner=args.owner, due=args.due, priority=args.priority, note=args.note)
            store.save()
            return t
        if action[1] == "export":
            return store.to_csv()
        return {"summary": store.summary(), "tasks": store.list(status=args.status, owner=args.owner, overdue_only=args.overdue)}
    if args.command == "kb":
        from scripts.agency.knowledge import KnowledgeBase

        kb = KnowledgeBase(args.client)
        if action[1] == "add":
            return kb.add(args.kind, args.text, tags=args.tag, date=args.date)
        return {"entries": kb.search(args.query) if action[1] == "search" else kb.timeline()}
    if args.command == "projects":
        from scripts.agency.compare import compare_projects, render_comparison_html
        from scripts.clients.portfolio import load_config
        from scripts.reporting.branding import Brand

        cfg = load_config(args.config) if args.config else {"clients": []}
        rep = cfg.get("report") or {}
        cmp = compare_projects(args.reports, names={c["id"]: c.get("name") or c["id"] for c in cfg["clients"]})
        if args.format == "json":
            return cmp
        brand = Brand.from_config(cfg.get("agency"), show_powered_by=bool(rep.get("show_powered_by", False)))
        return render_comparison_html(cmp, brand=brand, language=rep.get("language") or "ar")
    if args.command == "fixes":
        from scripts.agency.fixes import apply_fixes, revert_fix, suggest_fixes

        if action[1] == "suggest":
            return suggest_fixes(_audit(args.url, args).crawl)
        if action[1] == "revert":
            return revert_fix(args.log_dir, args.entry)
        if Path(args.log_dir).resolve().is_relative_to(Path(args.root).resolve()):
            raise ValueError("Keep --log-dir outside the site folder, so backups are not published with the site.")
        return apply_fixes(_load(args.fixes)["fixes"], args.root, args.log_dir, ids=args.id, approved_by=args.approved_by)
    if args.command == "migrate":
        from scripts.changes import migration as mig

        if action[1] == "snapshot":
            from scripts.monitoring.site_watch import build_watch_snapshot

            snap = build_watch_snapshot(_audit(args.url, args))
            if snap["crawl_stopped_reason"] != "queue_exhausted":
                print(f"[optivance] The crawl stopped early ({snap['crawl_stopped_reason']}); raise --max-pages so no old URL is missed.",
                      file=sys.stderr)
            return snap
        if action[1] == "map":
            return mig.map_to_csv(mig.suggest_redirect_map(_snapshot(args.old), _snapshot(args.new)))
        rows = mig.read_map(Path(args.map).read_text(encoding="utf-8-sig"))
        if action[1] == "rules":
            return mig.export_rules(rows, args.server)
        if action[1] == "compare":
            return mig.compare_sites(_snapshot(args.old), _snapshot(args.new), rows)
        out: dict[str, Any] = {"map": mig.check_map(rows, old=_snapshot(args.old) if args.old else None)}
        if args.live:
            out["live"] = mig.check_live(rows, _client(None, requests=len(rows) * 6 + 10, seconds=args.max_seconds, local=False))
        return out
    if args.command == "changes":
        from scripts.changes.impact import build_timeline, log_change

        if action[1] == "log":
            return log_change(args.store, args.text, url=args.url, date=args.date)
        return build_timeline(args.store, args.site, gsc_rows=_gsc(args.gsc_csv), days=args.days)
    if args.command == "experiments":
        from scripts.changes.experiments import ExperimentTracker

        tr = ExperimentTracker(args.client)
        if action[1] == "add":
            return tr.add(args.hypothesis, pages=args.page, change=args.change, start=args.start, days=args.days)
        if action[1] == "finish":
            return tr.finish(args.id, _gsc(args.gsc_csv), lesson=args.lesson)
        return {"experiments": tr.items}
    if args.command == "js":
        from scripts.changes.js_pages import HOW_TO_AR, HOW_TO_EN, compare_rendered, find_js_dependent_pages

        if action[1] == "scan":
            audit = _audit(args.url, args)
            return {"pages_checked": audit.crawl_metadata["pages_processed"], "likely_js_pages": find_js_dependent_pages(audit.crawl),
                    "next_step": {"en": HOW_TO_EN, "ar": HOW_TO_AR}}
        resp = _client(args.url, requests=5, seconds=60.0, local=args.allow_local_targets).get(args.url)
        if resp.status_code != 200:
            raise ValueError(f"{args.url} returned HTTP {resp.status_code}.")
        return compare_rendered(resp.body, Path(args.rendered).read_bytes(), url=resp.final_url)
    from scripts.changes.competitor_watch import watch_competitors

    return watch_competitors(args.competitor, args.store, audit=lambda u: _audit(u, args))


def handles(args: argparse.Namespace) -> bool:
    return args.command in COMMANDS or (args.command == "competitors" and getattr(args, "comp_action", None) == "watch")


def dispatch(args: argparse.Namespace) -> int:
    try:
        result = _run(args)
        text = result if isinstance(result, str) else dumps_deterministic(result, indent=2) + "\n"
        if args.output:
            # newline="" keeps the CSV's own line endings.
            with open(args.output, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
        else:
            sys.stdout.write(text)
            sys.stdout.flush()
    except (ValueError, OSError, KeyError) as exc:
        if isinstance(exc, OptivanceError):
            raise
        raise OptivanceError(str(exc) or type(exc).__name__, code="INVALID_INPUT") from exc
    return 0
