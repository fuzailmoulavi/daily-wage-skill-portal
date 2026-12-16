import type {
  AccountSummary,
  AuthTokenResponse,
  ClientProfile,
  DemandForecastResponse,
  DemoProfiles,
  EmployerProfile,
  Engagement,
  EvaluationReport,
  InteractionSummary,
  Job,
  JobRecommendationsResponse,
  Locality,
  MatchingContextType,
  MatchingPreference,
  NotificationItem,
  PortfolioItem,
  ProfessionalProfile,
  ProfessionalRecommendationsResponse,
  Project,
  ProjectRecommendationsResponse,
  Taxonomy,
  UserDocument,
  WorkerProfile,
  WorkerRecommendationsResponse,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE || "") + "/api/v1";
const TOKEN_KEY = "lw_jwt_token_v1";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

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
      // Ignore parse errors
    }
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

export const api = {
  getTaxonomy: () => request<Taxonomy>("/reference/taxonomy"),
  getLocalities: () => request<Locality[]>("/reference/localities"),
  getDemoProfiles: () => request<DemoProfiles>("/demo/profiles"),

  demoLogin: (accountId: number) =>
    request<AuthTokenResponse>("/auth/demo-login", {
      method: "POST",
      body: JSON.stringify({ account_id: accountId }),
    }),
  login: (login_identifier: string, password: string) =>
    request<AuthTokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ login_identifier, password }),
    }),
  register: (payload: Record<string, unknown>) =>
    request<AuthTokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getMe: () => request<AccountSummary>("/auth/me"),
  listDocuments: () => request<UserDocument[]>("/auth/documents"),
  submitDocument: (payload: { doc_type: string; title: string; reference_number: string }) =>
    request<UserDocument>("/auth/documents", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getWorker: (workerId: number) => request<WorkerProfile>(`/workers/${workerId}`),
  updateWorker: (workerId: number, payload: Record<string, unknown>) =>
    request<WorkerProfile>(`/workers/${workerId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  getEmployer: (employerId: number) => request<EmployerProfile>(`/employers/${employerId}`),
  getClient: (clientId: number) => request<ClientProfile>(`/clients/${clientId}`),
  getProfessional: (profId: number) => request<ProfessionalProfile>(`/professionals/${profId}`),
  updateProfessional: (profId: number, payload: Record<string, unknown>) =>
    request<ProfessionalProfile>(`/professionals/${profId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  addPortfolioItem: (profId: number, payload: Record<string, unknown>) =>
    request<PortfolioItem>(`/professionals/${profId}/portfolio`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deletePortfolioItem: (profId: number, itemId: number) =>
    request<void>(`/professionals/${profId}/portfolio/${itemId}`, {
      method: "DELETE",
    }),

  listJobs: (params: Record<string, unknown> = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") query.set(k, String(v));
    });
    const qs = query.toString();
    return request<Job[]>(`/jobs${qs ? `?${qs}` : ""}`);
  },
  createJob: (payload: Record<string, unknown>) =>
    request<Job>("/jobs", { method: "POST", body: JSON.stringify(payload) }),
  getJobRecommendations: (jobId: number) =>
    request<JobRecommendationsResponse>(`/jobs/${jobId}/recommendations`),
  getWorkerRecommendations: (workerId: number, params: Record<string, unknown> = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") query.set(k, String(v));
    });
    const qs = query.toString();
    return request<WorkerRecommendationsResponse>(
      `/workers/${workerId}/recommendations${qs ? `?${qs}` : ""}`
    );
  },

  listProjects: (params: Record<string, unknown> = {}) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") query.set(k, String(v));
    });
    const qs = query.toString();
    return request<Project[]>(`/projects${qs ? `?${qs}` : ""}`);
  },
  createProject: (payload: Record<string, unknown>) =>
    request<Project>("/projects", { method: "POST", body: JSON.stringify(payload) }),
  getProjectRecommendations: (projectId: number) =>
    request<ProjectRecommendationsResponse>(`/projects/${projectId}/recommendations`),
  getProfessionalRecommendations: (
    profId: number,
    params: Record<string, unknown> = {}
  ) => {
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") query.set(k, String(v));
    });
    const qs = query.toString();
    return request<ProfessionalRecommendationsResponse>(
      `/professionals/${profId}/recommendations${qs ? `?${qs}` : ""}`
    );
  },

  listEngagements: (statusFilter?: string) =>
    request<Engagement[]>(
      `/engagements${statusFilter ? `?status_filter=${statusFilter}` : ""}`
    ),
  createEngagement: (payload: Record<string, unknown>) =>
    request<Engagement>("/engagements", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  respondEngagement: (engagementId: number, payload: Record<string, unknown>) =>
    request<Engagement>(`/engagements/${engagementId}/respond`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  getPreferences: (context: MatchingContextType) =>
    request<MatchingPreference>(`/preferences/${context}`),
  savePreferences: (
    context: MatchingContextType,
    payload: { weights: Record<string, number>; hard_filters: Record<string, unknown> }
  ) =>
    request<MatchingPreference>(`/preferences/${context}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  resetPreferences: (context: MatchingContextType) =>
    request<MatchingPreference>(`/preferences/${context}`, {
      method: "DELETE",
    }),

  logInteraction: (payload: {
    context: MatchingContextType;
    entity_type: "job" | "project" | "worker" | "professional";
    entity_id: number;
    action: "view" | "click" | "apply" | "invite" | "accept" | "complete";
  }) =>
    request<{ status: string }>("/intelligence/interactions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getIntelligenceSummary: () =>
    request<InteractionSummary>("/intelligence/summary"),
  getDemandForecast: () => request<DemandForecastResponse>("/intelligence/forecast"),
  getEvaluation: () => request<EvaluationReport>("/evaluation/compare"),

  listNotifications: () => request<NotificationItem[]>("/notifications"),
  markNotificationRead: (notificationId: number) =>
    request<NotificationItem>(`/notifications/${notificationId}/read`, {
      method: "PATCH",
    }),
  markAllNotificationsRead: () =>
    request<{ marked_read: number }>("/notifications/read-all", {
      method: "POST",
    }),

  submitReport: (payload: {
    target_type: "job" | "project" | "account";
    target_id: number;
    reason: string;
    details?: string | null;
  }) =>
    request("/reports", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
