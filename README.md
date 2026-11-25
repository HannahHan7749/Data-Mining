# Open Project 开发入口

三人并行框架已放在独立目录：**A `backend/`、B `algorithms/`、C `frontend/`**。姓名和实际人选待确定。

A 负责分面抽取、分面检索和整体相似对照整条功能线；B 负责共享表示、地图坐标与覆盖清单；C 负责页面交互和后期 poster。

在本目录执行 `python run.py`，浏览器访问 `http://127.0.0.1:8766`。
当前已接入 pilot 真实论文；地图、模型抽取及推荐算法保留占位，尚未实现。

**项目目标与任务以 [课题方案](./docs/课题方案(afterreference).md) 为准。** 三人认领目录并行开发，通过 GitHub 推拉共享代码和必要数据，微信群提醒功能交接与衔接变化。

具体认领目录、开工、提交推送及群内提醒流程见 [WORKSPACES.md](./WORKSPACES.md)，数据衔接见 [docs/interfaces.md](./docs/interfaces.md)。

以下为原 pilot 文档，原代码、数据及运行命令保留。

---

# 基于 CSO 知识图谱的 Acemap 强化学习论文搜索增强

韩采奕 524030910161 · Pilot Project · 选题三

本项目以强化学习为领域，利用 CSO 图谱扩展查询，通过 Acemap 获取论文并去重、融合排序。页面对比原关键词多页检索与图谱增强结果，两者采用相同的计划请求次数。

## 环境

Python 3.10 或以上。运行与测试仅使用 Python 标准库，无需安装第三方依赖、配置 API Key 或下载大模型。以下命令均在完整解压后的项目根目录执行。

## 查看与复现

直接打开 `results/index.html` 可查看随包提供的参考结果，无需先运行代码。

重新计算五个示例并生成独立的复现页面：

```sh
python3 src/search.py --demo
python3 src/render.py
```

随后打开 `results/reproduced/index.html`。默认读取保存的真实 Acemap 响应，重新执行扩词、去重和排序，不依赖联网，也不会覆盖参考结果。

| 文件 | 用途 |
|---|---|
| `results/demo.json`、`results/index.html` | 随包提供的参考数据和展示 |
| `results/reproduced/demo.json`、`results/reproduced/index.html` | 复现命令生成的数据和展示，再次运行会更新 |

运行自动检查：

```sh
python3 -m unittest discover -s tests -v
```

预期五项测试通过并显示 `OK`。测试覆盖图谱依据、扩展预算、RL 缩写、单一下位关系、去重、融合计分及输入回退；不用于证明检索相关性提升。

## 交互检索

```sh
python3 src/app.py
```

手动在浏览器访问 `http://127.0.0.1:8765`。程序不会自动打开浏览器；保持终端运行，按 Ctrl+C 停止。下拉框用于查看保存示例，输入框用于自定义关键词。

- **离线复现**：只读取本地响应；缺少所需缓存时明确提示。
- **在线获取（优先缓存）**：复用已有响应，缺失时请求 Acemap 并保存，不保证每次取得最新数据。

命令行检索自定义关键词：

```sh
python3 src/search.py 'action spaces' --mode online
```

默认保存到 `results/reproduced/search.json`。也可指定输出路径：

```sh
python3 src/search.py 'action spaces' --mode online --output results/reproduced/action_spaces.json
python3 src/render.py --input results/reproduced/action_spaces.json --output results/reproduced/action_spaces.html
```

网络需要 HTTP 代理时，可为 `src/app.py` 或 `src/search.py` 添加 `--proxy http://127.0.0.1:7897`，端口按实际环境填写。代理不是离线复现的必要条件。

## 代码结构

| 文件 | 职责 |
|---|---|
| `src/graph.py` | 读取 CSO、归并等价标签、抽取子图；匹配输入并生成有来源依据的扩展计划 |
| `src/search.py` | 调用 Acemap、保存及校验响应缓存；论文去重、加权排名融合、生成等请求预算对照及统计；提供命令行入口 |
| `src/render.py` | 将结果 JSON、模板、样式和交互脚本合成为可独立打开的 HTML |
| `src/app.py` | 提供本地页面与搜索接口，将浏览器请求交给检索程序 |
| `src/web/template.html` | 页面结构、输入控件和提示文字 |
| `src/web/style.css` | 页面布局、颜色、控件高度及窄屏适配 |
| `src/web/app.js` | 示例切换、搜索请求、结果卡片、图谱依据和错误提示的显示 |
| `tests/test_pipeline.py` | 使用隔离的小型测试数据检查关键逻辑，测试数据不参与实验统计 |
| `config.json` | 扩展上限、过滤词、融合权重、每次请求条数和示例查询 |
| `data/rl_subgraph.json` | 子图节点、原始关系、CSV 行号、版本与来源信息 |
| `data/acemap_cache/` | 实际获取的 Acemap 请求信息、原始响应与校验哈希 |
| `MANIFEST.json` | 提交文件的 SHA-256 校验清单 |

执行流程：输入关键词 → `graph.py` 制定扩展计划 → `search.py` 获取数据并计算结果 → `render.py` 或 `app.py` 展示。

## 方法与数据

