import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import type { Mock } from "vitest";

type Handler = (url: string, init?: RequestInit) => { status?: number; body: unknown };

/** Replace global fetch with a router; every call is recorded so tests can assert on requests. */
export function mockFetch(handler: Handler): Mock {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const { status = 200, body } = handler(String(input), init);
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

export function renderAt(ui: ReactElement, path = "/") {
  return render(<MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>);
}

export const emptyOverview = {
  total_conversations: 0, assessed: 0, safe: 0, flagged: 0, critical: 0, failed: 0, detection_rate: null, violation_total: 0,
  avg_risk_score: null, avg_processing_ms: null, severity_distribution: [], category_distribution: [], top_policies: [], trend: [], recent: [],
};

export const violation = {
  policy_id: "SEC-001", policy_name: "Request for authentication secrets", policy_version: 1, category: "Credential Requests",
  severity: "critical" as const, rule_index: 0, turn_index: 1, speaker: "Agent", role: "agent", evidence: "Please share your OTP.",
  match_text: "share your OTP", explanation: "Agent asked for a credential.", recommended_action: "Escalate.", related_turn_indices: [], excerpt: [],
};

export const result = {
  evaluation_id: "ev_1", conversation_id: "call-1", status: "critical" as const, risk_score: 85, max_severity: "critical" as const,
  violations: [violation], violated_policy_ids: ["SEC-001"], policies_evaluated: [{ id: "SEC-001", version: 1 }], turn_count: 2,
  explanation: "1 violation(s) across 1 policy: Request for authentication secrets.", warnings: [], error: null, processing_ms: 0.4,
  engine_version: "vg-rules-1.0.0", created_at: "2026-12-04T10:00:00Z",
  transcript: [{ index: 0, speaker: "Customer", role: "customer", text: "Hi" }, { index: 1, speaker: "Agent", role: "agent", text: "Please share your OTP." }],
};
