# 论文研究地图

基于真实 Acemap 论文、CSO 3.5 概念图谱的本地研究探索系统。当前支持强化学习和数据挖掘两个领域：可以查看概念分支、浏览论文地图、以论文为种子探索相似工作与问题／方法分面，并在强化学习领域回放先导项目的图谱增强检索对照。具体功能、限制和下一步见 [当前方案](docs/PROJECT.md)。

## 项目文档

- [当前方案](docs/PROJECT.md)：目标、数据流、已实现功能、边界、后续实验。
- [分工与协作](docs/TEAM.md)：三人待认领职责、代码归属、交接与验证。
- [接口约定](docs/interfaces.md)：页面与后端的数据格式和入口。

## 运行与在线获取

支持 macOS 和 Windows，Python 3.10+，无需安装第三方 Python 包，也无需 GPU。先在终端进入克隆下来的 `Data-Mining` 项目目录（该目录内应有 `run.py`）。下面分别给出 macOS 终端与 Windows PowerShell 命令。

**macOS（zsh / bash）**

```sh
python3 run.py
```

**Windows（PowerShell）**

```powershell
python run.py
```

可先用 `python3 --version`（macOS）或 `python --version`（Windows）确认版本。Windows 若只有 `py` 命令，将本文的 `python` 换成 `py -3`。路径包含空格或中文时使用引号，例如 Windows 中 `Set-Location 'D:\1thisterm\数据挖掘\OpenProject\Data-Mining'`。不需要 Node.js、npm 或单独启动前端。

浏览器手动打开 `http://127.0.0.1:8766`。终端持续显示运行状态是正常的，`Ctrl+C` 停止。端口占用时在启动命令后加 `--port 8767` 并打开相应地址。初次加载 CSO 和地图可能稍慢。已保存论文的浏览、地图和推荐可以离线使用，不需要模型 API。

强化学习可以直接选论文、生成阅读清单、看地图和整体相似推荐。页面中的“筛选当前论文”只筛本地列表；“在线获取新论文”调用 Acemap、保存缓存并加入当前领域。更新或补充论文需要网络；如需本机代理：

macOS：

```sh
python3 run.py --proxy http://127.0.0.1:7897
```

Windows PowerShell：

```powershell
python run.py --proxy http://127.0.0.1:7897
```

也可在命令行准备数据：

macOS：

```sh
python3 -m backend.prepare_domain --domain data_mining --query "data mining" --online
```

Windows PowerShell：

```powershell
python -m backend.prepare_domain --domain data_mining --query "data mining" --online
```

可增加 `--proxy http://127.0.0.1:7897`。在线获取使用已有 Acemap 接口；接口不可达、空结果或访问受限时会显示错误。成功获取的数据保存在 `data/acemap_cache/` 与对应的 `data/open_project/<domain_id>.json`。重复获取按稳定论文 ID 去重。需围绕更多子方向重复执行获取，才能形成适合分析的领域论文池。

## 分面抽取

整体相似推荐、清单和地图可直接运行。分面记录目前以规则抽取基线为主，明确显示 `heuristic` 来源；少量记录已使用 DeepSeek API。两类记录都需人工核验，不能仅凭证据字符串宣称正确识别问题或方法。模型无需下载到本机。

在终端设置 DeepSeek API Key（不要写入项目文件或提交到仓库），先处理少量论文：

macOS：

```sh
export MODEL_API_KEY='你的密钥'
python3 -m backend.extract_facets --provider api --model deepseek-flash --limit 5
```

Windows PowerShell：

```powershell
$env:MODEL_API_KEY = '你的密钥'
python -m backend.extract_facets --provider api --model deepseek-flash --limit 5
```

这些环境变量仅对当前终端及它启动的程序生效；换终端需要重新设置。若需要设置 `HTTPS_PROXY`，macOS 用 `export HTTPS_PROXY='http://127.0.0.1:7897'`，Windows PowerShell 用 `$env:HTTPS_PROXY = 'http://127.0.0.1:7897'`。

