import {regionContainingPaper} from './map-regions.js?v=6';

const views = new WeakMap();
const NS = 'http://www.w3.org/2000/svg';
const modeLabels = {overall: '整体相近', other_methods: '相近问题的不同方法',
  other_applications: '相近方法的其他应用', author_hops: '同作者及合作者的工作'};

export function renderMap(element, data, {onSelect, onTopic, onOtherTopics, onBack, mapTitle = '',
  layout, papers = [], selectedId = '', highlightedIds = [], coveredBranches = [], visibleIds = null, mode = ''} = {}) {
  const activeId = element.contains(document.activeElement) ? document.activeElement.dataset.paperId : null;
  const previous = views.get(element);
  previous?.controller.abort();
  const sameLayout = previous?.layout === layout && previous?.data === data;
  const model = {data, layout, view: sameLayout ? {...previous.view} : {x: 0, y: 0, w: 1000, h: 600},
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
  if (!points.length && !layout?.regions.length) {
    element.classList.remove('map-expanded');
    element.textContent = '当前筛选范围没有可显示的论文。';
    return;
  }
  const byPoint = new Map(points.map(p => [p.paper_id, p]));
  const toolbar = document.createElement('div'); toolbar.className = 'map-tools';
  const status = document.createElement('span'); status.className = 'map-zoom';
  const canvas = document.createElement('div'); canvas.className = 'map-canvas map-canvas--regions';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('aria-label', `${mapTitle || 'CSO 话题'}地图。可进入话题或选中论文。方向键浏览论文点，回车选中。`);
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
  if (onBack) {
    const button = control('← 返回上一层地图', onBack, '返回上一层地图');
    button.className = 'map-back-to-topics';
    const title = document.createElement('strong'); title.className = 'map-view-title';
    title.textContent = mapTitle;
    toolbar.append(title);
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
  const create = (tag, attributes, parent = svg) => {
    const node = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    parent.append(node); return node;
  };
  const outsideScope = layout ? points.filter(point => !layout.positions.has(point.paper_id)) : [];
  const outsidePositions = new Map(outsideScope.map((point, index) =>
    [point.paper_id, [310 + index * 630 / Math.max(1, outsideScope.length), 568]]));
  const xy = point => layout?.positions.get(point.paper_id) || outsidePositions.get(point.paper_id) ||
    [50 + point.x * 900, 40 + point.y * 520];
  const selectedBranches = layout?.memberships.get(selectedId) || [];
  // A paper can match several topics, but its dot is placed in exactly one region.
  const selectedRegion = regionContainingPaper(layout, selectedId);
  const coverageIds = new Set(coveredBranches);
  const shownIds = new Set(points.filter(point => !visibleIds || visibleIds.has(point.paper_id)).map(point => point.paper_id));
  const activateTopic = id => id === layout.otherId ? onOtherTopics() : onTopic(id);
  const regionLabels = [];
  for (const region of (layout?.regions || [])) {
    const {polygon, center: [x, y], labelWidth} = region;
    const covered = region.branchIds.some(id => coverageIds.has(id));
    const selected = region === selectedRegion;
    const count = [...region.members].filter(id => shownIds.has(id)).length;
    const placed = region.points.filter(point => shownIds.has(point.paper_id)).length;
    const countLabel = placed === count ? `${count} 篇` : `匹配 ${count} 篇 · 本区 ${placed} 点`;
    const label = `${region.label}，${countLabel}${covered ? '，导览已覆盖' : ''}${selected ? '，当前论文所在区域' : ''}`;
    const classes = ['map-region', `map-region--${region.color}`, covered && 'map-region--covered'];
    const group = create('g', {class: classes.filter(Boolean).join(' ')});
    if (region.branchIds.length) {
      group.setAttribute('data-map-topic', region.id);
      group.setAttribute('tabindex', '0');
      group.setAttribute('role', 'button');
      group.setAttribute('aria-label', `${label}，${region.id === layout.otherId ? '进入分组地图' : '进入话题'}`);
      group.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault(); activateTopic(region.id);
        }
      });
    }
    create('title', {}, group).textContent = label;
    create('path', {d: `M ${polygon.join(' L ')} Z`, class: 'map-region-land',
      'vector-effect': 'non-scaling-stroke'}, group);
    const fontSize = Math.min(30, Math.max(17, labelWidth / 9));
    const lines = regionLabelLines(region.label, labelWidth, fontSize);
    const halfHeight = (lines.length - 1) * fontSize * .525;
    const title = create('text', {x, y: y - halfHeight,
      'text-anchor': 'middle', 'font-size': fontSize, class: 'map-region-name'}, group);
    for (const [line, text] of lines.entries()) {
      create('tspan', {x, dy: line ? fontSize * 1.05 : 0}, title).textContent = text;
    }
    const countNode = create('text', {x, y: y + halfHeight + 20,
      'text-anchor': 'middle', class: `map-region-count${covered ? ' map-region-count--covered' : ''}`}, group);
    countNode.textContent =
      `${countLabel}${covered ? ' · 导览已覆盖' : ''}${region.id === layout.otherId ? ' · 进入地图 ›' : ''}`;
    regionLabels.push(title, countNode);
  }
  if (selectedRegion) {
    create('path', {d: `M ${selectedRegion.polygon.join(' L ')} Z`, class: 'map-region-selection',
      'vector-effect': 'non-scaling-stroke'});
  }
  if (outsideScope.length) {
    create('rect', {x: 20, y: 545, width: 960, height: 46, rx: 9, class: 'map-region-overflow'});
    create('text', {x: 39, y: 573, class: 'map-region-count'}).textContent = '当前话题外的选中或推荐论文';
  }
  const seed = byPoint.get(selectedId);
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
    create('title', {}, group).textContent = `${paper.title}\n${paper.year || '年份未知'}`;
    create('circle', {cx, cy, r: isSeed ? 11 : isRecommended ? 9 : 6,
      class: isSeed ? 'seed-node' : isRecommended ? 'recommended-node' : 'paper-node',
      'vector-effect': 'non-scaling-stroke'}, group);
    if (isSeed || isRecommended) {
      const label = create('text', {x: cx + (cx > 700 ? -16 : 16), y: cy + 4,
        'text-anchor': cx > 700 ? 'end' : 'start', class: 'map-label'}, group);
      label.textContent = paper.title.length > 46 ? paper.title.slice(0, 44) + '…' : paper.title;
    }
    group.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(point.paper_id); }
    });
  }
  // Draw place names above ordinary paper dots, while keeping selected and recommended dots foremost.
  regionLabels.forEach(label => svg.append(label));
  [...svg.querySelectorAll('.map-node')].filter(node => highlighted.has(node.dataset.paperId) || node.dataset.paperId === selectedId)
    .forEach(node => svg.append(node));
  const nodes = [...svg.querySelectorAll('.map-node')];
  const active = nodes.find(node => node.dataset.paperId === activeId);
  let tabStop = active || nodes.find(node => node.dataset.paperId === selectedId) || nodes[0];
  tabStop?.setAttribute('tabindex', '0');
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
  let moved = false, start = null, target = null;
  svg.addEventListener('pointerdown', event => {
    if (event.button !== 0 && event.pointerType === 'mouse') return;
    if (!pointers.size) {
      moved = false; start = {x: event.clientX, y: event.clientY};
      target = event.target.closest('[data-paper-id], [data-map-topic]');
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
      if (event.type === 'pointerup' && !moved && target) {
        if (target.dataset.paperId) onSelect(target.dataset.paperId);
        else activateTopic(target.dataset.mapTopic);
      }
    }
  };
  svg.addEventListener('pointerup', release);
  svg.addEventListener('pointercancel', release);
  svg.addEventListener('wheel', event => {
    if (!event.ctrlKey && !event.metaKey) return;
    event.preventDefault(); zoom(Math.exp(-Math.max(-100, Math.min(100, event.deltaY)) * .003), event.clientX, event.clientY);
  }, {passive: false});
  const footer = document.createElement('div'); footer.className = 'map-footer';
  const caption = document.createElement('span'); caption.className = 'map-summary';
  const outside = visibleIds ? points.filter(point => !visibleIds.has(point.paper_id)) : [];
  const outsideSeed = outside.some(point => point.paper_id === selectedId);
  const outsideRecommendations = outside.length - Number(outsideSeed);
  caption.textContent = `当前范围 ${points.length - outside.length} / ${layout?.scopeSize ?? data.points.length} 篇` +
    (outsideSeed ? ' · 当前论文在筛选范围外' : '') +
    (selectedRegion ? ` · 虚线：当前论文所在「${selectedRegion.label}」区`
      : selectedId && seed && layout ? ' · 当前论文在此话题区域外' : '') +
    (outsideRecommendations ? ` · 另标出范围外推荐 ${outsideRecommendations} 篇` : '') + ' · ' +
    (modeLabels[mode] ? `${edges} 条“${modeLabels[mode]}”推荐连线`
      : mode === 'coverage' ? '绿色描边为导览已覆盖的话题' : '点击彩色区域进入子话题');
  const explanation = document.createElement('details'); explanation.className = 'map-explainer';
  const explanationSummary = document.createElement('summary');
  explanationSummary.textContent = '地图操作与计数说明';
  const hint = document.createElement('p'); hint.className = 'map-hint';
  hint.textContent = '拖动平移 · Ctrl + 滚轮缩放 · 展开大图后可双指缩放。';
  const method = document.createElement('p'); method.className = 'map-method';
  method.textContent = '当前范围内每篇论文画一个点。匹配数包含在其他区落点的论文，本区点数只数画在这里的点。' +
    (layout?.hasUnmatched ? '系统按标题、摘要和检索来源判断话题归属。暂未归入任何下位话题的论文放在「未匹配子话题」区，仍可点击查看。' : '') +
    (selectedRegion ? ` 当前论文显示在「${selectedRegion.label}」区。` : '') +
    (selectedBranches.length ? ` 另可匹配的话题：${selectedBranches.map(branch => branch.label).join('、')}。` : '');
  explanation.append(explanationSummary, hint, method);
  footer.append(caption, explanation);
  element.append(toolbar, canvas, footer); update();
  active?.focus({preventScroll: true});
}

function regionLabelLines(label, width, fontSize) {
  const limit = Math.max(5, Math.floor(width * .86 / (fontSize * .52)));
  const lines = [];
  let rest = label;
  while (rest.length > limit && lines.length < 1) {
    const split = rest.lastIndexOf(' ', limit);
    const cut = split > 0 ? split : limit;
    lines.push(rest.slice(0, cut));
    rest = rest.slice(cut).trim();
  }
  return [...lines, rest.length > limit ? `${rest.slice(0, limit - 1)}…` : rest];
}
