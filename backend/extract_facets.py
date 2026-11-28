"""Batch facet extraction. Saved output drives the UI without repeat API calls."""
import argparse
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path
from backend.domains import ROOT
from backend.repository import get_papers
from backend.domains import DOMAINS
from backend.file_lock import exclusive_lock

PATH = ROOT / "data/open_project/facets.json"
SCHEMA = {"type": "object", "properties": {
    "problem": {"type": "string"}, "method": {"type": "string"},
    "application": {"type": "string"}, "problem_evidence": {"type": "string"},
    "method_evidence": {"type": "string"}, "application_evidence": {"type": "string"}},
    "required": ["problem", "method", "application", "problem_evidence", "method_evidence", "application_evidence"]}
PROMPT = ("Read only this paper's title and abstract. Extract the research problem, "
          "specific method, and concrete application setting. Use short labels (at most 12 words); "
          "put the exact supporting text separately in the evidence fields. The application setting "
          "may be stated in the title (for example, wafer fabrication), even if the abstract does not "
          "call it an application. For each field, copy a short exact supporting substring from the "
          "input. Every specific claim in a label must be supported by that field's evidence quote; "
          "do not combine two methods into one label when one short quote supports only one of them. "
          "If unsupported, use an empty string. Return JSON only with "
          "string keys problem, method, application, problem_evidence, method_evidence, "
          "application_evidence. Example JSON: "
          '{"problem":"prediction","method":"neural network","application":"health",'
          '"problem_evidence":"prediction","method_evidence":"neural network",'
          '"application_evidence":"health"}.\n')


def sentences(text):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", text or "") if x.strip()]


def heuristic(paper):
    """Explicitly labelled low-confidence baseline; never presented as LLM output."""
    text = paper.get("abstract") or ""
    rules = {
        "problems": r"\b(problem|task|challenge|aim|goal|objective|address|study)\b",
        "methods": r"\b(propose|present|introduce|method|algorithm|approach|framework|model)\b",
        "applications": r"\b(application|applied|robot|control|game|health|traffic|navigation|energy|recommendation)\b",
    }
    result = {"status": "ready", "source": "heuristic", "paper_id": paper["paper_id"]}
    for field, pattern in rules.items():
        hit = next((s for s in sentences(text) if re.search(pattern, s, re.I)), None)
        result[field] = [{"label": hit[:160], "evidence": hit}] if hit else []
    return result


def model_extract(paper, provider, model):
    input_text = f"TITLE: {paper['title']}\nABSTRACT: {paper['abstract']}"
    payload = {"model": model, "messages": [{"role": "user", "content": PROMPT + input_text}],
               "stream": False, "format": SCHEMA, "options": {"temperature": 0}}
    if provider == "ollama":
        url, headers = "http://127.0.0.1:11434/api/chat", {"Content-Type": "application/json"}
    else:
        key = os.getenv("MODEL_API_KEY")
        if not key:
            raise ValueError("需要在环境变量 MODEL_API_KEY 中设置密钥")
        url = os.getenv("MODEL_API_URL", "https://api.deepseek.com/chat/completions")
        payload = {"model": model, "messages": payload["messages"],
                   "response_format": {"type": "json_object"},
                   "thinking": {"type": "disabled"}, "temperature": 0,
                   "max_tokens": 1024}
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + key}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=120) as response:
        raw = json.load(response)
    choice = raw["choices"][0] if provider == "api" else None
    content = raw["message"]["content"] if provider == "ollama" else choice["message"]["content"]
    if not content or not content.strip():
        reason = choice.get("finish_reason", "unknown") if choice else "unknown"
        raise ValueError(f"模型返回空内容（finish_reason={reason}）；请检查 JSON 输出和模型状态")
    data = json.loads(content)
    original = paper["title"] + " " + paper["abstract"]
    result = {"status": "ready", "source": provider + ":" + model, "paper_id": paper["paper_id"]}
    for field, singular in [("problems", "problem"), ("methods", "method"), ("applications", "application")]:
        evidence = str(data.get(singular + "_evidence") or "").strip()
        label = str(data.get(singular) or "").strip()
        result[field] = [{"label": label, "evidence": evidence}] if label and evidence and evidence in original else []
    return result


