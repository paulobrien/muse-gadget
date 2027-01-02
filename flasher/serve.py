"""Loopback-only static server for the generated installer."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import sys

SETTINGS = "--settings" in sys.argv
PORT = 8766 if SETTINGS else 8765
ROOT = Path(__file__).resolve().parent / (".stage/settings" if SETTINGS else "dist")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_head(self):
        if self.path in ("/?board=s3-18", "/?board=s3-175c"):
            self.path = "/"
        if SETTINGS and self.path.endswith(".bin"):
            self.send_error(404)
            return None
        if (self.headers.get("Host") != f"127.0.0.1:{PORT}" or
                not re.fullmatch(r"/(?:index\.html|installer\.js|redeem\.js|theme\.js|pds\.css|screen-home\.png|style\.css|device\.svg|notices\.txt|[0-9a-f]{64}\.bin)?", self.path)):
            self.send_error(404)
            return None
        if self.path == "/":
            self.path = "/index.html"
        if (ROOT / self.path[1:]).resolve().parent != ROOT:
            self.send_error(404)
            return None
        return super().send_head()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        policy = ("default-src 'none'; connect-src https://*.workers.dev/v1/invites/redeem"
                  if self.path == '/redeem.js' else
                  "default-src 'none'; script-src 'self'; worker-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.send_header("Content-Security-Policy", policy)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "serial=(self)")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    if not (ROOT / "index.html").is_file():
        raise SystemExit("Run npm run build:settings first." if SETTINGS else "Run prepare.py first.")
    print(f"Open http://127.0.0.1:{PORT}/", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
