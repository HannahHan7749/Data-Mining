"""Fill missing abstracts from public metadata and paper landing pages; no LLM calls."""
import argparse
import hashlib
import json
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from difflib import SequenceMatcher
from html import unescape
from html.parser import HTMLParser

from backend.domains import ROOT, DOMAINS
from backend.repository import domain_path, save_papers

CACHE = ROOT / "outputs/abstract_enrichment"
REPORT = ROOT / "data/open_project/abstract_enrichment_report.json"
HEADERS = {"User-Agent": "AI3602-ResearchMap/1.0 (public scholarly metadata)",
           "Accept": "application/json,text/html;q=0.9,*/*;q=0.5"}


def normalized_doi(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", "", (value or "").strip(), flags=re.I).lower()


def landing_url(paper):
    doi = normalized_doi(paper.get("doi"))
    if doi:
        return "https://doi.org/" + doi
    url = paper.get("url") or ""
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host in {"arxiv.org", "export.arxiv.org"}:
        return "https://arxiv.org/abs/" + re.sub(r"\.pdf$", "", parsed.path.split("/", 2)[-1])
    if host == "proceedings.mlr.press" and parsed.path.endswith(".pdf"):
        parts = parsed.path.strip("/").split("/")
        return "https://proceedings.mlr.press/" + "/".join(parts[:2]).removesuffix(".pdf") + ".html"
    if host == "jmlr.org" and parsed.path.endswith(".pdf"):
        match = re.search(r"/papers/volume(\d+)/([^/]+)/", parsed.path)
        if match:
            return f"https://jmlr.org/papers/v{match[1]}/{match[2]}.html"
    if host in {"papers.nips.cc", "papers.neurips.cc", "proceedings.neurips.cc"}:
        match = re.search(r"/paper(?:_files/paper)?/(\d+)/file/([a-f0-9]+)-Paper\.pdf", parsed.path)
        if match:
            return f"https://proceedings.neurips.cc/paper/{match[1]}/hash/{match[2]}-Abstract.html"
    return url


def fetch(url, payload=None, *, refresh=False):
    key = hashlib.sha256((url + json.dumps(payload, sort_keys=True)).encode()).hexdigest()
    path = CACHE / (key + ".json")
    if path.exists() and not refresh:
        return json.loads(path.read_text(encoding="utf-8"))
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload else None,
                                 headers=HEADERS | ({"Content-Type": "application/json"} if payload else {}))
    with urllib.request.urlopen(req, timeout=12) as response:
        body = response.read(6_000_000)
        result = {"url": response.url, "content_type": response.headers.get("Content-Type", ""),
                  "body": body.decode(response.headers.get_content_charset() or "utf-8", errors="replace")}
    path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []

    def handle_data(self, text):
        self.parts.append(text)


def plain(value):
    parser = TextParser(); parser.feed(value or "")
    return re.sub(r"\s+", " ", unescape(" ".join(parser.parts))).strip()


def reconstruct(index):
    positions = {position: word for word, offsets in (index or {}).items() for position in offsets}
    return " ".join(positions[position] for position in sorted(positions))


class AbstractParser(HTMLParser):
    """Read explicit abstract sections/metadata rather than arbitrary page summaries."""
    def __init__(self):
        super().__init__(); self.meta = {}; self.depth = 0; self.captures = []; self.blocks = []; self.titles = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = (attrs.get("name") or attrs.get("property") or "").lower()
            self.meta.setdefault(key, []).append(attrs.get("content", "")); return
        if tag in {"br", "hr", "img", "input", "link", "source", "wbr", "area", "base", "embed", "param"}:
            return
        self.depth += 1
        marker = (attrs.get("id", "") + " " + attrs.get("class", "")).lower()
        if tag in {"section", "div", "blockquote"} and re.search(r"(?:^|[\s_-])(?:abstract|abs1)(?:$|[\s_-])", marker):
            self.captures.append([self.depth, []])
        if tag == "title": self.captures.append([self.depth, [], "title"])

    def handle_startendtag(self, tag, attrs):
        if tag == "meta": self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in {"meta", "br", "hr", "img", "input", "link", "source", "wbr", "area", "base", "embed", "param"}: return
        for capture in self.captures[:]:
            if capture[0] == self.depth:
                (self.titles if len(capture) == 3 else self.blocks).append(" ".join(capture[1]))
                self.captures.remove(capture)
        self.depth = max(0, self.depth - 1)

    def handle_data(self, text):
        for capture in self.captures: capture[1].append(text)


