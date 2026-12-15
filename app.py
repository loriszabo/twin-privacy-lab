#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run the local browser demo or reproduce the exhaustive benchmark."""

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from urllib.parse import urlsplit

from twin_privacy.benchmark import run_benchmark
from twin_privacy.model import CAP, REPORTS
from twin_privacy.session import CAPS, Session

STATIC = Path(__file__).resolve().parent / "twin_privacy" / "static"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}
SESSIONS = {}
SESSION_LOCK = Lock()


class Handler(BaseHTTPRequestHandler):
    def write_response(self, status, content_type, payload):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def json_response(self, data, status=HTTPStatus.OK):
        self.write_response(status, "application/json", json.dumps(data).encode())

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ASSETS:
            filename, content_type = ASSETS[path]
            self.write_response(HTTPStatus.OK, content_type, (STATIC / filename).read_bytes())
        elif path == "/api/benchmark":
            self.json_response(run_benchmark())
        else:
            self.json_response({"error": "Page not found."}, HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in {"/api/session", "/api/share", "/api/verify"}:
            self.json_response({"error": "Page not found."}, HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 65_536:
                raise ValueError("Request body must be valid JSON.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Request body must be a JSON object.")
            with SESSION_LOCK:
                result = self.apply(path, data)
                # Serialize while holding the lock because receipts are session-owned.
                payload = json.dumps(result).encode()
        except (ValueError, KeyError) as error:
            self.json_response({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return
        except PermissionError as error:
            self.json_response({"error": str(error)}, HTTPStatus.FORBIDDEN)
            return
        self.write_response(HTTPStatus.OK, "application/json", payload)

    @staticmethod
    def apply(path, data):
        if path == "/api/session":
            previous = data.get("session")
            if isinstance(previous, str):
                SESSIONS.pop(previous, None)
            choice = str(data.get("cap", float(CAP)))
            if choice not in CAPS:
                raise ValueError("Choose one of the supported disclosure limits.")
            session_id = token_urlsafe(24)
            session = Session(CAPS[choice])
            SESSIONS[session_id] = session
            return {"session": session_id, **session.state()}

        session_id = data.get("session")
        if not isinstance(session_id, str) or session_id not in SESSIONS:
            raise ValueError("This demo session has ended. Reset the example to continue.")
        session = SESSIONS[session_id]
        if path == "/api/verify":
            receipts = data.get("receipts")
            return {"verified": isinstance(receipts, list) and session.verify(receipts)}
        report = data.get("report")
        if not isinstance(report, str) or report not in REPORTS:
            raise ValueError("Unknown report.")
        session.share(report)
        return {"session": session_id, **session.state()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", action="store_true", help="print exact benchmark results as JSON")
    parser.add_argument("--port", type=int, default=8000, help="local browser port (default: 8000)")
    args = parser.parse_args()
    if args.benchmark:
        print(json.dumps(run_benchmark(), indent=2))
        return
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Twin Privacy Lab · http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
