# 论文研究地图

基于真实 Acemap 论文、CSO 3.5 概念图谱的本地研究探索系统。预置强化学习和数据挖掘两个领域，也可从 CSO 计算机领域概念中创建新领域。可以查看概念分支、浏览论文地图、以论文为种子探索相似工作与问题／方法分面，并在强化学习领域回放先导项目的图谱增强检索对照。具体功能、限制和下一步见 [当前方案](docs/PROJECT.md)。

## 项目文档

- [下一阶段方案](docs/NEXT_PHASE_PLAN.md)：动态领域、数据清洗、独立人工评价及后续方向的实施顺序。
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

修改后端 Python 文件后，需要在运行服务的终端按 `Ctrl+C`，重新运行 `python3 run.py`（Windows 使用 `python run.py`），再刷新网页。仅刷新网页会读取新页面文件，但旧服务进程仍使用启动时加载的 Python 代码；此时页面会提示版本不一致，覆盖式清单可能无法按当前话题生成。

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

### 创建新的 CSO 领域

启动页面后，在“新领域”输入 CSO 英文概念（如 `information retrieval`），点击“查找 CSO 概念”，在候选列表中确认概念，再点击“创建领域并在线获取论文”。领域定义写入 `data/open_project/domains.json`，重启后仍会显示。首轮会按领域主词、CSO 等价名称和多个下位话题分别检索。首批论文若获取成功，会进入同领域快照，地图、概念导航、整体相似、作者探索和阅读清单可以直接使用。已有领域可以点地图上方的“扩充领域论文池”补做这一轮。在线接口失败时领域仍保留，可以再次扩充，或在上方输入关键词并点击“在线查找”。创建领域不会自动调用收费模型。

新论文的“相近问题的不同方法”和“相近方法的其他应用”依赖分面。已有 API Key 时，按下方说明设置环境变量，并将抽取命令加上 `--domain <新领域ID>`；领域 ID 可在 `data/open_project/domains.json` 查看。无摘要论文不会被模型处理，未完成分面时页面会显示待处理。新领域的论文池仍需人工检查是否离题、重复或缺失。

这两类推荐比较的是标题与摘要抽取的**问题／方法／场景标签的 TF-IDF 文本相似度**，不是人工确认的“同一个问题／方法”。相近项须达到 0.40，差异项须低于 0.80 且不能是相同标签；默认按 `0.7 × 相近项相似度 + 0.3 × (1 − 差异项相似度)` 取前 5 篇。可在推荐卡片展开“比较依据”核查两篇论文的标签、原文证据与分数。模型可能把方法误提为问题，宽泛标签也可能造成误报；没有通过筛选不代表确无关联，结果需要人工核验。

论文库汇总多个 Acemap 检索词得到的候选，**现在按当前领域或 CSO 话题的相关性重排**，不再按入库先后显示，也不是 Acemap 对该领域词的一次搜索排名。重排分数为 `0.55 × 标题 TF-IDF 相似度 + 0.35 × 摘要 TF-IDF 相似度 + CSO 话题加分`：命中当前话题加 0.08，命中下位话题加 0.02；展开“为什么排在这里”可核查各项。论文卡片另标明首次采集时的查询词、页码和该次查询中的名次；旧快照从保留的 Acemap 原始响应中恢复这些信息。标题无需包含领域词，子话题检索也会带入论文；低分候选仍保留在列表末尾，尚未人工判定每篇都属于该领域。切换“查找论文”后则按标题／DOI／作者匹配排序；强化学习 Pilot 的原词检索、扩词融合与概念重排对照仍在单独面板，本论文库的本地重排不能直接当作 Pilot 效果提升证据。

首轮创建或扩充领域时，程序搜索主词前 3 页、最多 2 个等价名称和最多 8 个 CSO 直接下位话题的第一页，单页最多 10 篇；实际请求与返回量取决于图谱和 Acemap 响应。论文按稳定 ID 去重，保留带来论文的检索词、页码和名次。这些是 Acemap 关键词接口返回的候选，**不要求标题含领域词**；不能把首轮数量当作该领域论文总量，也不能把扩词命中的候选直接当作人工确认的领域论文。研究地图在根话题显示当前领域的全部已保存论文；选中下位话题后，地图和论文库按该话题及其后代的 CSO 概念命中或检索来源筛选，补充论文后仍停留在该话题。跨方向导览从当前话题的论文池里选最多 10 篇，并在地图上标记；它不会产生额外论文。需要扩充地图时，可在“按 CSO 研究话题探索”中选择一个下位话题，再点“在线补充当前话题的论文”，或在上方手动输入关键词在线查找。新增论文仍需抽查相关性。

