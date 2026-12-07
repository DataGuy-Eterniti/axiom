"""AXIOM local evidence and verification command center."""

import json
import re
import secrets
import subprocess
import sys
import threading
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "results" / "raw"
TOKEN = secrets.token_hex(32)
PORT = 8765

LOCK = threading.Lock()
STATE = {
    "status": "idle",
    "output": "",
    "process": None,
}


def load_reports():
    records = []

    for path in sorted(REPORTS.glob("EXP-*.json")):
        try:
            record = json.loads(
                path.read_text(encoding="utf-8-sig")
            )
            if isinstance(record, dict):
                record["_filename"] = path.name
                records.append(record)
        except (OSError, ValueError):
            continue

    return records


def latest(records, experiment_id):
    matches = [
        r for r in records
        if r.get("experiment_id") == experiment_id
    ]

    return matches[-1] if matches else {}


def run_verification():
    environment = os.environ.copy()

    environment.pop("AXIOM_ALLOW_LIVE_SIE", None)
    environment.pop("SIE_API_KEY", None)
    environment["PYTHONPATH"] = str(ROOT / "src")
    environment["PYTHONIOENCODING"] = "utf-8"

    process = None

    try:
        process = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(
                    ROOT / "experiments"
                    / "verify_recovered_repair.py"
                ),
            ],
            cwd=ROOT,
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=0,
        )

        with LOCK:
            STATE["process"] = process

        while True:
            character = process.stdout.read(1)

            if not character:
                break

            with LOCK:
                STATE["output"] = (
                    STATE["output"] + character
                )[-60000:]

                if (
                    STATE["status"] == "running"
                    and STATE["output"].endswith(
                        "authorize isolated verification: "
                    )
                ):
                    STATE["status"] = "awaiting_approval"

        code = process.wait()

        with LOCK:
            STATE["status"] = (
                "completed" if code == 0 else "failed"
            )

    except Exception as exc:
        with LOCK:
            STATE["status"] = "failed"
            STATE["output"] += "\n" + str(exc)

    finally:
        if process and process.poll() is None:
            process.kill()

        with LOCK:
            STATE["process"] = None


STATIC = Path(__file__).resolve().parent / "static"
FIGURES = ROOT / "results" / "figures"

# Read-only files the interface may load. Paths are fixed here and never
# built from request input.
STATIC_FILES = {
    "/static/app.css": ("app.css", "text/css"),
    "/static/app.js": ("app.js", "text/javascript"),
}

RAW_NAME = re.compile(r"^EXP-[A-Za-z0-9_.-]+\.jsonl?$")
FIGURE_NAME = re.compile(r"^FIG-[0-9]{3}_[a-z_]+\.svg$")

SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'"
)


def load_context():
    """Read-only repository context: recorded test run and figures."""

    context = {"test_execution": None, "figures": []}

    try:
        record = json.loads(
            (REPORTS / "test_execution.json").read_text(
                encoding="utf-8-sig"
            )
        )
        context["test_execution"] = {
            "timestamp_utc": record.get("timestamp_utc"),
            "return_code": record.get("return_code"),
            "total_parsed": record.get("total_parsed"),
            "passed": record.get("passed"),
        }
    except (OSError, ValueError):
        pass

    try:
        manifest = json.loads(
            (FIGURES / "manifest.json").read_text(encoding="utf-8-sig")
        )
        for entry in manifest.get("figures", []):
            name = Path(str(entry.get("file", ""))).name
            if FIGURE_NAME.match(name) and (FIGURES / name).is_file():
                context["figures"].append({
                    "name": name,
                    "caption": entry.get("caption", ""),
                    "source": entry.get("source", ""),
                    "sha256": entry.get("sha256", ""),
                })
    except (OSError, ValueError):
        pass

    return context


