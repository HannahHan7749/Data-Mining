"""将页面模板、样式、交互脚本和检索结果合成为独立 HTML。"""

import argparse
import html
import json
from pathlib import Path

from graph import ROOT

WEB = Path(__file__).resolve().parent / "web"


def render(data, label="交互搜索页面"):
    """嵌入所有资源，使生成的页面无需网络即可查看已保存结果。"""
    template = (WEB / "template.html").read_text(encoding="utf-8")
    css = (WEB / "style.css").read_text(encoding="utf-8")
    script = (WEB / "app.js").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    template = template.replace(
        "<main>", '<main><p class="tag">' + html.escape(label) + "</p>", 1
    )
    return (
        template.replace("__CSS__", css)
        .replace("__JS__", script)
        .replace("__DATA__", payload)
    )


def main():
    parser = argparse.ArgumentParser(description="生成复现展示，不覆盖随包提供的展示页")
    parser.add_argument(
        "--input", type=Path, default=ROOT / "results/reproduced/demo.json"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "results/reproduced/index.html"
    )
    args = parser.parse_args()
    if not args.input.exists():
        parser.error("未找到复现数据，请先运行 python3 src/search.py --demo")
    data = json.loads(args.input.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = [data]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        render(data, "复现生成的结果 · 来源：" + args.input.name), encoding="utf-8"
    )
    print("复现网页已生成：", args.output.resolve())


if __name__ == "__main__":
    main()