地图按当前话题的 CSO 直接下位话题划分接壤的浅色区域。点击区域进入对应话题。概览显示匹配论文最多的八个分支；点击“其他子话题”会进入一张单独的地图，其中的每个分支各占一个区域。可继续点击分区，也可返回上一层地图。未匹配到子话题的论文有独立区域。区域篇数按话题匹配统计，一篇论文可以计入多个区域。每篇论文只显示一个点，优先放在直接命中的话题中；选中时使用虚线标出它匹配的区域。区内点位由固定种子随机分布，距离仅供浏览。蓝点是候选论文，橙点是当前论文，绿点是推荐或导览入选论文。运行导览后，覆盖到的话题区显示绿色描边。页面中的“按 CSO 话题补充论文”会展开选题入口；选择话题并执行在线获取后，新增论文才会进入地图。

“跨方向导览选读”用于快速了解同一领域的不同研究分支，与右侧“按相关性排列全部候选”承担不同任务。没有输入主题时，根话题默认以领域名称（NLP 使用其完整 CSO 别名）作为检索主题；下位话题默认用当前话题名称。导览只从当前 CSO 话题的同一论文池选取有摘要的论文，先排除与主题相似度低于最高候选 35% 的论文，再逐步选择至多 10 篇，兼顾相关性、已选论文间少重复、新 CSO 概念和新的直接下位话题。页面显示每篇新增的分支／概念；**入选顺序是算法选择顺序，不是必读顺序或质量排名**。叶子话题没有下位分支时改称“本话题优先阅读”，按标题与摘要的主题相关性排列。叶子话题由在线检索带入、但文本相似度为 0 的候选仍可出现，须人工核验。入选有时不足 10 篇；“已映射概念”来自短语匹配，不是独立人工验证。

论文卡片可展开查看命中的 CSO 概念和排序依据。论文库显示当前话题相关性分数及标题／摘要／CSO 构成；本地查找显示标题／DOI／作者匹配依据；推荐列表显示理由和分数；有下位分支的导览显示该步选择分中的主题相似度、与已选论文的重复程度、新增概念和新增下位话题。导览是逐篇贪心选择，每一位的分数都基于此前已选的论文，不能解释为全局相关性或论文质量分数。

### 智能检索与论文证据问答

页面上方可输入自然语言，点“识别意图”，核对并修改“执行方式”和关键词，再点“执行”。现支持主题探索、按 DOI／标题找论文、近五年论文、跨方向导览、围绕当前种子找相近问题的不同方法或相近方法的其他应用，以及论文证据问答。识别基于可检查的规则；不确定时默认主题探索，用户应核对。上述搜索与导览使用**当前领域的已保存论文**，不会自动在线获取。

选中 CSO 下位话题后，证据问答只检索该话题范围内有摘要的已保存论文；若选择了种子论文，会优先考虑它。检索最多 5 篇，用标题和摘要作为模型输入，要求回答中的具体论断标注 `[1]` 等论文编号，页面同时显示对应论文与摘要片段。问答需要与分面抽取相同的 `MODEL_API_KEY`，**只有点执行问答时才调用模型**，可能产生 API 费用。系统不读取论文全文，也不能保证引用确实支持每一项结论；没有可用摘要时明确提示。可点击来源论文回到地图和详情核验。

输入 `深入研究 q-learning`，识别后选择“分步骤研究概览”并执行，可运行有界 DeepResearch 原型：先由模型提出 2–4 个子问题及英文检索词，再分别搜索**当前 CSO 话题内**带摘要的已保存论文，合并最多 8 篇候选，最后由模型生成带 `[编号]` 来源的概览。页面展示每步检索词、候选、报告和摘要。一次执行最多调用模型两次，可能产生费用；它不会自动获取新论文、不读取全文，也不会自动验证摘要是否真的支持报告结论。当前论文池不全面、摘要缺失或检索词偏差会造成遗漏。正式展示前应人工检查检索覆盖和引用支持情况。

报告按标题、段落、加粗和列表排版；点击正文中的 `[编号]` 会展开并定位到右侧对应的论文摘要。页面上的示例按钮可直接填入问题；研究范围标签会显示当前 CSO 话题与已保存论文数量。引用仍需人工核查。

### 一次完整的页面搜索示例

1. 打开页面，在“新领域”输入 `computer vision`，点“查找 CSO 概念”，选择对应概念，再点“创建领域并在线获取论文”。如果已创建，直接在“领域”下拉框选择即可。首次获取会向 Acemap 发起多次请求，等待完成后看页面提示的成功请求数和已保存论文数；这不是该学科的论文总量。
2. 想扩大整个地图的候选池，点地图上方的“扩充领域论文池”。它补取主词、等价名与下位话题的预定页面；重复点击已完成的请求通常不会继续增加论文。想探索更具体的方向，点“按 CSO 话题补充论文”，选择如 `gesture recognition` 的下位话题，再点“在线补充当前话题的论文”。获取后继续停留在该下位话题，可点路径中的上级返回。也可在上方输入 `object detection` 并点“在线查找”。这三个动作会在线获取并去重保存论文。
3. 想从已保存候选中查看 `object detection`，在上方输入后点“探索主题”。这一步只筛选当前论文池，不联网。右侧“论文库”列出筛选结果；点击某篇论文或地图上的点，会在右上方显示详情、摘要、概念与来源。“论文库”内部的搜索框只按标题进一步缩小显示范围。
4. 选定一篇作为种子后，点“整体相近”查看基于标题与摘要的推荐。其他问题—方法推荐依赖抽取分面；如当前论文有摘要且尚未分析，可点“调用 DeepSeek 分析当前论文”（需要已配置 API Key，可能产生费用）。
5. 清除上方筛选后，右下“论文库”按当前话题相关性显示全部候选；想快速看不同研究分支，点左下“生成跨方向导览”。它从同一池里选最多 10 篇兼顾相关、少重复与分支覆盖的论文，并在地图上标绿，**不会在线获取或增加论文库数量**。进入无下位分支的话题时，左侧按钮改为“生成优先阅读”，只按本话题相关性选取。展开每篇的“为什么排在这里”可看选择依据。

