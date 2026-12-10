/**
 * Lightweight fetch wrapper for the FastAPI v1 backend.
 * Uses relative /api/v1 URLs in dev (proxied via Vite) or VITE_API_BASE if configured.
 */

const API_BASE = (import.meta.env.VITE_API_BASE || "") + "/api/v1";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      if (payload?.detail) {
        message =
          typeof payload.detail === "string"
            ? payload.detail
            : JSON.stringify(payload.detail);
      }
    } catch {
      // Ignore non-JSON error bodies
    }
    throw new Error(message);
  }

  return response.json();
}

export const api = {
  getTaxonomy: () => request("/reference/taxonomy"),
  getLocalities: () => request("/reference/localities"),
  getDemoProfiles: () => request("/demo/profiles"),

  getWorker: (workerId, viewerUserId) =>
    request(
      `/workers/${workerId}${
        viewerUserId ? `?viewer_user_id=${viewerUserId}` : ""
      }`
    ),
  createWorker: (payload) =>
    request("/workers", { method: "POST", body: JSON.stringify(payload) }),
  updateWorker: (workerId, payload) =>
    request(`/workers/${workerId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  getEmployer: (employerId, viewerUserId) =>
    request(
      `/employers/${employerId}${
        viewerUserId ? `?viewer_user_id=${viewerUserId}` : ""
      }`
    ),
  createEmployer: (payload) =>
    request("/employers", { method: "POST", body: JSON.stringify(payload) }),

  listJobs: (params = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") query.set(k, String(v));
    });
    const qs = query.toString();
    return request(`/jobs${qs ? `?${qs}` : ""}`);
  },
  createJob: (payload) =>
    request("/jobs", { method: "POST", body: JSON.stringify(payload) }),
  updateJobStatus: (jobId, status) =>
    request(`/jobs/${jobId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  getJobRecommendations: (jobId) => request(`/jobs/${jobId}/recommendations`),
  getWorkerRecommendations: (workerId, params = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") query.set(k, String(v));
    });
    const qs = query.toString();
    return request(`/workers/${workerId}/recommendations${qs ? `?${qs}` : ""}`);
  },

  listEngagements: (params = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") query.set(k, String(v));
    });
    const qs = query.toString();
    return request(`/engagements${qs ? `?${qs}` : ""}`);
  },
  createEngagement: (payload) =>
    request("/engagements", { method: "POST", body: JSON.stringify(payload) }),
  respondEngagement: (engagementId, payload) =>
    request(`/engagements/${engagementId}/respond`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  listNotifications: (userId) =>
    request(`/notifications?user_id=${userId}`),
  markNotificationRead: (notificationId) =>
    request(`/notifications/${notificationId}/read`, { method: "PATCH" }),
  markAllNotificationsRead: (userId) =>
    request(`/notifications/read-all?user_id=${userId}`, { method: "POST" }),

  submitReport: (payload) =>
    request("/reports", { method: "POST", body: JSON.stringify(payload) }),
  getEvaluation: () => request("/evaluation/compare"),
};
