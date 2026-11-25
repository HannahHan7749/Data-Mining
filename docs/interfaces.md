# 三人衔接约定

只约定这些即可，后续成员认领不影响目录结构。

项目功能与分工以 [课题方案](./课题方案(afterreference).md) 为准，GitHub 推拉及微信群提醒流程见 [WORKSPACES.md](../WORKSPACES.md)。本文件只描述已经搭好的衔接入口，不增加独立工程任务。

## 论文 ID

`paper_id` 直接沿用 pilot 的 `identity()`：DOI 优先、其次来源 ID、最后标题年份。不重新编号，不用列表下标。原来源 ID 另存 `source_id`。所有分面、坐标、推荐都用 `paper_id` 对应。

## A 提供的本地接口

| GET 路径 | 返回内容 |
| --- | --- |
| `/api/papers` | `{papers: [...], total, with_abstract}`，已读取现有真实缓存 |
| `/api/concepts` | `{concepts: [...]}`，现有 CSO 概念 |
| `/api/facets?paper_id=...` | `{paper_id, status, problems: [{label, evidence}], methods: [{label, evidence}]}` |
| `/api/map` | B 的 `{status, points: [{paper_id, x, y, concept_id}]}` |
| `/api/recommendations?mode=...&seed_id=...&query=...&limit=5` | `{status, mode, seed_id, items: [{paper_id, score, reason}]}`；coverage 交 B，其他模式交 A |
| `/api/health` | 服务是否启动，当前 `stage` 为 `framework` |

论文对象含 `paper_id/title/abstract/year/url/doi/authors/source_id/has_abstract/concept_ids/cache_sources`。`concept_ids` 当前为空，留给 A 进行真实映射。

`mode` 取 `overall`（整体相似）、`other_methods`（同问题其他解法）、`other_applications`（同方法其他应用）、`coverage`（覆盖清单）。前三种需种子，coverage 可传主题。C 使用 URLSearchParams 处理带 DOI 等符号的 ID。

## A/B 的函数边界

**A：`backend/facet_search.py`，负责种子检索整条功能线。**

```python
recommend_facets(papers, facets, *, mode, seed_id, limit=5)
```

`mode` 是 `overall`、`other_methods` 或 `other_applications`，即整体相似对照与两类分面排序，全部归 A。`facets` 按 paper_id 索引；缺少分面状态为 `not_processed`。A 可复用 B 的编码函数，不重复部署表示模型。

**B：只提供共享表示、地图坐标和覆盖清单。**

```python
build_map(papers)
recommend_coverage(papers, *, query="", limit=10)
```

位于 `algorithms/map_layout.py` 和 `algorithms/ranking.py`，不依赖 A 的分面才能启动。共享文本表示入口是 `algorithms/embeddings.py` 的 `encode_texts(texts)`，供 A/B 复用。`papers` 为全部论文对象列表。字段增加没问题，改已有字段或函数参数时告诉其他两人。

本地服务已按 mode 分发到 A/B，C 仍使用同一个 `/api/recommendations` 接口，无需为分工调整重写页面。

占位状态为 `not_implemented` / `not_processed`，完成后用 `ready`；没有结果就返回空列表。不要为了让页面有图而返回随机坐标、伪造分面或假推荐。

## C 开发时

论文列表、API 包装、按钮及分面显示骨架已接好，直接改 `frontend/`。A、B 还没完成时，页面会显示相应占位状态；无需为了启动框架先准备人工样例或模型账号。