先试强化学习领域的 5 篇，检查 `data/open_project/facets.json` 中的标签与原文证据；满意后去掉 `--limit 5` 处理其余摘要。数据挖掘领域用 `--domain data_mining` 运行相同命令。每篇有摘要的论文调用一次付费 API；再次运行同一模型会跳过已处理记录。分面结果保存后，正常打开网页不再调用模型。如果当前终端使用代理，可通过标准环境变量 `HTTPS_PROXY` 配置。

单引号只用于保护密钥中的特殊字符；不加引号也可能正常设置。若出现“模型返回空内容”，程序会显示 DeepSeek 的 `finish_reason`，并继续处理其他论文；可再次运行同一命令重试失败项。末行的“文件现有记录”包含此前的规则或 API 结果，判断本次是否成功应看“本次成功”计数。

若只想重新抽取一篇已处理论文，可在已有 API Key 的终端运行：

macOS：

```bash
python3 -m backend.extract_facets --provider api --model deepseek-flash --paper-id 'doi:10.1109/tase.2020.3017481' --force
```

Windows PowerShell：

```powershell
python -m backend.extract_facets --provider api --model deepseek-flash --paper-id 'doi:10.1109/tase.2020.3017481' --force
```

`--paper-id` 限定论文，`--force` 覆盖它原来的分面记录。重新抽取会产生一次 API 调用；完成后刷新网页查看结果。

默认请求地址是 `https://api.deepseek.com/chat/completions`。如果以后换成兼容 OpenAI Chat Completions 的其他服务，可通过 `MODEL_API_URL` 覆盖地址，并指定相应模型名：

macOS：

```sh
export MODEL_API_URL='https://你的服务商地址/chat/completions'
python3 -m backend.extract_facets --provider api --model YOUR_MODEL_NAME --limit 5
```

Windows PowerShell：

```powershell
$env:MODEL_API_URL = 'https://你的服务商地址/chat/completions'
python -m backend.extract_facets --provider api --model YOUR_MODEL_NAME --limit 5
```

其他服务的模型名、URL 和 JSON 输出支持以其官方文档为准。已预装 `--provider heuristic` 的基线数据；模型抽取会覆盖对应论文的规则结果。项目也保留本地 Ollama 接口，但当前使用 DeepSeek API，不需要安装或下载本地模型。

### 抽取两个领域的全部摘要

在上述已设置 `MODEL_API_KEY` 的终端运行（项目读取的变量名是 `MODEL_API_KEY`，并非官方示例中的 `DEEPSEEK_API_KEY`）：

macOS：

```sh
python3 -u -m backend.extract_facets --provider api --model deepseek-flash --domain reinforcement_learning
python3 -u -m backend.extract_facets --provider api --model deepseek-flash --domain data_mining
```

Windows PowerShell：

```powershell
python -u -m backend.extract_facets --provider api --model deepseek-flash --domain reinforcement_learning
python -u -m backend.extract_facets --provider api --model deepseek-flash --domain data_mining
```

两条命令依次运行。程序逐篇显示进度并保存结果，跳过已有同模型记录；中断后重新运行会继续处理剩余论文。2026-11-27 补取后，当前快照有强化学习 244 篇、数据挖掘 115 篇带摘要论文，无摘要论文会跳过。补取前的 298 条模型分面已保留，新补摘要共 61 篇，需运行这两条命令追加抽取。`--limit 5` 限定的是论文列表前 5 篇；当前已有这些样例的模型结果时，它们会被直接跳过，不会再处理 5 篇新论文。全量处理时去掉 `--limit` 即可。

