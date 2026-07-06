const BASE = "http://localhost:8000";

async function getJSON(path) {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`GET ${path} failed: ${res.status}`);
  return res.json();
}

async function postJSON(path, body) {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`POST ${path} failed: ${res.status}`);
  return res.json();
}

export const api = {
  health: () => getJSON("/api/health"),
  chat: (payload) => postJSON("/api/chat", payload),
  dashboardOverview: () => getJSON("/api/dashboard/overview"),
  network: (params) => getJSON(`/api/network?${new URLSearchParams(params)}`),
  organizedGroups: (minSize = 3) => getJSON(`/api/organized-groups?min_size=${minSize}`),
  hotspots: (topN = 10, category) =>
    getJSON(`/api/hotspots?top_n=${topN}${category ? `&category=${encodeURIComponent(category)}` : ""}`),
  trends: (groupBy = "month", category) =>
    getJSON(`/api/trends?group_by=${groupBy}${category ? `&category=${encodeURIComponent(category)}` : ""}`),
  forecast: (monthsAhead = 3, topN = 5) => getJSON(`/api/forecast?months_ahead=${monthsAhead}&top_n=${topN}`),
  socio: (location) => getJSON(`/api/socio${location ? `?location=${encodeURIComponent(location)}` : ""}`),
  offenderDemographics: () => getJSON("/api/offender-demographics"),
  topOffenders: (topN = 10, location) =>
    getJSON(`/api/offenders/top?top_n=${topN}${location ? `&location=${encodeURIComponent(location)}` : ""}`),
  offenderDetail: (id) => getJSON(`/api/offenders/${id}`),
  firSearch: (params) => getJSON(`/api/fir/search?${new URLSearchParams(params)}`),
  firDetail: (id) => getJSON(`/api/fir/${id}`),
  firSimilar: (id) => getJSON(`/api/fir/${id}/similar`),
  firLeads: (id) => getJSON(`/api/fir/${id}/leads`),
  financial: (personId) => getJSON(`/api/financial/${personId}`),
  financialFlagged: (topN = 20) => getJSON(`/api/financial-flagged?top_n=${topN}`),
  audit: (role) => getJSON(`/api/audit?role=${encodeURIComponent(role)}`),
};
