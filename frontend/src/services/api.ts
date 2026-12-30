import type {
  ChangeSummary,
  ChatMessage,
  ChatResponse,
  DashboardSummary,
  ExperimentProposal,
  ExperimentResult,
  ExplanationResult,
  LabResultRecord,
  ReportResponse,
  StatSummary,
  UploadResponse,
} from "./types";

// In dev, Vite proxies /api -> http://localhost:8000 (see vite.config.ts).
// In production (Docker), nginx does the same proxying - see frontend/nginx.conf.
const BASE = "/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API error ${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string }>("/health"),

  /**
   * Upload a lab result file.
   * Supported by the backend dispatcher: .csv, .xlsx, .xls, .pdf.
   *
   * `patientId` and `reportDate` are optional form fields the backend uses
   * when the file itself doesn't contain that information (which is common
   * for PDFs from lab portals).
   */
  uploadFile: async (
    file: File,
    patientId: string = "ME",
    reportDate?: string
  ): Promise<UploadResponse> => {
    const form = new FormData();
    form.append("file", file);
    form.append("patient_id", patientId);
    if (reportDate) form.append("report_date", reportDate);

    const res = await fetch(`${BASE}/upload`, { method: "POST", body: form });
    if (!res.ok) {
      const detail = await res.text();
      throw new Error(detail || `Upload failed (${res.status})`);
    }
    return res.json();
  },

  /**
   * Fetch a lab report from a public URL.
   * The backend detects the content type (.csv/.xlsx/.pdf/HTML table)
   * automatically and rejects private/internal hosts.
   */
  uploadFromUrl: async (
    url: string,
    patientId: string = "ME"
  ): Promise<UploadResponse> => {
    return request<UploadResponse>("/upload/from-url", {
      method: "POST",
      body: JSON.stringify({ url, patient_id: patientId }),
    });
  },

  // Kept for local development: loads the clearly-labeled synthetic dataset.
  // Not intended for production use - the button is hidden outside dev mode.
  loadSyntheticDemo: () =>
    request<{ accepted: number; rejected: number; results: LabResultRecord[] }>(
      "/upload/synthetic-demo",
      { method: "POST" }
    ),

  clearResults: () => request<{ cleared: boolean }>("/lab-results", { method: "DELETE" }),

  listResults: () => request<LabResultRecord[]>("/lab-results"),

  dashboardSummary: () => request<DashboardSummary>("/dashboard/summary"),

  getTestHistory: (testName: string) =>
    request<{ test_name: string; unit: string; points: LabResultRecord[] }>(
      `/lab-results/${encodeURIComponent(testName)}/trends`
    ),

  proposeExperiment: (targetTest: string) =>
    request<ExperimentProposal>("/ml/experiments/propose", {
      method: "POST",
      body: JSON.stringify({ target_test: targetTest }),
    }),

  runExperiment: (experimentId: string, inputValues?: Record<string, number>) =>
    request<ExperimentResult>(`/ml/experiments/${experimentId}/run`, {
      method: "POST",
      body: JSON.stringify({ input_values: inputValues ?? null }),
    }),

  explainPrediction: (predictionId: string) =>
    request<ExplanationResult>(`/ml/explain/${predictionId}`, { method: "POST" }),

  chat: (message: string, selectedTest: string | null, history: ChatMessage[]) =>
    request<ChatResponse>("/agent/chat", {
      method: "POST",
      body: JSON.stringify({
        session_id: "default-session",
        message,
        selected_test: selectedTest,
        history,
      }),
    }),

  generateReport: () => request<ReportResponse>("/reports/generate", { method: "POST" }),
};

// ---------------------------------------------------------------------------
// Client-side helpers. These operate on data already loaded by listResults(),
// to avoid extra round-trips for simple aggregations.
// ---------------------------------------------------------------------------

export function groupByTest(records: LabResultRecord[]): Map<string, LabResultRecord[]> {
  const map = new Map<string, LabResultRecord[]>();
  for (const r of records) {
    const key = r.standardized_test_name;
    if (!map.has(key)) map.set(key, []);
    map.get(key)!.push(r);
  }
  return map;
}

export function computeStatsClientSide(records: LabResultRecord[]): StatSummary | null {
  if (records.length === 0) return null;
  const sorted = [...records].sort((a, b) => a.timestamp.localeCompare(b.timestamp));
  const values = sorted.map((r) => r.value);
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  const sortedVals = [...values].sort((a, b) => a - b);
  const median =
    sortedVals.length % 2 === 0
      ? (sortedVals[sortedVals.length / 2 - 1] + sortedVals[sortedVals.length / 2]) / 2
      : sortedVals[(sortedVals.length - 1) / 2];
  const std = Math.sqrt(values.reduce((a, b) => a + (b - mean) ** 2, 0) / values.length);
  const latest = sorted[sorted.length - 1];
  return {
    test_name: latest.standardized_test_name,
    n: values.length,
    mean: Math.round(mean * 1000) / 1000,
    median: Math.round(median * 1000) / 1000,
    std: Math.round(std * 1000) / 1000,
    min: Math.min(...values),
    max: Math.max(...values),
    latest_value: latest.value,
    latest_status: latest.status,
  };
}

export function computeChangeClientSide(records: LabResultRecord[]): ChangeSummary | null {
  if (records.length === 0) return null;
  const sorted = [...records].sort((a, b) => a.timestamp.localeCompare(b.timestamp));
  const first = sorted[0];
  const last = sorted[sorted.length - 1];
  const absChange = Math.round((last.value - first.value) * 1000) / 1000;
  const pctChange = first.value !== 0 ? Math.round((absChange / first.value) * 10000) / 100 : 0;
  return {
    test_name: last.standardized_test_name,
    period: "all",
    first_value: first.value,
    last_value: last.value,
    absolute_change: absChange,
    percent_change: pctChange,
    direction: absChange > 0 ? "increased" : absChange < 0 ? "decreased" : "unchanged",
    data_sufficiency:
      sorted.length === 1
        ? "single point - no trend can be computed"
        : sorted.length === 2
        ? "only two data points - trend is indicative, not robust"
        : "sufficient",
  };
}