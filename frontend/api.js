async function get(path, params = {}) {
  const url = new URL(path, window.location.origin);
  Object.entries(params).forEach(([key, value]) => url.searchParams.set(key, value));
  return request(url);
}
async function request(path, options) {
  let response;
  try { response = await fetch(path, options); }
  catch { throw new Error('无法连接本地服务，请确认 run.py 正在运行。'); }
  const data = await response.json().catch(() => {
    throw new Error(`本地服务返回了无法读取的响应（HTTP ${response.status}）。`);
  });
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}
export const api = {
  health: () => get('/api/health'),
  collect: (domain, query) => request('/api/collect', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({domain, query}),
  }),
  collectDomain: (domain) => request('/api/collect', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({domain, scope: 'domain'}),
  }),
  domains: () => get('/api/domains'),
  domainCandidates: (query) => get('/api/domain_candidates', {query}),
  createDomain: (conceptId) => request('/api/domains', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({concept_id: conceptId}),
  }),
  extractFacet: (domain, paperId) => request('/api/extract_facet', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({domain, paper_id: paperId}),
  }),
  papers: (domain) => get('/api/papers', {domain}),
  libraryRanking: (domain, topicId, query) => get('/api/library_ranking', {domain, topic_id: topicId, query}),
  search: (domain, query) => get('/api/search', {domain, query, limit:100}),
  intent: (domain, query) => get('/api/intent', {domain, query}),
  researchAnswer: (domain, question, topicId, seedId) => request('/api/research_answer', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({domain, question, topic_id: topicId, seed_id: seedId}),
  }),
  deepResearch: (domain, question, topicId) => request('/api/deep_research', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({domain, question, topic_id: topicId}),
  }),
  facets: (domain, paperId) => get('/api/facets', {domain, paper_id: paperId}),
  map: (domain) => get('/api/map', {domain}),
  topics: (domain) => get('/api/topics', {domain}),
  expansion: (domain, query) => get('/api/expansion', {domain, query}),
  pilotCompare: (query) => get('/api/pilot_compare', {domain: 'reinforcement_learning', query}),
  recommendations: (params) => get('/api/recommendations', params),
};
