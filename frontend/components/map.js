// C: render B's coordinates here, then add point clicks and highlighting.
export function renderMap(element, data, { onSelect, papers } = {}) {
  element.textContent = data.message || `已收到 ${data.points.length} 个坐标，待实现地图渲染。`;
  // data.points: [{paper_id, x, y, concept_id}]
  // Call onSelect(paper_id) on click. Use papers to look up titles.
}
