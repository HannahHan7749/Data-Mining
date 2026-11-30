import {api} from './api.js?v=12';
import {renderMap} from './components/map.js?v=18';
import {buildRegionLayout} from './components/map-regions.js?v=6';
import {renderPapers} from './components/papers.js?v=11';
import {paperSource} from './components/paper-source.js';
import {renderFacets} from './components/facets.js?v=5';
import {renderResearchText} from './components/research-report.js?v=2';

const $ = id => document.getElementById(id);
const state = {domain: '', ready: false, papers: [], map: null, topics: new Map(),
  path: [], otherTopicsOpen: false, selectedId: '', paperHistory: [], highlighted: [], query: '', recommendationRequest: 0, recommendationMode: '',
  searchIds: null, searchReasons: {}, searchRequest: 0, domainRequest: 0, facetRequest: 0, pilotRequest: 0,
  facetSource: '', facetLoading: false, canExtract: false, paperQuery: '',
  libraryRankingKey: '', libraryRanking: null, libraryRankingError: '', libraryRankRequest: 0,
  pendingLibraryScrollId: '', assistantRequest: 0, recentMinimumYear: 0};
const modeButtons = [...document.querySelectorAll('[data-mode]')];
const regionLayouts = new WeakMap();
let collecting = false;
let extractingFacet = false;
let candidateRequest = 0;

function updateWorkspaceNav() {
  const section = ['#seed', '#facet-panel', '#paper-empty-state'].includes(location.hash)
    ? '#explore-map' : location.hash;
  document.querySelectorAll('.workspace-nav a').forEach(link => {
    if (link.getAttribute('href') === section) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  });
}
window.addEventListener('hashchange', updateWorkspaceNav);
updateWorkspaceNav();