def title_matches(expected, actual):
    norm = lambda text: re.sub(r"[^\w]", "", unescape(text).lower())
    a, b = norm(expected), norm(actual)
    return bool(a and b) and (a in b or SequenceMatcher(None, a, b).ratio() >= .9)


def page_abstract(html, paper):
    parser = AbstractParser(); parser.feed(html)
    titles = parser.meta.get("citation_title", []) + parser.meta.get("dc.title", []) + parser.meta.get("og:title", []) + parser.titles
    if not any(title_matches(paper["title"], title) for title in titles): return ""
    dois = parser.meta.get("citation_doi", []) + parser.meta.get("dc.identifier", [])
    doi = normalized_doi(paper.get("doi"))
    actual = [normalized_doi(value) for value in dois if "10." in value]
    if doi and actual and doi not in actual: return ""
    options = parser.blocks + parser.meta.get("citation_abstract", []) + parser.meta.get("dc.description", []) + parser.meta.get("dcterms.abstract", [])
    options = [re.sub(r"^(?:Abstract|Summary)\s*[:.]?\s*", "", plain(text), flags=re.I) for text in options]
    return max((text for text in options if 150 <= len(text) <= 15000), key=len, default="")


def source_record(text, provider, url):
    return {"abstract": text, "source": provider, "url": url,
            "retrieved_at": datetime.now(timezone.utc).isoformat()}


def crossref(paper, *, refresh=False):
    doi = normalized_doi(paper.get("doi"))
    if not doi: return None, None
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    response = json.loads(fetch(url, refresh=refresh)["body"])["message"]
    if normalized_doi(response.get("DOI")) != doi or not any(title_matches(paper["title"], title) for title in response.get("title", [])):
        return None, None
    text = plain(response.get("abstract"))
    landing = response.get("resource", {}).get("primary", {}).get("URL")
    return (source_record(text, "Crossref", url) if len(text) >= 150 else None), landing


