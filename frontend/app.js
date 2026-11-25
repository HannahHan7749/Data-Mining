import { api } from "./api.js";
import { renderMap } from "./components/map.js";
import { renderPapers } from "./components/papers.js";
import { renderFacets } from "./components/facets.js";

const $ = (id) => document.getElementById(id);
const state = { papers: [], selectedId: "", query: "" };

function showList() {
  const query = state.query.toLowerCase();
  const papers = state.papers.filter((p) => `${p.title} ${p.abstract}`.toLowerCase().includes(query));
  $("list-count").textContent = `(${papers.length})`;
  renderPapers($("papers"), papers, selectPaper, state.selectedId);
}

async function selectPaper(paperId) {
  state.selectedId = paperId;
  $("seed").textContent = state.papers.find((p) => p.paper_id === paperId).title;
  document.querySelectorAll("[data-mode]").forEach((button) => button.disabled = false);
  $("facets").textContent = "读取分面……";
  showList();
  try {
    const data = await api.facets(paperId);
    if (state.selectedId === paperId) renderFacets($("facets"), data);
  } catch (error) {
    $("notice").textContent = error.message;
  }
}

async function recommend(mode) {
  try {
    const data = await api.recommendations({ mode, seed_id: state.selectedId, query: $("query").value.trim() });
    $("notice").textContent = data.message || `推荐结果：${data.items.length} 篇`;
    const byId = new Map(state.papers.map((paper) => [paper.paper_id, paper]));
    const papers = data.items.map((item) => byId.get(item.paper_id)).filter(Boolean);
    if (data.status === "not_implemented") {
      $("recommendations").textContent = data.message;
    } else {
      renderPapers($("recommendations"), papers, selectPaper, state.selectedId);
    }
    // C: update map highlights from data.items when the map is implemented.
  } catch (error) {
    $("notice").textContent = error.message;
  }
}

$("filter").addEventListener("click", () => {
  state.query = $("query").value.trim();
  showList();
});
$("query").addEventListener("keydown", (event) => { if (event.key === "Enter") $("filter").click(); });
$("coverage").addEventListener("click", () => recommend("coverage"));
document.querySelectorAll("[data-mode]").forEach((button) => button.addEventListener("click", () => recommend(button.dataset.mode)));

try {
  const [data, map] = await Promise.all([api.papers(), api.map()]);
  state.papers = data.papers;
  $("summary").textContent = `已读取 ${data.total} 篇 pilot 真实论文，其中 ${data.with_abstract} 篇有摘要。`;
  showList();
  renderMap($("map"), map, { onSelect: selectPaper, papers: state.papers });
} catch (error) {
  $("summary").textContent = `加载失败：${error.message}`;
}
