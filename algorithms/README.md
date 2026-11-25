# 算法代码

- `embeddings.py`：标准库 TF-IDF 文本表示与余弦相似度，供地图和检索复用。
- `map_layout.py`：将当前论文池确定性投影到二维；位置仅供浏览，不能直接解释为精确主题距离。
- `ranking.py`：根据相关性、去重复与 CSO 概念覆盖选择阅读清单。

这些模块由本地服务调用，网页绘图在 `frontend/components/map.js`。方法解释和后续评价计划见 [当前方案](../docs/PROJECT.md)。