function updateControls() {
  const hasPaper = Boolean(state.selectedId);
  document.querySelector('.inspector').classList.toggle('inspector--empty', !hasPaper);
  $('paper-empty-state').hidden = hasPaper;
  document.querySelector('.selected-paper-label').hidden = !hasPaper;
  $('paper-back').hidden = !hasPaper;
  $('seed').hidden = !hasPaper;
  $('paper-details').hidden = !hasPaper;
  $('facet-panel').hidden = !hasPaper;
  const facetLink = document.querySelector('.feature-strip a[href="#facet-panel"], .feature-strip a[href="#paper-empty-state"]');
  if (facetLink) facetLink.href = hasPaper ? '#facet-panel' : '#paper-empty-state';
  $('intent-detect').disabled = !state.ready;
  for (const id of ['query', 'search-mode', 'filter', 'clear-query', 'library-query', 'coverage']) {
    $(id).disabled = !state.ready;
  }
  $('collect').disabled = !state.ready || collecting;
  $('collect-domain').disabled = !state.ready || collecting;
  $('collect-topic').disabled = !state.ready || state.path.length < 2 || collecting;
  $('create-domain').disabled = collecting;
  $('pilot-run').disabled = !state.ready || state.pilotPending;
  const previous = state.paperHistory.at(-1);
  $('paper-back').disabled = !state.ready || !previous;
  $('paper-back').title = previous ? `返回：${state.byPaper?.get(previous.paperId)?.title || '上一篇论文'}` : '';
  for (const button of modeButtons) button.disabled = !state.ready || !state.selectedId;
  const selected = state.byPaper?.get(state.selectedId);
  const modelReady = state.facetSource.startsWith('api:');
  $('extract-facet').disabled = !state.ready || !selected?.has_abstract || !state.canExtract ||
    state.facetLoading || extractingFacet || modelReady;
  $('extract-facet').textContent = extractingFacet ? '正在分析论文……'
    : modelReady ? '已完成模型分析' : '调用 DeepSeek 分析当前论文';
}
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
  state.pendingRecommendation = null;
  state.highlighted = [];
  setActiveMode();
  $('recommendations').textContent = '选择上方推荐方式，探索相关论文。';
  $('recommendation-heading').textContent = '推荐结果';
  $('recommendation-status').textContent = '';
  $('coverage-summary').textContent = '从当前话题选出最多 10 篇论文';
  $('coverage-list').textContent = '点击生成，从右侧候选中选择少量论文。';
}
function clearCoverageMapHighlight() {
  if (state.recommendationMode !== 'coverage' && state.pendingRecommendation !== $('coverage-summary')) return;
  const pending = state.pendingRecommendation === $('coverage-summary');
  state.recommendationRequest++;
  state.pendingRecommendation = null;
  state.highlighted = [];
  setActiveMode();
  if (pending) {
    $('coverage-summary').textContent = '已切换操作；可重新生成导览。';
    $('coverage-list').textContent = '点击生成，从右侧候选中选择少量论文。';
  } else if (!$('coverage-summary').textContent.includes('地图高亮已清除')) {
    $('coverage-summary').textContent += ' · 地图高亮已清除';
  }
}
function clearPaper() {
  state.selectedId = '';
  state.paperHistory = [];
  state.facetSource = '';
  state.facetLoading = false;
  state.facetRequest++;
  $('seed').textContent = '选择一篇论文';
  $('selected-paper-link').hidden = true;
  $('facets').textContent = '选择一篇论文查看分面。';
  renderPaperDetails(null);
  for (const button of modeButtons) button.disabled = true;
  $('extract-facet-status').textContent = '选择有摘要的论文后可按需提取，可能产生 API 费用。';
  updateControls();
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
  if (paper.retrieval_hits?.length) {
    const origins = document.createElement('details');
    const summary = document.createElement('summary'); summary.textContent = '这篇论文由哪些检索词找到';
    const hits = document.createElement('p'); hits.className = 'detail-meta';
    hits.textContent = paper.retrieval_hits.slice(0, 8).map(hit =>
      `“${hit.query}”第 ${hit.page} 页、第 ${hit.rank} 位`).join('；');
    origins.append(summary, hits); element.append(origins);
  }
}
function topicPapers(papers, topicId) {
  if (topicId === state.path[0]) return papers;
  const descendants = new Set([topicId]);
  for (const id of descendants) {
    for (const child of state.topics.get(id).children) descendants.add(child);
  }
  const norm = value => value.toLowerCase().replaceAll(/[_-]/g, ' ').replaceAll(/\s+/g, ' ').trim();
  const terms = new Set([...descendants].map(id => norm(state.topics.get(id).label)));
  return papers.filter(paper => (paper.concept_ids || []).some(id => descendants.has(id)) ||
    (paper.retrieval_hits || []).some(hit => terms.has(norm(hit.query))));
}
function keywordPapers() {
  const titleQuery = $('library-query').value.normalize('NFKC').trim().toLowerCase();
  const topicQuery = state.query.toLowerCase();
  const papers = state.searchIds
    ? state.searchIds.map(id => state.byPaper.get(id)).filter(Boolean)
    : state.papers.filter(paper => !topicQuery || `${paper.title} ${paper.abstract || ''}`.toLowerCase().includes(topicQuery));
  return papers.filter(paper => (!state.recentMinimumYear || Number(paper.year) >= state.recentMinimumYear) &&
    (!titleQuery || paper.title.normalize('NFKC').toLowerCase().includes(titleQuery)));
}
function visiblePapers() {
  return topicPapers(keywordPapers(), state.path.at(-1));
}
async function loadLibraryRanking(key, topicId, query) {
  const domain = state.domain;
  const request = ++state.libraryRankRequest;
  try {
    const result = await api.libraryRanking(domain, topicId, query);
    if (state.libraryRankingKey !== key || state.domain !== domain || request !== state.libraryRankRequest) return;
    state.libraryRanking = Object.fromEntries(result.items.map(item => [item.paper_id, item]));
    state.libraryRankingError = '';
    showList();
    if (state.pendingLibraryScrollId === state.selectedId) {
      const id = state.pendingLibraryScrollId;
      state.pendingLibraryScrollId = '';
      requestAnimationFrame(() => scrollToLibraryPaper(id));
    }
  } catch (error) {
    if (state.libraryRankingKey !== key || state.domain !== domain || request !== state.libraryRankRequest) return;
    state.libraryRankingError = error.message;
    showList();
  }
}
function scrollToLibraryPaper(id) {
  if (state.selectedId !== id) return;
  const container = $('papers');
  const card = [...container.querySelectorAll('[data-paper-id]')]
    .find(node => node.dataset.paperId === id);
  if (!card) return;
  const parent = container.getBoundingClientRect(), target = card.getBoundingClientRect();
  container.scrollTop += target.top - parent.top - (parent.height - target.height) / 2;
}
function showList(papers = visiblePapers()) {
  const path = state.path.map(id => state.topics.get(id)?.label).filter(Boolean);
  const scope = path.join(' › ') || $('domain').selectedOptions[0]?.dataset.label || '当前领域';
  const filter = state.query ? ` · 关键词筛选：“${state.query}”`
    : state.paperQuery ? ` · 查找论文：“${state.paperQuery}”` : '';
  const titleFilter = $('library-query').value.trim();
  const current = `当前范围：${scope}${filter}${state.recentMinimumYear ? ` · ${state.recentMinimumYear} 年起` : ''}${titleFilter ? ` · 标题筛选：“${titleFilter}”` : ''}`;
  $('map-scope').textContent = current;
  $('library-scope').textContent = current;
  const assistantPool = topicPapers(state.papers, state.path.at(-1));
  $('assistant-scope').textContent = `当前问答范围 · ${scope} · ${assistantPool.length} 篇已保存候选`;
  const hasChildren = Boolean(state.topics.get(state.path.at(-1))?.children.length);
  $('coverage-heading').textContent = hasChildren ? '跨方向导览选读' : '本话题优先阅读';
  $('coverage-description').textContent = hasChildren
    ? '右侧按当前话题相关性排列全部候选；这里从同一论文池挑出少量有主题关联、覆盖不同 CSO 下位话题且尽量不重复的论文。入选顺序是算法选择顺序，不是必读顺序，也不代表评价更高。'
    : '当前话题没有下位分支；这里从同一论文池按标题与摘要的主题相关性选出最多 10 篇，便于先读。';
  $('coverage').textContent = hasChildren ? '生成跨方向导览 / Explore different branches' : '生成优先阅读 / Start with relevant papers';
  $('coverage-scope').textContent = `当前选读范围：${scope}（${hasChildren ? '兼顾不同下位话题' : '按本话题相关性排序'}）`;
  $('list-count').textContent = `${papers.length} / ${state.papers.length} 篇`;
  if (!state.searchIds) {
    const topicId = state.path.at(-1);
    const query = state.path.length > 1 ? '' : state.query;
    const key = JSON.stringify([state.domain, topicId, query]);
    if (key !== state.libraryRankingKey) {
      state.libraryRankingKey = key;
      state.libraryRanking = null;
      state.libraryRankingError = '';
      loadLibraryRanking(key, topicId, query);
    }
    if (state.libraryRankingError) {
      $('papers').textContent = `当前话题排序失败：${state.libraryRankingError}。请刷新页面或重新选择话题。`;
      return;
    }
    if (!state.libraryRanking) {
      $('papers').textContent = '正在按当前话题相关性排序……';
      return;
    }
    papers = [...papers].sort((a, b) =>
      (state.libraryRanking[a.paper_id]?.selection_rank ?? Infinity) -
      (state.libraryRanking[b.paper_id]?.selection_rank ?? Infinity));
  }
  renderPapers($('papers'), papers, id => selectPaper(id, {openDetails: true}), state.selectedId,
    state.searchReasons, {}, state.searchIds ? {} : state.libraryRanking);
  if (!papers.length) $('papers').textContent = state.papers.length
    ? '没有匹配论文。可清除关键词或返回上一级概念。'
    : '当前领域尚无已保存的论文。可使用在线查找补充。';
}
function refreshFilters() {
  const papers = visiblePapers();
  if (!papers.some(paper => paper.paper_id === state.selectedId)) clearPaper();
  clearRecommendations();
  showTopics();
  $('papers').scrollTop = 0;
  showList(papers);
  showMap(papers);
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
      ? (Number.isFinite(paper.precision_score)
        ? `图谱分数 ${paper.precision_score.toFixed(4)} · ${paper.precision_reason}` : paper.precision_reason)
      : kind === 'enhanced'
        ? `融合分数 ${paper.score.toFixed(4)} · 命中：${paper.hits.map(hit => `${hit.query} 第${hit.rank}名`).join('；')}${paper.new_vs_equal_budget ? ' · 等预算对照未出现' : ''}`
        : `${paper.year || '年份未提供'} · 原词连续多页`;
    item.append(title, detail); container.append(item);
  }
}
async function runPilotCompare() {
  const request = ++state.pilotRequest;
  state.pilotPending = true;
  const query = $('query').value.trim() || 'reinforcement learning';
  $('pilot-run').disabled = true;
  $('pilot-result').replaceChildren();
  $('pilot-status').textContent = `正在读取 ${query} 的已保存响应……`;
  try {
    const result = await api.pilotCompare(query);
    if (request !== state.pilotRequest) return;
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
    if (request === state.pilotRequest) $('pilot-status').textContent = `无法复现：${error.message}。可先用 Pilot 命令行在线获取并保存该关键词的响应。`;
  } finally {
    if (request === state.pilotRequest) {
      state.pilotPending = false;
      updateControls();
    }
  }
}
function showMap(papers = visiblePapers()) {
  if (!state.map) return;
  const topicId = state.path.at(-1), topic = state.topics.get(topicId);
  if (!regionLayouts.has(state.map)) regionLayouts.set(state.map, new Map());
  const layouts = regionLayouts.get(state.map);
  if (!layouts.has(topicId)) {
    const scope = topicPapers(state.papers, topicId);
    const branches = topic.children.filter(id => !state.path.includes(id)).map(id => ({
      id, label: state.topics.get(id).label, papers: topicPapers(scope, id),
    }));
    layouts.set(topicId, buildRegionLayout(state.map.points, scope, topic, branches));
  }
  const mainLayout = layouts.get(topicId);
  const otherCount = mainLayout.otherBranches.length;
  const inOtherTopics = state.otherTopicsOpen && otherCount > 0;
  const groupId = `other:${topicId}`;
  if (inOtherTopics && !layouts.has(groupId)) {
    const group = mainLayout.regions.find(region => region.id === mainLayout.otherId);
    const groupedPapers = state.papers.filter(paper => group.members.has(paper.paper_id));
    layouts.set(groupId, buildRegionLayout(state.map.points, groupedPapers,
      {id: groupId, label: group.label}, mainLayout.otherBranches, otherCount));
  }
  const layout = inOtherTopics ? layouts.get(groupId) : mainLayout;
  const visibleIds = new Set(papers.map(paper => paper.paper_id).filter(id => !inOtherTopics || layout.positions.has(id)));
  const map = $('map');
  renderMap(map, state.map, {onSelect: id => selectPaper(id, {fromMap: true}),
    onTopic: id => {
      $('topic-picker').open = true;
      choosePath([...state.path, id]);
    }, onOtherTopics: () => {
      clearCoverageMapHighlight();
      state.otherTopicsOpen = true;
      showMap();
      map.querySelector('.map-back-to-topics')?.focus({preventScroll: true});
    }, onBack: inOtherTopics ? () => {
      clearCoverageMapHighlight();
      state.otherTopicsOpen = false;
      showMap();
      map.querySelector(`[data-map-topic="${mainLayout.otherId}"]`)?.focus({preventScroll: true});
    } : null, mapTitle: inOtherTopics ? `其他 ${otherCount} 个子话题` : '',
    papers: state.papers, layout, selectedId: state.selectedId,
    highlightedIds: state.highlighted, visibleIds,
    mode: state.recommendationMode});
}
function showTopics() {
  const path = $('topic-path');
  path.replaceChildren();
  for (const [index, id] of state.path.entries()) {
    const label = state.topics.get(id).label;
    if (index === state.path.length - 1) {
      const current = document.createElement('span');
      current.setAttribute('aria-current', 'location');
      current.tabIndex = -1;
      current.textContent = label;
      path.append(current);
    } else {
      const button = document.createElement('button');
      button.textContent = label;
      button.addEventListener('click', () => choosePath(state.path.slice(0, index + 1)));
      path.append(button, ' › ');
    }
  }
  $('topic-children').replaceChildren();
  const children = state.topics.get(state.path.at(-1)).children.filter(id => !state.path.includes(id));
  const pool = visiblePapers();
  for (const child of children) {
    const count = topicPapers(pool, child).length;
    const button = document.createElement('button');
    button.textContent = `${state.topics.get(child).label} · ${count}`;
    button.title = '计数包含该话题及其下位话题，并随关键词筛选更新';
    button.addEventListener('click', () => choosePath([...state.path, child]));
    $('topic-children').append(button);
  }
  if (!children.length) $('topic-children').textContent = '此话题没有下位主题';
}
function choosePath(path) {
  state.assistantRequest++;
  $('assistant-status').textContent = '已切换话题；此前的问答结果不再代表当前范围。';
  $('assistant-answer').replaceChildren();
  state.path = path;
  state.otherTopicsOpen = false;
  if (state.recommendationMode === 'coverage' || state.pendingRecommendation === $('coverage-summary')) clearRecommendations();
  refreshFilters();
  updateControls();
  $('topic-path').querySelector('[aria-current]').focus({preventScroll: true});
  $('notice').textContent = `当前话题匹配 ${visiblePapers().length} 篇已保存论文。`;
}
async function selectPaper(id, {fromMap = false, openDetails = false, recordHistory = true} = {}) {
  const paper = state.byPaper.get(id);
  if (!paper) return;
  const visible = visiblePapers().includes(paper);
  if (recordHistory && state.selectedId && state.selectedId !== id) {
    state.paperHistory.push({paperId: state.selectedId,
      mode: state.recommendationMode === 'coverage' ? '' : state.recommendationMode});
    if (state.paperHistory.length > 20) state.paperHistory.shift();
  }
  if (state.selectedId !== id) {
    if (state.recommendationMode === 'coverage' || state.pendingRecommendation === $('coverage-summary'))
      clearCoverageMapHighlight();
    else clearRecommendations();
  }
  state.selectedId = id;
  for (const card of $('coverage-list').querySelectorAll('[data-paper-id]')) {
    const selected = card.dataset.paperId === id;
    card.classList.toggle('paper-selected', selected);
    const button = card.querySelector('button');
    if (button) {
      button.textContent = selected ? '当前种子' : '选为种子';
      button.setAttribute('aria-pressed', String(selected));
      button.classList.toggle('selected', selected);
    }
  }
  state.facetSource = '';
  state.facetLoading = true;
  $('seed').textContent = paper.title;
  $('selected-paper-link').hidden = false;
  $('selected-paper-link').textContent = visible ? '查看当前论文、证据与推荐' : '查看当前论文（筛选范围外）';
  renderPaperDetails(paper);
  $('facets').textContent = '正在读取问题、方法与证据……';
  $('extract-facet-status').textContent = '正在检查已保存的分面。';
  for (const button of modeButtons) button.disabled = false;
  updateControls();
  showList(); showMap();
  if (openDetails) $('seed').focus();
  if (fromMap && visible) {
    if (!state.searchIds && !state.libraryRanking) state.pendingLibraryScrollId = id;
    else requestAnimationFrame(() => scrollToLibraryPaper(id));
  }
  const request = ++state.facetRequest;
  try {
    const facets = await api.facets(state.domain, id);
    if (request === state.facetRequest) {
      state.facetSource = facets.source || '';
      renderFacets($('facets'), facets);
      $('extract-facet-status').textContent = state.facetSource.startsWith('api:')
        ? '显示已保存的模型分析。'
        : !paper.has_abstract ? '这篇论文没有摘要，暂时无法提取分面。'
          : state.canExtract ? '可分析当前这篇论文，可能产生 API 费用。'
            : '本地服务未配置 MODEL_API_KEY。仍可查看已有证据和推荐。';
    }
  } catch (error) {
    if (request === state.facetRequest) {
      $('facets').textContent = `读取分面失败：${error.message}。可重新选择论文重试。`;
      $('extract-facet-status').textContent = '请重新选择论文，确认是否已有模型结果。';
    }
  } finally {
    if (request === state.facetRequest) {
      state.facetLoading = false;
      updateControls();
    }
  }
}
$('paper-back').addEventListener('click', async () => {
  const previous = state.paperHistory.pop();
  if (!previous) return;
  updateControls();
  await selectPaper(previous.paperId, {openDetails: true, recordHistory: false});
  if (previous.mode && state.selectedId === previous.paperId) recommend(previous.mode);
});
$('paper-empty-topic').addEventListener('click', () => {
  $('topic-picker').open = true;
  $('topic-picker').scrollIntoView({behavior: 'smooth', block: 'center'});
  $('topic-picker').querySelector('summary').focus({preventScroll: true});
});
$('extract-facet').addEventListener('click', async () => {
  const domain = state.domain;
  const paperId = state.selectedId;
  if ($('extract-facet').disabled) return;
  extractingFacet = true;
  updateControls();
  $('extract-facet-status').textContent = '正在调用 DeepSeek 分析这篇论文并保存结果，可能需要等待……';
  try {
    const result = await api.extractFacet(domain, paperId);
    if (state.domain !== domain || state.selectedId !== paperId) return;
    state.facetRequest++;
    state.facetLoading = false;
    state.facetSource = result.facet.source || '';
    renderFacets($('facets'), result.facet);
    $('extract-facet-status').textContent = result.cached
      ? '已读取此前保存的模型分析，没有再次调用 API。'
      : '分析已保存。可按提取到的分面尝试相关推荐。';
    clearRecommendations();
    showMap();
  } catch (error) {
    if (state.domain === domain && state.selectedId === paperId)
      $('extract-facet-status').textContent = `分析失败：${error.message}`;
  } finally {
    extractingFacet = false;
    updateControls();
  }
});
function resetSearch() {
  state.searchRequest++;
  state.searchIds = null;
  state.searchReasons = {};
  state.query = '';
  state.recentMinimumYear = 0;
  state.paperQuery = '';
  $('query').value = '';
  $('library-query').value = '';
  $('expansion').textContent = '';
}
async function loadDomain({preserveFilters = false} = {}) {
  if (!preserveFilters) state.otherTopicsOpen = false;
  state.assistantRequest++;
  $('intent-plan').hidden = true;
  $('assistant-answer').replaceChildren();
  $('assistant-status').textContent = '';
  const request = ++state.domainRequest;
  const domain = $('domain').value;
  const path = preserveFilters ? state.path : [];
  const selectedId = preserveFilters ? state.selectedId : '';
  if (!preserveFilters) resetSearch();
  else state.searchRequest++;
  state.pilotRequest++;
  state.pilotPending = false;
  state.ready = false; state.domain = domain; state.map = null; state.path = [];
  state.libraryRankRequest++; state.libraryRankingKey = ''; state.libraryRanking = null;
  state.libraryRankingError = ''; state.pendingLibraryScrollId = '';
  $('retry').hidden = true;
  $('notice').textContent = '正在加载领域论文与概念……';
  if (!preserveFilters) $('collection-status').hidden = true;
  for (const id of ['map-scope', 'library-scope', 'coverage-scope']) $(id).textContent = '正在加载范围……';
  $('topic-path').replaceChildren();
  $('topic-children').replaceChildren();
  $('papers').textContent = '正在加载论文……';
  $('list-count').textContent = '';
  $('map').classList.remove('map-expanded');
  $('map').textContent = '正在生成地图……';
  clearPaper();
  clearRecommendations();
  $('pilot-panel').hidden = domain !== 'reinforcement_learning';
  $('pilot-panel').open = false;
  $('pilot-result').replaceChildren();
  $('pilot-status').textContent = '可输入 reinforcement learning 或 q-learning 后运行。';
  updateControls();
  try {
    const [data, topics] = await Promise.all([api.papers(domain), api.topics(domain)]);
    if (request !== state.domainRequest) return;
    state.papers = data.papers;
    state.byPaper = new Map(data.papers.map(paper => [paper.paper_id, paper]));
    state.topics = new Map(topics.nodes.map(topic => [topic.id, topic]));
    state.path = [topics.root];
    for (const id of path.slice(1)) {
      if (!state.topics.get(state.path.at(-1)).children.includes(id)) break;
      state.path.push(id);
    }
    if (state.paperQuery) {
      try {
        const ranked = await api.search(domain, state.paperQuery);
        if (request !== state.domainRequest) return;
        setPaperMatches(ranked, state.paperQuery);
      } catch (error) {
        if (request !== state.domainRequest) return;
        $('expansion').textContent = `论文检索结果未能刷新：${error.message}。可重新点击“查找论文”。`;
      }
    }
    const option = $('domain').selectedOptions[0];
    option.textContent = `${option.dataset.label} (${data.total})`;
    state.ready = true;
    $('notice').textContent = `${option.dataset.label} · ${data.total} 篇已保存论文 · ${data.with_abstract} 篇有摘要`;
    updateControls();
    showTopics(); showList();
    if (state.byPaper.has(selectedId)) selectPaper(selectedId);
  } catch (error) {
    if (request !== state.domainRequest) return;
    state.ready = false;
    updateControls();
    $('notice').textContent = `加载领域失败：${error.message}`;
    $('papers').textContent = '论文暂不可用。';
    $('map').textContent = '地图暂不可用。';
    for (const id of ['map-scope', 'library-scope', 'coverage-scope']) $(id).textContent = '范围暂不可用。';
    $('retry').hidden = false;
    return;
  }
  try {
    const map = await api.map(domain);
    if (request !== state.domainRequest) return;
    state.map = map;
    showMap();
  } catch (error) {
    if (request !== state.domainRequest) return;
    $('map').textContent = `地图加载失败：${error.message}`;
    $('retry').hidden = false;
  }
}
async function recommend(mode) {
  const request = ++state.recommendationRequest;
  if (state.pendingRecommendation) state.pendingRecommendation.textContent = '已切换推荐方式。';
  const status = $(mode === 'coverage' ? 'coverage-summary' : 'recommendation-status');
  const list = $(mode === 'coverage' ? 'coverage-list' : 'recommendations');
  state.pendingRecommendation = status;
  status.textContent = '正在生成……';
  list.replaceChildren();
  setActiveMode();
  state.highlighted = [];
  showMap();
  try {
    const query = mode === 'coverage' && $('search-mode').value === 'topic' && state.path.length === 1
      ? state.query : '';
    const topicId = state.path.at(-1);
    const result = await api.recommendations({domain: state.domain, mode,
      seed_id: state.selectedId, query, topic_id: topicId, limit: mode === 'coverage' ? 10 : 5});
    if (request !== state.recommendationRequest) return;
    if (mode === 'coverage' && (result.topic_id !== topicId || !result.strategy ||
        result.items.some(item => !item.selection?.new_subtopic_ids))) {
      throw new Error('本地服务仍在运行旧版程序。请在运行服务的终端按 Ctrl+C，重新运行 python run.py，再刷新页面。');
    }
    setActiveMode(mode);
    state.highlighted = result.items.map(x => x.paper_id);
    showMap();
    const reasons = Object.fromEntries(result.items.map(x => [x.paper_id, x.reason]));
    const ranking = Object.fromEntries(result.items.map(x => [x.paper_id, x]));
    const items = result.items.map(x => state.byPaper.get(x.paper_id)).filter(Boolean);
    const visible = new Set(visiblePapers().map(paper => paper.paper_id));
    const outside = items.filter(paper => !visible.has(paper.paper_id)).length;
    const mapNote = outside ? ` · 地图额外标出筛选范围外的 ${outside} 篇` : '';
    if (mode === 'coverage') {
      const concepts = new Set(items.flatMap(p => p.concept_ids || []));
      const source = result.query_source === 'user' ? '输入主题' : '当前话题';
      const strategy = result.strategy === 'relevance' ? '本话题精选' : '跨方向导览';
      const branches = result.strategy === 'diverse' ? ` · 覆盖 ${(result.covered_subtopic_ids || []).length} 个下位话题` : '';
      status.textContent = `${result.topic_label} · ${strategy} · ${items.length}/${result.scope_total} 篇 · ${concepts.size} 个已映射概念${branches} · ${source}：${result.effective_query}${mapNote}`;
      renderPapers($('coverage-list'), items, id => selectPaper(id, {openDetails: true}), state.selectedId, reasons, {}, ranking);
    } else {
      const label = {overall:'整体相近', other_methods:'相近问题的不同方法', other_applications:'相近方法的其他应用', author_hops:'同作者及合作者的工作'}[mode];
      $('recommendation-heading').textContent = `${label} · ${items.length} 篇`;
      const missingAbstract = mode !== 'author_hops' && !state.byPaper.get(state.selectedId)?.has_abstract;
      const emptyMessage = missingAbstract
        ? (mode === 'overall' ? '这篇论文没有摘要，无法比较标题与摘要的整体相似度。'
          : '这篇论文没有摘要，无法抽取研究问题、方法和应用场景，因此无法判断哪些论文符合当前比较方式。')
        : result.message || '暂无匹配结果。';
      status.textContent = items.length
        ? (mode === 'overall' ? '按标题和摘要比较文本相似度' : result.message || '') + mapNote
        : emptyMessage;
      const comparisons = Object.fromEntries(result.items.filter(x => x.comparison).map(x => [x.paper_id, x.comparison]));
      renderPapers($('recommendations'), items, id => selectPaper(id, {openDetails: true}), state.selectedId, reasons, comparisons, ranking);
      if (!items.length && (result.status !== 'ready' || missingAbstract)) {
        $('recommendations').textContent = emptyMessage;
      }
    }
  } catch (error) {
    if (request === state.recommendationRequest) status.textContent = `生成失败：${error.message}`;
  } finally {
    if (request === state.recommendationRequest) state.pendingRecommendation = null;
  }
}
$('domain').addEventListener('change', () => loadDomain());
function setPaperMatches(result, query) {
  state.paperQuery = query;
  state.searchIds = result.items.map(paper => paper.paper_id);
  state.searchReasons = Object.fromEntries(result.items.map(paper => [paper.paper_id, paper.reason]));
}
async function runSearch() {
  $('library-query').value = '';
  const request = ++state.searchRequest, domain = state.domain;
  const query = $('query').value.trim();
  if ($('search-mode').value === 'paper') {
    if (!query) { resetSearch(); refreshFilters(); return; }
    $('notice').textContent = '正在查找论文 / Finding papers…';
    try {
      const result = await api.search(domain, query);
      if (request !== state.searchRequest || domain !== state.domain) return;
      setPaperMatches(result, query);
      state.query = ''; state.path = state.path.slice(0, 1);
      refreshFilters();
      $('expansion').textContent = '';
      $('notice').textContent = `找到 ${result.total} 篇，显示前 ${result.items.length} 篇 / ${result.total} matches in this field. 查看下方论文库 / See the paper library below.`;
      if (result.items.length) selectPaper(result.items[0].paper_id);
    } catch (error) { if (request === state.searchRequest) $('notice').textContent = error.message; }
    return;
  }
  state.searchIds = null; state.searchReasons = {}; state.paperQuery = '';
  state.query = query;
  refreshFilters();
  $('notice').textContent = `当前筛选匹配 ${visiblePapers().length} 篇已保存论文。`;
  $('expansion').textContent = query ? '正在查找 CSO 概念……' : '';
  if (query) {
    try {
      const plan = await api.expansion(domain, query);
      if (request !== state.searchRequest) return;
      $('expansion').textContent = plan.concept
        ? `CSO：${plan.concept}；可扩展：${plan.terms.join('、') || '无'}` : plan.reason;
    } catch (error) { if (request === state.searchRequest) $('expansion').textContent = error.message; }
  }
}
$('filter').addEventListener('click', runSearch);
async function detectSearchIntent() {
  const query = $('intent-query').value.trim();
  if (!query) { $('assistant-status').textContent = '请先输入要搜索或提问的内容。'; return; }
  const request = ++state.assistantRequest, domain = state.domain;
  $('assistant-status').textContent = '正在识别意图……';
  $('intent-plan').hidden = true;
  $('assistant-answer').replaceChildren();
  try {
    const result = await api.intent(domain, query);
    if (request !== state.assistantRequest || domain !== state.domain) return;
    $('intent-action').value = result.intent;
    $('intent-action').dispatchEvent(new Event('change'));
    $('intent-target').value = result.target || result.query;
    $('intent-reason').textContent = `${result.label}：${result.reason} 请核对关键词和执行方式。`;
    $('intent-plan').hidden = false;
    $('assistant-status').textContent = '识别完成。';
  } catch (error) {
    if (request === state.assistantRequest) $('assistant-status').textContent = error.message;
  }
}
async function executeSearchIntent() {
  const action = $('intent-action').value;
  const target = $('intent-target').value.trim();
  if (!target && !['other_methods', 'other_applications'].includes(action)) {
    $('assistant-status').textContent = '请填写关键词或问题。'; return;
  }
  if (action !== 'coverage') {
    clearCoverageMapHighlight();
    showMap();
  }
  $('assistant-answer').replaceChildren();
  if (action === 'deep_research') {
    const request = ++state.assistantRequest, domain = state.domain, topicId = state.path.at(-1);
    $('assistant-status').textContent = '正在拆解问题、逐项检索并撰写带来源的概览；通常需要等待两次模型调用……';
    try {
      const result = await api.deepResearch(domain, target, topicId);
      if (request !== state.assistantRequest || domain !== state.domain || topicId !== state.path.at(-1)) return;
      renderAssistantResult(result, result.report, '分步骤研究概览');
      $('assistant-status').textContent = result.generated
        ? `报告基于当前话题的 ${result.scope_total} 篇已保存候选；请核查引用是否支持结论。`
        : '当前论文证据不足，未生成研究报告。';
    } catch (error) {
      if (request === state.assistantRequest) $('assistant-status').textContent = `研究概览失败：${error.message}`;
    }
    return;
  }
  if (action === 'qa') {
    if (state.query === target) { resetSearch(); refreshFilters(); }
    const request = ++state.assistantRequest, domain = state.domain, topicId = state.path.at(-1);
    $('assistant-status').textContent = '正在从当前话题的已保存论文中找证据并生成回答……';
    try {
      const result = await api.researchAnswer(domain, target, topicId, state.selectedId);
      if (request !== state.assistantRequest || domain !== state.domain || topicId !== state.path.at(-1)) return;
      renderAssistantResult(result, result.answer, '论文证据问答');
      $('assistant-status').textContent = result.generated ? '回答已生成；请通过下方摘要与原论文核查。' : '当前没有足够的可用摘要。';
    } catch (error) {
      if (request === state.assistantRequest) $('assistant-status').textContent = `问答失败：${error.message}`;
    }
    return;
  }
  if (action === 'other_methods' || action === 'other_applications') {
    if (!state.selectedId) { $('assistant-status').textContent = '请先从地图或论文库选择一篇种子论文。'; return; }
    await recommend(action);
    $('assistant-status').textContent = $('recommendation-status').textContent.startsWith('生成失败')
      ? $('recommendation-status').textContent : '已在当前论文的“问题—方法探索”中显示推荐。';
    $('facet-panel').scrollIntoView({behavior: 'smooth', block: 'start'});
    return;
  }
  state.recentMinimumYear = action === 'recent' ? new Date().getFullYear() - 5 : 0;
  $('query').value = target;
  $('search-mode').value = action === 'paper' ? 'paper' : 'topic';
  await runSearch();
  if (action === 'coverage') {
    await recommend('coverage');
    $('coverage-panel').scrollIntoView({behavior: 'smooth', block: 'start'});
    $('assistant-status').textContent = $('coverage-summary').textContent.startsWith('生成失败')
      ? $('coverage-summary').textContent : '已根据当前主题生成跨方向导览。';
  } else {
    $('assistant-status').textContent = action === 'paper' ? '已按标题或 DOI 查找本地论文。' : action === 'recent'
      ? `已筛选 ${state.recentMinimumYear} 年起的已保存论文。` : '已在当前领域探索主题；在线扩充请使用“在线查找”。';
    (action === 'paper' ? $('papers') : $('explore-map')).scrollIntoView({behavior: 'smooth', block: 'start'});
  }
}
function renderAssistantResult(result, body, label) {
  const container = $('assistant-answer'); container.replaceChildren();
  const sources = result.sources || [];
  const jumpToSource = number => {
    const card = document.getElementById(`assistant-source-${number}`);
    if (!card) return;
    card.open = true;
    card.scrollIntoView({behavior: 'smooth', block: 'center'});
    card.classList.add('source-focus');
    setTimeout(() => card.classList.remove('source-focus'), 1800);
  };
  if (result.tasks?.length) {
    const plan = document.createElement('section'); plan.className = 'assistant-steps';
    const heading = document.createElement('h3'); heading.textContent = `研究路径 · ${result.tasks.length} 个子问题`;
    const note = document.createElement('p'); note.className = 'help';
    note.textContent = '每一步单独检索当前话题的论文；候选仍需核查。';
    const grid = document.createElement('div'); grid.className = 'assistant-step-grid';
    result.tasks.forEach((task, index) => {
      const card = document.createElement('article'); card.className = 'assistant-step';
      const number = document.createElement('span'); number.className = 'assistant-step-number';
      number.textContent = String(index + 1).padStart(2, '0');
      const title = document.createElement('h4'); title.textContent = task.question;
      const terms = document.createElement('p'); terms.className = 'assistant-step-terms';
      terms.textContent = `检索词 · ${task.search_terms.join(' · ')}`;
      const matches = document.createElement('div'); matches.className = 'assistant-step-matches';
      if (!task.candidates.length) matches.textContent = '当前论文池中未找到候选';
      else {
        const caption = document.createElement('span'); caption.textContent = '候选论文'; matches.append(caption);
        task.candidates.forEach(item => {
          const button = document.createElement('button'); button.type = 'button';
          button.textContent = `[${item.source_number}]`;
          button.addEventListener('click', () => jumpToSource(item.source_number));
          matches.append(button);
        });
      }
      card.append(number, title, terms, matches); grid.append(card);
    });
    plan.append(heading, note, grid); container.append(plan);
  }
  const workspace = document.createElement('div'); workspace.className = 'assistant-output-grid';
  const report = document.createElement('article'); report.className = 'assistant-report';
  const reportHeading = document.createElement('div'); reportHeading.className = 'assistant-result-heading';
  const heading = document.createElement('h3'); heading.textContent = label;
  const level = document.createElement('span'); level.textContent = '证据范围：论文标题与摘要';
  reportHeading.append(heading, level);
  const content = document.createElement('div'); content.className = 'research-prose';
  renderResearchText(content, body, jumpToSource);
  report.append(reportHeading, content); workspace.append(report);
  if (sources.length) {
    const evidence = document.createElement('aside'); evidence.className = 'assistant-evidence';
    const title = document.createElement('h3'); title.textContent = `来源论文 · ${sources.length}`;
    const help = document.createElement('p'); help.textContent = '点开摘要核对；点击报告中的编号可定位到这里。';
    evidence.append(title, help);
    sources.forEach((source, index) => {
      const card = document.createElement('details'); card.className = 'assistant-source';
      card.id = `assistant-source-${index + 1}`;
      if (index === 0 && result.cited.includes(index + 1)) card.open = true;
      const summary = document.createElement('summary');
      const badge = document.createElement('span'); badge.className = 'assistant-source-number';
      badge.textContent = `[${index + 1}]`;
      const name = document.createElement('strong'); name.textContent = source.title;
      summary.append(badge, name);
      if (result.cited.includes(index + 1)) {
        const used = document.createElement('span'); used.className = 'assistant-source-used';
        used.textContent = '已引用'; summary.append(used);
      }
      const meta = document.createElement('p'); meta.className = 'assistant-source-meta';
      meta.textContent = source.year ? `${source.year} · 当前论文池` : '当前论文池';
      const excerpt = document.createElement('p'); excerpt.className = 'assistant-source-abstract';
      excerpt.textContent = source.abstract;
      const open = document.createElement('button'); open.type = 'button';
      open.textContent = '在研究地图查看这篇论文 ↗';
      open.addEventListener('click', () => {
        selectPaper(source.paper_id, {openDetails: true});
        $('explore-map').scrollIntoView({behavior: 'smooth', block: 'start'});
      });
      card.append(summary, meta, excerpt, open); evidence.append(card);
    });
    workspace.append(evidence);
  }
  container.append(workspace);
}
$('intent-action').addEventListener('change', () => {
  const action = $('intent-action').value;
  $('intent-action-help').textContent = action === 'deep_research'
    ? '先拆解问题再生成报告，最多两次模型调用；只使用当前话题已保存论文。'
    : action === 'qa' ? '回答需要一次模型调用，来源仅限当前话题的标题与摘要。'
      : ['other_methods', 'other_applications'].includes(action)
        ? '请先在地图或论文库选一篇种子论文。'
        : '这个操作使用当前已保存的论文，不会自动在线获取新论文。';
});
$('intent-detect').addEventListener('click', detectSearchIntent);
document.querySelectorAll('[data-assistant-example]').forEach(button => button.addEventListener('click', () => {
  $('intent-query').value = button.dataset.assistantExample;
  detectSearchIntent();
  $('research-assistant').scrollIntoView({behavior: 'smooth', block: 'start'});
}));
$('intent-execute').addEventListener('click', executeSearchIntent);
$('intent-query').addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.isComposing) detectSearchIntent();
});
$('search-mode').addEventListener('change', () => {
  resetSearch();
  const paper = $('search-mode').value === 'paper';
  $('query').placeholder = paper ? '论文标题、DOI 或作者 / Title, DOI or author' : '主题关键词 / e.g. q-learning';
  $('query-label').textContent = paper ? '论文标题、DOI 或作者 / Title, DOI or author' : '主题关键词 / Topic keywords';
  $('filter').textContent = paper ? '查找论文 / Find paper' : '探索主题 / Explore';
  refreshFilters(); $('query').focus();
});
$('clear-query').addEventListener('click', () => {
  resetSearch();
  refreshFilters();
  $('notice').textContent = '已清除关键词筛选。';
  $('query').focus();
});
$('query').addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.isComposing) $('filter').click();
});
$('library-query').addEventListener('input', refreshFilters);
$('coverage').addEventListener('click', () => recommend('coverage'));
$('open-topic-picker').addEventListener('click', () => {
  $('topic-picker').open = true;
  $('topic-picker').scrollIntoView({behavior: 'smooth', block: 'center'});
});
$('pilot-run').addEventListener('click', runPilotCompare);
function collectionSummary(result) {
  const issue = result.errors[0];
  const processed = `完成 ${result.completed_requests.length}/${result.planned_requests.length} 次检索，新增或补全 ${result.new_papers} 篇，共保存 ${result.total} 篇。`;
  return issue ? `${processed} ${result.errors.length} 次请求失败，首个错误：${issue.term}（${issue.error}）。` : processed;
}
async function collectPapers(lookup, pendingMessage, status) {
  if (collecting) return;
  const domain = state.domain;
  status.hidden = false;
  collecting = true;
  updateControls();
  status.textContent = pendingMessage;
  try {
    const result = await lookup(domain);
    if (state.domain !== domain) {
      updateDomainCount(domain, result.total);
      return;
    }
    if (result.completed_requests.length) await loadDomain({preserveFilters: true});
    if (state.domain !== domain) return;
    if (state.ready || status !== $('notice')) {
      status.hidden = false;
      status.textContent = collectionSummary(result);
    }
  } catch (error) {
    if (state.domain === domain) {
      status.hidden = false;
      status.textContent = `在线获取失败：${error.message}`;
    }
  } finally { collecting = false; updateControls(); }
}
function updateDomainCount(domain, total) {
  const option = [...$('domain').options].find(entry => entry.value === domain);
  if (option) option.textContent = `${option.dataset.label} (${total})`;
}
$('collect').addEventListener('click', () => {
  const query = $('query').value.trim();
  if (!query) { $('notice').textContent = '请输入关键词再在线查找。'; $('query').focus(); return; }
  collectPapers(domain => api.collect(domain, query), `正在向 Acemap 查找“${query}”……`, $('notice'));
});
$('collect-domain').addEventListener('click', () => {
  const label = $('domain').selectedOptions[0].dataset.label;
  collectPapers(api.collectDomain, `正在从 Acemap 扩充“${label}”的论文池……`, $('collection-status'));
});
$('collect-topic').addEventListener('click', () => {
  const topic = state.topics.get(state.path.at(-1)).label;
  collectPapers(domain => api.collect(domain, topic), `正在从 Acemap 补充“${topic}”的论文……`, $('collection-status'));
});
$('new-domain-query').addEventListener('input', () => {
  candidateRequest++;
  $('domain-candidates').hidden = true;
  $('create-domain').hidden = true;
  $('domain-notice').textContent = '';
});
$('find-domain').addEventListener('click', async () => {
  const request = ++candidateRequest;
  const query = $('new-domain-query').value.trim();
  const notice = $('domain-notice');
  if (!query) { notice.textContent = '请输入要查找的 CSO 概念。'; $('new-domain-query').focus(); return; }
  notice.textContent = '正在匹配 CSO 概念……';
  $('domain-candidates').hidden = true;
  $('create-domain').hidden = true;
  try {
    const result = await api.domainCandidates(query);
    if (request !== candidateRequest) return;
    const select = $('domain-candidates'); select.replaceChildren();
    for (const candidate of result.candidates) {
      const option = document.createElement('option');
      option.value = candidate.id;
      option.textContent = `${candidate.label}（${candidate.aliases.join('、')}）`;
      option.dataset.label = candidate.label;
      select.append(option);
    }
    select.hidden = !result.candidates.length;
    $('create-domain').hidden = !result.candidates.length;
    notice.textContent = result.candidates.length
      ? `找到 ${result.candidates.length} 个概念。请确认后创建；首次在线获取可能需要等待。`
      : 'CSO 的计算机领域中未找到匹配概念，请尝试英文全称或更短的关键词。';
  } catch (error) { if (request === candidateRequest) notice.textContent = error.message; }
});
$('new-domain-query').addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.isComposing) $('find-domain').click();
});
$('create-domain').addEventListener('click', async () => {
  const selected = $('domain-candidates').selectedOptions[0];
  if (!selected || collecting) return;
  const request = state.domainRequest;
  const notice = $('domain-notice');
  $('create-domain').disabled = true;
  collecting = true;
  updateControls();
  notice.textContent = '正在保存领域并从 Acemap 获取首批论文……';
  try {
    const domain = await api.createDomain(selected.value);
    if (![...$('domain').options].some(option => option.value === domain.id)) {
      const option = document.createElement('option');
      option.value = domain.id; option.dataset.label = domain.label;
      option.textContent = `${domain.label} (0)`; $('domain').append(option);
    }
    if (request === state.domainRequest) {
      $('domain').value = domain.id;
      await loadDomain();
    }
    try {
      const result = await api.collectDomain(domain.id);
      if (state.domain === domain.id && result.completed_requests.length) await loadDomain({preserveFilters: true});
      else if (state.domain !== domain.id) updateDomainCount(domain.id, result.total);
      notice.textContent = `“${domain.label}”已保存。 ${collectionSummary(result)}`;
    } catch (error) {
      notice.textContent = `领域已保存，但在线获取失败：${error.message}。可在该领域使用上方“在线查找”重试。`;
    }
  } catch (error) { notice.textContent = `创建领域失败：${error.message}`; }
  finally { collecting = false; $('create-domain').disabled = false; updateControls(); }
});
modeButtons.forEach(button => button.addEventListener('click', () => recommend(button.dataset.mode)));
setActiveMode();
async function start() {
  $('retry').hidden = true;
  $('notice').textContent = '正在加载研究领域……';
  try {
    const [data, health] = await Promise.all([api.domains(), api.health()]);
    state.canExtract = health.facet_extraction_available === true;
    const warning = $('server-warning');
    warning.hidden = health.api_version === 'deep-research-v1';
    if (!warning.hidden) warning.textContent = '页面代码已更新，但本地服务仍在运行旧版程序。请在运行服务的终端按 Ctrl+C，重新运行 python run.py，再刷新页面。';
    if (!data.domains.length) throw new Error('服务尚未配置可用领域。');
    $('domain').replaceChildren();
    for (const domain of data.domains) {
      const option = document.createElement('option');
      option.value = domain.id;
      option.dataset.label = domain.label;
      option.textContent = `${domain.label} (${domain.papers})`;
      $('domain').append(option);
    }
    $('domain').disabled = false;
    if (data.domains.some(domain => domain.id === 'reinforcement_learning')) $('domain').value = 'reinforcement_learning';
    await loadDomain();
  } catch (error) {
    $('notice').textContent = `启动失败：${error.message}`;
    $('map').textContent = '地图暂不可用。';
    $('retry').hidden = false;
  }
}
$('retry').addEventListener('click', () => state.domain ? loadDomain() : start());
start();
