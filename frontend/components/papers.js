// C: list/cards. The initial version displays real pilot data.
export function renderPapers(element, papers, onSelect, selectedId = "") {
  element.replaceChildren();
  if (!papers.length) {
    element.textContent = "当前没有匹配论文。";
    return;
  }
  for (const paper of papers) {
    const card = document.createElement("article");
    card.className = "paper";
    const title = document.createElement("h3");
    title.textContent = paper.title;
    const meta = document.createElement("p");
    meta.textContent = `${paper.year || "年份未提供"} · ${paper.has_abstract ? "有摘要" : "无摘要"}`;
    const button = document.createElement("button");
    button.textContent = paper.paper_id === selectedId ? "当前种子" : "选为种子";
    if (paper.paper_id === selectedId) button.className = "selected";
    button.addEventListener("click", () => onSelect(paper.paper_id));
    card.append(title, meta, button);
    element.append(card);
  }
}
