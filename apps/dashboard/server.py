"""Live dashboard: a stdlib http.server app over the shared store.

Reads tasks, workflows, events, and telemetry from the shared data
directory (see core/store) and renders them as HTML. No hardcoded demo
rows: an empty store renders empty tables.

The index also lists cyber finding reports read from
``cyber_reports.json`` in the data dir (read-only; no new actions).

Actions update real state through the same gates as the API:
- POST /tasks/<id>/release and /reject change a held task
  (awaiting_review -> completed / rejected) in the task store.
- POST /workflows/<id>/approve resumes an awaiting_approval workflow
  through the orchestrator (approving its pending step, then running);
  /reject ends it as rejected. Workflow state is saved back to the
  workflow store after every action.

Run: ``python3 -m apps.dashboard.server [--port 8000] [--host 127.0.0.1]
[--data-dir <dir>]``. Local-only by design: it binds 127.0.0.1 and has
no authentication — do not expose this port beyond localhost. The
``--host 0.0.0.0`` form exists only for running inside a container,
where the published port must still be localhost-only (see
``compose.app.yaml``) unless authentication is added first.

The server also exposes ``GET /metrics`` (SX-03): the live stores
rendered as Prometheus text exposition format, for scraping by a
Prometheus server running on the same host.

Health endpoints (SX-07): ``GET /health`` is liveness only (the process
answers). ``GET /ready`` is readiness: it strictly parses every shared
store and answers 200 only when all four parse; a corrupt store file
answers 503 with the store name, never its contents.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

if __package__ in (None, ""):
    sys.path.insert(
        0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    )

from core.events.events import EventEmitter  # noqa: E402
from core.health import check_readiness  # noqa: E402
from core.metrics.collector import collect_metrics  # noqa: E402
from core.metrics.exposition import render_metrics  # noqa: E402
from core.orchestrator.workflow import Workflow  # noqa: E402
from core.store.store import (  # noqa: E402
    EventLog,
    TaskStore,
    TelemetryLog,
    WorkflowStore,
    read_json,
    resolve_data_dir,
)


def _source(model_id) -> str:
    """Per-row provenance for the Tasks table (SX-06).

    TEST: the model id begins with "test-" — a local test backend ran
    the task (see tests/helpers/servers.py, deployment id "test-fast").
    LIVE: a real backend reported a deployment id (configs/models.yaml
    ids such as local-ollama-fast, remote-openai-fast — none begins
    with "test-"). unknown: no model was reported, e.g. the task failed
    before any backend ran (adapter_not_configured).
    """
    if not model_id:
        return "unknown"
    if str(model_id).startswith("test-"):
        return "TEST"
    return "LIVE"


def _esc(value) -> str:
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def _row(cells: list[str]) -> str:
    return "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


class Dashboard:
    """Dashboard state: stores + a gateway factory for workflow resumes."""

    def __init__(self, data_dir: str | None = None, gateway_factory=None) -> None:
        self.data_dir = resolve_data_dir(data_dir)
        self.tasks = TaskStore(self.data_dir)
        self.workflows = WorkflowStore(self.data_dir)
        self.events = EventLog(self.data_dir)
        self.telemetry = TelemetryLog(self.data_dir)
        self.gateway_factory = gateway_factory

    def _gateway(self):
        if self.gateway_factory is not None:
            return self.gateway_factory()
        from apps.api.app import create_api

        return create_api(data_dir=self.data_dir).gateway

    # -- task actions -------------------------------------------------
    def release_task(self, task_id: str) -> bool:
        record = self.tasks.get(task_id)
        if record is None or record.get("status") != "awaiting_review":
            return False
        record["status"] = "completed"
        self.tasks.put(record)
        self.events.append({"task_id": task_id, "event_type": "released"})
        return True

    def reject_task(self, task_id: str) -> bool:
        record = self.tasks.get(task_id)
        if record is None or record.get("status") != "awaiting_review":
            return False
        record["status"] = "rejected"
        self.tasks.put(record)
        self.events.append({"task_id": task_id, "event_type": "rejected"})
        return True

    # -- workflow actions ---------------------------------------------
    def approve_workflow(self, workflow_id: str) -> bool:
        data = self.workflows.get(workflow_id)
        if data is None or data.get("status") != "awaiting_approval":
            return False
        emitter = EventEmitter(jsonl_path=os.path.join(self.data_dir, "events.jsonl"))
        workflow = Workflow.from_dict(data, self._gateway(), emitter=emitter)
        summary = workflow._summary()
        pending = summary.get("next_step")
        if pending is not None:
            workflow.approve(pending)
        workflow.run({})
        self.workflows.put(workflow.to_dict())
        return True

    def reject_workflow(self, workflow_id: str) -> bool:
        data = self.workflows.get(workflow_id)
        if data is None or data.get("status") != "awaiting_approval":
            return False
        emitter = EventEmitter(jsonl_path=os.path.join(self.data_dir, "events.jsonl"))
        workflow = Workflow.from_dict(data, self._gateway(), emitter=emitter)
        workflow.reject()
        self.workflows.put(workflow.to_dict())
        return True

    # -- rendering ------------------------------------------------------
    def _findings(self) -> list[dict]:
        """Cyber finding reports persisted to cyber_reports.json.

        Read-only: this never writes, and a missing or malformed file
        renders as an empty listing rather than an error page.
        """
        try:
            data = read_json(os.path.join(self.data_dir, "cyber_reports.json"), {})
        except Exception:
            return []
        if not isinstance(data, dict):
            return []
        reports = [r for r in data.values() if isinstance(r, dict)]
        return sorted(reports, key=lambda r: r.get("created_at", ""))

    def render_index(self) -> str:
        tasks = self.tasks.all()
        workflows = self.workflows.all()
        events = self.events.all()[-50:]
        telemetry = self.telemetry.all()[-50:]
        stamps = [
            e.get("timestamp")
            for e in list(self.events.all()) + list(self.telemetry.all())
            if isinstance(e.get("timestamp"), (int, float))
        ]
        freshness = (
            datetime.fromtimestamp(max(stamps), tz=timezone.utc).isoformat()
            if stamps
            else "no events yet"
        )
        task_rows = "".join(
            _row(
                [
                    f'<a href="/tasks/{_esc(t["task_id"])}">{_esc(t["task_id"])}</a>',
                    _esc(t.get("status")),
                    _esc(t.get("request", {}).get("headers", {}).get("agent_id"))
                    if isinstance(t.get("request"), dict)
                    else "",
                    _esc((t.get("result") or {}).get("model_id")),
                    _esc(_source((t.get("result") or {}).get("model_id"))),
                    _esc(t.get("error_code")),
                ]
            )
            for t in tasks
        ) or '<tr><td colspan="6">No tasks yet.</td></tr>'
        workflow_rows = "".join(
            _row(
                [
                    f'<a href="/workflows/{_esc(w["workflow_id"])}">{_esc(w["workflow_id"])}</a>',
                    _esc(w.get("status")),
                    _esc(
                        next(
                            (
                                s["step_id"]
                                for s in w.get("steps", [])
                                if s.get("status") == "completed"
                            ),
                            "",
                        )
                    ),
                ]
            )
            for w in workflows
        ) or '<tr><td colspan="3">No workflows yet.</td></tr>'
        event_rows = "".join(
            _row([_esc(e.get("task_id")), _esc(e.get("event_type")), _esc(e.get("timestamp"))])
            for e in events
        ) or '<tr><td colspan="3">No events yet.</td></tr>'
        telemetry_rows = "".join(
            _row(
                [
                    _esc(t.get("event")),
                    _esc(t.get("task_id")),
                    _esc(t.get("outcome") or t.get("group")),
                    _esc(t.get("error_code")),
                ]
            )
            for t in telemetry
        ) or '<tr><td colspan="4">No telemetry yet.</td></tr>'
        findings = self._findings()
        findings_rows = "".join(
            _row(
                [
                    _esc(r.get("report_id")),
                    _esc(r.get("title")),
                    _esc(r.get("target")),
                    _esc(r.get("source_skill")),
                    _esc(r.get("total_findings")),
                    _esc(r.get("created_at")),
                ]
            )
            for r in findings
        ) or '<tr><td colspan="6">No cyber findings yet.</td></tr>'
        return f"""<!doctype html><html><head><meta charset="utf-8">
