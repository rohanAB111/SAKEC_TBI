"""
SAKEC TBI & Entrepreneurship and Incubation Cell — AI Ideation & Pre-Incubation Hub Server
Standalone Drop-In Server + Optional 3-Line Mount Hook for existing `server.py`.

Run standalone (zero edits to existing platform):
    python3 ideation_server.py

Optional mount in existing `server.py`:
    import ideation_server
    if ideation_server.handle_ideation_request(self, "GET"): return

Developed by Dr. Rohan Appasaheb Borgalli
"""

import mimetypes
import os
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import ideation_module

PORT = int(os.environ.get("IDEATION_PORT", os.environ.get("PORT", 8090)))


def _resolve_static_file(filename: str):
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base_dir, "static", filename),
        os.path.join(os.getcwd(), "static", filename),
        os.path.join(base_dir, filename),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def _serve_static(handler, filename: str) -> bool:
    fpath = _resolve_static_file(filename)
    if not fpath:
        handler.send_response(404)
        handler.send_header("Content-Type", "text/plain; charset=utf-8")
        handler.end_headers()
        handler.wfile.write(f"Asset not found: {filename}".encode("utf-8"))
        return True
    ctype, _ = mimetypes.guess_type(fpath)
    if not ctype:
        ctype = "application/octet-stream"
    if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
        ctype += "; charset=utf-8"
    with open(fpath, "rb") as f:
        data = f.read()
    handler.send_response(200)
    handler.send_header("Content-Type", ctype)
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "no-cache")
    handler.end_headers()
    handler.wfile.write(data)
    return True


def handle_ideation_request(handler, method: str) -> bool:
    """
    Universal dispatcher usable both standalone and mounted inside existing `server.py`.
    Handles:
      - `/api/ideation/*` (all REST endpoints)
      - `/ideation`, `/ideation/` (UI entry page)
      - `/static/ideation.css`, `/static/ideation.js`, `/ideation.css`, `/ideation.js`
    Returns True if handled, False so existing `server.py` can continue untouched.
    """
    parsed = urllib.parse.urlparse(handler.path)
    path = parsed.path

    if path.startswith("/api/ideation"):
        return ideation_module.handle_ideation_api(handler, method, parsed)

    if method == "GET":
        if path in ("/ideation", "/ideation/"):
            return _serve_static(handler, "ideation.html")
        if path in ("/static/ideation.css", "/ideation.css"):
            return _serve_static(handler, "ideation.css")
        if path in ("/static/ideation.js", "/ideation.js"):
            return _serve_static(handler, "ideation.js")

    return False


class IdeationStandaloneHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[SAKEC-IDEATION] {self.address_string()} - {format % args}")

    def _dispatch(self, method: str):
        parsed = urllib.parse.urlparse(self.path)
        # In standalone mode, root `/` also opens the AI Ideation Hub UI
        if method == "GET" and parsed.path in ("/", "/index.html"):
            _serve_static(self, "ideation.html")
            return
        if handle_ideation_request(self, method):
            return
        self.send_response(404)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(b'{"error":"Route not found in SAKEC AI Ideation Hub"}')

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def do_OPTIONS(self):
        self._dispatch("OPTIONS")


def main():
    ideation_module.init_ideation_db()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), IdeationStandaloneHandler)
    print(f"SAKEC TBI AI Ideation & Pre-Incubation Hub running on http://0.0.0.0:{PORT}")
    print(f"Shared SQLite Database: {ideation_module.DB_PATH}")
    server.serve_forever()


if __name__ == "__main__":
    main()
