# 当前接口约定

本地服务由 `python run.py` 启动，默认地址 <http://127.0.0.1:8766>。查询参数 `domain` 默认 `reinforcement_learning`，另支持 `data_mining` 和通过 CSO 概念创建的领域 ID；前端调用时应显式传领域。各功能只在当前已保存的领域论文池中运行，在线获取是单独操作。

| 接口 | 用途 |
| --- | --- |
| `GET /api/health`、`GET /api/domains` | 服务状态、领域及当前论文数。服务状态含 `facet_extraction_available`，表示服务进程是否配置了模型密钥 |
| `GET /api/domain_candidates?query=...` | 在 CSO 计算机领域概念中查找候选，返回 URI、名称和别名 |
| `POST /api/domains` | JSON 请求体 `{ "concept_id": "CSO URI" }`；注册或复用领域，保存到 `domains.json` |
| `GET /api/papers?domain=...` | 论文列表、总数和有摘要数 |
| `GET /api/search?domain=...&query=...&limit=100` | 本地标题／DOI／作者检索，返回排序后的 `items[{paper_id, score, reason}]` 与匹配总数 `total`；limit 为 1–100 |
| `GET /api/intent?domain=...&query=...` | 规则识别搜索或问答意图，返回建议执行方式及理由；用户可修改后再执行 |
| `GET /api/library_ranking?domain=...&topic_id=...&query=...` | 当前 CSO 话题内的候选论文相关性重排，返回分数及解释，包含标题、摘要相似度和概念命中分项 |
| `GET /api/concepts?domain=...`、`GET /api/topics?domain=...` | CSO 概念列表与领域概念树 |
| `GET /api/expansion?domain=...&query=...` | 查询概念匹配和图谱扩展依据 |
| `GET /api/facets?domain=...&paper_id=...` | 一篇论文的分面和证据 |
| `GET /api/map?domain=...` | 服务端论文坐标与概念信息，按 `paper_id` 对应列表；网页另按 CSO 分区重新布局可见论文点 |
| `GET /api/recommendations?domain=...&mode=...&seed_id=...&query=...&limit=...` | 推荐或阅读清单 |
| `GET /api/pilot_compare?domain=reinforcement_learning&query=...` | 仅强化学习已缓存查询的 Pilot 检索对照 |
| `POST /api/collect` | JSON 请求体 `{ "domain": "data_mining", "query": "data mining" }`，按关键词在线采集并保存；或传 `{ "domain": "data_mining", "scope": "domain" }` 执行领域扩充 |
| `POST /api/extract_facet` | JSON 请求体 `{ "domain": "...", "paper_id": "..." }`，显式对一篇有摘要的已保存论文调用 DeepSeek；返回 `facet` 和 `cached` |
| `POST /api/research_answer` | JSON 请求体 `{ "domain": "...", "question": "...", "topic_id": "...", "seed_id": "..." }`；在当前话题的已保存标题与摘要中检索证据，再调用模型生成带编号来源的回答 |
| `POST /api/deep_research` | JSON 请求体 `{ "domain": "...", "question": "...", "topic_id": "..." }`；模型规划子问题、从当前话题已保存论文检索候选、生成带编号来源的概览，最多两次模型调用 |

推荐 `mode` 取 `overall`、`other_methods`、`other_applications`、`author_hops`、`coverage`。前三种及 `author_hops` 需 `seed_id`；`coverage` 可传 `query`，未传时使用当前领域名称（若有合适的完整 CSO 别名则优先使用），响应会给出 `effective_query` 和 `query_source`。`limit` 范围 1–50。请求失败返回 `error`，前端需展示错误，不应伪造结果。

论文对象以 `paper_id` 关联图点、分面与推荐。ID 优先使用 DOI，其次来源 ID，再以标题和年份构造；不要用数组下标持久关联。常用字段有 `title`、`abstract`、`year`、`url`、`doi`、`authors`、`concept_ids`、`has_abstract`。地图点含 `paper_id`、`x`、`y`、`concept_id`。推荐条目含 `paper_id`、`score` 和解释字段；分面条目含 `label` 与可核对的 `evidence`。字段变动须同步 `backend/server.py`、`frontend/api.js` 和使用该字段的组件。