接口与模型名参照 [DeepSeek 官方说明](https://api-docs.deepseek.com/)。抽取完成后刷新网页查看，日常浏览无需设置密钥。

### 抽取结果共享给队友

模型抽取结果保存在 `data/open_project/facets.json`，该文件可以提交到 GitHub；队友拉取后刷新网页即可使用，无需自己的模型密钥，也无需重复抽取。新增论文时，对应领域的论文快照 `data/open_project/<domain_id>.json` 也要一起共享，保证论文 ID 对得上。

建议约定一人集中运行抽取并更新 `facets.json`，其他人拉取后使用，避免同时修改同一 JSON 文件造成冲突或覆盖。密钥仅保存在终端环境变量中，不提交到仓库。已有同模型结果会被抽取脚本跳过；`--force` 会重新抽取，应按需使用。

完成抽取并确认结果文件后，可使用下面的 Git 命令（macOS 与 Windows 相同；仅为操作说明）：

```sh
git add data/open_project/facets.json
git commit -m "Update extracted paper facets"
git push
```

队友在本地工作已保存、可安全更新时运行 `git pull`，然后刷新网页。

## 地图交互与参考

### 摘要补取与来源

已按 DOI／标题从 Crossref、OpenAlex、Semantic Scholar 和论文公开页面补取 61 篇摘要，仅填写原先为空的字段。每篇新增摘要的 `abstract_source` 记录来源、URL 与获取时间；统计和未补齐清单保存在 `data/open_project/abstract_enrichment_report.json`。强化学习仍缺 29 篇，数据挖掘仍缺 17 篇。原有论文 ID、摘要及分面结果保留。

论文链接优先使用 DOI 登记页，arXiv 预印本、期刊／会议页面、机构仓储和学术索引分别标注；后两者不统一称为出版社官网。论文列表与详情面板共用 `frontend/components/paper-source.js` 生成链接。旧的 arXiv、PMLR、JMLR 及标准 NeurIPS PDF 链接优先转换为对应论文页面。

### 地图浏览

页面顶部提供研究地图、问题—方法探索、覆盖式阅读清单三个入口。桌面布局以地图与右侧论文详情并排展示，选中论文后可查看作者、年份、DOI、摘要、概念标签和来源链接；分面推荐与证据也位于右侧。覆盖清单有独立结果区，展示论文数与已映射概念数；Pilot 对照位于页面下方折叠区。

搜索栏可切换“探索主题 / Topic”和“查找论文 / Paper”。前者按主题过滤标题、摘要并展示 CSO 扩词；后者按标题、DOI（也接受 DOI URL）或作者查询当前领域已保存论文，点击结果即可作为推荐种子。DOI 优先精确匹配，标题匹配优先于作者。需要扩大论文池时再点击“在线查找 / Find online”，该按钮使用 Acemap，不调用模型。论文模式下生成覆盖清单以当前领域为范围，不将作者名或 DOI 当作研究主题。

首屏提供中英双语的科研入门愿景与三步入口；桌面地图与论文详情面板等高，详情内部滚动。底部“检索方法对照”保留先导项目的离线比较，用于展示原词检索、CSO 扩词融合和概念重排的区别，不占用主要探索区域。

论文库内另有名称检索框，输入即筛选当前列表；它不发起网络请求。所有源码、补取脚本和更新后的论文数据均位于本仓库。提交时包含 `data/open_project/` 及 `frontend/assets/fonts/`（包括字体许可证）；`outputs/` 中的下载缓存与备份、`.env` 密钥文件已被忽略。标题使用本地 Noto Serif SC 与 DM Serif Display 字形文件，离线可用，无需在队友电脑安装字体。

地图可用“展开大图”进入更大的浏览视图，按 Escape 或点“退出大图”返回。支持鼠标拖动、滚轮／触控板缩放、触屏单指拖动和双指缩放，也提供放大、缩小和重置按钮。换推荐方式和选择论文会保留当前缩放位置；换领域后重置。

橙色点为当前论文，绿色点为推荐论文。四种种子推荐会从种子连到当前可见的推荐论文，连线表示当前选择的推荐关系，说明文字标明推荐类型。覆盖清单没有种子关系，因此不画此类边。点选论文可查看分面证据，并切换推荐方式。当前显示所选论文与推荐论文的短标题，其余标题悬停查看。

以下是交互和后续设计的参考，并非已复现这些系统的算法：

| 参考系统 | 值得借鉴 | 与本项目的区别 |
| --- | --- | --- |
| [Connected Papers](https://www.connectedpapers.com/about?trk=article-ssr-frontend-pulse_little-text-block) | 用局部网络组织种子及相关论文、突出选中论文 | 其相似度基于共被引与文献耦合、使用力导向布局；本项目当前为文本投影与分面推荐连线 |
| [Open Knowledge Maps](https://openknowledgemaps.org/faq) | 将研究主题组织成有标签的分组，提供领域概览 | 其使用元数据聚类并生成区域标签；本项目目前尚未实现主题气泡或聚类着色 |
| [ResearchRabbit](https://www.researchrabbit.ai/articles/guide-to-using-researchrabbit) | 从选中论文继续探索相似工作、参考文献和施引论文 | 本项目目前没有接入可靠的引用边；作者关联与分面探索只在已保存论文内运行 |

后续优先考虑“按 CSO 子主题着色＋图例”和“主题分组／区域标签”，帮助解释领域结构。地图目前仍使用 TF-IDF 随机投影；交互改进本身不代表二维布局算法或推荐效果得到提升。

## 方法和边界

- 概念与扩词：CSO 3.5 公开 CSV。领域按 CSO 根概念抽子图；论文概念采用保守短语匹配，结果需抽查。源文件 `data/CSO.3.5.csv.zip` 保留来源：`https://cso.kmi.open.ac.uk/download/version-3.5/CSO.3.5.csv.zip`。
- 文本表示：标准库 TF-IDF；当前单次推荐在同一候选池内拟合共享词表。地图使用确定性随机投影，只作为浏览坐标。
- 清单：相关性、论文间去重复、CSO 概念新增覆盖的贪心选择。当前覆盖按命中概念计数，尚未实现层级去重；不能直接用覆盖数宣称推荐更优。
- 分面：模型离线抽取问题、方法、应用及原文证据。代码只接受证据确实出现在标题摘要中的字段；语义正确性仍需人工判断。
- 即时获取会把新论文加入领域快照；新论文还没有分面时需再次运行抽取程序。地图坐标会因论文池更新而变化。
- 无摘要论文仍能显示，但不参与需要摘要的排序。

现阶段这是可运行的系统开发版。离线对照与消融实验已整理在 `experiments/`（运行 `python -m experiments.run`，结果输出到 `experiments/results/`，含 Poster 用图和 A_REPORT.md），但这些是行为诊断量，尚未完成独立人工标注评价；不要将推荐差异当作效果提升结论。项目网页入口是 `run.py`；先导项目中仍需使用的检索逻辑已经整理进 `backend/`。

### Pilot 图谱增强检索对照

在强化学习领域，页面可点击“对当前关键词运行对照”，离线重放已保存的 Acemap 响应。三列依次显示原词连续多页、CSO 扩词后的加权倒数排名融合，以及基于查询概念和直接下位概念命中的概念近邻重排；原词与扩词检索计划请求次数相同。每条增强结果显示命中的查询词和原排名，概念近邻重排显示图谱命中依据。默认可试 `reinforcement learning`、`q-learning` 等已缓存示例。也支持 `recent research results on q-learning`，其中 recent 明确按近五年过滤；这是一条可核验的意图识别规则，不是通用自然语言理解。其他关键词若没有对应缓存，会显示缺失提示；先用 `python3 -m backend.acemap_search '关键词' --mode online` 获取并保存，再刷新页面。该命令的结果文件默认写入 `outputs/search/`，运行缓存则保存在 `data/acemap_cache/`。该对照目前仅适用于强化学习子图，图谱加权规则也尚未经独立相关性评估。

选择论文后可点击“同作者及合作者的工作”。一跳结果与种子论文共享作者；两跳结果通过种子作者的合作者关联。只在当前领域已保存论文中查找，并显示作者路径。当前快照没有可靠的机构字段，因此尚未实现同机构关联。

获取 Pilot 查询缓存的双平台命令（会访问 Acemap）：

```sh
# macOS
python3 -m backend.acemap_search 'q-learning' --mode online
```

```powershell
# Windows PowerShell
python -m backend.acemap_search 'q-learning' --mode online
```

## 本地检查与协作

macOS：

```sh
python3 -m unittest discover -s tests -v
```

Windows PowerShell：

```powershell
python -m unittest discover -s tests -v
```

JSON 文件统一使用 UTF-8；论文快照写入在 macOS 上使用 `fcntl`、在 Windows 上使用 `msvcrt` 文件锁，均为 Python 标准库。自动生成的 `.lock`、`.tmp` 文件已被 Git 忽略，不需要手动创建或提交。两种系统共用同一套源码与数据，不需要各维护一份项目。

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
