# 成员 C 工作区

这里是全部前端，不需要先安装 Node、npm 或 Vue。通过仓库根目录的 `python run.py` 打开网页，不要双击 index.html。

- `index.html` / `styles.css`：页面结构与样式。
- `app.js`：按钮、种子状态、列表和推荐联动。
- `api.js`：只在这里调用 A 的本地 JSON 服务。
- `components/map.js`：你负责画地图、点选与高亮；B 只负责坐标。
- `components/papers.js`：真实论文卡片与选择，基础版已经可用。
- `components/facets.js`：问题、方法、证据显示，后续扩成并排比较。

目前是真实论文列表加功能占位，不是完成的 demo。收到坐标和推荐后在这些文件里实现交互；不需要自己调用模型或重新计算排名。

后期 poster、操作脚本放 `presentation/`；录屏、导出图放 `outputs/presentation/`（默认不提交大文件）。
