# 跨方向导览实验

比较仅相关性、去掉分支奖励和完整导览三种策略，记录阅读清单从第 1 篇到第 10 篇的累计分支覆盖，并计算主题相关性与论文间相似度。

## 环境与运行

使用 Python 3.10+ 和 Matplotlib：

```sh
python -m pip install matplotlib
```

在仓库根目录运行以下命令，结果保存到各自的新目录：

```sh
# 用冻结论文输入复现两个根话题案例
python experiments/guide/run_guide_experiment.py --snapshot experiments/guide/results/guide-experiment-20261130 --output outputs/guide/root

# 检查冻结输入中强化学习、数据挖掘的全部非叶子话题
python experiments/guide/check_branch_reward.py --output outputs/guide/audit

# 生成聚类案例的覆盖曲线和相似度图
python experiments/guide/plot_clustering_guide_case.py --audit outputs/guide/audit --output outputs/guide/clustering
```

`--output` 指定一个新目录。根话题脚本省略 `--snapshot` 时读取当前论文库；批量检查和聚类脚本通过 `--source` 指定含规范化论文快照的目录。绘图在 Windows 使用微软雅黑，在其他系统使用 Noto Sans CJK SC 等中文字体。

支持下载 GitHub ZIP 后解压运行。实验记录始终保存源文件哈希；从 Git 工作区运行时还记录提交号，从 ZIP 运行时记录来源类型为 `source_archive`，提交号为 `null`。

## 策略与指标

- **仅相关性**：按查询与论文标题、摘要的 TF-IDF 余弦相似度排序。
- **去掉分支奖励**：使用完整导览的候选预筛、相关性、重复惩罚和概念奖励，将分支奖励权重设为 0。
- **完整导览**：保留正相关且达到最高主题相似度 35% 的候选，以 `0.65r − 0.25重复度 + 0.10min(新增概念数, 2) + 0.15min(新增分支数, 1)` 逐篇贪心选择，预算为 10 篇。

每种策略生成一次有序清单，累计覆盖曲线使用该清单的实际前缀。覆盖统计 CSO 直接下位分支，同一论文可覆盖多个分支。主题相关性为查询与入选论文的平均余弦相似度；论文间相似度为入选论文两两余弦相似度的均值。

批量检查遍历两个领域的非叶子话题，纳入至少有 10 篇摘要、至少 2 个可覆盖分支且共同预筛后可返回 10 篇的话题。聚类案例选自这次批量检查；其选择过程及全体汇总保存在运行记录中。

## 数据与结果

`results/guide-experiment-20261130/` 保存两个根话题的冻结输入、逐篇选择、覆盖曲线、指标和图表。输入中强化学习有 313 篇论文、276 篇摘要，数据挖掘有 207 篇论文、176 篇摘要。`source/` 保存当次算法代码和 CSO 数据，`manifest.json` 记录哈希和运行版本。

`results/branch-reward-audit-20261130/` 保存批量检查的汇总、逐话题结果、排除记录及聚类案例图表。脚本运行时核对排序、表示、话题映射与 CSO 数据的哈希；新结果写入 `--output` 指定的目录。

主要文件包括：

- `*-snapshot.json`：规范化论文、话题树、分支映射和查询。
- `guide_curves.csv`、`guide_quality.csv`：各前缀和完整清单的指标。
- `guide_selections.csv`／`selections.json`：论文 ID、入选顺序与评分分量。
- `branch_reward_cases.csv`、`excluded_cases.csv`、`summary.json`：批量检查结果。
- `*.svg`、`*.png`：覆盖曲线与相似度图。

历史图文件保留生成时的 `07-reading-guide` 命名。