def extract_saved_paper(domain_id, paper_id, *, provider="api", model="deepseek-flash", force=False):
    """Extract one saved paper and reuse an existing result from the same model."""
    if domain_id not in DOMAINS:
        raise ValueError("未知研究领域")
    paper = next((item for item in get_papers(domain_id) if item["paper_id"] == paper_id), None)
    if paper is None:
        raise ValueError("论文不在当前领域的已保存数据中")
    if not paper.get("has_abstract"):
        raise ValueError("这篇论文没有摘要，暂时无法抽取问题、方法和应用场景")
    if provider not in {"api", "ollama", "heuristic"}:
        raise ValueError("无效的分面抽取方式")
    source = "heuristic" if provider == "heuristic" else f"{provider}:{model}"
    PATH.parent.mkdir(parents=True, exist_ok=True)
    paper_lock = PATH.parent / ("facet-" + hashlib.sha256(paper_id.encode()).hexdigest() + ".lock")
    # Guard duplicate requests for this paper across threads and CLI processes.
    # Network work must not hold the shared facets-file write lock.
    with exclusive_lock(paper_lock):
        records = json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {}
        if not force and records.get(paper_id, {}).get("status") == "ready" \
                and records[paper_id].get("source") == source:
            return records[paper_id], True
        record = heuristic(paper) if provider == "heuristic" else model_extract(paper, provider, model)
        with exclusive_lock(PATH.with_suffix(".lock")):
            records = json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {}
            records[paper_id] = record
            temporary = PATH.with_suffix(".tmp")
            temporary.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(PATH)
        return record, False


def main():
    parser = argparse.ArgumentParser(description="Extract and save paper facets")
    parser.add_argument("--domain", choices=DOMAINS, default="reinforcement_learning")
    parser.add_argument("--provider", choices=["heuristic", "ollama", "api"], default="heuristic")
    parser.add_argument("--model", help="API 默认 deepseek-flash；Ollama 须指定已安装的模型")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--paper-id", help="Only process this saved paper ID, for example doi:10.1109/...")
    parser.add_argument("--force", action="store_true", help="Re-extract already processed papers in the selected set")
    args = parser.parse_args()
    if args.provider == "api":
        args.model = args.model or "deepseek-flash"
        if not os.getenv("MODEL_API_KEY"):
            parser.error("API 模式需要 MODEL_API_KEY 环境变量")
    elif args.provider == "ollama" and not args.model:
        parser.error("Ollama 模式需要 --model 指定本机已有模型")
    papers = [p for p in get_papers(args.domain) if p["has_abstract"]]
    if args.paper_id:
        papers = [p for p in papers if p["paper_id"] == args.paper_id]
        if not papers:
            parser.error("指定的论文 ID 不在当前领域有摘要的论文中")
    if args.limit: papers = papers[:args.limit]
    succeeded = skipped = failed = 0
    for index, p in enumerate(papers, 1):
        try:
            print(f"正在抽取 [{index}/{len(papers)}] {p['title']}", flush=True)
            _, cached = extract_saved_paper(args.domain, p["paper_id"], provider=args.provider,
                                            model=args.model, force=args.force)
        except Exception as exc:
            failed += 1
            print("failed", p["paper_id"], str(exc), flush=True)
            continue
        if cached:
            skipped += 1
        else:
            succeeded += 1
    records = json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {}
    print(f"本次成功 {succeeded}，已处理跳过 {skipped}，失败 {failed}；"
          f"文件现有 {len(records)} 条记录：{PATH}")


if __name__ == "__main__":
    main()
