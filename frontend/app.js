import {api} from './api.js?v=4';
import {renderMap} from './components/map.js?v=3';
import {renderPapers} from './components/papers.js?v=3';
import {renderFacets} from './components/facets.js';

const $ = id => document.getElementById(id);
const state = {domain: 'reinforcement_learning', papers: [], map: {points: []}, topics: null,
  topicId: '', selectedId: '', highlighted: [], query: ''};
function topicIds() {
  if (!state.topics || state.topicId === state.topics.root) return null;
  const byId = new Map(state.topics.nodes.map(n => [n.id, n]));
  const ids = new Set(), queue = [state.topicId];
  for (const id of queue) {
    if (ids.has(id)) continue;
    ids.add(id);
    queue.push(...(byId.get(id)?.children || []));
  }
  return ids;
}
function topicPapers() {
  const ids = topicIds();
  return ids ? state.papers.filter(p => (p.concept_ids || []).some(id => ids.has(id))) : state.papers;
}
function visiblePapers() {
  const q = state.query.toLowerCase();
  return topicPapers().filter(p => !q || `${p.title} ${p.abstract}`.toLowerCase().includes(q));
}
function showList() {
  const papers = visiblePapers();
  $('list-count').textContent = `(${papers.length})`;
  renderPapers($('papers'), papers, selectPaper, state.selectedId);
}
function renderPilotColumn(container, papers, kind = 'original') {
  container.replaceChildren();
  for (const [index, paper] of papers.entries()) {
    const item = document.createElement('article'); item.className = 'pilot-paper';
    const title = document.createElement('a'); title.textContent = `${index + 1}. ${paper.title}`;
    title.href = paper.url || '#'; title.target = '_blank'; title.rel = 'noopener';
    const detail = document.createElement('p');
    detail.textContent = kind === 'precision'
      ? `图谱分数 ${paper.precision_score.toFixed(4)} · ${paper.precision_reason}`
      : kind === 'enhanced'
        ? `融合分数 ${paper.score.toFixed(4)} · 命中：${paper.hits.map(hit => `${hit.query} 第${hit.rank}名`).join('；')}${paper.new_vs_equal_budget ? ' · 等预算对照未出现' : ''}`
        : `${paper.year || '年份未提供'} · 原词连续多页`;
    item.append(title, detail); container.append(item);
  }
}
async function runPilotCompare() {
  const query = $('query').value.trim() || 'reinforcement learning';
  $('pilot-run').disabled = true;
  $('pilot-status').textContent = `正在读取 ${query} 的已保存响应……`;
  try {
    const result = await api.pilotCompare(query);
    const plan = result.plan.expansions.map(x => `${x.term}（${x.relation}）`).join('、') || '没有可用扩展';
    const metrics = result.metrics;
    $('pilot-status').textContent = `${result.status === 'ok' ? '缓存完整' : '部分结果'} · ${result.intent.interpretation}：原词 ${result.equal_budget.length} 篇，增强 ${result.enhanced.length} 篇；计划各 ${metrics.planned_requests_per_method} 次请求。相对等预算原词结果新增 ${metrics.new_vs_equal_budget} 篇。扩展：${plan}。`;
    const resultBox = $('pilot-result'); resultBox.replaceChildren();
    const grid = document.createElement('div'); grid.className = 'pilot-grid';
    for (const [heading, papers, kind] of [
      ['Acemap 原词多页', result.equal_budget, 'original'],
      ['CSO 扩词＋融合排序', result.enhanced, 'enhanced'],
      ['CSO 概念近邻重排', result.precision.papers, 'precision'],
    ]) {
      const column = document.createElement('div');
      const h = document.createElement('h3'); h.textContent = `${heading}（${papers.length}）`;
      const list = document.createElement('div'); list.className = 'pilot-list';
      renderPilotColumn(list, papers, kind);
      column.append(h, list); grid.append(column);
    }
    resultBox.append(grid);
  } catch (error) {
    $('pilot-status').textContent = `无法复现：${error.message}。可先用 Pilot 命令行在线获取并保存该关键词的响应。`;
  } finally { $('pilot-run').disabled = false; }
}
function showMap() {
  const visibleIds = new Set(topicPapers().map(p => p.paper_id));
  renderMap($('map'), state.map, {onSelect: id => selectPaper(id, true), papers: state.papers,
    selectedId: state.selectedId, highlightedIds: state.highlighted, visibleIds});
}
function showTopics() {
  if (!state.topics) return;
  const byId = new Map(state.topics.nodes.map(n => [n.id, n]));
  const parent = new Map();
  for (const n of state.topics.nodes) for (const child of n.children) if (!parent.has(child)) parent.set(child, n.id);
  const path = []; let id = state.topicId;
  while (id && byId.has(id) && !path.includes(id)) { path.unshift(id); id = parent.get(id); }
  $('topic-path').replaceChildren();
  for (const topicId of path) {
    const button = document.createElement('button'); button.textContent = byId.get(topicId).label;
    button.addEventListener('click', () => chooseTopic(topicId)); $('topic-path').append(button);
    if (topicId !== state.topicId) $('topic-path').append(' › ');
  }
  $('topic-children').replaceChildren();
  const children = byId.get(state.topicId)?.children || [];
  for (const child of children) {
    const count = state.papers.filter(p => (p.concept_ids || []).includes(child)).length;
    const button = document.createElement('button');
    button.textContent = `${byId.get(child).label} · ${count}`;
    button.title = '数字是直接命中数；点击查看该话题及其下位话题';
    button.addEventListener('click', () => chooseTopic(child)); $('topic-children').append(button);
  }
  if (!children.length) $('topic-children').textContent = '此话题没有下位主题';
}
function chooseTopic(id) {
  state.topicId = id; state.selectedId = ''; state.highlighted = [];
  $('seed').textContent = '先选择论文'; $('facets').textContent = '尚未选择论文';
  showTopics(); showList(); showMap();
  $('notice').textContent = `当前话题含 ${visiblePapers().length} 篇已保存论文；可点击地图点查看。`;
}
async function selectPaper(id, fromMap = false) {
  const paper = state.papers.find(p => p.paper_id === id);
  if (!paper) return;
  if (fromMap && !visiblePapers().some(p => p.paper_id === id)) {
    state.query = ''; $('query').value = '';
  }
  state.selectedId = id;
  $('seed').textContent = paper.title;
  document.querySelectorAll('[data-mode]').forEach(button => button.disabled = false);
  showList(); showMap();
  if (fromMap) requestAnimationFrame(() => {
    const container = $('papers');
    const card = [...container.querySelectorAll('[data-paper-id]')]
      .find(node => node.dataset.paperId === id);
    if (card) {
      const parent = container.getBoundingClientRect(), target = card.getBoundingClientRect();
      container.scrollTop += target.top - parent.top - (parent.height - target.height) / 2;
    }
  });
  try { renderFacets($('facets'), await api.facets(state.domain, id)); }
  catch (error) { $('notice').textContent = error.message; }
}
async function loadDomain() {
  const domain = $('domain').value;
  state.domain = domain; state.selectedId = ''; state.highlighted = []; state.query = ''; state.topics = null;
  $('pilot-panel').hidden = domain !== 'reinforcement_learning';
  $('pilot-result').replaceChildren();
  $('pilot-status').textContent = '可输入 reinforcement learning 或 q-learning 后运行。';
  $('query').value = ''; $('seed').textContent = '先选择论文';
  $('facets').textContent = '尚未选择论文';
  $('recommendations').textContent = '请生成阅读清单或选择一篇论文';
  document.querySelectorAll('[data-mode]').forEach(button => button.disabled = true);
  try {
    const [data, map, topics] = await Promise.all([api.papers(domain), api.map(domain), api.topics(domain)]);
    if (state.domain !== domain) return;
    state.papers = data.papers; state.map = map; state.topics = topics; state.topicId = topics.root;
    $('summary').textContent = `${$('domain').selectedOptions[0].textContent}：${data.total} 篇真实论文，其中 ${data.with_abstract} 篇有摘要。`;
    $('notice').textContent = data.total ? '可选择论文或输入主题。' : '该领域尚无已保存论文；按 README 获取数据后刷新。';
    showTopics(); showList(); showMap();
  } catch (error) { $('summary').textContent = `加载失败：${error.message}`; }
}
async function recommend(mode) {
  try {
    const query = $('query').value.trim() || state.query;
    const result = await api.recommendations({domain: state.domain, mode,
      seed_id: state.selectedId, query, limit: mode === 'coverage' ? 10 : 5});
    $('notice').textContent = result.message || `找到 ${result.items.length} 篇`;
    const byId = new Map(state.papers.map(p => [p.paper_id, p]));
    state.highlighted = result.items.map(x => x.paper_id); showMap();
    const reasons = Object.fromEntries(result.items.map(x => [x.paper_id, x.reason]));
    renderPapers($('recommendations'), result.items.map(x => byId.get(x.paper_id)).filter(Boolean),
      selectPaper, state.selectedId, reasons);
  } catch (error) { $('notice').textContent = error.message; }
}
$('domain').addEventListener('change', loadDomain);
$('filter').addEventListener('click', async () => {
  state.query = $('query').value.trim(); showList();
  if (state.query) {
    try {
      const plan = await api.expansion(state.domain, state.query);
      $('expansion').textContent = plan.concept
        ? `CSO：${plan.concept}；可扩展：${plan.terms.join('、') || '无'}` : plan.reason;
    } catch (error) { $('expansion').textContent = error.message; }
  }
});
$('query').addEventListener('keydown', event => { if (event.key === 'Enter') $('filter').click(); });
$('coverage').addEventListener('click', () => recommend('coverage'));
$('pilot-run').addEventListener('click', runPilotCompare);
$('collect').addEventListener('click', async () => {
  const query = $('query').value.trim();
  if (!query) { $('notice').textContent = '先输入主题词'; return; }
  $('collect').disabled = true;
  $('notice').textContent = '正在向 Acemap 获取并保存真实论文，可能需要等待……';
  try {
    const result = await api.collect(state.domain, query);
    await loadDomain();
    $('query').value = query; $('filter').click();
    $('notice').textContent = `新增 ${result.new_papers} 篇，当前共 ${result.total} 篇；请求问题 ${result.errors.length} 个。`;
  } catch (error) { $('notice').textContent = `在线获取失败：${error.message}`; }
  finally { $('collect').disabled = false; }
});
document.querySelectorAll('[data-mode]').forEach(button => button.addEventListener('click', () => recommend(button.dataset.mode)));
try {
  const data = await api.domains();
  $('domain').replaceChildren();
  for (const domain of data.domains) {
    const option = document.createElement('option'); option.value = domain.id;
    option.textContent = `${domain.label} (${domain.papers})`; $('domain').append(option);
  }
  $('domain').value = state.domain;
  await loadDomain();
} catch (error) { $('summary').textContent = `启动失败：${error.message}`; }
