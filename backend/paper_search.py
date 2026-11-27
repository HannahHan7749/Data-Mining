"""Find saved papers by title, DOI, or author without network calls."""
import re
from urllib.parse import unquote


def normalize(value):
    return " ".join(re.findall(r"\w+", (value or "").casefold()))


def search_papers(papers, query, limit=50):
    query = unquote(query.strip())
    if not query: return {"items": [], "total": 0}
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", "", query, flags=re.I).casefold()
    is_doi = bool(re.match(r"^10\.\d{4,9}/", doi))
    words = normalize(query).split()
    hits = []
    for paper in papers:
        paper_doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", paper.get("doi", ""), flags=re.I).casefold()
        title, authors = normalize(paper.get("title")), normalize(" ".join(paper.get("authors") or []))
        if is_doi:
            score, reason = (100, "DOI 精确匹配 / Exact DOI") if doi == paper_doi else (0, "")
        elif normalize(query) == title:
            score, reason = 90, "标题精确匹配 / Exact title"
        elif words and all(word in title.split() for word in words):
            score, reason = 60 + len(words) / max(1, len(title.split())), "标题关键词匹配 / Title match"
        elif words and all(word in authors.split() for word in words):
            score, reason = 40, "作者匹配 / Author match"
        else: score, reason = 0, ""
        if score: hits.append({"paper_id": paper["paper_id"], "score": score, "reason": reason})
    hits.sort(key=lambda x: (-x["score"], x["paper_id"]))
    return {"items": hits[:limit], "total": len(hits)}
