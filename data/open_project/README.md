# 论文研究地图数据

- `<domain_id>.json`：已取得 Acemap 论文的领域快照，按稳定 `paper_id` 去重。当前包括强化学习、数据挖掘、计算机视觉、自然语言处理和机器人领域；在线补充论文后会更新。
- `facets.json`：按 `paper_id` 索引的问题、方法和应用分面，含 `status`、`source`、标签与标题摘要原文证据。`source=heuristic` 表示规则基线，`source=api:...` 表示模型抽取；两者都需抽查语义正确性。
- 上一级 `acemap_cache/`：接口原始响应；上一级 `CSO.3.5.csv.zip`：公开图谱输入。快照、响应和图谱不应被混同。

在线收集和抽取方式见 [项目 README](../../README.md)。不要把 API 密钥写进任何 JSON 或提交。