class Handler(BaseHTTPRequestHandler):

    def send_data(
        self, content, status=200, mime="application/json",
        download=None,
    ):
        if isinstance(content, bytes):
            payload = content
        else:
            if not isinstance(content, str):
                content = json.dumps(content)
            payload = content.encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", SECURITY_POLICY)
        self.send_header("Referrer-Policy", "no-referrer")
        if download:
            self.send_header(
                "Content-Disposition",
                f'attachment; filename="{download}"',
            )
        self.end_headers()
        self.wfile.write(payload)

    def valid_host(self):
        return self.headers.get("Host") in {
            f"127.0.0.1:{PORT}",
            f"localhost:{PORT}",
        }

    def do_GET(self):
        if not self.valid_host():
            self.send_data("Invalid host", 403, "text/plain")
            return

        path, _, query = self.path.partition("?")

        if path == "/":
            try:
                page = (STATIC / "index.html").read_text(encoding="utf-8")
            except OSError:
                self.send_data("Interface files missing", 500, "text/plain")
                return
            self.send_data(
                page.replace("__TOKEN__", TOKEN),
                mime="text/html",
            )

        elif path in STATIC_FILES:
            name, mime = STATIC_FILES[path]
            try:
                self.send_data((STATIC / name).read_bytes(), mime=mime)
            except OSError:
                self.send_data("Not found", 404, "text/plain")

        elif path == "/api/context":
            self.send_data(load_context())

        elif path == "/api/evidence/raw":
            # Original evidence bytes, unmodified, for download.
            name = ""
            for part in query.split("&"):
                key, _, value = part.partition("=")
                if key == "name":
                    name = value
            if not RAW_NAME.match(name):
                self.send_data("Invalid evidence name", 400, "text/plain")
                return
            target = REPORTS / name
            if target.parent != REPORTS or not target.is_file():
                self.send_data("Evidence not found", 404, "text/plain")
                return
            self.send_data(
                target.read_bytes(),
                mime="application/x-ndjson"
                if name.endswith(".jsonl") else "application/json",
                download=name,
            )

        elif path.startswith("/figures/"):
            name = path[len("/figures/"):]
            target = FIGURES / name
            if not FIGURE_NAME.match(name) or not target.is_file():
                self.send_data("Not found", 404, "text/plain")
                return
            self.send_data(target.read_bytes(), mime="image/svg+xml")

        elif path == "/api/evidence":
            self.send_data(load_reports())

        elif path == "/api/state":
            with LOCK:
                state = {
                    "status": STATE["status"],
                    "output": STATE["output"],
                }

            self.send_data(state)

        else:
            self.send_data("Not found", 404, "text/plain")

    def do_POST(self):
        if (
            not self.valid_host()
            or self.headers.get("X-Axiom-Token") != TOKEN
        ):
            self.send_data("Forbidden", 403, "text/plain")
            return

        with LOCK:
            if self.path == "/api/run":
                if STATE["status"] in {
                    "running", "awaiting_approval"
                }:
                    self.send_data("Already running", 409, "text/plain")
                    return

                STATE["status"] = "running"
                STATE["output"] = ""

                threading.Thread(
                    target=run_verification,
                    daemon=True,
                ).start()

            elif self.path in {"/api/approve", "/api/deny"}:
                process = STATE["process"]

                if (
                    STATE["status"] != "awaiting_approval"
                    or not process
                    or process.poll() is not None
                ):
                    self.send_data(
                        "No pending approval", 409, "text/plain"
                    )
                    return

                answer = (
                    "APPROVE\n"
                    if self.path == "/api/approve"
                    else "DENY\n"
                )

                STATE["status"] = "running"
                process.stdin.write(answer)
                process.stdin.flush()

            else:
                self.send_data("Not found", 404, "text/plain")
                return

        self.send_data({"accepted": True})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(
        ("127.0.0.1", PORT), Handler
    )

    print(f"AXIOM Command Center: http://127.0.0.1:{PORT}")
    print("Local-only interface. No live inference.")
    print("Press Ctrl+C to stop.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with LOCK:
            process = STATE["process"]

            if process and process.poll() is None:
                process.kill()

        server.server_close()