def run(apply=False, *, refresh=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    domains = {domain: json.loads(domain_path(domain).read_text(encoding="utf-8"))
               for domain in DOMAINS if domain_path(domain).exists()}
    missing = {p["paper_id"]: p for papers in domains.values() for p in papers if not (p.get("abstract") or "").strip()}
    found, errors, landings = {}, {}, {}
    def check(paper):
        try: return paper["paper_id"], *crossref(paper, refresh=refresh), None
        except Exception as exc: return paper["paper_id"], None, None, str(exc)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for index, job in enumerate(as_completed([pool.submit(check, p) for p in missing.values()]), 1):
            key, record, landing, error = job.result()
            if record: found[key] = record
            if landing: landings[key] = landing
            if error: errors.setdefault(key, []).append("Crossref: " + error)
            if index % 15 == 0: print(f"Crossref {index}/{len(missing)}, found {len(found)}", flush=True)
    unresolved = [p for key, p in missing.items() if key not in found and p.get("doi")]
    for start in range(0, len(unresolved), 25):
        batch = unresolved[start:start+25]
        try:
            query = urllib.parse.urlencode({"filter": "doi:" + "|".join(normalized_doi(p["doi"]) for p in batch),
                                            "per-page": 50, "select": "id,doi,title,abstract_inverted_index"})
            response = json.loads(fetch("https://api.openalex.org/works?" + query, refresh=refresh)["body"])
            by_doi = {normalized_doi(p["doi"]): p for p in batch}
            for item in response["results"]:
                paper = by_doi.get(normalized_doi(item.get("doi")))
                text = reconstruct(item.get("abstract_inverted_index"))
                if paper and title_matches(paper["title"], item.get("title", "")) and len(text) >= 150:
                    found[paper["paper_id"]] = source_record(text, "OpenAlex", item["id"])
        except Exception as exc: print("OpenAlex:", str(exc), flush=True)
        print(f"Metadata found {len(found)}", flush=True)
    unresolved = [p for key, p in missing.items() if key not in found and p.get("doi")]
    if unresolved:
        try:
            url = "https://api.semanticscholar.org/graph/v1/paper/batch?fields=title,abstract,externalIds,url"
            items = json.loads(fetch(url, {"ids": ["DOI:" + normalized_doi(p["doi"]) for p in unresolved]}, refresh=refresh)["body"])
            for paper, item in zip(unresolved, items):
                if not item: continue
                text = item.get("abstract") or ""
                if normalized_doi(item.get("externalIds", {}).get("DOI")) == normalized_doi(paper["doi"]) and title_matches(paper["title"], item.get("title", "")) and len(text) >= 150:
                    found[paper["paper_id"]] = source_record(text, "Semantic Scholar", item["url"])
        except Exception as exc: print("Semantic Scholar:", str(exc), flush=True)
    print(f"Metadata total: {len(found)}; checking public landing pages", flush=True)
    def page(paper):
        url = landings.get(paper["paper_id"]) or landing_url(paper)
        if not url: return paper["paper_id"], None, "No source URL"
        try:
            response = fetch(url, refresh=refresh)
            if "pdf" in response["content_type"]: return paper["paper_id"], None, "Source is PDF"
            text = page_abstract(response["body"], paper)
            return paper["paper_id"], source_record(text, "Paper landing page", response["url"]) if text else None, "No matched abstract section" if not text else None
        except Exception as exc: return paper["paper_id"], None, str(exc)
    unresolved = [p for key, p in missing.items() if key not in found]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for index, job in enumerate(as_completed([pool.submit(page, p) for p in unresolved]), 1):
            key, record, error = job.result()
            if record: found[key] = record
            if error: errors.setdefault(key, []).append("Landing page: " + error)
            if index % 10 == 0: print(f"Pages {index}/{len(unresolved)}, total found {len(found)}", flush=True)
    (CACHE / "candidates.json").write_text(json.dumps(found, ensure_ascii=False, indent=2), encoding="utf-8")
    report = {"updated_at": datetime.now(timezone.utc).isoformat(), "applied": apply, "domains": {}}
    for domain, papers in domains.items():
        enriched = []
        for paper in papers:
            record = found.get(paper["paper_id"])
            if record and not (paper.get("abstract") or "").strip():
                paper["abstract"] = record["abstract"]
                paper["has_abstract"] = True
                paper["abstract_source"] = {k: v for k, v in record.items() if k != "abstract"}
                enriched.append(paper)
        if apply and enriched: save_papers(domain, enriched)
        remaining = [{"paper_id": p["paper_id"], "title": p["title"], "url": landing_url(p), "reasons": errors.get(p["paper_id"], [])}
                     for p in papers if not (p.get("abstract") or "").strip()]
        report["domains"][domain] = {"total": len(papers), "added": len(enriched),
            "with_abstract": len(papers)-len(remaining), "remaining": remaining,
            "added_papers": [{"paper_id": p["paper_id"], "title": p["title"], "source": p["abstract_source"]} for p in enriched]}
        print(domain, "added", len(enriched), "remaining", len(remaining), flush=True)
    destination = REPORT if apply else CACHE / "report.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def apply_cached():
    """Apply the last staged batch without making any network requests."""
    candidates = json.loads((CACHE / "candidates.json").read_text(encoding="utf-8"))
    report = json.loads((CACHE / "report.json").read_text(encoding="utf-8"))
    facets_path = ROOT / "data/open_project/facets.json"
    facets_before = facets_path.read_bytes()
    backup = CACHE / ("backup-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f"))
    backup.mkdir(parents=True)
    shutil.copy2(facets_path, backup / facets_path.name)
    for domain, info in report["domains"].items():
        path = domain_path(domain)
        shutil.copy2(path, backup / path.name)
        papers = json.loads(path.read_text(encoding="utf-8"))
        expected = {p["paper_id"]: p for p in info["added_papers"]}
        enriched = []
        for paper in papers:
            record = candidates.get(paper["paper_id"])
            staged = expected.get(paper["paper_id"])
            if not record or not staged or (paper.get("abstract") or "").strip(): continue
            if not title_matches(paper["title"], staged["title"]):
                raise ValueError("Staged paper title changed: " + paper["paper_id"])
            paper["abstract"] = record["abstract"]
            paper["has_abstract"] = True
            paper["abstract_source"] = {k: v for k, v in record.items() if k != "abstract"}
            enriched.append(paper)
        if enriched: save_papers(domain, enriched)
        remaining = {p["paper_id"] for p in papers if not (p.get("abstract") or "").strip()}
        info["added"] = len(enriched)
        info["with_abstract"] = len(papers) - len(remaining)
        info["remaining"] = [p for p in info["remaining"] if p["paper_id"] in remaining]
        print(domain, "added", len(enriched), "with_abstract", info["with_abstract"], "remaining", len(remaining), flush=True)
    assert facets_before == facets_path.read_bytes(), "Existing facet records changed unexpectedly"
    report["applied"] = True
    report["updated_at"] = datetime.now(timezone.utc).isoformat()
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Existing facet results preserved; backup:", backup, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Save verified candidates into domain snapshots")
    parser.add_argument("--apply-cached", action="store_true", help="Apply staged candidates without network requests")
    parser.add_argument("--refresh", action="store_true", help="Fetch fresh responses instead of reusing HTTP cache")
    args = parser.parse_args()
    if args.apply_cached: apply_cached()
    else: run(args.apply, refresh=args.refresh)
