"""Local HTTP server for the research map."""
import argparse
import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from algorithms.map_layout import build_map
from algorithms.ranking import recommend_coverage
from backend.domains import DOMAINS, domain_candidates, register_domain, expansion, topic_tree
from backend.facet_search import recommend_facets
from backend.repository import domain_path, get_concepts, get_facets, get_papers
from backend.author_hops import recommend_author_hops
from backend.search_enhancements import compare_pilot
from backend.paper_search import search_papers
from backend.topic_scope import child_groups, scoped_papers
from backend.library_ranking import rank_library
from backend.query_intent import detect_intent
from backend.research_assistant import answer_question
from backend.deep_research import run_deep_research

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
MODES = {"overall", "other_methods", "other_applications", "author_hops", "coverage"}


class Handler(BaseHTTPRequestHandler):
    def send_json(self, payload, status=200):
        self.send_bytes(json.dumps(payload, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def send_bytes(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        request = urlsplit(self.path)
        args = parse_qs(request.query)
        value = lambda key, default="": args.get(key, [default])[0]
        try:
            domain_id = value("domain", "reinforcement_learning")
            if domain_id not in DOMAINS:
                raise ValueError("未知研究领域")
            if request.path == "/api/health":
                self.send_json({"status": "ok", "stage": "working", "api_version": "deep-research-v1",
                                "facet_extraction_available": bool(os.getenv("MODEL_API_KEY"))})
            elif request.path == "/api/domains":
                domains = []
                for key, data in DOMAINS.items():
                    path = domain_path(key)
                    total = len(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else 0
                    domains.append({"id": key, **data, "papers": total})
                self.send_json({"domains": domains})
            elif request.path == "/api/domain_candidates":
                self.send_json({"candidates": domain_candidates(value("query"))})
            elif request.path == "/api/papers":
                papers = get_papers(domain_id)
                self.send_json({"papers": papers, "total": len(papers),
                                "with_abstract": sum(p["has_abstract"] for p in papers)})
            elif request.path == "/api/search":
                limit = int(value("limit", "50"))
                if not 1 <= limit <= 100: raise ValueError("limit 应在 1 到 100 之间")
                self.send_json(search_papers(get_papers(domain_id), value("query"), limit))
            elif request.path == "/api/intent":
                self.send_json(detect_intent(value("query")))
            elif request.path == "/api/library_ranking":
                topic_id = value("topic_id") or topic_tree(domain_id)["root"]
                papers, topic, scope = scoped_papers(get_papers(domain_id), domain_id, topic_id)
                aliases = DOMAINS[domain_id].get("aliases", [])
                full_names = [name for name in aliases if " " in name]
                default_query = (min(full_names, key=len) if full_names else DOMAINS[domain_id]["root"])
                query = value("query").strip() or (default_query if scope == "domain" else topic["label"])
                self.send_json(rank_library(papers, domain_id, topic_id, query))
            elif request.path == "/api/concepts":
                self.send_json({"concepts": get_concepts(domain_id)})
            elif request.path == "/api/topics":
                self.send_json(topic_tree(domain_id))
            elif request.path == "/api/expansion":
                self.send_json(expansion(domain_id, value("query")))
            elif request.path == "/api/pilot_compare":
                if domain_id != "reinforcement_learning":
                    raise ValueError("Pilot 对照目前只适用于强化学习领域")
                self.send_json(compare_pilot(value("query", "reinforcement learning")))
            elif request.path == "/api/facets":
                paper_id = value("paper_id")
                self.send_json(get_facets(paper_id) if any(p["paper_id"] == paper_id for p in get_papers(domain_id))
                               else {"error": "论文不存在"}, 200 if any(p["paper_id"] == paper_id for p in get_papers(domain_id)) else 404)
            elif request.path == "/api/map":
                self.send_json(build_map(get_papers(domain_id)))
            elif request.path == "/api/recommendations":
                mode = value("mode", "overall")
                if mode not in MODES:
                    raise ValueError("无效推荐模式")
                papers = get_papers(domain_id)
                limit = int(value("limit", "10" if mode == "coverage" else "5"))
                if not 1 <= limit <= 50:
                    raise ValueError("limit 应在 1 到 50 之间")
                if mode == "coverage":
                    requested_query = value("query").strip()
                    topic_id = value("topic_id") or topic_tree(domain_id)["root"]
                    papers, topic, scope = scoped_papers(papers, domain_id, topic_id)
                    aliases = DOMAINS[domain_id].get("aliases", [])
                    full_names = [name for name in aliases if " " in name]
                    domain_query = min(full_names, key=len) if full_names else DOMAINS[domain_id]["root"]
                    effective_query = requested_query or (domain_query if scope == "domain" else topic["label"])
                    strategy = "diverse" if topic["children"] else "relevance"
                    groups = child_groups(papers, domain_id, topic_id) if strategy == "diverse" else {}
                    result = recommend_coverage(papers, query=effective_query, limit=limit,
                                                strategy=strategy, groups_by_paper=groups,
                                                include_zero_relevance=not requested_query)
                    result["effective_query"] = effective_query
                    result["query_source"] = "user" if requested_query else scope
                    result["topic_id"] = topic_id
                    result["topic_label"] = topic["label"]
                    result["scope_total"] = len(papers)
                elif mode == "author_hops":
                    result = recommend_author_hops(papers, value("seed_id"), limit=limit)
                else:
                    seed_id = value("seed_id")
                    if not any(p["paper_id"] == seed_id for p in papers):
                        raise ValueError("请选择当前领域的有效种子论文")
                    facets = {p["paper_id"]: get_facets(p["paper_id"]) for p in papers}
                    result = recommend_facets(papers, facets, mode=mode, seed_id=seed_id, limit=limit)
                self.send_json(result)
            elif request.path.startswith("/api/"):
                self.send_json({"error": "接口不存在"}, 404)
            else:
                self.serve_frontend(request.path)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, 400)
        except Exception as exc:
            self.send_json({"error": str(exc)}, 500)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in {"/api/collect", "/api/domains", "/api/extract_facet", "/api/research_answer", "/api/deep_research"}:
            self.send_json({"error": "接口不存在"}, 404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("请求体过大或为空")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("请求体必须是 JSON 对象")
            if path == "/api/domains":
                self.send_json(register_domain(str(body.get("concept_id", ""))), 201)
                return
            domain_id = body.get("domain", "")
            if domain_id not in DOMAINS:
                raise ValueError("未知研究领域")
            if path == "/api/extract_facet":
                from backend.extract_facets import extract_saved_paper
                record, cached = extract_saved_paper(domain_id, str(body.get("paper_id", "")))
                self.send_json({"facet": record, "cached": cached})
                return
            if path == "/api/research_answer":
                self.send_json(answer_question(domain_id, str(body.get("question", "")),
                                               str(body.get("topic_id", "")),
                                               str(body.get("seed_id", ""))))
                return
            if path == "/api/deep_research":
                self.send_json(run_deep_research(domain_id, str(body.get("question", "")),
                                                 str(body.get("topic_id", ""))))
                return
            from backend.prepare_domain import fetch_domain_initial, fetch_query
            if body.get("scope") == "domain":
                result = fetch_domain_initial(domain_id, online=True, proxy=self.server.proxy)
            else:
                query = str(body.get("query", "")).strip()
                result = fetch_query(domain_id, query, pages=2, online=True, proxy=self.server.proxy)
            self.send_json(result)
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json({"error": str(exc)}, 400)
        except Exception as exc:
            self.send_json({"error": str(exc)}, 502)

    def serve_frontend(self, path):
        relative = "index.html" if path == "/" else unquote(path).lstrip("/")
        target = (FRONTEND / relative).resolve()
        if not target.is_relative_to(FRONTEND.resolve()) or not target.is_file():
            self.send_bytes(b"Not found", "text/plain; charset=utf-8", 404)
            return
        # Windows registry associations can report .js as text/plain, which
        # browsers reject for ES modules. Fix our web assets' types explicitly.
        content_type = {".js": "application/javascript", ".css": "text/css",
                        ".html": "text/html", ".json": "application/json"}.get(target.suffix.lower())
        content_type = content_type or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {"application/javascript", "application/json"}:
            content_type += "; charset=utf-8"
        self.send_bytes(target.read_bytes(), content_type)


def main():
    parser = argparse.ArgumentParser(description="Research map local server")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--proxy", help="Optional HTTP proxy, e.g. http://127.0.0.1:7897")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.proxy = args.proxy
        print(f"Open http://127.0.0.1:{server.server_port} (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
