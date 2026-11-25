"""A: local HTTP bridge. C owns files served from frontend/."""

import argparse
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from algorithms.map_layout import build_map
from algorithms.ranking import recommend_coverage
from backend.facet_search import recommend_facets
from backend.repository import get_concepts, get_facets, get_papers

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
MODES = {"overall", "other_methods", "other_applications", "coverage"}


class Handler(BaseHTTPRequestHandler):
    def send_json(self, payload, status=200):
        self.send_bytes(json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status)

    def send_bytes(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        request = urlsplit(self.path)
        args = parse_qs(request.query)
        value = lambda name, default="": args.get(name, [default])[0]
        try:
            if request.path == "/api/health":
                self.send_json({"status": "ok", "stage": "framework"})
            elif request.path == "/api/papers":
                papers = get_papers()
                self.send_json({"papers": papers, "total": len(papers), "with_abstract": sum(p["has_abstract"] for p in papers)})
            elif request.path == "/api/concepts":
                self.send_json({"concepts": get_concepts()})
            elif request.path == "/api/facets":
                paper_id = value("paper_id")
                if not any(p["paper_id"] == paper_id for p in get_papers()):
                    self.send_json({"error": "论文不存在"}, 404)
                else:
                    self.send_json(get_facets(paper_id))
            elif request.path == "/api/map":
                self.send_json(build_map(get_papers()))
            elif request.path == "/api/recommendations":
                mode = value("mode", "overall")
                if mode not in MODES:
                    raise ValueError("无效 mode")
                seed_id = value("seed_id")
                papers = get_papers()
                if mode != "coverage" and not any(p["paper_id"] == seed_id for p in papers):
                    raise ValueError("请选择有效种子论文")
                limit = int(value("limit", "10" if mode == "coverage" else "5"))
                if not 1 <= limit <= 50:
                    raise ValueError("limit 应在 1 到 50 之间")
                if mode == "coverage":
                    self.send_json(recommend_coverage(papers, query=value("query"), limit=limit))
                else:
                    facets = {p["paper_id"]: get_facets(p["paper_id"]) for p in papers}
                    self.send_json(recommend_facets(papers, facets, mode=mode, seed_id=seed_id, limit=limit))
            elif request.path.startswith("/api/"):
                self.send_json({"error": "接口不存在"}, 404)
            else:
                self.serve_frontend(request.path)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, 400)
        except Exception as exc:
            self.send_json({"error": str(exc)}, 500)

    def serve_frontend(self, path):
        relative = "index.html" if path == "/" else unquote(path).lstrip("/")
        target = (FRONTEND / relative).resolve()
        if not target.is_relative_to(FRONTEND.resolve()) or not target.is_file():
            self.send_bytes(b"Not found", "text/plain", 404)
            return
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {"application/javascript", "application/json"}:
            content_type += "; charset=utf-8"
        self.send_bytes(target.read_bytes(), content_type)


def main():
    parser = argparse.ArgumentParser(description="Open project local framework")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Open http://127.0.0.1:{server.server_port} (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