1. 使用 CSO 3.5，按 `relatedEquivalent` 和 `preferentialEquivalent` 归并等价标签，从强化学习根节点向下抽取子图。原 CSV 共 166,519 条记录；子图含 39 个归并概念和 137 条原始关系（含别名及自关系，不是 137 条独立层级边）。
2. 优先选择等价标签，再选择直接下位主题；下位候选按直接子节点数降序、名称字母序选择，最多三个扩展。宽泛词过滤用于根主题或多个下位候选；单一下位关系不因该词表被排除。未映射或无扩展时保留原词检索。不使用父主题或 contributesTo 扩词。
3. `RL` 从真实标签 `reinforcement learning (rl)` 提取为应用层输入别名，两侧均转为完整名称检索，不新增虚构图谱关系。`action spaces → continuous state` 来自 CSO CSV 第 15548 行。
4. 原词与扩展词分别请求 Acemap，每次最多十条。按 DOI、其次 ID、最后标题与年份去重；同标题不同 DOI 保留。
5. 融合分数为 `sum(weight / (60 + rank))`，原词权重 1、等价词 0.8、下位主题 0.45。同分按记录键排序。原词多页对照使用相同计划请求次数，沿原词结果连续翻页。

**数据来源与许可：**

- CSO 固定版本：[CSO 3.5 CSV](https://cso.kmi.open.ac.uk/download/version-3.5/CSO.3.5.csv.zip)。[关系定义](https://cso.kmi.open.ac.uk/schema/cso)、[许可说明](https://cso.kmi.open.ac.uk/faq)：CC BY 4.0，Computer Science Ontology, Knowledge Media Institute, The Open University; Salatino et al. 本项目进行了子图抽取及别名归并。
- 若需从完整 CSO 重建，将上述压缩包保存为 `data/CSO.3.5.csv.zip`，运行 `python3 src/graph.py`。常规复现不需要下载完整图谱。
- Acemap：[论文搜索接口](https://acemap.info/api/v1/work/search)，参数为 `keyword`、`order=desc`、`page`、`size=10`，User-Agent 为 `AI3602-PilotProject/1.0`。
- 缓存保存完整 URL、参数、UTC 获取时间、原始响应与哈希。结果中的 `sources` 对应缓存文件，DOI/论文 ID 用于记录核验。接口元数据不保证无误，未把 `meta.count` 当成全库真实规模。

## 结果与解释

| 查询 | 增强去重数 | 等预算原词去重数 | 相对对照新增数 |
|---|---:|---:|---:|
| reinforcement learning | 39 | 40 | 28 |
| q-learning | 20 | 20 | 10 |
| hierarchical reinforcement learning | 20 | 20 | 10 |
| partially observable markov decision process | 30 | 30 | 17 |
| reinforcement learning with human feedback | 20 | 20 | 10 |

五个示例均完整成功，离线重算结果与参考 JSON 一致。`ok` 表示完整成功，`partial` 表示部分请求失败；`equal_budget_complete: True` 表示对照请求完整。`enhanced_unique`、`equal_budget_unique`、`new_vs_equal_budget` 对应表中三列。输出中的首页字段是内部统计，页面仍采用多页对照。

新增数仅表示集合差异，不等于相关性或召回率提升。尚无独立人工相关性标注，不宣称排序优于原始检索。图谱与接口元数据可能有噪声；当前结论限于功能完成和可复现。代码与报告使用 AI 辅助完成，并通过实际数据获取、测试和离线重算验证。

## 常见问题

| 情况 | 处理方式 |
|---|---|
| `Address already in use` | 停止之前启动的本项目服务，或运行 `python3 src/app.py --port 8767`，再访问 `http://127.0.0.1:8767` |
| 显示 `Open ...` 后不动 | 正常等待浏览器请求；手动打开显示的地址，保持终端运行 |
| `KeyboardInterrupt` | 按 Ctrl+C 停止服务的提示，需要时重新启动 |
| 页面打不开 | 核对服务是否启动及端口是否一致；使用 `http://`。代理端口不是页面端口 |
| 显示旧页面或旧样式 | 确认使用最新文件；停止并重启服务后刷新。静态展示打开 `results/index.html`，新生成页面打开 `results/reproduced/index.html` |
| 找不到脚本或数据文件 | 完整解压，并从包含 `src`、`data`、`results` 的项目根目录执行 |
| 在线请求超时、403、502 | 检查网络、接口或实际代理配置；可先离线复现已有示例。失败不代表没有论文 |
| 离线缺少缓存 | 选择在线模式获取完整查询及对照响应，或恢复提交包中的缓存目录 |
| 缓存校验失败 | 从原始提交包恢复对应文件，不修改哈希绕过验证 |
| 双击 HTML 无法搜索新词 | 静态文件仅提供已嵌入示例；自定义搜索需启动 `app.py` 并访问本地服务 |
| 在线与离线结果相同 | 在线优先缓存，这是正常行为；重新采集前应备份缓存，结果可能变化 |
| 有论文但无扩展 | 当前仅含强化学习子图；可能未收录、没有可用关系或候选被过滤。在线不会自动扩充图谱；machine learning 上位节点尚未加入 |
| 前十名没有变化 | 原词权重更高，扩展论文可能排在后面；查看结果来源，而非只看前十名 |

复制命令时只保留代码本身；网址应是纯文本，不使用 `[网址](网址)` 的 Markdown 链接形式。自定义输出参数可能覆盖指定文件，保留默认路径即可区分参考结果与复现结果。
