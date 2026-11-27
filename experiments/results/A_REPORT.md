# A：对照与消融实验结果

本次实验全部离线运行，没有调用模型或论文 API。输入数据副本、哈希、种子与参数见 snapshot/ 和 manifest.json。

## 数据

| 领域 | 论文 | 有摘要 | 已有模型分面 |
|---|---:|---:|---:|
| reinforcement_learning | 273 | 244 | 244 |
| data_mining | 132 | 115 | 115 |

## 实验设置

1. 检索：5 个固定缓存查询；各消融使用完整方案的同一请求预算，删掉的扩词请求用原词后续页补足。比较原词、仅等价词、仅下位词、扩词无重排、完整方案。
2. 分面：每领域取 SHA256(paper_id) 排序前 N 篇三分面完整论文作种子；所有变体在同一完整分面候选池内运行。比较全文、仅目标分面、差异打分、差异打分加排除规则。
3. 清单：两个领域各 6 个固定查询；同一论文池、同一 K=10，分别去掉去重复项、概念覆盖项，以及同时去掉两项。

## 均值汇总

| 指标 | 变体 | 均值 |
|---|---|---:|
| search_concept_hit | keyword_only | 0.86 |
| search_concept_hit | aliases_only | 0.78 |
| search_concept_hit | children_only | 0.86 |
| search_concept_hit | expansion_no_rerank | 0.78 |
| search_concept_hit | full | 0.92 |
| facet_alternative_similarity | whole_text | 0.071331 |
| facet_alternative_similarity | target_only | 0.049727 |
| facet_alternative_similarity | difference_score_only | 0.048647 |
| facet_alternative_similarity | full | 0.048647 |
| facet_target_similarity | whole_text | 0.075661 |
| facet_target_similarity | target_only | 0.325089 |
| facet_target_similarity | difference_score_only | 0.325089 |
| facet_target_similarity | full | 0.325089 |
| facet_return_count | whole_text | 5 |
| facet_return_count | target_only | 2.6875 |
| facet_return_count | difference_score_only | 2.6875 |
| facet_return_count | full | 2.6875 |
| coverage_concepts | relevance_only | 11.416667 |
| coverage_concepts | no_coverage | 11.75 |
| coverage_concepts | no_diversity | 22.583333 |
| coverage_concepts | full | 23 |
| coverage_redundancy | relevance_only | 0.131452 |
| coverage_redundancy | no_coverage | 0.11446 |
| coverage_redundancy | no_diversity | 0.109649 |
| coverage_redundancy | full | 0.104733 |
| coverage_relevance | relevance_only | 0.190734 |
| coverage_relevance | no_coverage | 0.187293 |
| coverage_relevance | no_diversity | 0.141991 |
| coverage_relevance | full | 0.136494 |

完整分面方案返回的标准化相同另一分面条目数：0。缓存不完整的检索运行：0，已从检索汇总中排除。

## 主要发现

1. 检索：与同等预算的纯关键词检索相比，图谱扩词平均为每条查询的前 10 名带来约 2 篇关键词检索遗漏的下位主题论文；概念重排把前 10 名概念命中率从 0.86 提高到 0.92。仅等价词扩词时命中率降至 0.78，说明缩写／复数形式的扩词以精度为代价换覆盖，重排是恢复精度的关键步骤。
2. 分面：分面约束把目标分面相似度从 0.076 提高到 0.325，同时把另一分面相似度从 0.071 压低到 0.049；标准化后的相同方法／应用条目数为 0。返回数量从固定 5 篇降到约 2.69 篇，是差异约束淘汰不满足条件候选的直接结果。
3. 清单：概念覆盖与去重使前 10 名覆盖的 CSO 概念数从 11.4 提高到 23.0，论文间平均相似度从 0.131 降到 0.105；相关性从 0.191 降到 0.136，是以相关性为代价换覆盖与多样性的明确权衡。

## 结果怎么解释

- 这些结果衡量实际候选、排序和标签行为。没有独立人工相关性标注，不能据此宣称 Precision、Recall 或 nDCG 提升。
- 目标相似度、另一分面相似度与图谱命中率使用了算法本身的表示／标签，是内部诊断量，不是独立效果评价。
- 相同标签过滤后的零违规是功能约束检查；不同措辞仍可能表示相同方法，近似规则也可能排除有细微差别的方法。
- 覆盖数是 CSO 短语映射计数，可能包含层级重复；必须连同相关性和论文间相似度一起看，不能只挑覆盖数。
- 短摘要、概念词歧义、跨领域噪声、缺失分面会影响结果。cases.json 保留可追查的种子、推荐、标签和原文证据。

## Poster 可用材料

- poster_search.svg：扩词与重排的机制对照图。
- poster_facets.svg：分面消融图；建议结合 cases.json 的具体问题／方法变化案例。
- poster_coverage.svg：清单消融图；同时报告 coverage_ablation.csv 的相关性、去重复量。
- 建议标题使用‘系统行为对照与消融 / System behavior and ablations’，不写‘准确率提升’。

## 复跑

```sh
python -m experiments.run
# 使用已冻结的同一批输入复跑
python -m experiments.run --snapshot experiments/results/snapshot --output outputs/reproduced
```
