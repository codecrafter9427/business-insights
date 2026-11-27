import { getDemoToken } from "./auth";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8005";

export type ApiError = { error?: { code?: string; message?: string } };

async function apiFetch<T>(
  path: string,
  init: RequestInit = {}
): Promise<T> {
  const token = getDemoToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(init.body instanceof FormData) && !headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as ApiError | null;
    throw new Error(body?.error?.message ?? `Request failed (${res.status})`);
  }
  if (res.status === 204) return undefined as T;
  const ct = res.headers.get("content-type") ?? "";
  if (ct.includes("text/csv")) {
    return (await res.text()) as T;
  }
  return res.json() as Promise<T>;
}

export async function demoLogin(
  email: string,
  password: string
): Promise<{
  access_token: string;
  user: { email: string; role: string; organization?: string; display_name?: string };
}> {
  const res = await fetch(`${API_BASE}/api/v1/auth/demo-login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const message = body?.error?.message ?? `Login failed (${res.status})`;
    throw new Error(message);
  }
  return res.json();
}

export type Dataset = {
  id: string;
  name: string;
  description: string | null;
  row_count: number;
  schema_fields: string[];
  is_archived: boolean;
};

export type MetricDefinition = {
  id: string;
  code: string;
  name: string;
  description: string | null;
  formula: string;
  source_fields: string[];
  unit: string;
  caveats: string | null;
  refresh_cadence: string;
};

export type ChartPayload = {
  kind: "trend" | "breakdown" | "funnel";
  metric_code?: string;
  series?: Array<{ period: string; value: number; row_count?: number }>;
  items?: Array<{
    dimension?: string;
    stage?: string;
    value: number;
    row_count?: number;
  }>;
};

export type DashboardWidget = {
  id: string;
  title: string;
  widget_type: string;
  position: number;
  is_visible: boolean;
  metric_code: string | null;
  value: number | null;
  unit: string | null;
  formula: string | null;
  source_fields: string[] | null;
  caveats: string | null;
  row_count: number | null;
  chart: ChartPayload | null;
};

export type Dashboard = {
  id: string;
  name: string;
  description: string | null;
  period_start: string;
  period_end: string;
  layout: Record<string, unknown>;
  widgets: DashboardWidget[];
};

export type DatasetRow = {
  id: string;
  period_date: string;
  dimension_key: string;
  dimensions: Record<string, unknown>;
  measures: Record<string, unknown>;
};

export type ImportJob = {
  id: string;
  dataset_id: string | null;
  status: string;
  source_filename: string | null;
  summary: Record<string, unknown>;
  headers: string[];
  suggested_map: Record<string, string>;
  column_map: Record<string, string> | null;
};

export type AISource = { type: string; id: string; label: string };

export type AIResponse = {
  result: Record<string, unknown>;
  explanation: string;
  sources: AISource[];
  requires_confirmation: boolean;
};

export type AlertRule = {
  id: string;
  name: string;
  metric_code: string | null;
  metric_name: string | null;
  condition: string;
  threshold: number;
  is_active: boolean;
};

export type AlertFiring = {
  rule_id: string;
  rule_name: string;
  metric_code: string;
  metric_name: string;
  condition: string;
  threshold: number;
  current_value: number;
  unit: string;
  triggered: boolean;
  message: string;
};

export type ConnectorCatalogItem = {
  product_key: string;
  display_name: string;
  default_base_url: string;
  metric_codes: string[];
  summary_paths: string[];
};

export type ConnectorConnection = {
  id: string;
  product_key: string;
  display_name: string;
  base_url: string;
  status: string;
  api_version: string | null;
  last_health_at: string | null;
  last_sync_at: string | null;
  last_error: string | null;
  has_credential: boolean;
  token_hint: string | null;
  metric_codes: string[];
  capabilities: Record<string, unknown>;
};

export type ConnectorSyncRun = {
  id: string;
  connection_id: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  rows_written: number;
  partial: boolean;
  missing_codes: string[];
  error_message: string | null;
  summary: Record<string, unknown>;
};

export const api = {
  listDatasets: () =>
    apiFetch<{ items: Dataset[]; total: number }>("/api/v1/datasets"),
  getDataset: (id: string) => apiFetch<Dataset>(`/api/v1/datasets/${id}`),
  listDatasetRows: (id: string, qs = "") =>
    apiFetch<{ items: DatasetRow[]; total: number }>(
      `/api/v1/datasets/${id}/rows${qs}`
    ),
  exportDatasetCsvUrl: (id: string) =>
    `${API_BASE}/api/v1/datasets/${id}/export.csv`,
  listMetricDefinitions: () =>
    apiFetch<{ items: MetricDefinition[]; total: number }>(
      "/api/v1/metric-definitions"
    ),
  getDefaultDashboard: (
    start?: string,
    end?: string,
    includeHidden = false
  ) => {
    const params = new URLSearchParams();
    if (start) params.set("start_date", start);
    if (end) params.set("end_date", end);
    if (includeHidden) params.set("include_hidden", "true");
    const q = params.toString();
    return apiFetch<Dashboard>(
      `/api/v1/dashboards/default${q ? `?${q}` : ""}`
    );
  },
  updateDashboardLayout: (
    dashboardId: string,
    payload: {
      layout?: Record<string, unknown>;
      widgets?: Array<{ id: string; position: number; is_visible: boolean }>;
    }
  ) =>
    apiFetch<Dashboard>(`/api/v1/dashboards/${dashboardId}/layout`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  drillMetric: (code: string, start: string, end: string) =>
    apiFetch<{
      items: DatasetRow[];
      total: number;
      dataset_name: string | null;
      metric_code: string;
    }>(
      `/api/v1/metrics/${code}/drill?start_date=${start}&end_date=${end}&page_size=100`
    ),
  exportMetricsCsvUrl: (start?: string, end?: string) => {
    const params = new URLSearchParams();
    if (start) params.set("start_date", start);
    if (end) params.set("end_date", end);
    const q = params.toString();
    return `${API_BASE}/api/v1/metrics/export.csv${q ? `?${q}` : ""}`;
  },
  listImports: () =>
    apiFetch<{ items: ImportJob[]; total: number }>("/api/v1/imports"),
  uploadImport: async (datasetId: string, file: File) => {
    const form = new FormData();
    form.append("dataset_id", datasetId);
    form.append("file", file);
    return apiFetch<ImportJob>("/api/v1/imports/upload", {
      method: "POST",
      body: form,
    });
  },
  setMapping: (jobId: string, column_map: Record<string, string>) =>
    apiFetch<ImportJob>(`/api/v1/imports/${jobId}/mapping`, {
      method: "PUT",
      body: JSON.stringify({ column_map }),
    }),
  previewImport: (jobId: string) =>
    apiFetch<{
      valid_count: number;
      invalid_count: number;
      invalid_rows: Array<{ row_number: number; errors: string[] }>;
      preview_rows: DatasetRow[] | Record<string, unknown>[];
      column_map: Record<string, string>;
    }>(`/api/v1/imports/${jobId}/preview`, { method: "POST" }),
  commitImport: (jobId: string) =>
    apiFetch<{
      status: string;
      summary: Record<string, unknown>;
    }>(`/api/v1/imports/${jobId}/commit`, { method: "POST" }),
  askMetrics: (input: string, options: Record<string, unknown> = {}) =>
    apiFetch<AIResponse>("/api/v1/ai/ask-metrics", {
      method: "POST",
      body: JSON.stringify({ input, context_ids: [], options }),
    }),
  weeklySummary: (input = "Weekly summary", options: Record<string, unknown> = {}) =>
    apiFetch<AIResponse>("/api/v1/ai/weekly-summary", {
      method: "POST",
      body: JSON.stringify({ input, context_ids: [], options }),
    }),
  metricStory: (input: string, options: Record<string, unknown> = {}) =>
    apiFetch<AIResponse>("/api/v1/ai/metric-story", {
      method: "POST",
      body: JSON.stringify({ input, context_ids: [], options }),
    }),
  listAlertRules: () =>
    apiFetch<{ items: AlertRule[]; total: number }>("/api/v1/alerts"),
  evaluateAlerts: (start?: string, end?: string) => {
    const params = new URLSearchParams();
    if (start) params.set("start_date", start);
    if (end) params.set("end_date", end);
    const q = params.toString();
    return apiFetch<{
      period_start: string;
      period_end: string;
      firings: AlertFiring[];
      triggered_count: number;
    }>(`/api/v1/alerts/evaluate${q ? `?${q}` : ""}`);
  },
  createAlertRule: (body: {
    name: string;
    metric_code: string;
    condition: "above" | "below";
    threshold: number;
    is_active?: boolean;
  }) =>
    apiFetch<AlertRule>("/api/v1/alerts", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  patchAlertRule: (
    id: string,
    body: Partial<{ name: string; condition: string; threshold: number; is_active: boolean }>
  ) =>
    apiFetch<AlertRule>(`/api/v1/alerts/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  resetDemo: () =>
    apiFetch<{ status: string; message: string }>("/api/v1/demo/reset", {
      method: "POST",
    }),
  listConnectors: () =>
    apiFetch<{
      enabled: boolean;
      items: ConnectorConnection[];
      total: number;
      catalog: ConnectorCatalogItem[];
    }>("/api/v1/connectors"),
  createConnector: (body: {
    product_key: string;
    base_url?: string;
    display_name?: string;
  }) =>
    apiFetch<ConnectorConnection>("/api/v1/connectors", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  connectConnector: (
    id: string,
    body: { api_token: string; external_organization_hint?: string }
  ) =>
    apiFetch<ConnectorConnection>(`/api/v1/connectors/${id}/connect`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  disconnectConnector: (id: string) =>
    apiFetch<ConnectorConnection>(`/api/v1/connectors/${id}/disconnect`, {
      method: "POST",
    }),
  healthConnector: (id: string) =>
    apiFetch<{
      connection_id: string;
      ok: boolean;
      status: string;
      api_version: string | null;
      error?: { code?: string; message?: string } | null;
    }>(`/api/v1/connectors/${id}/health`, { method: "POST" }),
  syncConnector: (id: string) =>
    apiFetch<ConnectorSyncRun>(`/api/v1/connectors/${id}/sync`, {
      method: "POST",
    }),
  listConnectorSyncRuns: (id: string) =>
    apiFetch<{ items: ConnectorSyncRun[]; total: number }>(
      `/api/v1/connectors/${id}/sync-runs`
    ),
};

export async function downloadWithAuth(url: string, filename: string) {
  const token = getDemoToken();
  const res = await fetch(url, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new Error(`Download failed (${res.status})`);
  const blob = await res.blob();
  const href = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = href;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(href);
}

export { API_BASE };
