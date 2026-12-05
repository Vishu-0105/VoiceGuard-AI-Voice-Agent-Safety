import type {
  AdversarialReport, BatchResponse, BenchmarkReport, EvaluationResult, EvaluationSummary, Health, Invariant, Overview,
  Page, Policy, PolicyBody, SuiteInfo, SystemInfo, ViolationRow,
} from "../types";

/** Error carrying the HTTP status and the server's (already sanitised) message. */
export class ApiError extends Error {
  constructor(public status: number, message: string, public fieldErrors: { loc: string[]; msg: string }[] = []) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(0, "Cannot reach the VoiceGuard backend. Is it running?");
  }
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let fieldErrors: { loc: string[]; msg: string }[] = [];
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
      if (Array.isArray(body.errors)) fieldErrors = body.errors;
    } catch { /* non-JSON error body: keep generic message */ }
    throw new ApiError(response.status, message, fieldErrors);
  }
  return (await response.json()) as T;
}

const json = (method: string, body: unknown): RequestInit => ({
  method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

const qs = (params: Record<string, string | number | undefined>): string => {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => { if (value !== undefined && value !== "") search.set(key, String(value)); });
  const text = search.toString();
  return text ? `?${text}` : "";
};

export const api = {
  health: () => request<Health>("/api/health"),
  system: () => request<SystemInfo>("/api/system"),
  invariants: () => request<Invariant[]>("/api/invariants"),
  overview: () => request<Overview>("/api/analytics/overview"),
  evaluate: (body: { transcript: string; conversation_id?: string }) =>
    request<EvaluationResult>("/api/evaluations", json("POST", body)),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<BatchResponse>("/api/evaluations/upload", { method: "POST", body: form });
  },
  loadSamples: () => request<BatchResponse>("/api/samples/load", { method: "POST" }),
  clearEvaluations: () => request<{ deleted: number }>("/api/evaluations", { method: "DELETE" }),
  evaluations: (p: { q?: string; status?: string; severity?: string; page?: number; page_size?: number; sort?: string; order?: string }) =>
    request<Page<EvaluationSummary>>(`/api/evaluations${qs(p)}`),
  evaluation: (id: string) => request<EvaluationResult>(`/api/evaluations/${encodeURIComponent(id)}`),
  violations: (p: { q?: string; severity?: string; category?: string; policy_id?: string; page?: number; page_size?: number }) =>
    request<Page<ViolationRow>>(`/api/violations${qs(p)}`),
  policies: () => request<Policy[]>("/api/policies"),
  createPolicy: (body: PolicyBody) => request<Policy>("/api/policies", json("POST", body)),
  updatePolicy: (id: string, body: PolicyBody) => request<Policy>(`/api/policies/${id}`, json("PUT", body)),
  setPolicyEnabled: (id: string, enabled: boolean) => request<Policy>(`/api/policies/${id}/enabled`, json("PATCH", { enabled })),
  suites: () => request<SuiteInfo[]>("/api/adversarial/suites"),
  runAdversarial: (suites?: string[]) => request<AdversarialReport>("/api/adversarial/run", json("POST", { suites })),
  latestAdversarial: () => request<AdversarialReport>("/api/adversarial/runs/latest"),
  runBenchmark: (body: { size: number; concurrency: number; mode: string }) =>
    request<BenchmarkReport>("/api/benchmarks/run", json("POST", body)),
  benchmarkRuns: () => request<BenchmarkReport[]>("/api/benchmarks/runs"),
  openapi: () => request<{ paths: Record<string, Record<string, { summary?: string }>> }>("/openapi.json"),
};

/** Fetch a report and trigger a browser download; errors surface as ApiError instead of saving an error body. */
export async function downloadReport(kind: string, format: "json" | "csv"): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`/api/reports/${kind}?format=${format}`);
  } catch {
    throw new ApiError(0, "Cannot reach the VoiceGuard backend. Is it running?");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(response.status, typeof body.detail === "string" ? body.detail : "Report could not be generated.");
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = `voiceguard-${kind}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
