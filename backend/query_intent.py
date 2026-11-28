"""Small, inspectable intent router for the research UI."""
import re

INTENTS = {
    "topic": "探索研究主题",
    "paper": "查找指定论文",
    "coverage": "跨方向导览选读",
    "other_methods": "寻找相近问题的不同方法",
    "other_applications": "寻找相近方法的其他应用",
    "qa": "基于论文证据提问",
    "recent": "查看近五年论文",
    "deep_research": "生成分步骤研究概览",
}


def detect_intent(query):
    text = " ".join((query or "").strip().split())
    if not text:
        raise ValueError("请输入要搜索或提问的内容")
    if len(text) > 500:
        raise ValueError("输入请控制在 500 字以内")
    lower = text.casefold()
    target = text
    reason = "未命中明确的操作词，按主题探索；可在执行前更改。"
    intent = "topic"
    confidence = "low"
    patterns = [
        ("deep_research", r"^(?:深入研究|深度研究|研究报告|文献综述|deep research(?: on| about)?|research report(?: on| about)?)\s*[:：]?\s*(.+)$", "识别到分步骤研究需求"),
        ("recent", r"^(?:近五年|最近五年|近期|最新|recent|latest)\s*(?:关于|的|on|about|in)?\s*(?:论文|研究|papers|studies|research results|research)?\s*(?:关于|on|about|in)?\s*(.+)$", "识别到近期论文需求"),
        ("paper", r"^(?:找|查找|搜索|find|locate)\s*(?:论文|paper|article|doi|标题|title)[:：\s]*(.+)$", "识别到指定论文检索"),
        ("coverage", r"^(?:给我|生成|推荐|build|create|show)?\s*(?:一份|一个|a)?\s*(?:跨方向阅读清单|跨方向导览|覆盖式阅读清单|覆盖式清单|阅读清单|入门论文|reading path|reading list|overview of)\s*(?:关于|for|on|about)?\s*(.*)$", "识别到跨方向导览需求"),
        ("other_methods", r"^(?:找|查找|推荐|show|find)?\s*(?:同问题的其他解法|相近问题的不同方法|同一问题的其他方法|同问题其他解法|其他解法|不同方法|alternative methods|other methods|同问题|相近问题)(?:的论文|论文| papers?)?\s*(?:关于|for|on|about)?\s*(.*)$", "识别到相近问题的其他方法"),
        ("other_applications", r"^(?:找|查找|推荐|show|find)?\s*(?:同方法的其他应用|相近方法的其他应用|同方法其他应用|其他应用|different applications|other applications|同方法|相近方法)(?:的论文|论文| papers?)?\s*(?:关于|for|on|about)?\s*(.*)$", "识别到相近方法的其他应用"),
    ]
    for kind, pattern, explanation in patterns:
        match = re.fullmatch(pattern, text, re.I)
        if match:
            intent, target, reason, confidence = kind, match.group(1).strip(" ：:？?"), explanation, "high"
            if kind == "recent":
                target = re.sub(r"(?:的)?(?:论文|研究|papers|studies)$", "", target, flags=re.I).strip()
            break
    else:
        if re.search(r"(?:^10\.\d{4,9}/|doi\.org/|^doi:)", lower):
            intent, reason, confidence = "paper", "识别到 DOI", "high"
        elif re.search(r"[？?]$|有什么|有哪些|是什么|怎么|如何|为什么|是否|能否|区别|优缺点|请解释|请总结|请介绍|请分析|请问|^(?:比较|总结|概述|how\b|what\b|why\b|compare\b|summarize\b)", lower):
            intent, reason, confidence = "qa", "识别到需要有来源支撑的问答", "medium"
    return {"intent": intent, "label": INTENTS[intent], "target": target,
            "reason": reason, "confidence": confidence, "query": text}
