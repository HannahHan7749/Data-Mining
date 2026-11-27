# 当前接口约定

本地服务由 `python3 run.py` 启动，默认地址 <http://127.0.0.1:8766>。查询参数 `domain` 默认 `reinforcement_learning`，另支持 `data_mining`；前端调用时应显式传领域。各功能只在当前已保存的领域论文池中运行，在线获取是单独操作。

| 接口 | 用途 |
| --- | --- |
| `GET /api/health`、`GET /api/domains` | 服务状态、领域及当前论文数 |
| `GET /api/papers?domain=...` | 论文列表、总数和有摘要数 |
| `GET /api/search?domain=...&query=...&limit=100` | 本地标题／DOI／作者检索，返回排序后的 `items[{paper_id, score, reason}]` 与匹配总数 `total`；limit 为 1–100 |
| `GET /api/concepts?domain=...`、`GET /api/topics?domain=...` | CSO 概念列表与领域概念树 |
| `GET /api/expansion?domain=...&query=...` | 查询概念匹配和图谱扩展依据 |
| `GET /api/facets?domain=...&paper_id=...` | 一篇论文的分面和证据 |
| `GET /api/map?domain=...` | 论文二维坐标，按 `paper_id` 对应列表 |
| `GET /api/recommendations?domain=...&mode=...&seed_id=...&query=...&limit=...` | 推荐或阅读清单 |
| `GET /api/pilot_compare?domain=reinforcement_learning&query=...` | 仅强化学习已缓存查询的 Pilot 检索对照 |
| `POST /api/collect` | JSON 请求体 `{ "domain": "data_mining", "query": "data mining" }`，在线取得两页并保存 |

推荐 `mode` 取 `overall`、`other_methods`、`other_applications`、`author_hops`、`coverage`。前三种及 `author_hops` 需 `seed_id`；`coverage` 可传 `query`。`limit` 范围 1–50。请求失败返回 `error`，前端需展示错误，不应伪造结果。

论文对象以 `paper_id` 关联图点、分面与推荐。ID 优先使用 DOI，其次来源 ID，再以标题和年份构造；不要用数组下标持久关联。常用字段有 `title`、`abstract`、`year`、`url`、`doi`、`authors`、`concept_ids`、`has_abstract`。地图点含 `paper_id`、`x`、`y`、`concept_id`。推荐条目含 `paper_id`、`score` 和解释字段；分面条目含 `label` 与可核对的 `evidence`。字段变动须同步 `backend/server.py`、`frontend/api.js` 和使用该字段的组件。