<title>ai-ecosystem dashboard</title></head><body>
<h1>ai-ecosystem — live dashboard</h1>
<p>Source: live store data from {_esc(self.data_dir)} — every row below
comes from the shared task, workflow, event, and telemetry stores.
No demo rows are ever rendered. Latest event or telemetry:
{_esc(freshness)} (UTC).</p>
<p>Model shows the deployment id reported by the backend that ran the
task; local test backends report ids beginning with "test-". Source
marks each task from that same id: TEST when it begins with "test-"
(a local test backend), LIVE when a real backend reported a deployment
id, and unknown when no model was reported — for example a task that
failed before any backend ran. Agent
shows which agent submitted the task.</p>
<p><a href="/metrics">Prometheus metrics</a></p>
<h2>Tasks</h2><table><tr><th>Task</th><th>Status</th><th>Agent</th><th>Model</th><th>Source</th><th>Error</th></tr>
{task_rows}</table>
<h2>Workflows</h2><table><tr><th>Workflow</th><th>Status</th><th>Last completed step</th></tr>
{workflow_rows}</table>
<h2>Recent events</h2><table><tr><th>Task</th><th>Event</th><th>Timestamp</th></tr>
{event_rows}</table>
<h2>Recent telemetry</h2><table><tr><th>Event</th><th>Task</th><th>Outcome/Group</th><th>Error</th></tr>
{telemetry_rows}</table>
<h2>Cyber findings</h2><p>Read-only listing of finding reports
persisted to cyber_reports.json by the cyber agent (skill turns and
report runs). No actions are offered here.</p>
<table><tr><th>Report</th><th>Title</th><th>Target</th><th>Source skill</th><th>Findings</th><th>Created</th></tr>
{findings_rows}</table>
</body></html>"""

    def render_task(self, task_id: str) -> str | None:
        record = self.tasks.get(task_id)
        if record is None:
            return None
        events = self.events.for_task(task_id)
        event_rows = "".join(
            _row([_esc(e.get("event_type")), _esc(e.get("timestamp"))]) for e in events
        ) or '<tr><td colspan="2">No events yet.</td></tr>'
        actions = ""
        if record.get("status") == "awaiting_review":
            actions = f"""
