const views = new WeakMap();
const NS = 'http://www.w3.org/2000/svg';
const modeLabels = {overall: '整体相近', other_methods: '同问题的其他解法',
  other_applications: '同方法的其他应用', author_hops: '同作者及合作者的工作'};

export function renderMap(element, data, {onSelect, papers = [], selectedId = '', highlightedIds = [],
  visibleIds = null, mode = ''} = {}) {
  const activeId = element.contains(document.activeElement) ? document.activeElement.dataset.paperId : null;
  const previous = views.get(element);
  previous?.controller.abort();
  const model = {data, view: previous?.data === data ? {...previous.view} : {x: 0, y: 0, w: 1000, h: 600},
    expanded: previous?.data === data && previous.expanded, controller: new AbortController()};
  views.set(element, model);
  const signal = model.controller.signal;
  element.replaceChildren();
  element.classList.toggle('map-expanded', model.expanded);
  if (!data.points?.length) {
    element.textContent = '当前领域没有可绘制的论文。';
    return;
  }
  const byId = new Map(papers.map(p => [p.paper_id, p]));
  const highlighted = new Set(highlightedIds);
  const points = data.points.filter(p => byId.has(p.paper_id) &&
    (!visibleIds || visibleIds.has(p.paper_id) || highlighted.has(p.paper_id) || p.paper_id === selectedId));
  if (!points.length) {
    element.classList.remove('map-expanded');
    element.textContent = '当前筛选范围没有可显示的论文。';
    return;
  }
  const byPoint = new Map(points.map(p => [p.paper_id, p]));
  const toolbar = document.createElement('div'); toolbar.className = 'map-tools';
  const status = document.createElement('span'); status.className = 'map-zoom';
  const canvas = document.createElement('div'); canvas.className = 'map-canvas';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('aria-label', '论文研究地图。可拖动或缩放，方向键浏览论文点，回车选中。');
  svg.setAttribute('role', 'group');
  canvas.append(svg);
  const update = () => {
    const v = model.view;
    svg.setAttribute('viewBox', `${v.x} ${v.y} ${v.w} ${v.h}`);
    status.textContent = `${Math.round(100000 / v.w)}%`;
  };
  const world = (x, y) => new DOMPoint(x, y).matrixTransform(svg.getScreenCTM().inverse());
  function zoom(factor, clientX, clientY) {
    const rect = svg.getBoundingClientRect();
    const anchor = world(clientX ?? rect.left + rect.width / 2, clientY ?? rect.top + rect.height / 2);
    const v = model.view, width = Math.max(125, Math.min(2000, v.w / factor));
    const ratio = width / v.w;
    v.x = anchor.x - (anchor.x - v.x) * ratio;
    v.y = anchor.y - (anchor.y - v.y) * ratio;
    v.h *= ratio; v.w = width; update();
  }
  function control(label, action, title = label) {
    const button = document.createElement('button'); button.type = 'button';
    button.textContent = label; button.title = title; button.setAttribute('aria-label', title);
    button.addEventListener('click', action); toolbar.append(button); return button;
  }
  control('＋', () => zoom(1.3), '放大地图');
  control('−', () => zoom(1 / 1.3), '缩小地图');
  control('重置视图', () => { model.view = {x: 0, y: 0, w: 1000, h: 600}; update(); });
  const expand = control(model.expanded ? '退出大图' : '展开大图', () => {
    model.expanded = !model.expanded; element.classList.toggle('map-expanded', model.expanded);
    expand.textContent = model.expanded ? '退出大图' : '展开大图';
    expand.setAttribute('aria-label', expand.textContent);
    expand.setAttribute('aria-expanded', String(model.expanded));
  });
  expand.setAttribute('aria-expanded', String(model.expanded));
  window.addEventListener('keydown', event => {
    if (event.key === 'Escape' && model.expanded) expand.click();
  }, {signal});
  toolbar.append(status);
  const hint = document.createElement('span'); hint.className = 'map-hint';
  hint.textContent = '拖动平移 · Ctrl + 滚轮缩放 · 展开后可双指缩放'; toolbar.append(hint);
  const create = (tag, attributes, parent = svg) => {
    const node = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    parent.append(node); return node;
  };
  const xy = point => [50 + point.x * 900, 40 + point.y * 520];
  const seed = byPoint.get(selectedId);
  const preview = document.createElement('div');
  preview.className = 'map-preview';
  const previewType = document.createElement('span');
  const previewTitle = document.createElement('strong');
  preview.append(previewType, previewTitle);
  let hoveredId, focusedId;
  function showPreview() {
    const id = hoveredId || focusedId || seed?.paper_id;
    const paper = byId.get(id);
    const role = id === selectedId ? 'seed' : highlighted.has(id) ? 'recommended' : 'paper';
    preview.dataset.role = role;
    previewType.textContent = role === 'seed' ? '当前论文' : role === 'recommended' ? '推荐论文' : '论文标题';
    previewTitle.textContent = paper?.title || '指向论文点或用方向键查看标题';
    previewTitle.title = paper?.title || '';
  }
  showPreview();
  let edges = 0;
  if (seed && modeLabels[mode]) {
    const [x1, y1] = xy(seed);
    for (const id of highlightedIds) {
      const point = byPoint.get(id);
      if (!point || id === selectedId) continue;
      const [x2, y2] = xy(point);
      const line = create('line', {x1, y1, x2, y2, class: 'map-edge', 'vector-effect': 'non-scaling-stroke'});
      create('title', {}, line).textContent = `推荐关系：${modeLabels[mode]}`;
      edges++;
    }
  }
  for (const point of points) {
    const paper = byId.get(point.paper_id), isSeed = point.paper_id === selectedId;
    const isRecommended = highlighted.has(point.paper_id);
    const [cx, cy] = xy(point);
    const group = create('g', {'data-paper-id': point.paper_id, tabindex: '-1', role: 'button',
      'aria-label': paper.title, 'aria-pressed': String(isSeed), class: 'map-node'});
    if (isSeed) create('circle', {cx, cy, r: 18, class: 'seed-halo'}, group);
    if (isRecommended && !isSeed) {
      create('path', {d: `M ${cx} ${cy - 13} l 13 13 -13 13 -13 -13 Z`,
        class: 'map-marker recommended-node', 'vector-effect': 'non-scaling-stroke'}, group);
    } else {
      create('circle', {cx, cy, r: isSeed ? 10 : 6.5, class: `map-marker ${isSeed ? 'seed-node' : 'paper-node'}`,
        'vector-effect': 'non-scaling-stroke'}, group);
    }
    group.addEventListener('pointerenter', () => { hoveredId = point.paper_id; showPreview(); });
    group.addEventListener('pointerleave', () => { hoveredId = undefined; showPreview(); });
    group.addEventListener('focus', () => { focusedId = point.paper_id; showPreview(); });
    group.addEventListener('blur', () => { focusedId = undefined; showPreview(); });
    group.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(point.paper_id); }
    });
  }
  [...svg.querySelectorAll('.map-node')].filter(node => highlighted.has(node.dataset.paperId) || node.dataset.paperId === selectedId)
    .forEach(node => svg.append(node));
  const nodes = [...svg.querySelectorAll('.map-node')];
  const active = nodes.find(node => node.dataset.paperId === activeId);
  let tabStop = active || nodes.find(node => node.dataset.paperId === selectedId) || nodes[0];
  tabStop.setAttribute('tabindex', '0');
  svg.addEventListener('keydown', event => {
    const index = nodes.indexOf(event.target);
    if (index < 0) return;
    let next;
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = (index + 1) % nodes.length;
    else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = (index + nodes.length - 1) % nodes.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = nodes.length - 1;
    else return;
    event.preventDefault();
    tabStop.setAttribute('tabindex', '-1');
    tabStop = nodes[next];
    tabStop.setAttribute('tabindex', '0');
    tabStop.focus();
  });
  const pointers = new Map();
  let moved = false, start = null, targetId = '';
  svg.addEventListener('pointerdown', event => {
    if (event.button !== 0 && event.pointerType === 'mouse') return;
    if (!pointers.size) {
      moved = false; start = {x: event.clientX, y: event.clientY};
      targetId = event.target.closest('[data-paper-id]')?.dataset.paperId || '';
    } else moved = true;
    pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
    svg.setPointerCapture(event.pointerId); canvas.classList.add('is-dragging');
  });
  svg.addEventListener('pointermove', event => {
    if (!pointers.has(event.pointerId)) return;
    const old = [...pointers.values()];
    pointers.set(event.pointerId, {x: event.clientX, y: event.clientY});
    const now = [...pointers.values()];
    const center = list => ({x: list.reduce((s,p) => s+p.x, 0)/list.length,
      y: list.reduce((s,p) => s+p.y, 0)/list.length});
    const before = center(old), after = center(now);
    if (Math.hypot(event.clientX-start.x, event.clientY-start.y) > 5) moved = true;
    if (!moved) return;
    const a = world(before.x, before.y), b = world(after.x, after.y);
    model.view.x += a.x-b.x; model.view.y += a.y-b.y; update();
    if (now.length === 2) {
      const distance = list => Math.hypot(list[0].x-list[1].x, list[0].y-list[1].y);
      const previousDistance = distance(old);
      if (previousDistance > 0 && distance(now) > 0) zoom(distance(now)/previousDistance, after.x, after.y);
    }
  });
  const release = event => {
    if (!pointers.has(event.pointerId)) return;
    pointers.delete(event.pointerId);
    if (svg.hasPointerCapture(event.pointerId)) svg.releasePointerCapture(event.pointerId);
    if (!pointers.size) {
      canvas.classList.remove('is-dragging');
      if (event.type === 'pointerup' && !moved && targetId) onSelect(targetId);
    }
  };
  svg.addEventListener('pointerup', release);
  svg.addEventListener('pointercancel', release);
  svg.addEventListener('wheel', event => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault(); zoom(Math.exp(-Math.max(-100, Math.min(100, event.deltaY)) * .003), event.clientX, event.clientY);
  }, {passive: false});
  const caption = document.createElement('small');
  const outside = visibleIds ? points.filter(point => !visibleIds.has(point.paper_id)) : [];
  const outsideSeed = outside.some(point => point.paper_id === selectedId);
  const outsideRecommendations = outside.length - Number(outsideSeed);
  caption.textContent = `筛选结果 ${points.length - outside.length} / ${data.points.length} 篇` +
    (outsideSeed ? ' · 当前论文在筛选范围外' : '') +
    (outsideRecommendations ? ` · 另标出范围外推荐 ${outsideRecommendations} 篇` : '') + ' · ' +
    (modeLabels[mode] ? `${edges} 条“${modeLabels[mode]}”推荐连线`
      : mode === 'coverage' ? '覆盖式阅读清单，不绘制种子连线' : '选择论文并运行推荐后显示关系连线');
  const method = document.createElement('small'); method.className = 'map-method';
  method.textContent = data.method || '二维位置仅供浏览';
  element.append(toolbar, canvas, preview, caption, method); update();
  active?.focus({preventScroll: true});
}
