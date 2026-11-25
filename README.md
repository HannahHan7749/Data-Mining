# 论文研究地图

基于真实 Acemap 论文、CSO 3.5 概念图谱的本地研究探索系统。当前支持强化学习和数据挖掘两个领域：可以查看概念分支、浏览论文地图、以论文为种子探索相似工作与问题／方法分面，并在强化学习领域回放先导项目的图谱增强检索对照。具体功能、限制和下一步见 [当前方案](docs/PROJECT.md)。

## 项目文档

- [当前方案](docs/PROJECT.md)：目标、数据流、已实现功能、边界、后续实验。
- [分工与协作](docs/TEAM.md)：三人待认领职责、代码归属、交接与验证。
- [接口约定](docs/interfaces.md)：页面与后端的数据格式和入口。

## 运行与在线获取

Python 3.10+，无需安装第三方 Python 包：

```sh
python3 run.py
```

浏览器手动打开 `http://127.0.0.1:8766`。终端持续显示运行状态是正常的，`Ctrl+C` 停止。端口占用时用 `python3 run.py --port 8767` 并打开相应地址。初次加载 CSO 和地图可能稍慢。

强化学习可以直接选论文、生成阅读清单、看地图和整体相似推荐。页面中的“筛选当前论文”只筛本地列表；“在线获取新论文”调用 Acemap、保存缓存并加入当前领域。更新或补充论文需要网络；如需本机代理：

```sh
python3 run.py --proxy http://127.0.0.1:7897
```

也可在命令行准备数据：

```sh
python3 -m backend.prepare_domain --domain data_mining --query "data mining" --online
```

可增加 `--proxy http://127.0.0.1:7897`。在线获取使用已有 Acemap 接口；接口不可达、空结果或访问受限时会显示错误。成功获取的数据保存在 `data/acemap_cache/` 与对应的 `data/open_project/<domain_id>.json`。重复获取按稳定论文 ID 去重。需围绕更多子方向重复执行获取，才能形成适合分析的领域论文池。

## 分面抽取

整体相似推荐、清单和地图可直接运行。分面记录目前以规则抽取基线为主，明确显示 `heuristic` 来源；少量记录已使用 DeepSeek API。两类记录都需人工核验，不能仅凭证据字符串宣称正确识别问题或方法。模型无需下载到本机。

在终端设置 DeepSeek API Key（不要写入项目文件或提交到仓库），先处理少量论文：

```sh
export MODEL_API_KEY='你的密钥'
python3 -m backend.extract_facets --provider api --model deepseek-flash --limit 5
```

先试强化学习领域的 5 篇，检查 `data/open_project/facets.json` 中的标签与原文证据；满意后去掉 `--limit 5` 处理其余摘要。数据挖掘领域用 `--domain data_mining` 运行相同命令。每篇有摘要的论文调用一次付费 API；再次运行同一模型会跳过已处理记录。分面结果保存后，正常打开网页不再调用模型。如果当前终端使用代理，可通过标准环境变量 `HTTPS_PROXY` 配置。

单引号只用于保护密钥中的特殊字符；不加引号也可能正常设置。若出现“模型返回空内容”，程序会显示 DeepSeek 的 `finish_reason`，并继续处理其他论文；可再次运行同一命令重试失败项。末行的“文件现有记录”包含此前的规则或 API 结果，判断本次是否成功应看“本次成功”计数。

若只想重新抽取一篇已处理论文，可在已有 API Key 的终端运行：

```bash
python3 -m backend.extract_facets --provider api --model deepseek-flash --paper-id 'doi:10.1109/tase.2020.3017481' --force
```

`--paper-id` 限定论文，`--force` 覆盖它原来的分面记录。重新抽取会产生一次 API 调用；完成后刷新网页查看结果。

默认请求地址是 `https://api.deepseek.com/chat/completions`。如果以后换成兼容 OpenAI Chat Completions 的其他服务，可通过 `MODEL_API_URL` 覆盖地址，并指定相应模型名：

```sh
export MODEL_API_URL='https://你的服务商地址/chat/completions'
python3 -m backend.extract_facets --provider api --model YOUR_MODEL_NAME --limit 5
```

