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
  collect: (domain, query) => request('/api/collect', {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({domain, query}),
  }),
  domains: () => get('/api/domains'),
  papers: (domain) => get('/api/papers', {domain}),
  search: (domain, query) => get('/api/search', {domain, query, limit:100}),
  facets: (domain, paperId) => get('/api/facets', {domain, paper_id: paperId}),
  map: (domain) => get('/api/map', {domain}),
  topics: (domain) => get('/api/topics', {domain}),
  expansion: (domain, query) => get('/api/expansion', {domain, query}),
  pilotCompare: (query) => get('/api/pilot_compare', {domain: 'reinforcement_learning', query}),
  recommendations: (params) => get('/api/recommendations', params),
};
