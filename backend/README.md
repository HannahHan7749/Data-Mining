# 后端代码

- `server.py`：本地 HTTP 服务，提供论文、图谱、地图、推荐及在线收集接口。
- `domains.py`：读取 CSO 3.5，生成领域子图、概念树、查询扩展与论文概念映射。
- `prepare_domain.py`：从 Acemap 获取论文，写入原始缓存和领域快照。
- `enrich_abstracts.py`：从 Crossref、OpenAlex、Semantic Scholar 和论文落地页补充缺失摘要，记录来源并缓存响应。补摘要后需另行运行分面抽取。
- `acemap_search.py`、`graph_search.py`：Acemap 缓存、检索融合及可追溯的强化学习扩词逻辑，由原先导项目迁入，当前检索对照仍使用。
- `repository.py`：读取和保存领域论文、分面记录。
- `extract_facets.py`：用规则、DeepSeek 兼容 API 或可选 Ollama 从标题摘要抽取问题、方法、应用和证据；网页仅在用户点击单篇提取按钮时调用 API，并复用已保存结果。
- `facet_search.py`：整体相似、相近问题的不同方法、相近方法的其他应用候选推荐；返回分面相似度、筛选依据和原文证据。
- `author_hops.py`：已保存论文内的一跳和两跳作者关系。
- `search_enhancements.py`：Pilot 检索对照、CSO 概念重排与简单近期意图规则。
- `library_ranking.py`：对当前 CSO 话题下的已保存候选按标题、摘要和概念命中做可解释的本地重排，返回排序依据。
- `query_intent.py`：对自然语言查询给出可核对的规则路由，用户可以修改执行方式与检索词。
- `research_assistant.py`、`deep_research.py`：在当前 CSO 话题已保存的标题与摘要上进行证据问答、子问题规划和分步骤研究概览；模型调用由用户显式触发，结果包含可点击的编号引用和来源摘要。

接口字段见 [接口约定](../docs/interfaces.md)。密钥只通过环境变量提供，不写入仓库。