如果只想分析一篇论文，可在**启动网页服务的同一终端**设置 `MODEL_API_KEY` 后运行服务，选中一篇有摘要的论文，点击“调用 DeepSeek 分析当前论文”。只有点击时才会请求模型；结果写入 `data/open_project/facets.json`，同一模型已有结果会直接复用。若服务已启动但未设置密钥，先按 `Ctrl+C` 停止，在设置密钥的终端重新启动。密钥只保存在环境变量中，不要填在网页或提交到仓库。每次新抽取可能产生 API 费用；无摘要的论文无法提取。

## 分面抽取

整体相似推荐、清单和地图可直接运行。预置领域的带摘要论文已有 DeepSeek API 分面记录；新论文须另行抽取。分面仍需人工核验，不能仅凭证据字符串宣称正确识别问题或方法。模型无需下载到本机。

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

页面顶部提供研究地图、问题—方法探索、跨方向导览三个入口。桌面布局以地图与右侧论文详情并排展示，选中论文后可查看作者、年份、DOI、摘要、概念标签和来源链接；分面推荐与证据也位于右侧。点选另一篇论文后，详情上方的“返回上一篇论文”可逐步回到先前选中的论文，并重新显示当时的推荐方式；切换领域或清空选中论文时重置返回记录。导览清单有独立结果区，展示论文数与已映射概念数；Pilot 对照位于页面下方折叠区。

搜索栏可切换“探索主题 / Topic”和“查找论文 / Paper”。前者按主题过滤标题、摘要并展示 CSO 扩词；后者按标题、DOI（也接受 DOI URL）或作者查询当前领域已保存论文，点击结果即可作为推荐种子。DOI 优先精确匹配，标题匹配优先于作者。需要扩大论文池时再点击“在线查找 / Find online”，该按钮使用 Acemap，不调用模型。论文模式下生成导览清单以当前领域为范围，不将作者名或 DOI 当作研究主题。

首屏提供中英双语的科研入门愿景与三步入口；桌面地图与论文详情面板等高，详情内部滚动。底部“检索方法对照”保留先导项目的离线比较，用于展示原词检索、CSO 扩词融合和概念重排的区别，不占用主要探索区域。

论文库内另有名称检索框，输入即筛选当前列表；它不发起网络请求。所有源码、补取脚本和更新后的论文数据均位于本仓库。提交时包含 `data/open_project/`、所引用的 `data/acemap_cache/` 原始响应及 `frontend/assets/fonts/`（包括字体许可证）；`outputs/` 中的下载缓存与备份、`.env` 密钥文件已被忽略。中文大标题优先使用系统宋体并提供衬线字体回退，英文首页副标题使用本地 DM Serif Display 字形文件。

地图可用“展开大图”进入更大的浏览视图，按 Escape 或点“退出大图”返回。支持鼠标拖动、滚轮／触控板缩放、触屏单指拖动和双指缩放，也提供放大、缩小和重置按钮。换推荐方式和选择论文会保留当前缩放位置；换领域后重置。

橙色点为当前论文，绿色点为推荐论文。四种种子推荐会从种子连到当前可见的推荐论文，连线表示当前选择的推荐关系，说明文字标明推荐类型。导览清单没有种子关系，因此不画此类边。点选论文可查看分面证据，并切换推荐方式。当前显示所选论文与推荐论文的短标题，其余标题悬停查看。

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
| `algorithms/` | 文本表示、二维地图坐标、跨方向导览 |
| `frontend/` | 网页、概念树、地图、论文列表和交互 |
| `data/open_project/` | 领域注册清单、各领域论文快照与分面记录 |
| `data/acemap_cache/` | 自行取得的 Acemap 原始响应缓存 |
| `data/CSO.3.5.csv.zip` | CSO 3.5 原始数据；[来源](https://cso.kmi.open.ac.uk/download/version-3.5/CSO.3.5.csv.zip) |
| `tests/` | 自动检查 |
| `presentation/` | 三人共同制作的展示材料 |
| `config.json`、`data/rl_subgraph.json` | 当前强化学习检索对照使用的规则参数与可追溯子图 |

原先导项目中仍被当前功能调用的检索和图谱逻辑已迁入 `backend/acemap_search.py` 与 `backend/graph_search.py`；旧报告、静态页面和未使用的文件已删除。项目唯一网页入口为 `run.py`。
