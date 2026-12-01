# 对照与消融实验

## 运行

`run.py` 使用本地缓存和论文快照，对检索、分面推荐和跨方向导览进行离线对照与消融。

在仓库根目录运行：

```sh
python -m experiments.run
# 指定输入快照与输出目录
python -m experiments.run --snapshot experiments/results/snapshot --output outputs/reproduced
```

默认结果保存到 `outputs/diagnostics/`（Git 忽略）。`--snapshot` 指定输入快照，`--output` 指定结果目录，`--seeds` 设置每个领域的分面查询种子数，默认 12。

## 实验设置与指标

- **检索对照**：在相同请求预算下，比较原词多页、等价词扩展、下位词扩展、扩词融合和完整重排；统计候选数、返回篇数、结果重叠和 CSO 概念命中。
- **分面对照**：按论文 ID 的 SHA256 排序选择三分面完整的种子，比较整体文本、目标分面排序、差异加权和完整方案；统计目标与差异维度的标签相似度、相同差异标签条目数和返回篇数。
- **导览消融**：比较纯相关性、去掉概念奖励、去掉去重复项、去掉分支奖励和完整方案；统计概念与直接下位分支覆盖、主题相关性和论文间相似度。根话题、分支和叶子话题分别记录范围与策略。

分面变体 `target_only` 使用 s 下限与 s 排序；`difference_score_only` 使用 s 下限与加权排序；`full` 使用 s 下限、差异约束与加权排序。阈值从 `backend/facet_search.py` 读取并写入运行记录。

## 输出文件

- `snapshot/`：本次运行的论文、分面与配置输入。
- `manifest.json`：输入与代码哈希、种子 ID、参数和数据统计。
- `*_ablation.csv`：各查询与各变体的逐条结果。
- `cases.json`：分面比较实例及对应证据。
- `summary.json`、`REPORT.md`：汇总指标与实验报告。
- `poster_search.svg`、`poster_facets.svg`、`poster_coverage.svg`、`poster_topic_coverage.svg`：检索、分面与导览的汇总图。

## 分面推荐评测

使用 CSFCube 人工评分评估项目的「相近问题的不同方法」推荐，包含分面消融和参数敏感性实验。准备评测缓存后，从仓库根目录运行 `python -m experiments.facet_evaluation`，结果保存在 `outputs/facet_evaluation/`。数据准备、指标定义与运行步骤见 [分面推荐评测](facet_evaluation/README.md)。

## 跨方向导览评测

比较仅相关性、去掉分支奖励和完整导览，统计累计分支覆盖、平均主题相似度和论文间相似度。包含两个根话题对照、非叶子话题批量检查和聚类案例，提供冻结输入、逐条结果及绘图脚本。运行命令见 [导览实验](guide/README.md)，新结果保存到 `outputs/guide/` 下各命令指定的目录。

## 历史归档

`results/ARCHIVED_REPORT.md`、同目录 CSV／SVG／JSON 及 `snapshot/` 保存早期实验的输入、参数和结果，运行版本通过 `manifest.json` 中的代码哈希记录。当前运行结果使用独立输出目录保存。
