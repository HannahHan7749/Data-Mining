# 分面推荐评测

评测项目的「相近问题的不同方法」推荐。候选来自 CSFCube，研究问题与方法使用项目的 DeepSeek 抽取流程生成。每条查询的四种配置使用同一个候选池。固定快照包含 5 篇查询、454 个共同候选对。

## 评测设计

| 配置 | 筛选与排序 |
| --- | --- |
| 整体文本 | 按论文标题和摘要的 TF-IDF 余弦相似度排序 |
| A 仅背景排序 | 按背景相似度排序 |
| B 加筛选 | 按背景相似度排序，加入背景下限、方法上限及不同方法标签约束 |
| C 完整方案 | 使用 B 的筛选结果，按背景相似度和方法差异度加权排序 |

参数敏感性实验每次只改变背景相似度下限、方法相似度上限或背景排序权重中的一项。基准为 `s ≥ 0.10`、`d < 0.35`、`α = 0.30`。运行时逐查询核对 B 和 C 的推荐顺序与项目后端一致。

人工评分中背景相似度 ≥ 2 且方法相似度 ≤ 1 的候选为正例。严格定义将方法相似度限制为 0。P@5 固定除以 5，Recall@5 按每篇查询的候选池正例计算，nDCG@5 按同一标签衡量命中名次。固定快照上 C 的宏平均 P@5 为 0.36，nDCG@5 为 0.412，平均返回 4.8 篇。五篇查询的结果用于探索性比较。

## 运行

使用 Python 3.13 和 Matplotlib 3.10。已有评测缓存时，将 `facet_pool.csv`、`facet_representations.json`、`facet_protocol.json` 和 `web_short_labels/` 复制到本目录，再从仓库根目录运行：

~~~powershell
python -m pip install matplotlib==3.10.0
python -B -m experiments.facet_evaluation
~~~

输出写到 `outputs/facet_evaluation/`。逐查询和汇总 CSV 分别记录消融和参数扫描，`facet_protocol.json` 记录版本与参数，`figures/` 包含两组评测图的 SVG 和 PNG。默认使用 Windows 微软雅黑，可通过 `--font` 指定简体中文字体文件。

已有评测缓存时，支持在 GitHub ZIP 解压目录中运行。运行记录包含当前代码哈希；Git 工作区另外记录提交号，ZIP 来源记录为 `source_archive`，提交号为 `null`。

## 从源数据生成评测缓存

从项目根目录执行。先用 Git 克隆独立的历史基线，固定抽取与相似度缓存的原始代码；这一步也适用于当前项目由 ZIP 解压的情况。正式评测调用当前版本的推荐后端核对排序。

~~~powershell
git clone --no-checkout https://github.com/HannahHan7749/Data-Mining.git ../Data-Mining-baseline
git -C ../Data-Mining-baseline checkout --detach c8ffae54d159dd79827debd4f870a92ef3fdc68f
git clone https://github.com/iesl/CSFCube.git experiments/facet_evaluation/CSFCube
git -C experiments/facet_evaluation/CSFCube checkout --detach 7ffe012c1d92c470f185fc086086caf5b8e05ef3
python -B -m experiments.facet_evaluation.run_facets score
python -B -m experiments.facet_evaluation.run_web_facets extract
python -B -m experiments.facet_evaluation.run_web_facets evaluate
python -B -m experiments.facet_evaluation
~~~

运行 `extract` 前在当前终端设置 `MODEL_API_KEY`。首次运行会提交 455 篇公开论文的标题和摘要，抽取缓存支持断点续跑。重新调用模型可能生成不同短标签。输入数据、模型缓存和运行结果均保存在本地。 [CSFCube 数据版本](https://github.com/iesl/CSFCube/tree/7ffe012c1d92c470f185fc086086caf5b8e05ef3)
