export function renderMap(element, data, {onSelect, papers = [], selectedId = '', highlightedIds = [], visibleIds = null} = {}) {
  element.replaceChildren();
  if (!data.points?.length) {
    element.textContent = '当前领域尚无论文地图。先按 README 获取真实论文。';
    return;
  }
  const byId = new Map(papers.map(p => [p.paper_id, p]));
  const highlighted = new Set(highlightedIds);
  const canvas = document.createElement('div');
  canvas.className = 'map-canvas';
  let shown = 0;
  // Keep the plot visible even if the browser still has an older stylesheet.
  canvas.style.position = 'relative';
  canvas.style.height = '360px';
  canvas.style.width = '100%';
  canvas.style.overflow = 'hidden';
  canvas.style.background = 'linear-gradient(145deg, #f4f9fd, #ecf4fa)';
  for (const point of data.points) {
    if (visibleIds && !visibleIds.has(point.paper_id)) continue;
    const paper = byId.get(point.paper_id);
    if (!paper) continue;
    shown += 1;
    const dot = document.createElement('button');
    dot.className = 'map-dot';
    dot.style.position = 'absolute';
    dot.style.width = '11px';
    dot.style.height = '11px';
    dot.style.padding = '0';
    dot.style.borderRadius = '50%';
    dot.style.background = '#5d80ab';
    dot.style.transform = 'translate(-50%, -50%)';
    if (point.paper_id === selectedId) dot.classList.add('seed-dot');
    if (highlighted.has(point.paper_id)) dot.classList.add('highlight-dot');
    if (point.paper_id === selectedId) {
      dot.style.background = '#dc7745';
      dot.style.width = dot.style.height = '17px';
      dot.style.zIndex = '3';
    } else if (highlighted.has(point.paper_id)) {
      dot.style.background = '#348b72';
      dot.style.width = dot.style.height = '15px';
      dot.style.zIndex = '2';
    }
    dot.style.left = `${5 + 90 * point.x}%`;
    dot.style.top = `${5 + 90 * point.y}%`;
    dot.title = `${paper.title}\n${point.concept_id || '未映射概念'}`;
    dot.setAttribute('aria-label', paper.title);
    dot.addEventListener('click', () => onSelect(point.paper_id));
    canvas.append(dot);
  }
  element.append(canvas);
  const caption = document.createElement('small');
  caption.textContent = `显示 ${shown} / ${data.points.length} 篇 · ${data.method || '固定坐标'}；橙色为当前论文，绿色为推荐`;
  element.append(caption);
}
