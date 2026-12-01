# 论文研究地图数据

- `<domain_id>.json`：已取得 Acemap 论文的领域快照，按稳定 `paper_id` 去重。当前包括强化学习、数据挖掘、计算机视觉、自然语言处理、机器人、机器学习和深度学习；同一论文可能出现在多个领域。在线补充论文后会更新。
- `domains.json`：通过 CSO 注册的领域定义；已登记的领域不一定已有论文快照。
- `abstract_enrichment_report.json`：最近一次应用摘要补充的记录。论文元数据主要来自 Acemap，缺失摘要还可由 Crossref、OpenAlex、Semantic Scholar 和论文落地页补齐，来源保存在论文的 `abstract_source` 字段。
- `facets.json`：按 `paper_id` 索引的问题、方法和应用分面，含 `status`、`source`、标签与标题摘要原文证据。`source=heuristic` 表示规则基线，`source=api:...` 表示模型抽取；记录同时保存标签和对应原文证据。
- 上一级 `acemap_cache/`：接口原始响应；上一级 `CSO.3.5.csv.zip`：公开图谱输入。三者分别保存整理后的论文、接口响应和概念关系。

在线收集和抽取方式见 [项目 README](../../README.md)。不要把 API 密钥写进任何 JSON 或提交。

数据处理依次包括采集论文、补充摘要和抽取分面；论文数、有摘要数与有 API 分面记录数分别统计。最新快照数量见项目 README，历史实验的冻结输入放在 `experiments/results/snapshot/`，不随当前数据更新。
