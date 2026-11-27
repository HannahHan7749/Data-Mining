import {api} from './api.js?v=5';
import {renderMap} from './components/map.js?v=5';
import {renderPapers} from './components/papers.js?v=5';
import {paperSource} from './components/paper-source.js';
import {renderFacets} from './components/facets.js?v=2';

const $ = id => document.getElementById(id);
const state = {domain: 'reinforcement_learning', papers: [], map: {points: []}, topics: null,
  topicId: '', selectedId: '', highlighted: [], query: '', recommendationRequest: 0, recommendationMode: '',
  searchIds: null, searchReasons: {}, searchRequest: 0};
function setActiveMode(mode = '') {
  state.recommendationMode = mode;
  document.querySelectorAll('[data-mode], #coverage').forEach(button => {
    const active = (button.dataset.mode || 'coverage') === mode;
    button.classList.toggle('recommendation-active', active);
    button.setAttribute('aria-pressed', String(active));
  });
}
function clearRecommendations() {
  state.recommendationRequest += 1;
  state.highlighted = [];
  setActiveMode();
  $('recommendations').textContent = '选择上方推荐方式，探索相关论文。';
  $('recommendation-heading').textContent = '推荐结果';
}
function renderPaperDetails(paper) {
  const element = $('paper-details'); element.replaceChildren();
  if (!paper) { element.textContent = '点击地图或论文列表，查看作者、摘要与来源。'; return; }
  const meta = document.createElement('p'); meta.className = 'detail-meta';
  meta.textContent = [paper.year || '年份未提供', paper.doi ? `DOI: ${paper.doi}` : ''].filter(Boolean).join(' · ');
  const authors = document.createElement('p'); authors.className = 'detail-authors';
  authors.textContent = (paper.authors || []).join(' · ') || '作者信息未提供';
  const abstract = document.createElement('details'); abstract.open = true;
  const heading = document.createElement('summary'); heading.textContent = '论文摘要';
  const text = document.createElement('p'); text.className = 'detail-abstract';
  text.textContent = paper.abstract || '当前数据中未提供摘要。';
  abstract.append(heading, text); element.append(meta, authors, abstract);
  const tags = document.createElement('div'); tags.className = 'concept-tags';
  for (const id of (paper.concept_ids || [])) {
    const tag = document.createElement('span');
    tag.textContent = decodeURIComponent(id.split('/').pop()).replaceAll('_', ' '); tags.append(tag);
  }
  element.append(tags);
  const source = paperSource(paper);
  if (source) {
    const link = document.createElement('a'); link.href = source.url;
    link.textContent = source.label; link.target = '_blank'; link.rel = 'noopener'; element.append(link);
  }
  if (paper.abstract_source) {
    const provenance = document.createElement('p'); provenance.className = 'detail-meta';
    const link = document.createElement('a'); link.textContent = `摘要来源：${paper.abstract_source.source}`;
    const url = paper.abstract_source.url || '';
    if (/^https?:\/\//i.test(url)) { link.href = url; link.target = '_blank'; link.rel = 'noopener'; }
    provenance.append(link); element.append(provenance);
  }
}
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
  if (state.searchIds) {
    const byId = new Map(state.papers.map(p => [p.paper_id, p]));
    return state.searchIds.map(id => byId.get(id)).filter(Boolean);
  }
  const q = state.query.toLowerCase();
  return topicPapers().filter(p => !q || `${p.title} ${p.abstract}`.toLowerCase().includes(q));
}
function showList() {
  const query = $('library-query').value.normalize('NFKC').trim().toLowerCase();
  const papers = visiblePapers().filter(p => !query || p.title.normalize('NFKC').toLowerCase().includes(query));
  $('list-count').textContent = `(${papers.length})`;
  renderPapers($('papers'), papers, selectPaper, state.selectedId, state.searchReasons);
}
function renderPilotColumn(container, papers, kind = 'original') {
  container.replaceChildren();
  for (const [index, paper] of papers.entries()) {
    const item = document.createElement('article'); item.className = 'pilot-paper';
    const source = paperSource(paper);
    const title = document.createElement(source ? 'a' : 'span'); title.textContent = `${index + 1}. ${paper.title}`;
    if (source) { title.href = source.url; title.target = '_blank'; title.rel = 'noopener'; }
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
  const visibleIds = new Set(visiblePapers().map(p => p.paper_id));
  if (state.recommendationMode) {
    if (state.selectedId) visibleIds.add(state.selectedId);
    state.highlighted.forEach(id => visibleIds.add(id));
  }
  renderMap($('map'), state.map, {onSelect: id => selectPaper(id, true), papers: state.papers,
    selectedId: state.selectedId, highlightedIds: state.highlighted, visibleIds, mode: state.recommendationMode});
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
  state.searchRequest++; state.searchIds = null; state.searchReasons = {};
  state.topicId = id; state.selectedId = ''; state.highlighted = [];
  clearRecommendations();
  document.querySelectorAll('[data-mode]').forEach(button => button.disabled = true);
  $('seed').textContent = '先选择论文'; $('facets').textContent = '尚未选择论文';
  renderPaperDetails(null);
  showTopics(); showList(); showMap();
  $('notice').textContent = `当前话题含 ${visiblePapers().length} 篇已保存论文；可点击地图点查看。`;
}
async function selectPaper(id, fromMap = false) {
  const paper = state.papers.find(p => p.paper_id === id);
  if (!paper) return;
  if (fromMap && !visiblePapers().some(p => p.paper_id === id)) {
    state.query = ''; $('query').value = '';
  }
  if (state.selectedId !== id) clearRecommendations();
  state.selectedId = id;
  $('seed').textContent = paper.title;
  renderPaperDetails(paper);
  $('facets').textContent = '正在读取问题、方法与证据……';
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
  const domain = state.domain;
  try {
    const facets = await api.facets(domain, id);
    if (state.domain === domain && state.selectedId === id) renderFacets($('facets'), facets);
  } catch (error) {
    if (state.domain === domain && state.selectedId === id) $('facets').textContent = error.message;
  }
}
async function loadDomain() {
  const domain = $('domain').value;
  $('library-query').value = '';
  state.searchRequest++; state.searchIds = null; state.searchReasons = {};
  clearRecommendations();
  state.domain = domain; state.selectedId = ''; state.highlighted = []; state.query = ''; state.topics = null;
  $('pilot-panel').hidden = domain !== 'reinforcement_learning';
  $('pilot-result').replaceChildren();
  $('pilot-status').textContent = '可输入 reinforcement learning 或 q-learning 后运行。';
  $('query').value = ''; $('seed').textContent = '先选择论文';
  renderPaperDetails(null);
  $('coverage-list').textContent = '输入主题，或直接生成当前领域的阅读清单。';
  $('coverage-summary').textContent = '从当前领域选出最多 10 篇论文';
  $('facets').textContent = '尚未选择论文';
  $('recommendations').textContent = '请生成阅读清单或选择一篇论文';
  document.querySelectorAll('[data-mode]').forEach(button => button.disabled = true);
  try {
    const [data, map, topics] = await Promise.all([api.papers(domain), api.map(domain), api.topics(domain)]);
    if (state.domain !== domain) return;
    state.papers = data.papers; state.map = map; state.topics = topics; state.topicId = topics.root;
    $('notice').textContent = data.total ? '可选择论文或输入主题。' : '该领域尚无已保存论文；按 README 获取数据后刷新。';
    showTopics(); showList(); showMap();
    const initialPaper = state.papers.find(p => p.has_abstract) || state.papers[0];
    if (initialPaper) await selectPaper(initialPaper.paper_id);
  } catch (error) { $('notice').textContent = `加载失败：${error.message}`; }
}
async function recommend(mode) {
  const request = ++state.recommendationRequest;
  try {
    const query = $('search-mode').value === 'topic' ? $('query').value.trim() || state.query : '';
    const result = await api.recommendations({domain: state.domain, mode,
      seed_id: state.selectedId, query, limit: mode === 'coverage' ? 10 : 5});
    if (request !== state.recommendationRequest) return;
    setActiveMode(mode);
    $('notice').textContent = result.status === 'needs_facets' ? result.message
      : result.items.length ? (mode === 'coverage'
        ? `已生成 ${result.items.length} 篇阅读清单 / Your reading path is ready.`
        : `找到 ${result.items.length} 篇关联论文 / ${result.items.length} related papers found.`)
        : '暂无匹配结果 / No matching papers.';
    const byId = new Map(state.papers.map(p => [p.paper_id, p]));
    state.highlighted = result.items.map(x => x.paper_id); showMap();
    const reasons = Object.fromEntries(result.items.map(x => [x.paper_id, x.reason]));
    const items = result.items.map(x => byId.get(x.paper_id)).filter(Boolean);
    if (mode === 'coverage') {
      const concepts = new Set(items.flatMap(p => p.concept_ids || []));
      $('coverage-summary').textContent = `${items.length} 篇论文 · ${concepts.size} 个已映射概念 · ${query ? `主题：${query}` : '当前领域'}`;
      renderPapers($('coverage-list'), items, selectPaper, state.selectedId, reasons);
    } else {
      const label = {overall:'整体相近', other_methods:'同问题的其他解法', other_applications:'同方法的其他应用', author_hops:'同作者及合作者的工作'}[mode];
      $('recommendation-heading').textContent = `${label} · ${items.length} 篇`;
      const comparisons = Object.fromEntries(result.items.filter(x => x.comparison).map(x => [x.paper_id, x.comparison]));
      renderPapers($('recommendations'), items, selectPaper, state.selectedId, reasons, comparisons);
    }
  } catch (error) {
    if (request === state.recommendationRequest) $('notice').textContent = error.message;
  }
}
$('domain').addEventListener('change', loadDomain);
$('filter').addEventListener('click', async () => {
  $('library-query').value = '';
  const request = ++state.searchRequest, domain = state.domain;
  if ($('search-mode').value === 'paper') {
    const query = $('query').value.trim();
    if (!query) { state.searchIds = null; state.searchReasons = {}; state.query = ''; showList(); showMap(); return; }
    $('notice').textContent = '正在查找论文 / Finding papers…';
    try {
      const result = await api.search(domain, query);
      if (request !== state.searchRequest || domain !== state.domain) return;
      state.searchIds = result.items.map(p => p.paper_id);
      state.searchReasons = Object.fromEntries(result.items.map(p => [p.paper_id, p.reason]));
      state.query = ''; state.topicId = state.topics.root;
      clearRecommendations(); showTopics(); showList(); showMap();
      $('expansion').textContent = '';
      $('notice').textContent = `找到 ${result.total} 篇，显示前 ${result.items.length} 篇 / ${result.total} matches in this field. 查看下方论文库 / See the paper library below.`;
      if (result.items.length) await selectPaper(result.items[0].paper_id);
      else {
        state.selectedId = ''; $('seed').textContent = '未找到论文 / No matching paper';
        renderPaperDetails(null); $('facets').textContent = '请换个标题、DOI 或作者试试 / Try another title, DOI or author.';
        document.querySelectorAll('[data-mode]').forEach(button => button.disabled = true);
      }
      $('papers').scrollTop = 0;
    } catch (error) { if (request === state.searchRequest) $('notice').textContent = error.message; }
    return;
  }
  state.searchIds = null; state.searchReasons = {};
  state.query = $('query').value.trim(); showList();
  showMap();
  if (state.query) {
    try {
      const plan = await api.expansion(state.domain, state.query);
      $('expansion').textContent = plan.concept
        ? `CSO：${plan.concept}；可扩展：${plan.terms.join('、') || '无'}` : plan.reason;
    } catch (error) { $('expansion').textContent = error.message; }
  }
});
$('search-mode').addEventListener('change', () => {
  state.searchRequest++; state.searchIds = null; state.searchReasons = {}; state.query = '';
  $('query').value = ''; $('expansion').textContent = '';
  const paper = $('search-mode').value === 'paper';
  $('query').placeholder = paper ? '论文标题、DOI 或作者 / Title, DOI or author' : '主题关键词 / e.g. q-learning';
  $('query-label').textContent = paper ? '论文标题、DOI 或作者 / Title, DOI or author' : '主题关键词 / Topic keywords';
  $('filter').textContent = paper ? '查找论文 / Find paper' : '探索主题 / Explore';
  showList(); showMap(); $('query').focus();
});
$('query').addEventListener('keydown', event => { if (event.key === 'Enter') $('filter').click(); });
$('library-query').addEventListener('input', showList);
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
setActiveMode();
try {
  const data = await api.domains();
  $('domain').replaceChildren();
  for (const domain of data.domains) {
    const option = document.createElement('option'); option.value = domain.id;
    option.textContent = `${domain.label} (${domain.papers})`; $('domain').append(option);
  }
  $('domain').value = state.domain;
  await loadDomain();
} catch (error) { $('notice').textContent = `启动失败：${error.message}`; }
