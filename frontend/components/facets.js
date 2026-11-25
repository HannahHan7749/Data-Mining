// C: use the same renderer for seed and candidate when adding comparison UI.
export function renderFacets(element, data) {
  element.replaceChildren();
  if (data.status !== "ready") {
    element.textContent = "这篇论文尚无分面数据，待 A 完成离线抽取。";
    return;
  }
  for (const [key, label] of [["problems", "研究问题"], ["methods", "主要方法"]]) {
    const heading = document.createElement("strong");
    heading.textContent = label;
    element.append(heading);
    if (!(data[key] || []).length) {
      const missing = document.createElement("p");
      missing.textContent = "摘要未提供。";
      element.append(missing);
    }
    for (const facet of data[key] || []) {
      const entry = document.createElement("div");
      entry.className = "facet";
      const text = document.createElement("div");
      text.textContent = facet.label;
      const evidence = document.createElement("blockquote");
      evidence.textContent = facet.evidence;
      entry.append(text, evidence);
      element.append(entry);
    }
  }
}
