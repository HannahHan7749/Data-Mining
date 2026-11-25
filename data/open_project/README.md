# A 的 Open Project 数据

原始 pilot 缓存仍放在上一级的 `acemap_cache/`，不复制一份。

`facets.json` 当前为空，留给 A 填写。格式：以项目 `paper_id` 为键，每篇含 `status`、`problems`、`methods`；每个分面条目含 `label` 与原文 `evidence`。不要把整篇原始摘要文件或 API 密钥放进提示词输出字段。

格式示意（不是一篇真实论文或生成结果）：

```json
{
  "与/api/papers完全一致的paper_id": {
    "status": "ready",
    "problems": [{"label": "问题短语", "evidence": "原文片段"}],
    "methods": [{"label": "方法短语", "evidence": "原文片段"}]
  }
}
```
