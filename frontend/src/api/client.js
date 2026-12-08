const API_BASE = String(import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

export function safeNextPath(value) {
  if (typeof value !== "string") return "/dashboard";
  const path = value.trim();
  if (!path.startsWith("/") || path.startsWith("//") || path.includes("\\") || path.includes("://")) {
    return "/dashboard";
  }
  return path;
}

export function getToken() {
  return sessionStorage.getItem("es_token") || localStorage.getItem("es_token") || "";
}

export function saveSession(token, user, remember) {
  clearSession();
  const store = remember ? localStorage : sessionStorage;
  store.setItem("es_token", token);
  store.setItem("es_user", JSON.stringify(user));
}

export function clearSession() {
  sessionStorage.removeItem("es_token");
  sessionStorage.removeItem("es_user");
  localStorage.removeItem("es_token");
  localStorage.removeItem("es_user");
}

function withToken(url) {
  const token = getToken();
  if (!token) return url;
  return `${url}${url.includes("?") ? "&" : "?"}access_token=${encodeURIComponent(token)}`;
}

async function request(path, options = {}) {
  const { timeoutMs = 20000, ...fetchOptions } = options;
  const token = getToken();
  const headers = { ...(fetchOptions.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (!(fetchOptions.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...fetchOptions,
      headers,
      signal: controller.signal,
    });
  } catch (err) {
    if (err && err.name === "AbortError") {
      throw new Error("The request timed out. The server may be busy or restarting. Try again.");
    }
    throw new Error("Could not reach the server. It may be restarting. Try again in a moment.");
  } finally {
    clearTimeout(timer);
  }

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || err.message || msg;
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  getAssetUrl: (relPath) => {
    if (!relPath) return "";
    if (relPath.startsWith("http")) return relPath;
    if (relPath.startsWith("/api/")) return withToken(`${API_BASE}${relPath}`);
    return withToken(`${API_BASE}/api/data/${relPath}`);
  },

  health: () => request("/api/health"),

  // Auth
  login: (email, password, remember = false) =>
    request("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password, remember }) }),
  register: (payload) =>
    request("/api/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  me: () => request("/api/auth/me"),
  updateProfile: (payload) =>
    request("/api/auth/profile", { method: "PUT", body: JSON.stringify(payload) }),
  logout: () => request("/api/auth/logout", { method: "POST" }),

  // Events
  listEvents: () => request("/api/events"),
  getEvent: (id) => request(`/api/events/${id}`),
  createEvent: (payload) =>
    request("/api/events", { method: "POST", body: JSON.stringify(payload) }),
  updateEvent: (id, payload) =>
    request(`/api/events/${id}`, { method: "PUT", body: JSON.stringify(payload) }),
  deleteEvent: (id) => request(`/api/events/${id}`, { method: "DELETE" }),
  seedDemo: () => request("/api/events/seed-demo", { method: "POST" }),

  // Documents & RAG
  listDocuments: (eventId) => request(`/api/documents/event/${eventId}`),
  uploadDocuments: (eventId, files) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f));
    return request(`/api/documents/upload/${eventId}`, { method: "POST", body: fd, timeoutMs: 120000 });
  },
  searchEvidence: (eventId, q) =>
    request(`/api/documents/search/${eventId}?q=${encodeURIComponent(q)}`),
  getChunk: (chunkId) => request(`/api/documents/chunk/${chunkId}`),
  deleteDocument: (docId) => request(`/api/documents/${docId}`, { method: "DELETE" }),
  updateDocumentCategory: (docId, docCategory) =>
    request(`/api/documents/${docId}/category`, {
      method: "PATCH",
      body: JSON.stringify({ doc_category: docCategory }),
    }),
  reprocessDocuments: (eventId) =>
    request(`/api/documents/reprocess/${eventId}`, { method: "POST", timeoutMs: 120000 }),

  // Verification
  getVerification: (eventId) => request(`/api/verification/${eventId}`),
  addFact: (eventId, payload) =>
    request(`/api/verification/${eventId}/facts`, { method: "POST", body: JSON.stringify(payload) }),
  updateFact: (factId, payload) =>
    request(`/api/verification/facts/${factId}`, { method: "PUT", body: JSON.stringify(payload) }),
  resolveContradiction: (cid, resolvedValue) =>
    request(`/api/verification/contradictions/${cid}/resolve`, {
      method: "POST",
      body: JSON.stringify({ resolved_value: resolvedValue }),
    }),

  // Analytics
  computeAnalytics: (eventId) => request(`/api/analytics/${eventId}/compute`, { method: "POST", timeoutMs: 60000 }),

  // Templates
  listTemplates: () => request("/api/templates"),
  recommendTemplates: (eventId) => request(`/api/templates/recommend/${eventId}`),
  selectTemplate: (eventId, templateId) =>
    request("/api/templates/select", {
      method: "POST",
      body: JSON.stringify({ event_id: eventId, template_id: templateId }),
    }),
  favoriteTemplate: (templateId) => request(`/api/templates/${templateId}/favorite`, { method: "POST" }),
  unfavoriteTemplate: (templateId) => request(`/api/templates/${templateId}/favorite`, { method: "DELETE" }),
  extractTemplate: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/api/templates/extract", { method: "POST", body: fd });
  },
  saveTemplate: (payload) => request("/api/templates", { method: "POST", body: JSON.stringify(payload) }),
  updateTemplate: (templateId, payload) =>
    request(`/api/templates/${templateId}`, { method: "PUT", body: JSON.stringify(payload) }),
  duplicateTemplate: (templateId) => request(`/api/templates/${templateId}/duplicate`, { method: "POST" }),
  deleteTemplate: (templateId) => request(`/api/templates/${templateId}`, { method: "DELETE" }),

  // Reports
  listReports: (eventId = null) =>
    request(eventId ? `/api/reports?event_id=${encodeURIComponent(eventId)}` : "/api/reports"),
  getReport: (reportId) => request(`/api/reports/${reportId}`),
  generateReport: (payload) =>
    request("/api/reports/generate", { method: "POST", body: JSON.stringify(payload), timeoutMs: 180000 }),
  saveReport: (reportId, payload) =>
    request(`/api/reports/${reportId}`, { method: "PUT", body: JSON.stringify(payload) }),
  regenerateSection: (reportId, payload) =>
    request(`/api/reports/${reportId}/regenerate-section`, { method: "POST", body: JSON.stringify(payload), timeoutMs: 120000 }),
  restoreVersion: (reportId, versionNumber) =>
    request(`/api/reports/${reportId}/restore-version/${versionNumber}`, { method: "POST" }),
  deleteReport: (reportId) => request(`/api/reports/${reportId}`, { method: "DELETE" }),

  // Exports & Backup URLs
  docxUrl: (reportId) => withToken(`${API_BASE}/api/exports/report/${reportId}/docx`),
  pdfUrl: (reportId) => withToken(`${API_BASE}/api/exports/report/${reportId}/pdf`),
  previewHtmlUrl: (reportId) => withToken(`${API_BASE}/api/reports/${reportId}/preview-html`),
  zipUrl: (eventId, reportId) =>
    withToken(`${API_BASE}/api/exports/event/${eventId}/zip${reportId ? `?report_id=${reportId}` : ""}`),
  backupUrl: () => withToken(`${API_BASE}/api/exports/backup`),
  restoreBackup: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/api/exports/restore", { method: "POST", body: fd });
  },

  // Settings
  getSettings: () => request("/api/settings"),
  updateSettings: (payload) =>
    request("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
  getOllamaStatus: (baseUrl) =>
    request(`/api/settings/ollama-status${baseUrl ? `?base_url=${encodeURIComponent(baseUrl)}` : ""}`),
  testConnection: (payload) =>
    request("/api/settings/test-connection", { method: "POST", body: JSON.stringify(payload) }),
};
