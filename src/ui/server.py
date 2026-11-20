"""LIFELINE web interface (bonus, Section 11).

    python -m src.ui.server [--dataset data/master_release_v1.zip] [--port 8019] [--no-browser]

A small local web server built only on the Python standard library. It serves
one page (``src/ui/static/index.html``) and a JSON API. Long work (loading a
case, running modules, playing the campaign) runs as a background job; the
page polls the job and shows the elapsed time, so the interface never freezes.
Invalid input and infeasible situations come back as plain messages.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import threading
import time
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from src.campaign import DEFAULT_DATASET
from src.ui.engine import ROOT, Engine, UserError, load_results

STATIC = Path(__file__).resolve().parent / "static"
PLOTS = ROOT / "results" / "plots"
JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()


def _start_job(kind, action):
    job_id = uuid.uuid4().hex[:12]
    job = {"id": job_id, "kind": kind, "status": "running", "started": time.time(), "result": None, "error": None}
    with JOBS_LOCK:
        JOBS[job_id] = job
        for old in [k for k, v in JOBS.items() if v["status"] != "running" and time.time() - v["started"] > 3600]:
            JOBS.pop(old, None)

    def work():
        try:
            job["result"] = action()
            job["status"] = "done"
        except UserError as error:
            job["error"], job["status"] = str(error), "failed"
        except Exception as error:  # shown to the user, details in the console
            traceback.print_exc()
            job["error"], job["status"] = f"The engine stopped with {type(error).__name__}: {error}", "failed"
        job["seconds"] = round(time.time() - job["started"], 2)

    threading.Thread(target=work, daemon=True).start()
    return job_id


class Handler(BaseHTTPRequestHandler):
    engine: Engine = None

    def log_message(self, fmt, *args):  # quieter console
        if "/api/jobs/" not in (args[0] if args else ""):
            super().log_message(fmt, *args)

    def _send(self, status, body, content_type="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _error(self, status, message):
        self._send(status, {"error": message})

    def _file(self, path):
        if not path.is_file():
            return self._error(404, "Not found")
        self._send(200, path.read_bytes(), mimetypes.guess_type(path.name)[0] or "application/octet-stream")

    def do_GET(self):
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path in ("/", "/index.html"):
                return self._file(STATIC / "index.html")
            if url.path.startswith("/static/"):
                name = url.path[len("/static/"):]
                return self._file(STATIC / Path(name).name)
            if url.path.startswith("/plots/"):
                return self._file(PLOTS / Path(url.path[len("/plots/"):]).name)
            if url.path == "/api/info":
                return self._send(200, self.engine.info())
            if url.path == "/api/cases":
                tier = query.get("tier")
                rows = [r for r in self.engine.index() if not tier or r["tier"] == tier]
                return self._send(200, {"cases": rows})
            if url.path == "/api/results":
                return self._send(200, load_results())
            if url.path.startswith("/api/jobs/"):
                job = JOBS.get(url.path.rsplit("/", 1)[-1])
                if job is None:
                    return self._error(404, "Unknown job; it may have expired. Run it again.")
                return self._send(200, {**job, "elapsed": round(time.time() - job["started"], 1)})
            return self._error(404, "Not found")
        except UserError as error:
            return self._error(400, str(error))

    def do_POST(self):
        url = urlparse(self.path)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > 1_000_000:
                return self._error(413, "Request too large")
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._error(400, "The request was not valid JSON.")
        case_id = str(body.get("case_id", "")).strip()
        if url.path == "/api/load":
            job = _start_job("load", lambda: self.engine.overview(case_id))
        elif url.path == "/api/run":
            modules = [str(m) for m in body.get("modules", [])]
            try:
                day = int(body.get("day", 1))
            except (TypeError, ValueError):
                return self._error(400, "Day must be a number from 1 to 7.")
            job = _start_job("run", lambda: self.engine.run(case_id, modules, day))
        elif url.path == "/api/campaign":
            job = _start_job("campaign", lambda: self.engine.campaign(case_id))
        else:
            return self._error(404, "Not found")
        self._send(202, {"job": job})


def make_server(dataset=DEFAULT_DATASET, port=8019):
    Handler.engine = Engine(dataset)
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description="LIFELINE web interface")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--port", type=int, default=8019)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not args.dataset.is_file():
        raise SystemExit(f"Dataset not found: {args.dataset}. Pass --dataset path/to/master_release_v1.zip")
    server = make_server(args.dataset, args.port)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"LIFELINE interface running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")


if __name__ == "__main__":
    main()
