# 网页代码

通过仓库根目录运行 `python3 run.py`，浏览器打开 <http://127.0.0.1:8766>；无需 Node 构建。

- `index.html` 与 `styles.css`：页面结构和样式。
- `api.js`：本地 JSON 请求。
- `app.js`：领域、关键词、当前论文、地图与推荐状态联动。
- `components/map.js` 与 `components/map-regions.js`：CSO 话题分区、论文点布局和地图交互。
- `components/papers.js`：论文列表及定位。
- `components/facets.js`：问题、方法、应用和原文证据展示。
- `components/research-report.js`：安全渲染研究回答中的标题、加粗、列表和可点击来源编号，不把模型文本当成 HTML 执行。
- 概念导航通过 `/api/topics` 随领域加载。主题、论文检索和标题筛选共同限定论文库及地图的基础点集，范围外推荐会在地图说明中单独标注。

页面只展示已保存或在线取得的论文。查看已有分面不会触发模型调用。接口见 [interfaces.md](../docs/interfaces.md)，演示步骤见[界面试用记录](../presentation/role-c-demo.md)。
研究助手展示当前 CSO 话题范围；长报告分为研究步骤、正文和来源论文。点击正文中的 `[编号]` 可展开并定位到对应摘要，再从来源卡片跳转到地图查看论文。
