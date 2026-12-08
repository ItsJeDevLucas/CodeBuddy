"""Tiny localhost server that receives code from the VS Code extension."""
import hmac
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 1_000_000


def start(port, token, on_data):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            # Web pages send an Origin header; always reject those.
            given = self.headers.get("X-Buddy-Token", "")
            if self.headers.get("Origin") or not hmac.compare_digest(given.encode(), token.encode()):
                return self._reply(403)
            if self.path != "/code":
                return self._reply(404)
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= MAX_BODY:
                    return self._reply(413)
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError
            except ValueError:
                return self._reply(400)
            on_data(data)
            self._reply(204)

        def _reply(self, code):
            self.send_response(code)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
