# 分支奖励跨话题检查

使用根话题实验的同一份冻结输入，遍历强化学习与数据挖掘全部 145 个非叶子话题。按至少 10 篇摘要、至少 2 个可覆盖直接分支、共同相关性预筛后可返回 10 篇的规则纳入 9 个话题；其余 136 个话题及排除原因记录在 excluded_cases.csv。

检查将 branch_weight 分别设为 0 和 0.15，其他候选、查询、预算、预筛、重复惩罚与概念奖励保持相同。

| 话题 | 无分支奖励，k=10 覆盖 | 有分支奖励，k=10 覆盖 |
| --- | ---: | ---: |
| partially observable markov decision process | 2 | 2 |
| q-learning | 3 | 3 |
| reinforcement learning | 18 | 18 |
| association rule | 6 | 6 |
| classification | 3 | 3 |
| classifier | 4 | 4 |
| clustering | 9 | 10 |
| data mining | 11 | 11 |
| dna 16s | 3 | 3 |

9 个话题中最终覆盖增加 1 例、持平 8 例，平均覆盖由 6.556 到 6.667。3 个话题的选文顺序相同，6 个话题的顺序或选文发生变化。根话题与子话题共享部分论文。

聚类展示案例选自上述批量检查。其完整导览累计覆盖为 [2,3,4,6,7,8,9,10,10,10]，无分支奖励为 [2,2,3,4,4,6,6,7,9,9]。完整导览在第 5 篇覆盖 7 个分支，无分支奖励覆盖 4 个分支；第 10 篇分别覆盖 10 和 9 个分支。

branch_reward_cases.csv 保存逐话题结果，selections.json 保存选文和前缀，summary.json 保存汇总，clustering-case/ 保存聚类案例的指标、图表和选择记录。

运行命令与指标定义见 [导览实验说明](../../README.md)。
