# 海报最终版图 5、图 6

本目录复现海报最终版的分面消融与参数敏感性实验。使用网页同款 DeepSeek 短标签、CSFCube 的 5 篇查询和 454 个共同候选对。完整方案的背景相似度下限为 0.10，方法相似度须低于 0.35，背景排序权重 α 为 0.30。

- 图 5 展示整体文本、A（仅按背景排序）、B（加筛选）、C（加差异奖励）的 P@5、nDCG@5 和平均返回篇数。散点为逐查询 P@5。
- 图 6 每次只改变一个参数，展示 P@5、nDCG@5 和平均返回篇数。测试值等距排列，虚线标出最终版网页参数。

P@5 始终按 5 个位置计算。nDCG@5 使用相同的人工二值标签，并按每篇查询的理想前五名归一化。实验脚本逐查询核对 B 和 C 的推荐顺序与网页后端一致。

## 用已有缓存复现原图

将原实验目录的 `facet_pool.csv`、`facet_representations.json`、`facet_protocol.json` 和 `web_short_labels/` 复制到本目录后运行：

~~~powershell
Set-Location experiments/poster_facets
python -B tune_web_facets.py --report-selected
python -B plot_ranking_diagnostics.py
~~~

两张图的 SVG 和 PNG 在 `poster-figures/web-short-labels/ranking/`，逐查询明细在 `web_short_labels/tuned/`。绘图使用 Matplotlib 3.10 和微软雅黑，可通过 `--font` 指定其他简体中文字体。

## 从公开数据重跑

从仓库根目录执行。历史工作树固定最初的抽取及打分代码。生成最终版结果时，脚本调用当前仓库的推荐后端验证排序。

~~~powershell
git worktree add --detach ../Data-Mining-baseline c8ffae54d159dd79827debd4f870a92ef3fdc68f
git clone https://github.com/iesl/CSFCube.git experiments/poster_facets/CSFCube
git -C experiments/poster_facets/CSFCube checkout --detach 7ffe012c1d92c470f185fc086086caf5b8e05ef3
python -m pip install matplotlib==3.10.0
Set-Location experiments/poster_facets
python -B run_facets.py score
python -B run_web_facets.py extract
python -B run_web_facets.py evaluate
python -B tune_web_facets.py --report-selected
python -B plot_ranking_diagnostics.py
~~~

使用 Python 3.13。执行 `extract` 前在同一终端设置 `MODEL_API_KEY`。首次运行会提交 455 篇公开论文的标题和摘要，抽取缓存支持断点续跑。重新调用模型可能得到不同短标签。仓库忽略数据、模型缓存和生成物。 [CSFCube 数据版本](https://github.com/iesl/CSFCube/tree/7ffe012c1d92c470f185fc086086caf5b8e05ef3)
