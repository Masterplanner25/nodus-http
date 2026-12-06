"""Smoke-test the installed wheel. Run by CI from /tmp, so the checkout can't
shadow it.

Checks the wheel brings httpx, ships py.typed and the license, keeps the
HttpClient keywords nodus-sdk passes, and makes a real request (to a server on
127.0.0.1, no outside network) with a JSON body and trace header propagation.
"""
import importlib.metadata
import importlib.resources
import inspect
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import nodus_http
from nodus_http import HttpClient

assert "/tmp/wheel-venv/" in nodus_http.__file__, nodus_http.__file__
assert importlib.resources.files("nodus_http").joinpath("py.typed").is_file(), "py.typed missing"
assert any(f.name == "LICENSE" for f in importlib.metadata.files("nodus-http")), "LICENSE missing"
importlib.metadata.version("httpx")   # a declared dependency, so it must be installed

params = inspect.signature(HttpClient.__init__).parameters
for name in ("timeout", "base_url", "circuit_breaker", "retry"):   # what nodus-sdk passes
    assert name in params and params[name].kind is inspect.Parameter.KEYWORD_ONLY, name


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"path": self.path, "trace": self.headers.get("X-Trace-ID")}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    client = HttpClient(base_url=f"http://127.0.0.1:{server.server_port}", timeout=5,
                        get_trace_id_fn=lambda: "trace-123")
    response = client.get("/ping")
    assert response.ok and response.status_code == 200, response
    assert response.json == {"path": "/ping", "trace": "trace-123"}, response.json
finally:
    server.shutdown()

print("ok", nodus_http.__file__)
sys.exit(0)
