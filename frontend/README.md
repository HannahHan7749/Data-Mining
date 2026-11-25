# 网页代码

通过仓库根目录运行 `python3 run.py`，浏览器打开 <http://127.0.0.1:8766>；无需 Node 构建。

- `index.html` 与 `styles.css`：页面结构和样式。
- `api.js`：本地 JSON 请求。
- `app.js`：领域、关键词、当前论文、地图与推荐状态联动。
- `components/map.js`：论文散点图和选点交互。
- `components/papers.js`：论文列表及定位。
- `components/facets.js`：问题、方法、应用和原文证据展示。
- `topics.json`：前端概念导航数据；服务端 `/api/topics` 也提供当前 CSO 概念树。

页面只展示已保存或在线取得的论文。查看已有分面不会触发模型调用。接口见 [interfaces.md](../docs/interfaces.md)。
