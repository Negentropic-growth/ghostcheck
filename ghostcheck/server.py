"""Serve the GhostCheck dashboard and its single-page audit endpoints."""

import http.client
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .audit import audit_page
from .example import example_report
from .network import fetch_page, probe_resource


PUBLIC = Path(__file__).resolve().parents[1] / "public"
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
AUDIT_SLOTS = threading.BoundedSemaphore(3)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        super().setup()

    def reply(self, status, body, media_type):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, data):
        self.reply(status, json.dumps(data, ensure_ascii=True).encode(), "application/json")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/example":
            self.send_json(200, example_report())
        elif path == "/health":
            self.send_json(200, {"status": "ok"})
        elif path in FILES:
            name, media_type = FILES[path]
            self.reply(200, (PUBLIC / name).read_bytes(), media_type)
        else:
            self.send_json(404, {"error": "Page not found."})

    def do_POST(self):
        if self.path != "/api/audit":
            self.send_json(404, {"error": "Page not found."})
            return
        if self.headers.get("Sec-Fetch-Site") == "cross-site" or self.headers.get_content_type() != "application/json":
            self.send_json(400, {"error": "Send an audit request from the GhostCheck page."})
            return
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            if not 0 < content_length <= 4096:
                raise ValueError()
            data = json.loads(self.rfile.read(content_length))
            url = data.get("url") if isinstance(data, dict) else None
            if not isinstance(url, str):
                raise ValueError()
        except (ValueError, OSError):
            self.send_json(400, {"error": "Enter a webpage URL."})
            return
        if not AUDIT_SLOTS.acquire(blocking=False):
            self.send_json(503, {"error": "All audit slots are busy. Try again in a moment."})
            return
        try:
            result = audit_page(url, fetch_page, probe_resource)
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
        except (OSError, http.client.HTTPException):
            self.send_json(502, {"error": "GhostCheck could not read this website. Check the URL or try again."})
        else:
            self.send_json(200, result)
        finally:
            AUDIT_SLOTS.release()


def make_server(host, port):
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8410"))
    with make_server(host, port) as server:
        print(f"GhostCheck is listening at http://{host}:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