<form method="post" action="/tasks/{_esc(task_id)}/release"><button>Release</button></form>
<form method="post" action="/tasks/{_esc(task_id)}/reject"><button>Reject</button></form>"""
        pretty = _esc(json.dumps(record, indent=2, sort_keys=True, default=str))
        return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Task {_esc(task_id)}</title></head><body>
<h1>Task {_esc(task_id)}</h1><p>Status: {_esc(record.get("status"))}</p>
{actions}<h2>Record</h2><pre>{pretty}</pre>
<h2>Events</h2><table><tr><th>Event</th><th>Timestamp</th></tr>{event_rows}</table>
<p><a href="/">Back to dashboard</a></p></body></html>"""

    def render_workflow(self, workflow_id: str) -> str | None:
        data = self.workflows.get(workflow_id)
        if data is None:
            return None
        step_rows = "".join(
            _row(
                [
                    _esc(s.get("step_id")),
                    _esc(s.get("status")),
                    _esc(s.get("error_code")),
                ]
            )
            for s in data.get("steps", [])
        ) or '<tr><td colspan="3">No steps yet.</td></tr>'
        actions = ""
        if data.get("status") == "awaiting_approval":
            actions = f"""
<form method="post" action="/workflows/{_esc(workflow_id)}/approve"><button>Approve &amp; resume</button></form>
<form method="post" action="/workflows/{_esc(workflow_id)}/reject"><button>Reject</button></form>"""
        return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Workflow {_esc(workflow_id)}</title></head><body>
