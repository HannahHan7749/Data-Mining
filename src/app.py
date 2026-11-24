"""Local-only viewer: python3 src/app.py [--proxy URL]."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from graph import ROOT
from search import Client, search
from render import render


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parts = urlparse(self.path)
        if parts.path == "/":
            self.send(
                200,
                render(json.loads((ROOT / "results/demo.json").read_text())).encode(),
                "text/html; charset=utf-8",
            )
        elif parts.path == "/search":
            try:
                args = parse_qs(parts.query)
                mode = args.get("mode", ["cache"])[0]
                if mode not in ("cache", "online"):
                    raise ValueError("无效模式")
                result = search(args.get("q", [""])[0], Client(mode, self.server.proxy))
                self.send(
                    200,
                    json.dumps(result, ensure_ascii=False).encode(),
                    "application/json; charset=utf-8",
                )
            except Exception as e:
                self.send(
                    400,
                    json.dumps({"error": str(e)}, ensure_ascii=False).encode(),
                    "application/json; charset=utf-8",
                )
        else:
            self.send(404, b"Not found", "text/plain")

    def send(self, status, data, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--proxy")
    a = p.parse_args()
    s = HTTPServer(("127.0.0.1", a.port), Handler)
    s.proxy = a.proxy
    print(f"Open http://127.0.0.1:{a.port}", flush=True)
    s.serve_forever()
