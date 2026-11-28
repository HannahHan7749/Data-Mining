# A：功能与交付状态

核对日期：2026-11-28。按 TEAM.md 中「A：搜索与功能完善」核对仓库当前实现，不表示这些代码均由 A 编写。动态领域采集、领域质量整理和页面设计仍按各自分工协作。

## 当前结论

核心功能工程已实现；同预算检索对照、分面消融、清单消融均有离线脚本与结果。独立效果评价、展示案例的最终选择和 Poster 方法／结果文案仍未完成，因此不能把 A 的全部交付标为完成。

| A 的任务 | 状态 | 对应实现与范围 |
| --- | --- | --- |
| CSO 扩词与检索融合 | 已实现 | backend/graph_search.py、acemap_search.py；等价词、直接下位词、来源证据、稳定 ID 去重和 RRF 融合 |
| 同预算关键词对照与概念重排 | 已实现 | backend/search_enhancements.py、experiments/run.py；删除扩词后的请求预算用于原词后续页，缓存缺失的运行单列 |
| 问题／方法／应用分面推荐 | 已实现 | backend/facet_search.py；全文相似、同问题其他方法、同方法其他应用，规范化别名、差异约束和证据解释 |
| 模型抽取与结果复用 | 已实现，数据仍有缺口 | backend/extract_facets.py；批量／单篇调用、原文证据匹配、缓存、错误提示；新增论文不会自动全部抽取 |
| 论文搜索入口 | 已实现 | backend/paper_search.py；标题、作者、DOI；前端已有论文模式与论文库标题过滤 |
| 其他有用功能 | 已实现 | 近五年查询规则、作者一／两跳探索、当前话题下兼顾相关性、多样性、概念与子分支覆盖的阅读清单 |
| 自动回归检查 | 已实现并运行 | tests/；包括并发保存、分面请求去重及慢模型调用期间其他写入可继续 |
| 对照与消融 | 已运行，属于内部诊断 | experiments/results/；检索、分面、清单；本次补充 no_branch、根／分支／叶子话题案例 |
| 独立效果评价 | 未完成，需与 B 协作 | 目前无独立人工相关性标签，不能报告 Precision／nDCG 提升；后续计划见 NEXT_PHASE_PLAN.md |
| 展示交付 | 部分完成 | 已有 SVG、CSV、具体种子及证据；A 仍需与 B、C 共同选案例并完成方法／结果文案和 AI 使用说明 |

## 本次已修复

- 采集只提交更新的论文；在保存锁内与最新记录合并来源和检索命中，避免旧记录用空摘要覆盖已补好的摘要。
- 模型分析使用每篇论文独立的跨进程锁；网络等待不持有公共分面文件写锁。保存时重新读取最新记录，保留其他论文刚写入的结果。同一篇论文的重复请求复用前一请求结果。
- 不同文件不再共用一把线程锁；Windows 对长时间持锁采用等待重试，避免另一进程模型分析超过十秒时提前报锁错误。
- 清单实验加入直接子分支映射和 no_branch 消融；补充当前页面默认查询下的根／分支／叶子话题案例。叶子话题统一使用相关性策略，不把叶子案例混入分支覆盖均值。

## 实验材料

本次验证：37 项自动测试通过；临时本地 HTTP 服务的 22 次 GET 请求通过；用冻结输入复跑后，10 份 CSV／JSON／SVG 结果逐字节一致。未调用外部 API。Windows 已实跑；macOS 未在本机实跑。

- experiments/results/A_REPORT.md：本次数据、设置、数值、解释范围。
- search_ablation.csv：同预算检索与重排对照；Pilot 缓存范围限强化学习。
- facet_ablation.csv、cases.json：两个预置领域的分面对照及具体推荐证据。
- coverage_ablation.csv：两个预置领域各六条查询的清单消融。
- topic_coverage_ablation.csv：根话题与最多各三个有摘要的分支／叶子话题；记录策略、候选数和分支覆盖数。
- poster_*.svg：可交给 C 排版的图，其中 poster_topic_coverage.svg 为本次新增。
- snapshot/、manifest.json：冻结输入、代码／缓存哈希、种子及参数。新领域尚未纳入这组正式对照。

实验中的概念覆盖、标签相似度是内部诊断量。分支奖励是否有帮助需同时看相关性、重复度和具体结果，不能仅凭覆盖数认定整体效果更好。

## 还需要什么

1. 与 B 确定展示使用的领域及论文快照，按需补充新增论文分面。无需为了完成工程而处理所有新领域，也不要无差别重复调用 API；页面可逐篇分析。
2. 按 NEXT_PHASE_PLAN.md，与 B 共同完成选定范围的独立评价；A 负责将判断接入对照结果和整理失败案例。此项尚未开展，不能用程序自动生成的概念命中代替人工判断。
3. 与 C 选出能清楚说明「同问题异方法」或「同方法异应用」的真实例子，再加入清单案例，完成展示材料。A 提供方法、参数、结果解释，C 负责结合界面排版。

## 本地复跑（VS Code PowerShell）

```powershell
Set-Location 'D:\1thisterm\数据挖掘\OpenProject\Data-Mining'
& 'D:\anaconda2\python.exe' -B -m unittest discover -s tests -q
# 全部离线，不调用模型或论文 API
& 'D:\anaconda2\python.exe' -B -m experiments.run
# 同一冻结输入复跑，结果放在忽略目录，不覆盖展示材料
& 'D:\anaconda2\python.exe' -B -m experiments.run --snapshot experiments/results/snapshot --output outputs/reproduced
# 打开程序后访问 http://127.0.0.1:8766
& 'D:\anaconda2\python.exe' -B run.py
```

macOS/Linux 可将 Python 命令换为本机的 python3，项目路径换为本机克隆目录。上述检查和实验不需要 GPU、模型 Key 或外网；页面在线采集和模型抽取分别需要对应服务可用。