<h1>Workflow {_esc(workflow_id)}</h1><p>Status: {_esc(data.get("status"))}</p>
{actions}<h2>Steps</h2><table><tr><th>Step</th><th>Status</th><th>Error</th></tr>
{step_rows}</table>
<p><a href="/">Back to dashboard</a></p></body></html>"""


def make_handler(dashboard: Dashboard):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def _send_html(self, status: int, body: str) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_metrics(self) -> None:
            body = render_metrics(collect_metrics(dashboard.data_dir))
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, status: int, body: dict) -> None:
            data = json.dumps(body, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _redirect(self, location: str) -> None:
            self.send_response(303)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _send_error(self) -> None:
            # A store read failure (e.g. a corrupt store file) must render
            # a clean error page, never drop the connection.
            try:
                self._send_html(
                    500,
                    "<h1>Dashboard data unavailable</h1>"
                    "<p>The store could not be read. No rows are shown "
                    "rather than stale data.</p>",
                )
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):  # noqa: N802
            try:
                self._do_get()
            except Exception:
                self._send_error()

        def _do_get(self):
            path = unquote(urlparse(self.path).path)
            if path == "/":
                self._send_html(200, dashboard.render_index())
            elif path == "/metrics":
                self._send_metrics()
            elif path == "/health":
                self._send_json(200, {"status": "ok"})
            elif path == "/ready":
                readiness = check_readiness(dashboard.data_dir)
                self._send_json(200 if readiness["status"] == "ready" else 503, readiness)
            elif path.startswith("/tasks/"):
                task_id = path[len("/tasks/") :]
                page = dashboard.render_task(task_id)
                if page is None:
                    self._send_html(404, "<h1>Task not found</h1>")
                else:
                    self._send_html(200, page)
            elif path.startswith("/workflows/"):
                workflow_id = path[len("/workflows/") :]
                page = dashboard.render_workflow(workflow_id)
                if page is None:
                    self._send_html(404, "<h1>Workflow not found</h1>")
                else:
                    self._send_html(200, page)
            else:
                self._send_html(404, "<h1>Not found</h1>")

        def do_POST(self):  # noqa: N802
            try:
                self._do_post()
            except Exception:
                self._send_error()

        def _do_post(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                self.rfile.read(length)
            path = unquote(urlparse(self.path).path)
            parts = [p for p in path.split("/") if p]
            if len(parts) == 3 and parts[0] == "tasks" and parts[2] == "release":
                dashboard.release_task(parts[1])
                self._redirect(f"/tasks/{parts[1]}")
            elif len(parts) == 3 and parts[0] == "tasks" and parts[2] == "reject":
                dashboard.reject_task(parts[1])
                self._redirect(f"/tasks/{parts[1]}")
            elif len(parts) == 3 and parts[0] == "workflows" and parts[2] == "approve":
                dashboard.approve_workflow(parts[1])
                self._redirect(f"/workflows/{parts[1]}")
            elif len(parts) == 3 and parts[0] == "workflows" and parts[2] == "reject":
                dashboard.reject_workflow(parts[1])
                self._redirect(f"/workflows/{parts[1]}")
            else:
                self._send_html(404, "<h1>Not found</h1>")

    return Handler


def serve(dashboard: Dashboard, port: int = 8000, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(dashboard))
    server.daemon_threads = True
    return server


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ai-ecosystem-dashboard")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--data-dir", default=None)
    args = parser.parse_args(argv)
    dashboard = Dashboard(data_dir=args.data_dir)
    server = serve(dashboard, args.port, args.host)
    print(f"ai-ecosystem dashboard on http://{args.host}:{args.port} (data: {dashboard.data_dir})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
