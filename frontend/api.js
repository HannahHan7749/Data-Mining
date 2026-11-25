// C's single API entry point. No model keys or provider calls belong here.
async function get(path, params = {}) {
  const url = new URL(path, window.location.origin);
  Object.entries(params).forEach(([key, value]) => url.searchParams.set(key, value));
  const response = await fetch(url);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

export const api = {
  papers: () => get("/api/papers"),
  concepts: () => get("/api/concepts"),
  facets: (paperId) => get("/api/facets", { paper_id: paperId }),
  map: () => get("/api/map"),
  recommendations: (params) => get("/api/recommendations", params),
};
