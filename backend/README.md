# 成员 A 工作区

主要修改 `backend/` 和 `data/open_project/`。**A 负责分面检索整条功能线：抽取、整体相似对照、问题—方法排序、证据数据和后端接入。** B 只提供共享表示、坐标和覆盖清单，C 做网页。

- `pilot_adapter.py`：已复用 pilot，读取真实缓存、沿用 DOI/ID 去重规则。
- `repository.py`：给页面和算法提供论文、概念与缓存分面。
- `extract_facets.py`：留给你实现模型抽取或结果导入，不限定供应商。
- `facet_search.py`：你负责实现整体相似、同问题其他解法、同方法其他应用；可调用 B 的共享表示，不等 B 写分面排序。
- `server.py`：本地服务已搭好，种子检索转给你的 `recommend_facets`，覆盖清单转给 B，C 的前端调用方式不变。
- `data/open_project/facets.json`：你的分面输出，按 `paper_id` 索引。

现有论文已经能读，不需要先挑人工样例。模型主要用于一次性抽取问题、方法和原文证据；这里不部署本地生成模型。API 密钥放环境变量或本地 `.env`，不要提交。

运行入口在仓库根目录：`python run.py`。完整衔接说明见 `docs/interfaces.md`。
