"""Plot ranking-sensitive diagnostics from the verified webpage experiment."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

from tune_web_facets import ROOT, TUNED_RESULTS, read_pools

OUTPUT = ROOT / "poster-figures" / "web-short-labels" / "ranking"
SIZE = (178 / 25.4, 63 / 25.4)


def style_axis(ax):
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#d8e5e6", linewidth=0.6)
    ax.spines[:].set_visible(False)
    ax.tick_params(axis="both", length=0, pad=4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/msyh.ttc"),
                        help="Path to a font with Simplified Chinese glyphs.")
    font = parser.parse_args().font
    font_manager.fontManager.addfont(font)
    family = font_manager.FontProperties(fname=font).get_name()
    plt.rcParams.update({"font.family": family, "font.size": 9, "svg.fonttype": "path"})
    pools = read_pools()
    positives = {q: {r["paper_id"] for r in rows if r["background_rating"] >= 2 and r["method_rating"] <= 1}
                 for q, rows in pools.items()}
    discounts = [1 / math.log2(i + 2) for i in range(5)]

    def read(filename):
        with (TUNED_RESULTS / filename).open(encoding="utf-8", newline="") as stream:
            rows = [r for r in csv.DictReader(stream) if r["label_definition"] == "main"]
        for r in rows:
            relevant = positives[r["query_id"]]
            values = [pid in relevant for pid in r["returned_ids"].split()]
            assert sum(values) / 5 == float(r["p_at_5"])
            r["ndcg"] = sum(v * d for v, d in zip(values, discounts)) / sum(discounts[:len(relevant)])
        return rows

    def means(rows, name):
        return mean(float(r[name]) for r in rows)

    def save(fig, name):
        OUTPUT.mkdir(parents=True, exist_ok=True)
        for suffix in ("svg", "png"):
            fig.savefig(OUTPUT / f"{name}.{suffix}", dpi=350)
        plt.close(fig)

    ablation = read("facet_ablation.csv")
    fig, axes = plt.subplots(1, 3, figsize=SIZE)
    fig.subplots_adjust(left=.07, right=.98, bottom=.23, top=.78, wspace=.34)
    methods = ("overall", "A", "B", "C")
    colors = ("#a6b4b9", "#8eb9c7", "#397a9b", "#167668")
    for ax, field, title, digits in zip(
        axes, ("p_at_5", "ndcg", "returned_count"),
        ("宏平均 P@5", "宏平均 nDCG@5", "平均返回篇数"), (2, 3, 1), strict=True
    ):
        groups = [[r for r in ablation if r["configuration"] == m] for m in methods]
        values = [means(g, field) for g in groups]
        style_axis(ax)
        ax.bar(range(4), values, color=colors)
        for i, value in enumerate(values):
            if field == "p_at_5":
                ax.scatter([i + dx for dx in (-.24, -.12, 0, .12, .24)],
                           [float(r[field]) for r in groups[i]], s=12, facecolor="white",
                           edgecolor="#213638", linewidth=.6, zorder=3, clip_on=False)
                ax.text(i, value / 3, f"{value:.2f}", ha="center", va="center", size=8,
                        color="white" if i >= 2 else "#213638", weight="bold")
            else:
                ax.annotate(f"{value:.{digits}f}", (i, value), xytext=(0, 3), textcoords="offset points",
                            ha="center", size=8)
        ax.set_ylim(-.025 if field == "p_at_5" else 0,
                    {"p_at_5": .9, "ndcg": .5, "returned_count": 5.9}[field])
        ax.set_xticks(range(4), ("整体", "A", "B", "C"))
        ax.set_title(title, loc="left", pad=9)
    fig.text(.07, .045, "空心圆为单篇查询 P@5（n＝5） · 454 个候选对 · 整体为标题＋摘要基线", size=8)
    save(fig, "05-facet-ablation")

    sensitivity = read("facet_sensitivity.csv")
    fig, axes = plt.subplots(1, 3, figsize=SIZE, sharey=True)
    fig.subplots_adjust(left=.07, right=.985, bottom=.36, top=.70, wspace=.24)
    defaults = json.loads((TUNED_RESULTS / "facet_protocol.json").read_text(encoding="utf-8"))["default"]
    configurations = (("s_min", "背景相似度下限", defaults["s_min"]),
                      ("d_max", "方法相似度上限", defaults["d_max"]), ("alpha", "排序权重 α", defaults["alpha"]))
    for ax, (parameter, title, default) in zip(axes, configurations, strict=True):
        values = sorted({float(r["value"]) for r in sensitivity if r["parameter"] == parameter})
        groups = [[r for r in sensitivity if r["parameter"] == parameter and float(r["value"]) == v] for v in values]
        style_axis(ax)
        ax.set_title(title, loc="left", pad=8)
        ax.axvline(values.index(default), color="#b4c7c8", linewidth=.85, linestyle="--")
        ax.plot(range(len(values)), [means(g, "p_at_5") for g in groups], "o-", ms=3.7, color="#397a9b", label="P@5")
        ax.plot(range(len(values)), [means(g, "ndcg") for g in groups], "s-", ms=3.4, color="#167668", label="nDCG@5")
        ax.set_xticks(range(len(values)), [f"{v:.2f}" for v in values], fontsize=7.8)
        ax.set_ylim(0, .50)
        ax.set_yticks([0, .2, .4])
        box = ax.get_position()
        xmin, xmax = ax.get_xlim()
        fig.add_artist(Rectangle((box.x0, .10), box.width, .09, transform=fig.transFigure,
                                 facecolor="#edf5f4", edgecolor="none", zorder=0))
        for index, (value, group) in enumerate(zip(values, groups, strict=True)):
            x = box.x0 + box.width * (index - xmin) / (xmax - xmin)
            fig.text(x, .145, f"{means(group, 'returned_count'):.1f}", ha="center", va="center",
                     size=8, color="#167668" if value == default else "#213638",
                     weight="bold" if value == default else "normal")
    fig.legend(*axes[0].get_legend_handles_labels(), ncol=2, loc="upper left", frameon=False,
               bbox_to_anchor=(.057, .99))
    fig.text(.07, .22, "平均返回篇数（与上方参数对应）", size=8)
    fig.text(.07, .025, "每次只改变一个参数 · 测试点等距排列 · 虚线为本地网页默认值 · 5 篇查询", size=8)
    save(fig, "06-facet-sensitivity")


if __name__ == "__main__":
    main()
