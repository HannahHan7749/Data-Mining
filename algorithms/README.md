# 成员 B 工作区

主要修改 `algorithms/`。需供队友使用的小型坐标／推荐 JSON 可放 `algorithms/artifacts/` 并提交 Git；临时计算输出放 `outputs/algorithms/`（默认忽略，不会自动同步给队友）。

- `embeddings.py`：提供 A/B 可复用的文本表示函数；可用 CPU、共享 4060 或嵌入 API。分面如何组合和排序由 A 负责。
- `map_layout.py`：计算固定坐标，返回 `paper_id/x/y/concept_id`；不写前端。
- `ranking.py`：只实现 `recommend_coverage`，即相关性、去重复及方向覆盖的清单。

`build_map(papers)` 和 `recommend_coverage(...)` 已被 A 的服务接好。现在明确返回 `not_implemented`，不使用随机坐标或假推荐冒充功能。种子整体相似对照和分面排序统一由 A 在 `backend/facet_search.py` 实现。

可以直接 `from backend.repository import get_papers` 读取全部真实论文，不依赖分面数据即可做表示、地图坐标和覆盖清单。向 A 提供可调用的编码函数即可，不接手分面检索功能。

你只输出坐标和排序；C 在 `frontend/` 负责绘图及点击交互。完整输入输出见 `docs/interfaces.md`。依赖若增加，请在本目录添加自己的 `requirements.txt`，不要先改全组环境。