其他服务的模型名、URL 和 JSON 输出支持以其官方文档为准。已预装 `--provider heuristic` 的基线数据；模型抽取会覆盖对应论文的规则结果。项目也保留本地 Ollama 接口，但当前使用 DeepSeek API，不需要安装或下载本地模型。

## 方法和边界

- 概念与扩词：CSO 3.5 公开 CSV。领域按 CSO 根概念抽子图；论文概念采用保守短语匹配，结果需抽查。源文件 `data/CSO.3.5.csv.zip` 保留来源：`https://cso.kmi.open.ac.uk/download/version-3.5/CSO.3.5.csv.zip`。
- 文本表示：标准库 TF-IDF；当前单次推荐在同一候选池内拟合共享词表。地图使用确定性随机投影，只作为浏览坐标。
- 清单：相关性、论文间去重复、CSO 概念新增覆盖的贪心选择。当前覆盖按命中概念计数，尚未实现层级去重；不能直接用覆盖数宣称推荐更优。
- 分面：模型离线抽取问题、方法、应用及原文证据。代码只接受证据确实出现在标题摘要中的字段；语义正确性仍需人工判断。
- 即时获取会把新论文加入领域快照；新论文还没有分面时需再次运行抽取程序。地图坐标会因论文池更新而变化。
- 无摘要论文仍能显示，但不参与需要摘要的排序。

现阶段这是可运行的系统开发版，尚未完成独立人工评价和正式对照实验。不要将推荐差异当作效果提升结论。项目网页入口是 `run.py`；先导项目中仍需使用的检索逻辑已经整理进 `backend/`。

### Pilot 图谱增强检索对照

在强化学习领域，页面可点击“对当前关键词运行对照”，离线重放已保存的 Acemap 响应。三列依次显示原词连续多页、CSO 扩词后的加权倒数排名融合，以及基于查询概念和直接下位概念命中的概念近邻重排；原词与扩词检索计划请求次数相同。每条增强结果显示命中的查询词和原排名，概念近邻重排显示图谱命中依据。默认可试 `reinforcement learning`、`q-learning` 等已缓存示例。也支持 `recent research results on q-learning`，其中 recent 明确按近五年过滤；这是一条可核验的意图识别规则，不是通用自然语言理解。其他关键词若没有对应缓存，会显示缺失提示；先用 `python3 -m backend.acemap_search '关键词' --mode online` 获取并保存，再刷新页面。该命令的结果文件默认写入 `outputs/search/`，运行缓存则保存在 `data/acemap_cache/`。该对照目前仅适用于强化学习子图，图谱加权规则也尚未经独立相关性评估。

选择论文后可点击“同作者及合作者的工作”。一跳结果与种子论文共享作者；两跳结果通过种子作者的合作者关联。只在当前领域已保存论文中查找，并显示作者路径。当前快照没有可靠的机构字段，因此尚未实现同机构关联。

## 目录

| 路径 | 内容 |
| --- | --- |
| `run.py`、`backend/` | 本地服务、领域图谱、Acemap 数据收集、分面抽取和推荐接口 |
| `algorithms/` | 文本表示、二维地图坐标、覆盖式阅读清单 |
| `frontend/` | 网页、概念树、地图、论文列表和交互 |
| `data/open_project/` | 两个领域的论文快照与分面记录 |
| `data/acemap_cache/` | 自行取得的 Acemap 原始响应缓存 |
| `data/CSO.3.5.csv.zip` | CSO 3.5 原始数据；[来源](https://cso.kmi.open.ac.uk/download/version-3.5/CSO.3.5.csv.zip) |
| `tests/` | 自动检查 |
| `presentation/` | 三人共同制作的展示材料 |
| `config.json`、`data/rl_subgraph.json` | 当前强化学习检索对照使用的规则参数与可追溯子图 |

原先导项目中仍被当前功能调用的检索和图谱逻辑已迁入 `backend/acemap_search.py` 与 `backend/graph_search.py`；旧报告、静态页面和未使用的文件已删除。项目唯一网页入口为 `run.py`。
