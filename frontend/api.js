async function get(path, params = {}) {
  const url = new URL(path, window.location.origin);
  Object.entries(params).forEach(([key, value]) => url.searchParams.set(key, value));
  const response = await fetch(url);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}
async function post(path, body) {
  const response = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}
export const api = {
  collect: (domain, query) => post('/api/collect', {domain, query}),
  domains: () => get('/api/domains'),
  papers: (domain) => get('/api/papers', {domain}),
  search: (domain, query) => get('/api/search', {domain, query, limit:100}),
  facets: (domain, paperId) => get('/api/facets', {domain, paper_id: paperId}),
  map: (domain) => get('/api/map', {domain}),
  topics: async (domain) => {
    const response = await fetch('/topics.json?v=3');
    if (!response.ok) throw new Error('无法读取 CSO 话题数据');
    return (await response.json())[domain];
  },
  expansion: (domain, query) => get('/api/expansion', {domain, query}),
  pilotCompare: (query) => get('/api/pilot_compare', {domain: 'reinforcement_learning', query}),
  recommendations: (params) => get('/api/recommendations', params),
};
